# Task 3.3 — Restart and recovery framework

Green Means Go — A Robust Statistical Decision Support System for Formula 1 Race Strategy

Date: 2026-09-28. Methodology/sensitivity specification: recovery-candidates/0.1.0.
This is a methodological investigation, not a production eligibility policy update.
Task 2 completion and Task 3.2 analysis-eligibility/1.0.0 remain unchanged.

## 1. Purpose, estimand and decision

Question: after a neutralization, when may a confirmed completed driver lap enter
an explicitly defined descriptive population of ordinary green running?
Recovery qualification is distinct from completion, other pace criteria, physical
recovery, pairwise comparability and causal identification.

Recommendation B: no uniquely defensible primary *physical recovery* policy is
identified. Retain R0–R3 as named sensitivity definitions. R0 describes observed
clear non-pit running immediately after release; R1–R3 describe increasingly delayed
populations. None proves thermal, traffic or pace equilibrium. Choose a named target
before estimating anything and report the population changes across all four.
Do not choose R0 for sample size or R3 because more exclusion sounds more robust.

## 2. Evidence inspected and boundaries

Read AGENTS.md, PROJECT_CONTEXT.md, docs/observation_rules.md,
docs/comparability_framework.md, docs/eligibility_policy.md,
reports/task3_validation.md, current src/green_means_go/eligibility.py,
the successful Task 3 run status/test log, actual completed/unconfirmed/source
snapshot and episode/eligibility artifacts, and installed FastF1 3.8.3 core.py
accuracy/driver-ahead routines. Current canonical context confirms Task 3.2 COMPLETE.

Input sessions/runs:
- Task 2: outputs/runs/20260927T181654726439Z/original, session 2025-01-R.
- Task 3: outputs/runs/task3_20260927T185344509506Z/original.
- Task 3 successful workflow: 50/50 tests, deterministic rebuild, 858 observations,
  5,148 decisions. Those tests are historical evidence, not new recovery tests.

A standalone PowerShell calculation evaluates hypothetical populations and retains
row-level audit results. It neither imports/modifies the production evaluator nor
runs Python. It is scoped to the observed SC-only Australian chronology; VSC/red
branches below are methodology and future implementation requirements.

## 3. Green is an observed control state, not physiological recovery

| Factor | Observed fact in current artifacts | Plausible mechanism | Unobserved / not identified |
|---|---|---|---|
| Field compression | Shared SC windows, release timestamps, lapped-car instructions | Bunching changes racing opportunities | Complete gaps/headways and compression magnitude |
| Restart acceleration | Track-status transitions and asynchronous driver lap starts | Acceleration/braking patterns may persist into later laps | Physical acceleration recovery per driver |
| Traffic redistribution | Source positions and messages, no validated traffic feature | Passing/unlapping/pit exits alter following exposure | Full-lap traffic exposure or free-air state |
| Tyres | Compound, source age/newness/stint context | Reduced running may change tyre thermal state | Temperature, pressure, grip equilibrium, physical set identity |
| Pit activity | Entry/exit timestamps and flags | Warm-up or service can introduce another transient | Actual service and its thermal consequences |
| Timing | LapTime, boundaries, flags, episode coverage | Mixed laps contain both regimes | Exact physical release crossing and all timestamp errors |
| Weather/fuel | Sampled weather/rainfall; no measured fuel | Surface change and fuel burn change pace | Wetness, direct fuel load and isolated effects |

These mechanisms motivate sensitivity definitions; they are not measured effects.
A fast-looking lap is not evidence of recovery. No lap-time threshold, pace model,
variance stabilization test or outcome-selected window is used.

## 4. Clean-green lap definition

For this sensitivity experiment a clean-green history lap must:
1. Be confirmed completed under unchanged Task 2 rules with positive source LapTime.
2. Have known full [lap_start,lap_end) track coverage and coherent raw/derived status.
3. Have only clear status 1 throughout: no yellow, SC, VSC, VSC-ending or red overlap.
4. Have known False pit-in, pit-out, race-start and Task 2 restart flags.
5. Start at/after the relevant episode release and finish before the candidate lap
   starts; intervening lap-number gaps must be represented explicitly.

Yellow is included as a blocker to match Task 3.1's ordinary pure-green population;
this does not claim that every driver personally encountered each yellow sector.
A mixed release lap is not a full clean lap. Equal timestamps follow half-open
intervals: a lap starting exactly at release can qualify; one ending there cannot
supply post-release clean exposure. No timing boundary substitutes for LapTime.

Deleted, IsAccurate=False, missing sectors, tyre age, compound and weather sample
age do NOT independently prevent a history lap counting as clean. They remain
quality/conditioning context. A deleted but otherwise clean lap can advance recovery
while being excluded from the *candidate* legal-line pace outcome by the unchanged
not_deleted criterion. Known non-clean context wins over missing completion for
history classification; otherwise missing confirmation/coverage yields unknown.

## 5. Candidate policies: explicit timing and state rules

Let k be 0,1,2,3. Assess recovery at the candidate's lap start. Rk requires that
k consecutive clean-green laps have already completed after the most recent
neutralization episode. The candidate itself never satisfies its own requirement.
For an uninterrupted sequence beginning at lap L, earliest candidates are L,
L+1,L+2,L+3 for R0,R1,R2,R3 respectively, subject to other pace criteria.

- R0: no waiting lap; first fully clear candidate after observed release may enter.
- R1: at least one prior clean completed lap since release.
- R2: a completed run of two consecutive clean laps since release.
- R3: a completed run of three consecutive clean laps since release.

Before k is attained, a known non-clean lap resets the clean streak. Unknown/gaps
must maintain lower/upper possible streaks, not be filled as clean or non-clean.
Pass when recovery is established in every admissible history; fail when no
admissible history has attained k; otherwise unknown. Retain all witness keys.
Once attained, event recovery stays latched until another SC/VSC/red episode;
a later pit/yellow lap is handled by existing current-lap criteria and does not
silently create a second pit/thermal recovery policy. A rolling-last-k-clean rule
would be a DIFFERENT policy, not the definitions used here.

A new neutralization resets the event relationship per driver/time, including when
it starts inside a lap; that mixed lap cannot count as clean. Prior to any observed
intervention, recovery is not required only if history coverage is established.
Ambiguous initial history, open episode end or contradictory release stays unknown.

Replace ONLY recovery_resolved hypothetically. Other Task 3.2 required criteria
and fail-over-unknown aggregation remain unchanged. Known insufficient clean history
is ineligible under the named candidate policy, not unknown. Unknown physical
recovery persists as a scientific limitation even when candidate qualification is
fully computable. Production's 547 unknown rows are not relabeled in this task.

## 6. SC, VSC and red/restart event framework

SC: use recorded status-4 intervals as the control episode. A known transition
out of SC to another state ends SC but does not automatically permit a clean lap:
the full candidate/history lap must be clear. Track-status timing is primary;
SC IN THIS LAP announces a future end, not release. A composite SC-to-VSC/red
sequence must be treated as continued neutralization for recovery.

VSC: include status 6 and ending status 7; ending is not normal green. Recovery can
start after a supported clear transition, using driver-specific lap boundaries.
No SC bunching magnitude should be assumed for VSC. No VSC is present in this race;
R0–R3 VSC counts are not estimable here and must not be reported as a zero effect.

Red/restart: cross-check status 5, session Aborted/Started and race-control messages.
Aborted-to-Started alone does not identify standing versus rolling procedure or the
first physically racing interval. A suspended/mixed lap and restart lap cannot serve
as a clean witness. Known resume does not establish tyre state after possible pit
work or a long stoppage. Contradictions or unknown procedure need explicit unknown
or a restricted descriptive target; do not infer the restart type.

Australia has no observed red status or session Aborted-to-Started sequence. However,
it DOES have pre-race ABORTED START at 3294.381 and a formation-lap message at
3412.381, before session Started at 4260.355. This is not an in-race red restart.
Task 2's restart=False does not imply no restart-like racing activity after SC.

## 7. Actual episodes and boundary evidence

| SC episode | Interval (session s) | Source drivers | Confirmed drivers | Confirmed/quarantined members | Drivers with post-release clean laps |
|---|---|---:|---:|---|---:|
| sc:10 | [4328.954,5270.163) | 20 | 17 | 68/54 | 17 |
| sc:13 | [7667.268,8702.727) | 17 | 16 | 133/9 | 16 |
| sc:18 | [9223.734,9835.069) | 16 | 14 | 70/5 | 14 |

All three event memberships are incomplete for confirmed timing. Missing drivers
are not assigned fake post-release laps. First clean lap numbers happen to be 8,
42 and52 for the remaining drivers, but times are NOT synchronized:

| Episode | First clean start range (session s) | First clean sequence |
|---|---|---|
| sc:10 | 5286.534–5300.605 | all17 begin8,9,10,11 |
| sc:13 | 8717.622–8786.183 | all16 begin42,43; yellow/pit/mixed context breaks sequence44–45; only10 later have clean46 |
| sc:18 | 9849.422–9880.073 | all14 begin52,53,54,55; GAS54 deleted but counts as recovery history |

SC IN THIS LAP messages:5191.381,8607.381,9739.381. TRACK CLEAR messages:
5269.381,8702.381,9834.381. They differ from primary status release by0.782,0.346,
0.688 s. Do not average/interpolate or silently replace sources. The observed first
full clean starts are more than14 s after status release, so these small message
alignment differences do not change the first-clean assignment in this snapshot.
The absolute timestamps are source evidence, not independently exact physical truth.

The FIA race-control log corroborates the aborted start, pit-lane SC routing,
unlapping messages and three SC returns [S1]. It does not measure driver recovery.

## 8. Australian sensitivity results

Denominator858 confirmed laps for each row. Percentages rounded to two decimals.

| Hypothetical policy | Eligible | Ineligible | Unknown |
|---|---:|---:|---:|
| R0 | 547 (63.75%) | 311 (36.25%) | 0 (0%) |
| R1 | 500 (58.28%) | 358 (41.72%) | 0 (0%) |
| R2 | 453 (52.80%) | 405 (47.20%) | 0 (0%) |
| R3 | 413 (48.14%) | 445 (51.86%) | 0 (0%) |

All547 original final unknowns return under R0;500/453/413 under R1/R2/R3. The
remaining47/94/134 of the original547 are known waiting under the respective
candidate definition. All311 original ineligible observations remain ineligible.
These are conditional sensitivity results, not a change to policy1.0.0.
R3 removes134/547 (24.50%) of R0's eligible population, a15.62 percentage-point
change relative to all858. Zero candidate unknowns does not resolve physical state.

### Driver distribution (eligible counts)

| Driver | R0 | R1 | R2 | R3 |
|---|---:|---:|---:|---:|
| ALB | 34 | 31 | 28 | 25 |
| ALO | 25 | 24 | 23 | 22 |
| ANT | 33 | 30 | 27 | 24 |
| BEA | 32 | 29 | 26 | 24 |
| BOR | 27 | 25 | 23 | 22 |
| GAS | 32 | 29 | 26 | 25 |
| HAM | 34 | 31 | 28 | 25 |
| HUL | 34 | 31 | 28 | 25 |
| LAW | 27 | 25 | 23 | 21 |
| LEC | 34 | 31 | 28 | 25 |
| NOR | 35 | 32 | 29 | 26 |
| OCO | 32 | 29 | 26 | 24 |
| PIA | 33 | 30 | 27 | 25 |
| RUS | 34 | 31 | 28 | 25 |
| STR | 34 | 31 | 28 | 25 |
| TSU | 34 | 31 | 28 | 25 |
| VER | 33 | 30 | 27 | 25 |

All17 confirmed drivers retain some observations under each policy. Losses R0–R3
range from3 (ALO,25→22) to9 (several drivers). This is unequal exposure to later
releases/continued racing, not evidence that those drivers recover at different
physical rates. Survivor and participation selection remain.

### Compound, stint and phase distributions (eligible)

| Compound | R0 | R1 | R2 | R3 |
|---|---:|---:|---:|---:|
| INTERMEDIATE | 511 | 480 | 449 | 413 |
| HARD | 18 | 10 | 2 | 0 |
| MEDIUM | 18 | 10 | 2 | 0 |

R3 contains only intermediate tyres. It cannot support a slick-versus-intermediate
comparison and must not be described as representative dry-race pace.

| Preceding SC release / race phase | R0 | R1 | R2 | R3 |
|---|---:|---:|---:|---:|
| sc:10, first post-SC running block | 422 | 405 | 388 | 371 |
| sc:13, middle restart block | 42 | 26 | 10 | 0 |
| sc:18, final restart block | 83 | 69 | 55 | 42 |

These are event-clock phases, not arbitrary equal-sized lap bins. Exact lap-number
status distributions are saved in recovery_distributions.json. Key changes:
R0→R1 removes lap8(17),42(16),52(14); R1→R2 removes9(17),43(16),53(14).
R2→R3 removes10(17),46(10),54(13). GAS54 is already excluded from legal-line pace,
but counts as clean history; GAS55 can enter under R3. No future lap is used.
Second-release R0 candidates are42(16),43(16),46(10); no three-clean-lap streak
can finish before a subsequent eligible candidate before the next SC. Hence R3
removes the whole middle comparison block. The result is not simply dropping
three lap numbers after a global restart for every driver.

| Reported source stint number (pooled across drivers) | R0 | R1 | R2 | R3 |
|---|---:|---:|---:|---:|
| 4 | 422 | 405 | 388 | 371 |
| 5 | 36 | 20 | 4 | 0 |
| 6 | 89 | 75 | 61 | 42 |

Unique driver/source-stint groups with eligible laps:47,47,35,31 respectively.
A pooled source stint number is not a common physical tyre set. Full joint
(driver,source-stint) E/I/U counts are in recovery_distributions.json; the report
retains groups with zero eligible counts too.

## 9. Missingness and selection effects

All three SC episodes have quarantined timed members (54,9,5). Episode-total SC
analysis remains incomplete. This does not automatically make all later recovery
histories unknowable: each observed post-release driver sequence has confirmed
clean witnesses where required. Leader lap numbers are never substituted for individual timing; driver-specific
timestamps and lap numbers govern eligibility.

The audit explicitly includes all69 quarantine rows in history. Seven quarantine
rows start after a prior SC release: ALO33, LEC47, TSU47, LAW47, HAM47, BOR46,
PIA44. All seven are known non-clean from observed context. Six straddle a later
SC onset; PIA44 has pit/yellow context. None is counted as a clean completed lap.
No internal lap-number gaps or unresolved clean-history classifications occur in
these post-release sequences. Consequently the stated sensitivity qualifications
have zero final unknowns in this race. This is not a general promise for other races.

After unknown history in future data, a later observed k-lap clean run can establish
qualification without recovering earlier missing durations. If a missing interval
could hide a NEW event or release, episode identity itself is unknown and a count
alone cannot repair it. Do not infer event-stream completeness from absent messages.

Longer waiting favors survivors, later phases, uninterrupted trajectories and
particular compounds. It may exclude the very transitions strategy decisions must
address. Recovery-based qualification is not evidence of representativeness or
unconfoundedness. No time, pace or residual threshold was optimized in this study.

## 10. Dependence and observable-state alternatives

Recovered laps remain repeated observations within driver and source stint,
serially dependent and exposed to common race-control/weather conditions. Three
SC episodes do not become47 independent interventions because47 driver-release
histories exist. Recovery filtering does not solve dependence; future uncertainty
analysis must preserve driver/stint and shared event structure.

An operational event-state definition is observable: known episode end, whole-lap
clear coverage, no pit/start/restart, and k completed clean witnesses. It is auditable
but its waiting count is a convention. A physical equilibrium state based on tyre
temperature, headway stabilization or fuel is not identifiable here. DRS enablement,
source IsAccurate=True, unchanged compound and a 'normal-looking' time are not
validated substitutes for such a state. Source position does not establish free air.

## 11. Recommended structure and remaining assumptions

Choose B: keep multiple sensitivity definitions. Report policy_id, k, event kind,
episode ID, release source/time, classification timestamp, clean criteria version,
consecutive/latching convention, witness keys, lower/upper history bounds, reset
reasons, unknown reasons and input hashes. A later policy can select a primary
operational target only by an explicit scientific objective or external validation;
this single race cannot establish that R1, R2 or R3 equals physiological recovery.

Unresolved: whether count- or time-based delay better serves each estimand; which
mechanisms require separate pit/thermal recovery; effects of event duration/type;
standing versus rolling restart evidence; silent timeline gaps; uncertainty in
exact boundaries; all-clear versus driver-experienced yellow exposure; unmeasured
traffic/tyre state/fuel; cross-race and weather transport. The latch convention and
consecutive requirement themselves remain named sensitivity assumptions.

## 12. Computational audit and next-task requirements

Supporting audit files (under reports/task3_3_recovery/ on canonical delivery):
recovery_sensitivity_audit.ps1, recovery_summary.json,
recovery_sensitivity_rows.json, recovery_sequences.json, recovery_distributions.json,
and recovery_audit_manifest.json. These are research calculations, not production
eligibility artifacts or a replacement for Task3 tests. No production code is changed.

Verification:858 observations per policy; three-state reconciliation; nested sets
R3 subset R2 subset R1 subset R0; independent enumeration of all earlier consecutive
clean windows agrees with the streaming attainment calculation. The existing
production input/output/code hashes remain unchanged. No Python was invoked.

Next recommended task (not implemented): versioned recovery-sensitivity evaluator
implementing these explicit contracts and provenance while retaining policy1.0.0
artifacts. Acceptance must test before-start counting, exact interval endpoints,
new events, mixed laps, missing/quarantined witnesses, contradictory timelines,
consecutive breaks, attained-state latching, deleted/accuracy advisory behavior,
standing/rolling uncertainty, and VSC-ending/red synthetic cases. Reproduce the
Australian sensitivity populations with a full regression run. Do not silently
promote any Rk to a scientifically validated primary policy or start modelling.

## 13. Sources

[S1] FIA, 2025 Australian GP official race-control messages:
https://www.fia.com/sites/default/files/2025_01_aus_f1_r0_timing_raceracecontrolmessages_v01.pdf
Used as external corroboration of event/message types, not as a source of computed
eligibility counts. All counts and exact session seconds come from saved artifacts.

Installed FastF1 3.8.3 core.py is version-specific provenance for IsAccurate and
driver-ahead limitations. The source accuracy routine uses prior SC context and
sector/pit checks; it is not a validated physical recovery detector.

Task3.3 methodology and sensitivity investigation completed. Production policy
remains unchanged; repository delivery status is recorded separately if access blocks
saving the document. Sprint1 remains ACTIVE.


