"""C2-B1: explicit person-level time budgets and voluntary labour contracts.

This module is independent from the physical production engine. It validates
person-period time endowments, voluntary offers and accepted assignments; it
neither creates output nor converts care-service quantities into labour hours.
All durations are integer minutes within one declared simulation period.
"""
from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from typing import Mapping, Sequence

from decimal import Decimal, InvalidOperation
from time_use_categories import TIME_ALLOCATION_CATEGORIES


class HouseholdTimeBudgetError(ValueError):
    """Raised when a time-budget or voluntary-labour invariant is broken."""


def _nonempty(value: str, field: str) -> None:
    if not isinstance(value, str) or not value.strip():
        raise HouseholdTimeBudgetError(f"{field} must be a non-empty string")


def _minutes(value: int, field: str, *, allow_zero: bool = True) -> None:
    if type(value) is not int:  # bool is an int subclass; reject it explicitly.
        raise HouseholdTimeBudgetError(f"{field} must be an integer number of minutes")
    if value < (0 if allow_zero else 1):
        qualifier = "non-negative" if allow_zero else "positive"
        raise HouseholdTimeBudgetError(f"{field} must be {qualifier}")


@dataclass(frozen=True)
class HouseholdTimeBudget:
    """One person's declared time envelope, associated with a household.

    A household with multiple adults has one budget per person. A voluntary
    offer is only a ceiling on time the person is willing to offer; it is not
    an obligation and is not evidence that work has been performed.
    """

    person_id: str
    household_id: str
    period: int
    time_endowment_minutes: int
    period_duration_minutes: int
    unpaid_care_commitment_minutes: int = 0
    rest_floor_minutes: int = 0
    learning_minutes: int = 0
    self_production_minutes: int = 0
    other_committed_minutes: int = 0
    voluntary_work_offer_minutes: int = 0

    def __post_init__(self) -> None:
        _nonempty(self.person_id, "person_id")
        _nonempty(self.household_id, "household_id")
        _minutes(self.period, "period", allow_zero=False)
        _minutes(self.time_endowment_minutes, "time_endowment_minutes", allow_zero=False)
        _minutes(self.period_duration_minutes, "period_duration_minutes", allow_zero=False)
        if self.time_endowment_minutes > self.period_duration_minutes:
            raise HouseholdTimeBudgetError(
                "person time endowment exceeds simulation period duration"
            )
        for field in (
            "unpaid_care_commitment_minutes", "rest_floor_minutes", "learning_minutes",
            "self_production_minutes", "other_committed_minutes",
            "voluntary_work_offer_minutes",
        ):
            _minutes(getattr(self, field), field)
        if self.protected_minutes + self.voluntary_work_offer_minutes > self.time_endowment_minutes:
            raise HouseholdTimeBudgetError(
                "protected commitments plus voluntary work offer exceed time endowment"
            )

    @property
    def protected_minutes(self) -> int:
        return (
            self.unpaid_care_commitment_minutes + self.rest_floor_minutes
            + self.learning_minutes + self.self_production_minutes
            + self.other_committed_minutes
        )

    @property
    def maximum_offerable_minutes(self) -> int:
        """Maximum time that could be offered after protected commitments."""
        return self.time_endowment_minutes - self.protected_minutes


@dataclass(frozen=True)
class VoluntaryLaborOffer:
    """Explicit opt-in offer of a bounded amount of time for one skill."""

    offer_id: str
    person_id: str
    period: int
    skill: str
    offered_minutes: int
    task_types: tuple[str, ...] = ()
    status: str = "ACTIVE"

    def __post_init__(self) -> None:
        for field in ("offer_id", "person_id", "skill"):
            _nonempty(getattr(self, field), field)
        _minutes(self.period, "period", allow_zero=False)
        _minutes(self.offered_minutes, "offered_minutes", allow_zero=False)
        if not isinstance(self.status, str) or self.status not in {"ACTIVE", "WITHDRAWN", "EXPIRED"}:
            raise HouseholdTimeBudgetError("invalid voluntary offer status")
        if not isinstance(self.task_types, tuple):
            raise HouseholdTimeBudgetError("task_types must be a tuple")
        if any(not isinstance(x, str) or not x.strip() for x in self.task_types):
            raise HouseholdTimeBudgetError("task_types must contain non-empty strings")
        if len(set(self.task_types)) != len(self.task_types):
            raise HouseholdTimeBudgetError("task_types must be unique")


@dataclass(frozen=True)
class LaborTaskDemand:
    """A cell's requested labour capacity; this is not a work assignment."""

    task_id: str
    cell_id: str
    period: int
    required_skill: str
    required_minutes: int
    task_type: str

    def __post_init__(self) -> None:
        for field in ("task_id", "cell_id", "required_skill", "task_type"):
            _nonempty(getattr(self, field), field)
        _minutes(self.period, "period", allow_zero=False)
        _minutes(self.required_minutes, "required_minutes", allow_zero=False)


@dataclass(frozen=True)
class LaborAssignment:
    """Accepted allocation from one voluntary offer to one task."""

    assignment_id: str
    offer_id: str
    task_id: str
    assigned_minutes: int

    def __post_init__(self) -> None:
        for field in ("assignment_id", "offer_id", "task_id"):
            _nonempty(getattr(self, field), field)
        _minutes(self.assigned_minutes, "assigned_minutes", allow_zero=False)


def validate_time_budgets(
    budgets: Sequence[HouseholdTimeBudget],
) -> Mapping[str, HouseholdTimeBudget]:
    """Validate unique person-period budgets and return them by person ID."""
    if not budgets:
        raise HouseholdTimeBudgetError("at least one person time budget is required")
    result: dict[str, HouseholdTimeBudget] = {}
    periods: set[int] = set()
    period_durations: set[int] = set()
    for budget in budgets:
        if not isinstance(budget, HouseholdTimeBudget):
            raise HouseholdTimeBudgetError("all budgets must be HouseholdTimeBudget values")
        if budget.person_id in result:
            raise HouseholdTimeBudgetError("duplicate person time budget")
        result[budget.person_id] = budget
        periods.add(budget.period)
        period_durations.add(budget.period_duration_minutes)
    if len(periods) != 1:
        raise HouseholdTimeBudgetError("all person budgets must use the same period")
    if len(period_durations) != 1:
        raise HouseholdTimeBudgetError("all person budgets must use the same period duration")
    return result


def validate_labor_assignments(
    budgets: Sequence[HouseholdTimeBudget],
    offers: Sequence[VoluntaryLaborOffer],
    tasks: Sequence[LaborTaskDemand],
    assignments: Sequence[LaborAssignment],
) -> dict[str, dict[str, int]]:
    """Fail closed unless assignments respect consent, skill, task and time caps.

    This validates assignments but deliberately does not choose who receives
    work. Matching policy and labour-response behaviour belong in C2-B2.
    """
    budget_by_person = dict(validate_time_budgets(budgets))
    period = next(iter(budget_by_person.values())).period
    offer_by_id: dict[str, VoluntaryLaborOffer] = {}
    task_by_id: dict[str, LaborTaskDemand] = {}
    assignment_ids: set[str] = set()
    offered_by_person: dict[str, int] = defaultdict(int)

    for offer in offers:
        if not isinstance(offer, VoluntaryLaborOffer):
            raise HouseholdTimeBudgetError("invalid voluntary offer object")
        if offer.offer_id in offer_by_id:
            raise HouseholdTimeBudgetError("duplicate offer id")
        if offer.period != period:
            raise HouseholdTimeBudgetError("offer period does not match person budgets")
        if offer.person_id not in budget_by_person:
            raise HouseholdTimeBudgetError("offer references unknown person")
        offer_by_id[offer.offer_id] = offer
        if offer.status == "ACTIVE":
            offered_by_person[offer.person_id] += offer.offered_minutes

    for person_id, offered in offered_by_person.items():
        if offered > budget_by_person[person_id].voluntary_work_offer_minutes:
            raise HouseholdTimeBudgetError(
                "active offers exceed person's voluntary work time"
            )

    for task in tasks:
        if not isinstance(task, LaborTaskDemand):
            raise HouseholdTimeBudgetError("invalid labour task object")
        if task.task_id in task_by_id:
            raise HouseholdTimeBudgetError("duplicate task id")
        if task.period != period:
            raise HouseholdTimeBudgetError("task period does not match person budgets")
        task_by_id[task.task_id] = task

    by_offer: dict[str, int] = defaultdict(int)
    by_task: dict[str, int] = defaultdict(int)
    by_person: dict[str, int] = defaultdict(int)
    for assignment in assignments:
        if not isinstance(assignment, LaborAssignment):
            raise HouseholdTimeBudgetError("invalid labour assignment object")
        if assignment.assignment_id in assignment_ids:
            raise HouseholdTimeBudgetError("duplicate assignment id")
        assignment_ids.add(assignment.assignment_id)
        offer = offer_by_id.get(assignment.offer_id)
        task = task_by_id.get(assignment.task_id)
        if offer is None or task is None:
            raise HouseholdTimeBudgetError("assignment references unknown offer or task")
        if offer.status != "ACTIVE":
            raise HouseholdTimeBudgetError("withdrawn or expired offer cannot be assigned")
        if offer.period != task.period:
            raise HouseholdTimeBudgetError("offer and task periods differ")
        if offer.skill != task.required_skill:
            raise HouseholdTimeBudgetError("offer skill does not satisfy task skill")
        if offer.task_types and task.task_type not in offer.task_types:
            raise HouseholdTimeBudgetError("task type is outside voluntary offer scope")
        by_offer[offer.offer_id] += assignment.assigned_minutes
        by_task[task.task_id] += assignment.assigned_minutes
        by_person[offer.person_id] += assignment.assigned_minutes

    for offer_id, used in by_offer.items():
        if used > offer_by_id[offer_id].offered_minutes:
            raise HouseholdTimeBudgetError("assignments exceed a voluntary offer")
    for task_id, used in by_task.items():
        if used > task_by_id[task_id].required_minutes:
            raise HouseholdTimeBudgetError("assignments exceed task demand")
    for person_id, used in by_person.items():
        if used > budget_by_person[person_id].voluntary_work_offer_minutes:
            raise HouseholdTimeBudgetError("accepted work exceeds person's offered time")

    unoffered_time = {
        person_id: (
            budget.maximum_offerable_minutes - offered_by_person.get(person_id, 0)
        )
        for person_id, budget in sorted(budget_by_person.items())
    }
    unassigned_offer = {
        person_id: (
            offered_by_person.get(person_id, 0) - by_person.get(person_id, 0)
        )
        for person_id in sorted(budget_by_person)
    }
    uncommitted = {
        person_id: (
            budget.maximum_offerable_minutes - by_person.get(person_id, 0)
        )
        for person_id, budget in sorted(budget_by_person.items())
    }
    unused_offer_ceiling = {
        person_id: (
            budget.voluntary_work_offer_minutes - offered_by_person.get(person_id, 0)
        )
        for person_id, budget in sorted(budget_by_person.items())
    }
    if any(
        unoffered_time[person_id] + unassigned_offer[person_id]
        != uncommitted[person_id]
        for person_id in budget_by_person
    ):
        raise HouseholdTimeBudgetError("time commitment reconciliation failed")

    return {
        "assigned_minutes_by_person": dict(sorted(by_person.items())),
        "assigned_minutes_by_offer": dict(sorted(by_offer.items())),
        "assigned_minutes_by_task": dict(sorted(by_task.items())),
        "unassigned_offer_minutes_by_person": unassigned_offer,
        "unoffered_time_minutes_by_person": unoffered_time,
        "unused_offer_ceiling_minutes_by_person": unused_offer_ceiling,
        "uncommitted_minutes_by_person": uncommitted,
    }


def summarize_time_allocation_state(state: Mapping) -> dict:
    """Project a canonical LabourRegister time-allocation snapshot to minutes.

    This read-only adapter preserves person/period identity and reports observed
    category totals. It does not infer voluntary offers or future schedules.
    Sub-minute intervals are rejected because this simulation uses minutes.
    """
    if not isinstance(state, Mapping):
        raise HouseholdTimeBudgetError("time allocation state must be a mapping")
    person_ref, period = state.get("person_ref"), state.get("period")
    if not isinstance(person_ref, str) or not person_ref.strip():
        raise HouseholdTimeBudgetError("time allocation person_ref is required")
    if not isinstance(period, str) or not period.strip():
        raise HouseholdTimeBudgetError("time allocation period is required")

    def decimal_value(value, field):
        try:
            result = Decimal(str(value))
        except (InvalidOperation, ValueError, TypeError) as exc:
            raise HouseholdTimeBudgetError(f"{field} must be a decimal value") from exc
        if not result.is_finite():
            raise HouseholdTimeBudgetError(f"{field} must be finite")
        return result

    def whole_minutes(hours, field):
        minutes = hours * Decimal(60)
        integral = minutes.to_integral_value()
        if minutes != integral:
            raise HouseholdTimeBudgetError(f"{field} is below one-minute resolution")
        return int(integral)

    period_hours = decimal_value(state.get("period_hours"), "period_hours")
    if period_hours <= 0:
        raise HouseholdTimeBudgetError("period_hours must be positive")
    period_minutes = whole_minutes(period_hours, "period_hours")
    intervals = state.get("intervals")
    if not isinstance(intervals, (list, tuple)) or not intervals:
        raise HouseholdTimeBudgetError("time allocation requires interval records")

    normalized = []
    by_category = {category: 0 for category in TIME_ALLOCATION_CATEGORIES}
    for index, item in enumerate(intervals):
        if not isinstance(item, Mapping):
            raise HouseholdTimeBudgetError("time interval must be a mapping")
        category = item.get("category")
        if not isinstance(category, str) or category not in TIME_ALLOCATION_CATEGORIES:
            raise HouseholdTimeBudgetError("unknown time-allocation category")
        start = decimal_value(item.get("start_hour"), f"interval[{index}].start_hour")
        end = decimal_value(item.get("end_hour"), f"interval[{index}].end_hour")
        if start < 0 or end <= start or end > period_hours:
            raise HouseholdTimeBudgetError("time interval outside period bounds")
        duration = whole_minutes(end - start, f"interval[{index}] duration")
        normalized.append((start, end, category, duration))
    normalized.sort(key=lambda item: (item[0], item[1], item[2]))
    for index in range(1, len(normalized)):
        if normalized[index][0] < normalized[index - 1][1]:
            raise HouseholdTimeBudgetError("overlapping time intervals are not permitted")
    for _, _, category, duration in normalized:
        by_category[category] += duration
    allocated = sum(by_category.values())
    if allocated > period_minutes:
        raise HouseholdTimeBudgetError("time allocations exceed period duration")
    return {
        "person_ref": person_ref,
        "period": period,
        "period_minutes": period_minutes,
        "allocated_minutes": allocated,
        "uncovered_minutes": period_minutes - allocated,
        "by_category_minutes": {
            category: minutes for category, minutes in sorted(by_category.items()) if minutes
        },
    }
