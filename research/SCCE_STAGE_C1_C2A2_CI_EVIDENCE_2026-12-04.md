# SCCE Stage-C1 / Stage-C2-A2 paired evidence review — 2026-12-04

## Evidence provenance

- Repository: `Shtenco/synergistic_economics`
- Evidence-producing workflow run: [#2433](https://github.com/Shtenco/synergistic_economics/actions/runs/47413597301)
- Evidence-producing source commit: `488953793f90ea66031f813bd6e2fb5cf495a3a5`
- Artifact: `synergy-stage-c-experiment-evidence`, artifact ID `15882739492`
- Unit/prototype test job: 649 tests passed; an additional 9-test validation step passed.
- Stage-B coordination sensitivity and six-level response frontier passed; Stage-C1 distribution and floor sensitivities passed; Stage-C2-A2 100-seed endogenous household experiment passed.
- Cross-repository job passed, including pinned E2E, Metaverse tests, Maps trust/spatial tests, primary Cesium build, global Maps Python ingestion tests, live Kazakhstan sample and HardNAV accounting regressions. The npm legacy-peer-resolution adjustment resolved the earlier global Maps Arborist peer-tree failure.
- The separate HardNAV historical replay job was still running when this report was updated; no completion claim is made for that job.

The JSON files are synthetic simulation outputs, not observed economic data.

## 1. Experiment design

### Stage-C1 distribution sensitivity

- 24 periods, 7 cells, 10 households per cell (70 households).
- Economic regimes: market, central, cooperative, cellular.
- Household allocation rules: proportional, priority-weighted, floor-priority.
- Compound shock; priority dispersion 0.4; cellular reach 2 hops.
- Floor fractions: 0.25 and 0.75 with 20 paired seeds each; 0.50 with 100 paired seeds.
- For the floor-fraction comparison below, use only seeds 1–20 in all three artifacts. This makes the three floor settings directly paired on the same seed set. The 100-seed 0.50 artifact is not compared as a 100-versus-20 unpaired contrast.

### Stage-C2-A2 endogenous household feedback

- 100 paired seeds, 24 periods, 70 synthetic households.
- Four economic regimes × three household allocation rules.
- Compound shock, 0.50 essential floor, backlog-first service, retention 0.50, maximum backlog 1 period and maximum queue age 3 periods.
- 1,200 regime/household-rule/seed records.

## 2. Stage-C2-A2: proportional household allocation

The table reports means over 100 seeds. Fulfilment values are fractions of modelled demand; Gini is unitless. Output and consumption are fixed-price synthetic indices.

| Metric | Cellular | Central | Cooperative | Market |
|---|---:|---:|---:|---:|
| Current overall fulfilment | 0.4366 | 0.4524 | **0.5121** | 0.4748 |
| Current essential fulfilment | 0.3992 | 0.4410 | **0.4465** | 0.4691 |
| Current care fulfilment | 0.4920 | 0.5520 | **0.9812** | 0.4586 |
| Current food fulfilment | 0.3772 | 0.4147 | 0.3199 | **0.4716** |
| Cumulative lower-decile essential fulfilment | 0.2914 | 0.1343 | **0.3075** | 0.0397 |
| Cumulative essential-fulfilment Gini | 0.2007 | 0.3250 | **0.2072** | 0.4186 |
| Ending essential backlog | 0.6655 | 0.8111 | **0.0212** | 0.4491 |
| Fixed-price final consumption index | 775.50 | 769.63 | **828.30** | 795.52 |
| Fixed-price gross output index | 853.00 | 849.85 | **915.87** | 891.47 |
| Coordination hours per run | 107.96 | 17.07 | 28.58 | 16.16 |

The cooperative regime is strongest on overall fulfilment, care service, lower-decile fulfilment, backlog reduction and the two fixed-price indices in this configuration. It is weakest on current food fulfilment. This is a multi-objective trade-off, not a universal ranking.

Market has the highest current food fulfilment in this configuration, but its cumulative lower-decile essential fulfilment is only 0.0397 and its essential Gini is 0.4186. The result describes this synthetic model and parameterization only.

Cellular has a materially higher coordination-hours total. The gross-output index does not subtract coordination time, so it is not a net productivity measure. The model must account for coordination as an explicit labour input before comparing net output per total hour.

### 2.1. Household allocation-rule comparison

The same 100-seed C2-A2 artifact also compares proportional, priority-weighted and floor-priority allocation. The table reports the cumulative lower-decile essential fulfilment and cumulative essential Gini.

| Economic regime | Proportional: lower decile / Gini | Priority-weighted: lower decile / Gini | Floor-priority: lower decile / Gini |
|---|---:|---:|---:|
| Cellular | 0.2914 / 0.2007 | 0.1864 / 0.2799 | 0.2903 / 0.2018 |
| Central | 0.1343 / 0.3250 | 0.1328 / 0.3283 | 0.1337 / 0.3261 |
| Cooperative | 0.3075 / 0.2072 | 0.2722 / 0.2349 | 0.3045 / 0.2102 |
| Market | 0.0397 / 0.4186 | 0.0453 / 0.4180 | 0.0410 / 0.4183 |

In this parameterization, priority-weighted allocation reduces the lower-decile result and increases inequality in Cellular and Cooperative, even though aggregate outcomes remain close to the proportional rule. Priority weights therefore do not act as an equity guarantee. Need urgency, minimum guarantees and distributional fairness must be modelled as distinct policy objectives.

## 3. Paired bootstrap reanalysis against Market

The artifact includes per-seed paired records. To avoid relying only on the experiment script's normal-approximation intervals, the raw 100-seed differences were reanalysed with a paired percentile bootstrap: 20,000 resamples, base seed 20261204. The utility derives an independent deterministic seed for each metric from the base seed and a stable metric counter. Each comparison matches the same seed and household-allocation rule. Intervals below are 95% bootstrap intervals.

For the proportional household rule:

| Regime minus Market | Overall fulfilment | Care fulfilment | Food fulfilment | Lower-decile essential fulfilment | Essential Gini |
|---|---:|---:|---:|---:|---:|
| Cellular | -0.03819 [-0.03955, -0.03679] | +0.03340 [+0.02930, +0.03747] | -0.09437 [-0.09791, -0.09078] | +0.25174 [+0.24947, +0.25407] | -0.21786 [-0.22020, -0.21550] |
| Central | -0.02244 [-0.02579, -0.01942] | +0.09338 [+0.07671, +0.10891] | -0.05687 [-0.06191, -0.05181] | +0.09464 [+0.09159, +0.09759] | -0.09357 [-0.09961, -0.08734] |
| Cooperative | +0.03722 [+0.03616, +0.03828] | +0.52266 [+0.51823, +0.52706] | -0.15167 [-0.15422, -0.14905] | +0.26781 [+0.26537, +0.27033] | -0.21137 [-0.21382, -0.20891] |

The cooperative-versus-market differences in fixed-price indices are +32.77419 [+30.91464, +34.62318] for final consumption and +24.39571 [+22.13873, +26.64622] for gross output. The additional coordination requirement is +12.42190 [+12.34520, +12.49740] hours.

Important code-path clarification: the Stage-B engine does charge coordination labour against productive capacity. Input-allocation coordination hours are subtracted from the current period's labour budget before the post-message production cap is applied. Final-goods coordination hours are carried in `pending_coordination_hours` and subtracted from the following period's labour budget. Therefore the gross output results already reflect most coordination opportunity cost through reduced productive capacity; it would be incorrect to claim that all coordination hours are simply omitted from production. There is, however, a finite-horizon boundary: final-period coordination hours are included in total coordination hours but remain pending beyond the 24-period output horizon. The reported indices are still gross physical-production/consumption indices, not net value added or output per total person-hour. A future frontier report should expose both coordination hours charged within the horizon and terminal pending coordination hours.

The sign of the Gini difference is interpreted as a change in inequality: negative means lower inequality than Market. Bootstrap intervals quantify seed-to-seed uncertainty within this simulation design; they do not quantify model misspecification or external validity.

## 4. Stage-B coordination-labour response frontier

A separate Stage-B experiment ran 20 paired seeds over 24 periods under the compound shock and two-hop cellular reach. The packet overhead parameter was swept over `0.0, 0.0025, 0.005, 0.01, 0.02, 0.05` hours per message. Additional-record labour remained fixed at 0.002 hours per record. The zero-message-hour reference therefore still has nonzero coordination labour where additional records are processed.

Selected means:

| Regime | Message hours | Coordination hours | Fulfilment | Fixed-price final consumption | Fixed-price gross output |
|---|---:|---:|---:|---:|---:|
| Cellular | 0.01 | 107.65 | 0.46050 | 754.15 | 829.56 |
| Cellular | 0.02 | 214.84 | 0.45621 | 746.97 | 820.24 |
| Cellular | 0.05 | 527.38 | 0.38058 | 617.44 | 665.94 |
| Central | 0.01 | 17.93 | 0.46073 | 744.71 | 823.35 |
| Central | 0.05 | 89.65 | 0.46073 | 744.71 | 823.35 |
| Cooperative | 0.01 | 28.59 | 0.51128 | 824.82 | 911.40 |
| Cooperative | 0.05 | 143.00 | 0.51125 | 824.78 | 911.35 |
| Market | 0.01 | 16.16 | 0.47483 | 761.08 | 850.75 |
| Market | 0.05 | 80.82 | 0.47483 | 761.08 | 850.75 |

For Cellular, the paired difference at 0.02 versus the zero-message-hour reference is -9.32 gross-output index points (95% normal-approximation interval [-13.16, -5.48]) and -0.00428 fulfilment ([-0.00613, -0.00244]). At 0.05, the corresponding differences are -163.62 output points ([-168.20, -159.05]) and -0.07992 fulfilment ([-0.08217, -0.07766]).

At 0.05, Cooperative's paired gross-output change is only -0.052 points ([-0.129, +0.025]) and its fulfilment change is -0.000024 ([-0.000062, +0.000014]); both intervals include zero. Central and Market show no output or fulfilment change across the tested message-hour levels in this run, despite the measured coordination-hour increase.

Interpretation: coordination time is charged against productive labour capacity, but its output effect is conditional on whether labour capacity is binding. The same additional hours can have a large effect in one institutional configuration and almost no measured output effect in another. This is a model response, not proof that any real institution has zero coordination opportunity cost.

The frontier originally reported total coordination hours but did not expose the terminal pending coordination hours that are carried into the next period. A follow-up code change adds `ending_pending_coordination_hours` to the sensitivity, curve and frontier outputs. Its full CI confirmation and refreshed frontier evidence are pending.

## 5. Stage-C1 floor-priority sensitivity

The floor-priority allocator first attempts to serve a proportional floor share of each household's essential claim. If total available supply is below the sum of floor claims, the floor itself is shared proportionally and there is no residual capacity for priority-weighted allocation. If supply exceeds the floor claims, residual supply is allocated by essential priority.

This matters for interpretation: a floor fraction is not a guarantee that every household actually receives that fraction of need under scarcity. It is a first-stage claim protected only when aggregate supply is sufficient.

The table shows the paired difference `floor_priority - proportional` for seeds 1–20. Intervals are paired percentile-bootstrap 95% intervals from 20,000 resamples. Values are changes in fulfilment fractions; multiply by 100 for percentage points.

| Regime | Floor fraction | Lower-decile essential fulfilment difference | Essential Gini difference |
|---|---:|---:|---:|
| Cellular | 0.25 | -0.02537 [-0.02884, -0.02185] | +0.02048 [+0.01847, +0.02242] |
| Cellular | 0.50 | +0.00026 [-0.00100, +0.00147] | +0.00006 [-0.00021, +0.00032] |
| Cellular | 0.75 | +0.00018 [-0.00033, +0.00076] | +0.00008 [-0.00001, +0.00018] |
| Central | 0.25 | -0.00107 [-0.00279, +0.00048] | +0.00195 [+0.00119, +0.00277] |
| Central | 0.50 | -0.00082 [-0.00193, +0.00019] | +0.00122 [+0.00062, +0.00190] |
| Central | 0.75 | +0.00031 [-0.00011, +0.00077] | +0.00042 [+0.00011, +0.00077] |
| Cooperative | 0.25 | -0.00784 [-0.01007, -0.00554] | +0.00653 [+0.00577, +0.00732] |
| Cooperative | 0.50 | -0.00212 [-0.00382, -0.00036] | +0.00308 [+0.00271, +0.00345] |
| Cooperative | 0.75 | -0.00028 [-0.00102, +0.00047] | +0.00090 [+0.00073, +0.00105] |
| Market | 0.25 | +0.00005 [-0.00045, +0.00054] | -0.00042 [-0.00067, -0.00019] |
| Market | 0.50 | -0.00001 [-0.00045, +0.00037] | -0.00046 [-0.00066, -0.00027] |
| Market | 0.75 | +0.00006 [-0.00007, +0.00022] | -0.00033 [-0.00047, -0.00019] |

The 0.25 floor worsens the lower-decile result in Cellular and Cooperative under this priority-weighted residual rule. At 0.50 and 0.75 the differences are much smaller. These are sensitivity results on 20 paired seeds; they should not be used to choose a policy without broader held-out seeds and additional supply regimes.

A required next diagnostic is the fraction of cell × product × period observations in which (a) supply is below aggregate floor claims, (b) the floor is fully met with residual capacity, and (c) the floor claims exceed individual household supply. The current aggregate report does not expose this activation rate.

## 6. Interpretation and next experiments

1. Add explicit coordination time to the labour ledger and compute gross output, total labour hours, and net output under a transparent opportunity-cost convention. Do not subtract hours from output indices without a documented conversion.
2. Extend C2-B1 into C2-B2: skill- and task-specific matching, location/travel constraints, scheduling windows, task capacity and productivity. A voluntary offer is a ceiling, not proof of accepted or completed work.
3. Keep unpaid care commitments distinct from care-service demand and from care actually delivered. The queue's care units must not be converted to hours without a service technology and explicit provider-side time records.
4. Add the floor-activation diagnostics above, then run a larger paired sweep over supply scarcity, priority dispersion and floor fractions.
5. Use held-out seed blocks and multi-topology scenarios before drawing any comparative conclusions.

## 7. Recomputing the paired bootstrap

The standard-library analysis utility is `prototype/analyze_scce_stage_c_evidence.py`. It reads the four JSON files from the CI artifact and recomputes the seed-paired percentile bootstrap intervals:

```bash
python prototype/analyze_scce_stage_c_evidence.py \
  --c2-json stage-c2-a2-endogenous-households.json \
  --floor-25-json stage-c1-floor-25.json \
  --floor-50-json stage-c1-floor-50.json \
  --floor-75-json stage-c1-floor-75.json \
  --resamples 20000 \
  --seed 20261204 \
  --output stage-c-bootstrap-summary.json
```

The utility validates matching seed keys and fails closed when a comparison arm is missing. It does not rerun the economic simulations; it only analyses the archived paired outputs. The table endpoints in sections 3 and 5 have now been recomputed with the checked-in standard-library utility and the exact archived CI JSON artifacts. Each metric receives an independent deterministic stream (`base_seed + metric_counter`), and the displayed endpoints match the utility's output. The experiment JSON files remain the source of truth; rerunning the utility with the documented arguments reproduces the same bootstrap summaries.

## 8. Scope and limitations

- All households, shocks, production indices and economic regimes are synthetic.
- The experiment does not establish causal effects in real economies.
- Confidence intervals describe seed variation conditional on the chosen model and parameterization.
- The 20-seed floor sensitivity is exploratory.
- The Stage-B engine reduces productive capacity for coordination hours, but the reported indices are not net value added or output per total person-hour; terminal pending coordination hours extend beyond the finite simulation horizon.
- The current C2-B1 module validates time budgets and voluntary assignments but is not yet connected to production output, wages, ownership, or endogenous labour-supply behaviour.
