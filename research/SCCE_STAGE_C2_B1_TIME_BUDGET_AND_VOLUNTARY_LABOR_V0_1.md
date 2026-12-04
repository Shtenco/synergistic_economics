# SCCE Stage C2-B1 — Person-Level Time Budgets and Voluntary Labour

**Repository:** `Shtenco/synergistic_economics`  
**Status:** executable prototype specification; not an empirical labour-supply model  
**Version:** 0.1  
**Scope:** time accounting and validation of voluntary labour offers and accepted allocations

## 1. Purpose

C2-A2 makes household needs endogenous to the physical production cycle through demand signals and delayed care-service claims. It does not yet make household labour supply endogenous. C2-B1 introduces the smallest auditable layer needed before behavioural labour response, wage formation or monetary accounting can be modelled.

The implementation is deliberately separated from the Stage-B production engine. It validates time endowments, voluntary offers, task requirements and accepted allocations. It does not create production, assign ownership, determine compensation, infer utility, or authorise compulsory work.

This stage operationalises the principles already specified in:

- `research/VOLUME_XIII_LABOR_CONTRIBUTION_INCOME_AND_DISTRIBUTION.md`, especially sections 20–22 and 48–51;
- `research/VOLUME_VI_BENCHMARK_ECONOMIES_AND_EXPERIMENTAL_PROTOCOLS.md`, especially sections 29–30, 36–42.

**Boundary with the durable labour register:** the active research branch already contains `prototype/labour_register.py`, which is the durable event source for engagement offers, consent, accepted/scheduled/delivered hours, capability assessments and declared time-allocation intervals. This C2-B1 module is a model-side, in-memory validation contract for synthetic experiments; it is not a second durable register and must not replace or silently fork the canonical labour event history. A read-only adapter now projects the register's normalized time-allocation snapshot into integer-minute category totals; it rejects overlaps, unknown categories and intervals below the simulation's one-minute resolution. A separate engagement adapter is still required to join consented offers and accepted/scheduled/delivered hours with these time-use totals.

## 2. Unit of account and period

Time is stored as integer minutes, not binary floating-point hours. A period must be declared by the experiment. For a seven-day period, the calendar endowment for one person is 10,080 minutes; this is an example, not a default for all experiments.

A separate time budget is required for each person and period. A household with multiple adults must not be represented by one 10,080-minute household budget: each person has an individual time endowment, while household-level summaries may aggregate person-minutes after validation.

## 3. Time-budget state

For each person-period record, the declared time endowment must not exceed the period's calendar duration:

`0 < T_endowment <= T_period_duration`

All people in the same simulation period must use the same period duration. A person may have a smaller endowment than the full period (for example, because the modelled person is only observed for part of the period), but may not be assigned more time than the calendar contains.

For person `i` during period `t`, define protected time commitments:

`T_protected = T_unpaid_care_commitment + T_rest_floor + T_learning + T_self_production + T_other_committed`

The declared voluntary offer is a capacity ceiling, not an actual time-use category:

`T_protected + T_voluntary_offer <= T_endowment`

After active offers and accepted assignments are known:

`T_unoffered = T_endowment - T_protected - T_active_offers`

`T_unassigned_offer = T_active_offers - T_accepted_work`

`T_uncommitted = T_unoffered + T_unassigned_offer = T_endowment - T_protected - T_accepted_work`

`T_unused_offer_ceiling = T_declared_offer_ceiling - T_active_offers`

All quantities are integer minutes and non-negative. The declared offer ceiling is not itself an offer and must not be subtracted from unoffered time. The validator ensures active offers do not exceed the person's declared ceiling and accepted work never exceeds active offers. Unaccepted offered time remains uncommitted; withdrawn offers release their time back to the unoffered pool. Merely offering time does not consume it, create an employment obligation or prove completed work.

`rest_floor_minutes` is an experiment parameter reserved by the model. It must not be presented as a medical recommendation, statutory working-time rule or universal minimum. Legal limits and safety requirements belong in a separately declared jurisdictional constraint set.

## 4. Voluntary labour offer

An offer identifies offer ID, person ID, period, skill, offered minutes, optional permitted task types and snapshot status (`ACTIVE`, `WITHDRAWN`, or `EXPIRED`).

An offer is an opt-in object. No offer means no permission to assign work. The prototype does not infer consent from a household's needs, benefit eligibility, debt, membership, prior participation or AI recommendation.

Where one person creates multiple offers (for different skills or tasks), the sum of all active offers cannot exceed the person's declared voluntary-work ceiling. This prevents the same time from being offered twice.

A withdrawn or expired offer cannot receive a new assignment in the validated snapshot. A production implementation must preserve immutable offer and assignment history; withdrawal after an accepted assignment must be represented by a versioned cancellation/amendment event, not by silently rewriting the historical offer.

## 5. Task demand and accepted allocation

A task demand declares the cell, period, required skill, task type and required minutes. A `LaborAssignment` records accepted allocation from one active offer to one task.

The validator enforces:
1. offer, task and budget belong to the same period;
2. the person exists in the budget set;
3. the offer is active;
4. required skill matches the offer skill;
5. task type is within the offer's declared scope when a scope is supplied;
6. total assignments from an offer do not exceed offered minutes;
7. total assignments to a task do not exceed task demand;
8. total assignments for a person do not exceed the person's voluntary-work ceiling;
9. assignment and offer identifiers are unique.

An accepted allocation is not proof of actual attendance or completed work. A later stage must distinguish scheduled/accepted minutes from actual work records, breaks, absence, cancellation, quality and output. The time-use projection reports observed category totals only; it does not infer those values from engagement status.

## 6. Critical semantic boundaries

### 6.1 Household care claims are not caregiving hours

C2-A2's `care` quantity is a physical service-claim unit in the household service queue. It must not be interpreted as one minute, one hour or one worker-hour. A future service-production function may map labour inputs and other inputs to service outputs, but that mapping requires an explicit technology and calibration.

### 6.2 Unpaid care must not disappear

The time budget's unpaid-care commitment is a declared time allocation, not a direct conversion of care-service claim units and not a complete measure of care need. Unmet care needs remain in the C2-A2 service-claim queue. The model must not assume that a need automatically consumes caregiver hours: a future model must distinguish care need, unpaid care actually provided, formal care delivered, and unmet care. Substitution by external providers requires explicit service technology, quality, provider skills, household cost and the provider's own time constraints.

### 6.3 Time is not money or contribution score

Minutes cannot be converted automatically into wages, ownership, voting power, social guarantees or a universal contribution ranking. Those are distinct legal and institutional layers specified in Volume XIII.

### 6.4 Coordination time is a real input

Meeting, matching, administration, verification, dispute and governance time must be counted. It cannot be hidden inside a zero-cost coordination algorithm. However, the current module does not yet allocate measured coordination minutes to named people; that is a C2-B2/C2-D integration requirement.

## 7. Current implementation boundary

`prototype/household_time_budget.py` provides immutable typed records and fail-closed validation for the simulation layer. It is intentionally not a replacement for `LabourRegister`. It does not yet implement:
- labour-supply response to wages, income, care needs or preferences;
- matching or scheduling algorithms;
- skill acquisition, depreciation or worker productivity;
- work completion or output production functions;
- wages, taxes, social insurance or household cash balances;
- employer power, bargaining, unemployment or job search;
- daily time windows, travel time, shift constraints or fatigue dynamics;
- legal compliance for any specific jurisdiction.

These omissions are intentional. C2-B1 establishes accounting invariants before C2-B2 introduces matching and behavioural response.

## 8. Required next-stage integration

Before connecting C2-B1 to production or wage accounting, add an adapter that reads the canonical `LabourRegister` snapshots, preserves source event IDs and versions, and rejects stale or inconsistent snapshots. The adapter must not infer a skill from `activity_id`; capability assessments and task requirements must be joined explicitly. It must also distinguish planned/scheduled hours from delivered/verified hours.

C2-B2 should add:
- skill levels and task qualification rules;
- deterministic, documented matching policies (market search, cooperative allocation, central matching, cellular local matching);
- explicit unmatched demand and unaccepted offers;
- travel, training and coordination minutes as separate inputs;
- schedule conflicts and cancellation events;
- actual-work records distinct from accepted assignments;
- common initial skill and time endowments across institutional treatment arms.

C2-D should compare these policies under paired seeds and common shocks. It must report both physical output and distribution of time costs, including unpaid care, coordination, rest-floor violations, idle offered time and time autonomy. No policy should be declared superior using output alone.

## 9. Minimum invariants and tests

- person-period uniqueness;
- non-negative integer minute values (reject booleans and fractional values);
- protected commitments plus voluntary offer do not exceed the period endowment;
- one time budget per person, not one budget per multi-person household;
- active offers collectively fit within the person's voluntary-work ceiling;
- no assignment without an active voluntary offer;
- skill and task scope are respected;
- offer, task and person caps are respected;
- a person's time cannot be double-booked across multiple offers;
- repeated runs over identical inputs produce identical validation results.

## 10. Interpretation

Passing these tests proves only that the declared time and offer records satisfy the prototype's accounting constraints. It does not prove that the declared endowments are realistic, that the offers reflect real preferences, that matching is fair, that work is safe, or that any institution produces better welfare. Those claims require behavioural specification, empirical calibration, independent validation and ethical/legal review.
