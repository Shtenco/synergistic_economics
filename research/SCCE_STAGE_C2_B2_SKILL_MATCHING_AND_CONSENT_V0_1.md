# SCCE Stage C2-B2 — Skill-Aware Matching and Consent-Preserving Scheduling

**Version:** 0.1  
**Status:** design contract; implementation must follow only after source-register adapter tests  
**Parent:** C2-B1 person-level time budgets and voluntary labour  
**Repository:** `Shtenco/synergistic_economics`

## 1. Purpose and boundary

C2-B1 validates person-period time endowments, protected commitments, explicit voluntary offers and bounded accepted allocations. C2-B2 introduces a deterministic matching layer that connects eligible, consented labour capacity to typed production/service tasks.

C2-B2 must not create a second durable labour register. `prototype/labour_register.py` remains the canonical event source for engagement consent, scheduled/delivered hours, capability assessments and declared time-allocation intervals. The C2-B2 engine consumes immutable, authorized snapshots and emits proposed matching decisions. Durable scheduling and work-completion events remain explicit register transitions.

C2-B2 is not a wage, income, ownership, benefit-eligibility, debt-enforcement or social-ranking model.

## 2. Canonical source facts

### 2.1 Engagement aggregate

An `engagement.offered` event records person reference, activity ID, period, classification, consent basis and planned hours. The transition chain distinguishes:
- `OFFERED`: proposal exists; no accepted consent yet;
- `ACCEPTED`: person has accepted bounded hours and a `consent_ref` exists;
- `SCHEDULED`: accepted hours have already been scheduled;
- `STARTED`, `DELIVERED`, `STOPPED`, `VERIFIED`, `DISPUTED`, `SETTLED`;
- `DECLINED`, `WITHDRAWN`, `CANCELLED`.

Only `ACCEPTED` engagements with positive accepted hours and a valid consent reference may be considered for a new schedule. `OFFERED` is not consent. `SCHEDULED` hours are existing reservations and must not be scheduled a second time. Later execution states are not new matching capacity. Declined, withdrawn and cancelled engagements are ineligible. Withdrawal/cancellation is a new event, not mutation of historical consent.

### 2.2 Capability aggregate

A `capability.assessed` event is scoped to person and skill and records proficiency, scale maximum, evidence reference, assessment time and immutable assessment-history event IDs.

An assessment is not a universal credential. Eligibility requires an explicit policy naming accepted assessor authority, evidence requirements, scale normalization, minimum threshold and maximum assessment age. Missing or stale inputs fail closed.

### 2.3 Time-allocation aggregate

A `time.allocation.recorded` aggregate provides person-period intervals and period duration. Intervals are non-overlapping, bounded by the period and classified by the shared time-use category registry.

C2-B2 preserves aggregate revision and source event IDs. It must not infer that a planned engagement is actual time use.

## 3. Explicit activity-to-task qualification policy

Never infer skill from an activity label or free-form task description.

Introduce a versioned policy object:

```text
ActivityQualificationRule
  rule_id, rule_version, activity_id
  allowed_task_types[]
  required_skill_id
  minimum_proficiency, proficiency_scale_id
  accepted_assessor_authorities[]
  max_assessment_age, evidence_policy_id
  jurisdiction_scope
  effective_from, effective_until
```

A task is eligible only if the engagement activity matches an active rule; task type is allowed; capability aggregate matches the required skill; normalized proficiency meets threshold; assessment is current and evidence/authority policy passes; and engagement/task periods match.

A multi-skill rule must represent a conjunction of qualifications, not silently accept any one skill. Multi-skill task decomposition must be explicit. No matching algorithm may invent a missing activity-to-skill rule.

## 4. Time and schedule constraints

C2-B2 distinguishes accepted work, scheduled work, travel, coordination, delivered work, verified work, protected commitments and unassigned offered capacity.

A scheduled assignment needs an explicit time window. Duration-only records cannot detect overlap. Enforce:
- start < end and interval within declared period;
- total work minutes within accepted hours;
- no overlap with another assignment for the same person;
- no overlap with already-recorded time intervals;
- travel buffers between physically distinct locations;
- declared shift, safety, accessibility and jurisdictional constraints.

Travel is person-time. Record both productive task minutes and total person-time consumed. The person's voluntary capacity ceiling must cover the total time burden under the chosen consent convention.

Coordination is person-time too. If Stage-B continues to deduct coordination from aggregate cell labour, worker-level integration must replace that charge or reconcile it explicitly. Never subtract the same coordination hours from both aggregate cell capacity and named workers.

The rest floor is a declared simulation constraint, not medical advice or a universal statutory rule. Jurisdiction-specific legal constraints are separate versioned policy.

## 5. Matching pipeline

1. Acquire authorized immutable aggregate state, revision and full event history from LabourRegister; verify integrity and access rights.
2. Filter consent: only accepted, non-withdrawn, non-cancelled and not-already-scheduled capacity.
3. Join explicit activity rules to task types and current person-skill assessments.
4. Subtract protected commitments and existing schedules; reject overlapping windows and insufficient travel buffers.
5. Build candidate edges only for eligible person-task-slot pairs.
6. Run selected policy over the same candidate graph and constraints.
7. Reconcile person, offer, task, skill, period and time-window caps after matching.
8. Emit a proposed assignment manifest with source revisions, event IDs, rule versions and deterministic tie-break evidence.
9. Append a durable schedule event only through a separately authorized register command.
10. Record delivered and verified work separately; scheduled minutes never count as completed output.

## 6. Institutional matching policies

The comparison changes the matching rule, not rights or constraints:
- **Market search:** documented search/bid ranking; specify whether bids represent price, waiting time or non-monetary preferences. Do not invent purchasing power in the physical-only stage.
- **Central matching:** declared optimizer and objective under consent, skill, time and task constraints; not a universal welfare optimum.
- **Cooperative matching:** member-approved priorities and documented rotation/allocation; governance, participation and dispute time are costs.
- **Cellular matching:** local matching within declared communication radius, explicit relay consent and escalation for unmet essential tasks.

All policies receive identical accepted offers, skill evidence, tasks, time windows, travel graph, production technology, initial stocks, shocks and seeds. Topological unreachability is a measured constraint, not permission to assign an unqualified or non-consenting person.

## 7. Output production boundary

An assignment, accepted offer or scheduled hour is not output. A future production function may be:

```text
Q_j <= min(D_j, sum_i verified_minutes_ij / 60 * calibrated_productivity_ij * technology_factor_j)
```

Material inputs, quality, safety, rework, supervision and bottlenecks remain additional constraints. Skill proficiency is not automatically a linear productivity multiplier; the mapping requires calibration.

Current Stage-B `CellSpec.labour` is aggregate exogenous labour capacity. It cannot simply be added to person-level accepted hours. Before integration, either replace it with calibrated verified worker capacity or constrain worker-level matching inside the existing cell labour envelope. The second is the safer first experiment. Never count both as independent productive labour.

## 8. Event provenance and reproducibility

Every proposed assignment carries assignment ID, person reference, engagement aggregate ID/revision, offer and acceptance event IDs, consent reference, capability aggregate ID/revision, assessment event ID/evidence reference, qualification rule/version, task ID/version, period/window, work/travel/coordination minutes, matching policy/version, experiment seed and stable tie-break key.

A stale source revision invalidates the proposal and requires rematching. A proposal is not authority to write to the canonical register.

## 9. Required invariants and tests

**Consent**
- OFFERED-only engagement cannot be matched.
- ACCEPTED requires consent reference and positive accepted hours.
- WITHDRAWN, DECLINED and CANCELLED cannot be newly scheduled.
- SCHEDULED hours are reserved and cannot be double-booked.
- Withdrawal after scheduling creates a cancellation/release event; history is never erased.

**Skill**
- Activity-to-task mapping is explicit and versioned.
- Missing, expired, wrong-person or wrong-skill assessment is rejected.
- Scale normalization and proficiency boundaries are tested.
- Missing evidence or unauthorized assessor is rejected.
- Free-form activity label cannot substitute for skill ID.

**Time**
- Existing schedule and time-use intervals are preserved.
- Work, travel and coordination do not overlap or exceed accepted capacity.
- A worker cannot be assigned to simultaneous tasks; a task cannot be overfilled.
- Unaccepted offers remain unassigned and do not become compulsory labour.
- Protected commitments and rest floor are preserved.
- Coordination hours are not deducted twice.

**Provenance**
- Same snapshots, rule versions, inputs and seed produce byte-stable assignments.
- Candidate order cannot change results.
- Duplicate IDs, stale revisions and inconsistent histories fail closed.
- Every assignment traces to consent, capability evidence, qualification rule and task demand.
- Matching cannot write to LabourRegister without a separate authorized command.

## 10. Evaluation metrics

Report a multi-dimensional panel:
- task demand fulfilled and essential-task backlog;
- verified output by task and quality;
- unfilled demand and unmatched accepted offers;
- paid, unpaid-care, travel, training and coordination minutes;
- rest-floor violations (zero under the declared constraint);
- schedule conflicts and cancellations;
- time autonomy (offered but unaccepted minutes and time not offered);
- skill mismatch and stale-evidence rejections;
- coordination labour and terminal pending coordination;
- output per productive hour and output per total recorded person-hour, with denominators explicit;
- lower-tail task access and distribution of time burden.

Higher output cannot justify coercion, unsafe scheduling, unpaid-care displacement or reduced rest protection.

## 11. Implementation sequence

1. Build read-only engagement/capability snapshot projectors using `LabourRegister.state()` and `LabourRegister.history()`; retain revisions and event IDs.
2. Add explicit versioned activity qualification rules and schema validation.
3. Add a candidate graph and deterministic baseline matcher.
4. Add time-window, travel and already-scheduled interval conflict detection.
5. Add market, central, cooperative and cellular variants over the same candidate graph.
6. Add aggregate-labour-envelope bridge to Stage-B; do not yet replace `CellSpec.labour`.
7. Add verified-work-to-task-output bridge only after productivity and quality coefficients are declared.
8. Run paired held-out-seed and multi-topology experiments; publish filtered candidates and reasons.

## 12. Explicit non-claims

Passing C2-B2 tests proves only that matching respects declared consent, qualification, time and task constraints. It does not prove real productivity, fairness, legal compliance, economic superiority or improved welfare. Those require calibrated data, independent audits, worker participation and jurisdiction-specific review.
