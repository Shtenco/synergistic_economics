import unittest

from household_time_budget import (
    HouseholdTimeBudget,
    HouseholdTimeBudgetError,
    LaborAssignment,
    LaborTaskDemand,
    VoluntaryLaborOffer,
    validate_labor_assignments,
    validate_time_budgets,
    summarize_time_allocation_state,
)


class HouseholdTimeBudgetTests(unittest.TestCase):
    def setUp(self):
        self.budget = HouseholdTimeBudget(
            person_id="person-001", household_id="cell-1:hh-001", period=1,
            time_endowment_minutes=10080, period_duration_minutes=10080,
            unpaid_care_commitment_minutes=600,
            rest_floor_minutes=3360,
            learning_minutes=240,
            self_production_minutes=480,
            other_committed_minutes=300,
            voluntary_work_offer_minutes=2400,
        )
        self.offer = VoluntaryLaborOffer(
            offer_id="offer-1", person_id=self.budget.person_id,
            period=1, skill="food-processing", offered_minutes=1800,
            task_types=("packing", "quality-control"),
        )
        self.task = LaborTaskDemand(
            task_id="task-1", cell_id="cell-1", period=1,
            required_skill="food-processing", required_minutes=1500,
            task_type="packing",
        )

    def test_budget_conserves_time_and_offer_is_not_obligation(self):
        self.assertEqual(self.budget.protected_minutes, 4980)
        self.assertEqual(self.budget.maximum_offerable_minutes, 5100)
        result = validate_labor_assignments([self.budget], [self.offer], [self.task], [])
        self.assertEqual(result["assigned_minutes_by_person"], {})
        self.assertEqual(result["unassigned_offer_minutes_by_person"][self.budget.person_id], 1800)
        self.assertEqual(result["uncommitted_minutes_by_person"][self.budget.person_id], 5100)
        self.assertEqual(result["unoffered_time_minutes_by_person"][self.budget.person_id], 3300)
        self.assertEqual(result["unused_offer_ceiling_minutes_by_person"][self.budget.person_id], 600)
        self.assertEqual(
            result["unoffered_time_minutes_by_person"][self.budget.person_id]
            + result["unassigned_offer_minutes_by_person"][self.budget.person_id],
            result["uncommitted_minutes_by_person"][self.budget.person_id],
        )

    def test_valid_assignment_is_bounded_by_offer_and_task(self):
        assignment = LaborAssignment("a-1", "offer-1", "task-1", 1200)
        result = validate_labor_assignments([self.budget], [self.offer], [self.task], [assignment])
        self.assertEqual(result["assigned_minutes_by_person"][self.budget.person_id], 1200)
        self.assertEqual(result["unassigned_offer_minutes_by_person"][self.budget.person_id], 600)
        self.assertEqual(result["uncommitted_minutes_by_person"][self.budget.person_id], 3900)
        self.assertEqual(result["unoffered_time_minutes_by_person"][self.budget.person_id], 3300)
        self.assertEqual(result["unused_offer_ceiling_minutes_by_person"][self.budget.person_id], 600)

    def test_protected_time_plus_offer_cannot_exceed_total(self):
        with self.assertRaises(HouseholdTimeBudgetError):
            HouseholdTimeBudget(
                person_id="p", household_id="hh", period=1,
                time_endowment_minutes=100, period_duration_minutes=100, unpaid_care_commitment_minutes=30,
                rest_floor_minutes=40, voluntary_work_offer_minutes=31,
            )

    def test_bool_and_fractional_minutes_are_rejected(self):
        for value in (True, 1.5, "60"):
            with self.subTest(value=value):
                with self.assertRaises(HouseholdTimeBudgetError):
                    HouseholdTimeBudget("p", "hh", 1, value, 10080)

    def test_time_endowment_cannot_exceed_period_duration(self):
        with self.assertRaises(HouseholdTimeBudgetError):
            HouseholdTimeBudget(
                "p", "hh", 1, 10081, 10080,
            )

    def test_person_budgets_must_share_period_duration(self):
        second = HouseholdTimeBudget(
            "person-002", self.budget.household_id, 1,
            9000, 9000,
        )
        with self.assertRaises(HouseholdTimeBudgetError):
            validate_time_budgets([self.budget, second])

    def test_duplicate_person_budget_is_rejected(self):
        with self.assertRaises(HouseholdTimeBudgetError):
            validate_time_budgets([self.budget, self.budget])

    def test_multiple_offers_cannot_double_book_person_capacity(self):
        second = VoluntaryLaborOffer("offer-2", self.budget.person_id, 1, "quality-control", 1000)
        with self.assertRaises(HouseholdTimeBudgetError):
            validate_labor_assignments([self.budget], [self.offer, second], [self.task], [])

    def test_two_people_in_one_household_have_separate_budgets(self):
        second_budget = HouseholdTimeBudget(
            person_id="person-002", household_id=self.budget.household_id,
            period=1, time_endowment_minutes=10080, period_duration_minutes=10080,
            rest_floor_minutes=3360, voluntary_work_offer_minutes=3000,
        )
        second_offer = VoluntaryLaborOffer("offer-2", "person-002", 1, "food-processing", 1500)
        second_task = LaborTaskDemand("task-2", "cell-1", 1, "food-processing", 1500, "packing")
        result = validate_labor_assignments(
            [self.budget, second_budget], [self.offer, second_offer],
            [self.task, second_task], [LaborAssignment("a-2", "offer-2", "task-2", 1200)],
        )
        self.assertEqual(result["assigned_minutes_by_person"]["person-002"], 1200)

    def test_skill_mismatch_is_rejected(self):
        wrong = LaborTaskDemand("task-x", "cell-1", 1, "medical", 100, "packing")
        with self.assertRaises(HouseholdTimeBudgetError):
            validate_labor_assignments([self.budget], [self.offer], [wrong], [LaborAssignment("a-x", "offer-1", "task-x", 50)])

    def test_offer_scope_and_withdrawal_are_enforced(self):
        wrong_scope = LaborTaskDemand("task-x", "cell-1", 1, "food-processing", 100, "welding")
        with self.assertRaises(HouseholdTimeBudgetError):
            validate_labor_assignments([self.budget], [self.offer], [wrong_scope], [LaborAssignment("a-x", "offer-1", "task-x", 50)])
        withdrawn = VoluntaryLaborOffer("offer-w", self.budget.person_id, 1, "food-processing", 100, status="WITHDRAWN")
        with self.assertRaises(HouseholdTimeBudgetError):
            validate_labor_assignments([self.budget], [withdrawn], [self.task], [LaborAssignment("a-w", "offer-w", "task-1", 50)])

    def test_withdrawn_offer_releases_time_back_to_unoffered_pool(self):
        withdrawn = VoluntaryLaborOffer(
            "offer-w", self.budget.person_id, 1, "food-processing", 1800,
            status="WITHDRAWN",
        )
        result = validate_labor_assignments(
            [self.budget], [withdrawn], [self.task], [],
        )
        self.assertEqual(result["unoffered_time_minutes_by_person"][self.budget.person_id], 5100)
        self.assertEqual(result["unassigned_offer_minutes_by_person"][self.budget.person_id], 0)
        self.assertEqual(result["unused_offer_ceiling_minutes_by_person"][self.budget.person_id], 2400)
        self.assertEqual(result["uncommitted_minutes_by_person"][self.budget.person_id], 5100)

    def test_task_demand_cannot_be_overfilled(self):
        with self.assertRaises(HouseholdTimeBudgetError):
            validate_labor_assignments([self.budget], [self.offer], [self.task], [LaborAssignment("a-1", "offer-1", "task-1", 1501)])

    def test_period_mismatch_is_rejected(self):
        next_period = VoluntaryLaborOffer("offer-next", self.budget.person_id, 2, "food-processing", 100)
        with self.assertRaises(HouseholdTimeBudgetError):
            validate_labor_assignments([self.budget], [next_period], [self.task], [])

    def test_labour_register_time_allocation_projects_to_exact_minutes(self):
        state = {
            "person_ref": "person-001", "period": "2026-W49", "period_hours": "168",
            "intervals": [
                {"start_hour": "0", "end_hour": "56", "category": "rest"},
                {"start_hour": "56", "end_hour": "64", "category": "paid"},
                {"start_hour": "64", "end_hour": "70", "category": "unpaid_care"},
                {"start_hour": "70", "end_hour": "72", "category": "training"},
                {"start_hour": "72", "end_hour": "75", "category": "self_production"},
                {"start_hour": "75", "end_hour": "76", "category": "coordination"},
                {"start_hour": "76", "end_hour": "77", "category": "travel"},
                {"start_hour": "77", "end_hour": "168", "category": "leisure"},
            ],
        }
        result = summarize_time_allocation_state(state)
        self.assertEqual(result["period_minutes"], 10080)
        self.assertEqual(result["allocated_minutes"], 10080)
        self.assertEqual(result["uncovered_minutes"], 0)
        self.assertEqual(result["by_category_minutes"]["paid"], 480)
        self.assertEqual(result["by_category_minutes"]["unpaid_care"], 360)
        self.assertEqual(result["by_category_minutes"]["self_production"], 180)

    def test_time_allocation_projection_rejects_overlap_unknown_category_and_subminute(self):
        base = {"person_ref": "p", "period": "P1", "period_hours": "24", "intervals": []}
        with self.assertRaises(HouseholdTimeBudgetError):
            summarize_time_allocation_state(base | {"intervals": [
                {"start_hour": "0", "end_hour": "8", "category": "rest"},
                {"start_hour": "7", "end_hour": "9", "category": "paid"},
            ]})
        with self.assertRaises(HouseholdTimeBudgetError):
            summarize_time_allocation_state(base | {"intervals": [
                {"start_hour": "0", "end_hour": "8", "category": "work"},
            ]})
        with self.assertRaises(HouseholdTimeBudgetError):
            summarize_time_allocation_state(base | {"intervals": [
                {"start_hour": "0", "end_hour": "0.001", "category": "paid"},
            ]})

    def test_zero_time_endowment_and_malformed_status_are_rejected(self):
        with self.assertRaises(HouseholdTimeBudgetError):
            HouseholdTimeBudget("p", "hh", 1, 0, 10080)
        with self.assertRaises(HouseholdTimeBudgetError):
            VoluntaryLaborOffer("offer-bad", "p", 1, "skill", 10, status=[])


if __name__ == "__main__":
    unittest.main(verbosity=2)
