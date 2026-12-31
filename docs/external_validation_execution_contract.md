# Task 8.2 frozen multi-race external validation execution contract

Policy: `external-validation-execution/1.0.0`. Prepared 2026-10-06 before any external forecasts or performance inspection. Scope: PREREGISTRATION / EXECUTION CONTRACT ONLY.

Design acceptance requires the synthetic tests, parent receipts, input/dependency hashes and preservation checks. Canonical design freeze occurs only after controlled delivery. Task 8.1 COMPLETE; Task 8.2 NOT_STARTED, with separate design_status=FROZEN on verified delivery and execution_status=NOT_STARTED. Task 8 ACTIVE; Sprint 2 ACTIVE. This document does not authorize execution.

## 1. Scientific target and fixed universe

Test whether the Australian development findings generalize within the recorded 2025 season. Do not assume B0/S1 ordering will replicate. Task 7 remains historical development evidence and is never pooled into external primary metrics. The sealed 2024 holdout is outside this contract.

Full-season external set is the frozen 23 GP Race sessions 2025-02-R through 2025-24-R, all structurally intact, with no exclusions. 25,762 source records, 25,479 confirmed completed laps and 283 quarantined records describe acquisition, not forecast denominators. The representative panel remains China, Miami, Britain, Netherlands. It is a subset for interpretation, not a separate independent holdout and not the sole validation set.

Role mapping: China LOW_CONTROL_NO_RAINFALL; Netherlands SC_UPPER_QUARTILE, VSC_EXPOSED and COMPOUND_STINT_DIVERSITY; Britain RAINFALL_OBSERVED and PIT_UPPER_QUARTILE; Miami PIT_LOWER_QUARTILE. Do not recompute thresholds, memberships or representatives after performance. Use the accepted Task 8.1 artifacts, receipts and effective freeze.

## 2. Canonical definitions and exact code lineage

Parent policies: pace-pseudo-h1/1.0.0; information-time/pseudo-realtime/1.0.0; forecast-transition-support/1.0.0; completed-driver-lap/1.0.0; fastf1-snapshot/1.1.0; analysis-eligibility/1.0.0; recovery-sensitivity/1.0.0; comparison-support/1.0.0; multi-race-validation/1.0.0.

- B0, baseline-point-experiment/1.0.0: Y_n, the current confirmed completed origin in the admitted suffix. Do not skip an incompatible origin to substitute an older lap. Code: reports/task5_baseline/baseline_core.ps1, Get-Origin, Get-History, Get-PointRecord.
- B1, same version: median of maximal compatible contiguous H_n, including origin; even count is midpoint of the central values. One admitted value is sufficient mathematically. No tuned window or fallback.
- B2, local-pace-trend/1.0.0: centered intercept/age OLS on exactly H_n. beta=sum((a-mean_a)(Y-mean_Y))/Sxx; origin_location=mean_Y+beta*(origin_age-mean_a); prediction=origin_location+beta. Target age is origin_age+1, never realized target age. At least two distinct ages, positive Sxx, finite values and canonical valid geometry; otherwise abstain without B0 fallback. Code: diagnostic_core.ps1 and trend_core.ps1 under reports/task6_pace_evolution/.
- S1, trend-shrinkage-research/1.0.0: B0+lambda*(B2-B0), T=B2-B0 including fitted-level correction. Lambda minimizes prior-pair MAE over [0,1], using endpoints and interior d/T breakpoints; smallest minimizer wins. Preserve the implementation's 1e-12 loss tolerance. Code: reports/task7_shrinkage/shrinkage_core.ps1 and loss_core.ps1. One nonzero T identifies the mathematical constrained optimization but does not establish reliable learning. No pairs/all T=0 => lambda=0, COLD_START_B0. B0 available but B2 unavailable => lambda=0, B0_NO_TREND, T=null. B0 unavailable => S1 abstention; lambda=null. Preserve minimizer bounds, identified status and training count.

B2 slope is combined local temporal pace evolution, not physical tyre degradation. Fuel, traffic, management and track evolution are not observed causal controls. All four methods are point experiments; no distribution or predictive interval is added.

frozen_dependencies.json records every canonical policy/model/code SHA-256, accepted snapshot/recovery input and receipt lineage. The executor must validate all hashes before a first prediction and again before primary freeze. A mismatch is an integrity failure: stop, retain evidence, do not update expected hashes automatically. The future session adapter/evaluator must receive its own sealed code/config manifest before external execution; those implementations are not supplied here. Parent model bytes must remain unchanged.

## 3. Information time, cohort, history and scenario

RETROSPECTIVE PSEUDO-REAL-TIME: final-snapshot values of admitted past observations are treated as available with zero event-time delay. Revision/receipt history is unknown; this is not live-data validation.

Origin identity: (session, driver, numbered n), recorded completion t. Target is actual numbered n+1. Missing/quarantined/ambiguous n+1 is never replaced by a later observed lap. Input laps require number<=n and recorded end<=t; events require timestamp<=t. Exact time equality is permitted under the frozen zero-delay contract. Keep all completed origins in an audit ledger, including missing cutoff/outside-cohort records; such records cannot issue a point without the required state.

Q_R is the inherited retrospective eligible-origin cohort using final eligibility/correction labels; these are hindsight selection metadata, not verified prospective availability. Required origin regime uses the existing origin-start R qualification, overridden by a known new interruption by completion t. Preserve class-A origin fields and class-B audit/cohort labels; no target-dependent field enters the predictor.

H_n starts at admitted origin n and walks backwards one numbered lap at a time. Each historical link must be already completed by t, scenario-conforming under the same R, and match session, driver, current source stint, compound, episode and rainfall. Recorded age must advance exactly +1. Stop at first missing/failed/unknown/nonadjacent link; never skip a break or rejoin an older matching regime. No cross-driver, cross-stint, cross-session or cross-R borrowing.

Origin weather is latest unambiguous timestamped measurement<=t, not the observation builder's within-lap weather association. Age>120 seconds is stale; equality at 120 is permitted. Contradictory same-time readings are unknown; discrete fields are never interpolated.

After freezing predictions, evaluate C_R only on actual unique confirmed n+1: target start exactly origin end, increasing boundaries; both endpoints eligible under the same R; known matching source stint/compound and age+1; no pit/start/restart/nonclear exposure; matching neutralization/release episode; origin weather known/fresh and every captured intervening rainfall observation plus target-end as-of weather known/fresh and Boolean-equal. Known violation dominates additional unknowns while retaining all reasons. Target absence/quarantine stays UNKNOWN scenario unless the inherited contract explicitly establishes otherwise. Track rainfall is sensor continuity, not physical wetness.

The adapter must reproduce Australia's frozen predictive payloads and declared denominators before any external prediction, preserving all prefix/current-target/future-mutation tests. Remove/alter/append query-target or later fields: earlier prediction/history/lambda payload must remain unchanged. Legitimate admitted-past perturbation must affect appropriate predictions. Independently reconstruct history, support and prospective cutoff assertions, not merely compare output counts. Historical runner paths/run IDs may be adapted only as provenance presentation; model computation is frozen. No external metrics are computed in that parity gate.

## 4. Recovery and direct support

R0/R1/R2/R3 require respectively 0/1/2/3 earlier consecutive clean completed witness laps under recovery-sensitivity/1.0.0. Qualification at candidate start, latching, resets, bounds and red-procedure uncertainty are unchanged. Evaluate every R separately; never pool their populations, optimize R or interpret stricter R as causing better performance.

Compute unchanged origin support without consulting the query target: exact same-session/driver/stint/compound/episode/rain/R and exact recorded origin-age/+1 transition, using previously completed historical targets only. Record SUPPORTED/UNSUPPORTED/UNKNOWN and corresponding true/false/null support metadata. Australia's zero direct support is a development finding, not a hard-coded external result. Point availability and accuracy cannot manufacture support. Model-based EXTRAPOLATED_AGE labels and Level-0 borrowing remain explicit; strict-support forecasts remain a distinct path. Required unknown origin context abstains regardless of an available formula.

## 5. Denominators and failure ledger

Unique proposal key: (session_id, driver_number, origin_lap, target_lap=n+1, R, model, design_version). Keep one record for every confirmed source origin x every R x every model, including outside-cohort, unknown and failure records. Actual source accounting is checked; no forecast count is inferred from acquisition counts.

Per race x R x model report:

| Symbol / field | Definition and denominator |
|---|---|
| U / all_origins | All confirmed source-origin identities; missing origin-time records retained as unissuable audit rows |
| A / eligible_origins | Q_R=true among U; Q_R=false and unknown separately |
| B / model_forecastable | A with origin-only required state/history/mathematics satisfied; false and unassessed/null separately |
| C / issued | Successfully frozen finite point among A; deterministic success normally C=B, otherwise explain pipeline failure |
| D / confirmed_target_among_eligible | A with unique confirmed actual n+1; independent of issuance |
| E / scenario_supported_among_eligible | A with realized C_R=SUPPORTED; failure and unknown counts separately |
| F / scored | C intersect D intersect E |

D and E are not additional issuance gates. Report observed and scenario counts among issued separately, plus all four issued/not-issued x target-confirmed/not-confirmed cells within A. Report scenario-supported/unsupported/unknown cross-tabs. Quarantined, absent and ambiguous targets retain distinct labels. Abstention, outside-Q and pipeline failure are distinct; none receives zero error. Point-abstention rate uses assessed eligible successful-pipeline requests; report denominator and unknown/failed requests separately. Issuance fraction uses A and shows pipeline failures. No outcome-based origin deletion or outlier removal.

Canonical statuses remain point_available, INSUFFICIENT_EVIDENCE/POINT_AVAILABLE_ONLY or S1 SHADOW_POINT_AVAILABLE, target CONFIRMED/QUARANTINED/ABSENT/AMBIGUOUS and scenario SUPPORTED/UNSUPPORTED/UNKNOWN. Derived failure categories are audit mappings, not new eligibility rules: MODEL_NOT_FORECASTABLE, TARGET_UNOBSERVED, SCENARIO_NONCONFORMING, CONTEXT_UNKNOWN, PIPELINE_FAILURE, UNKNOWN, OUTSIDE_RETROSPECTIVE_COHORT. Retain native reason arrays plus all applicable audit reasons; do not hide a known failure behind a missing value.

A local runtime failure is retained for that race/model and unrelated work may continue. A hash, identity, leakage or contractual inconsistency stops the affected execution and prevents primary acceptance; do not quietly report surviving races as a complete 23-race validation. Failure status, source universe and actual contributing subset must be explicit.

## 6. Pairing, primary statistic and signed error

B0 is reference for B1, B2 and S1 independently. Paired membership is the exact intersection of their scored keys for the same race/R/cohort and identical actual target. Never subtract unmatched whole-model MAEs. Report pair-specific B0 metrics, candidate metrics, keys and paired N.

Use e=forecast-target in explicit requested-alias fields. Preserve the canonical legacy bias direction as error_target_minus_forecast=target-forecast; mean_error_s keeps that legacy meaning. The alias error_forecast_minus_target and its mean are the negatives. All absolute/squared metrics and paired Delta are identical under this transparent sign mapping. No silent secondary-metric sign reversal.

Delta_i=abs(e_candidate)-abs(e_B0), seconds. Negative favors candidate. Primary within-race D_r=mean(Delta_i) on paired rows. Mandatory complements: paired median/IQR/min/max, exact sign counts, and the inherited 1e-9-second DISPLAY-tie counts in separate fields. Display tolerance is not practical or statistical significance and never changes raw D_r.

Primary candidate cohorts: B1-vs-B0 pair-specific full intersection; B2-vs-B0 B2-common intersection; S1-vs-B0 full S1/B0-available scored intersection including cold-start/no-trend defaults. Separately report S1 B2-common and learned-only, COLD_START_B0, B0_NO_TREND and identified-lambda groups. Secondary cohorts never replace the primary after results. Keep full-method metrics separate from each paired comparison.

## 7. Race-level, macro and micro reporting

Race is the principal generalization unit; laps are temporally dependent and clustered in drivers/stints/shared events. This does not assert 23 independent draws from all possible races. For each of the 12 candidate x R combinations, report all 23 race D_r and paired N, including undefined rows.

Primary season quantity is MacroDelta=mean of defined D_r across races, equal race weight. Contributing set J is exactly races with paired N>0 for that candidate/R/cohort and valid complete pipeline. Report |J|, identities, undefined N=0 races and failed/unassessed races. If pipeline failures remain, results are explicitly partial and cannot close validation. Structural inclusion of all 23 does not guarantee all 23 contribute to every metric. Macro must not average zero placeholders for undefined races.

Secondary MicroDelta=sum of all paired Delta/sum paired N, observation weight. State race contributions and weights. For method metrics, micro RMSE=sqrt(total SSE/total N); never average race RMSE and call it pooled RMSE. Macro MAE, RMSE, bias, median AE and maximum AE mean the separately averaged race metrics on their defined race sets. Macro median AE is mean of race medians, not pooled median. Report mean race maximum distinctly from global maximum. Macro and micro need not agree.

For each candidate/R primary cohort: number of D_r<0, >0, exactly 0; separate display ties; median, Q1, Q3, min/max D_r; race paired-N distribution, including all 23 zeros separately from contributors; largest race weight and contribution concentration. Quantiles use Type-7 known finite values. Descriptive leave-one-race-out MacroDelta, with contributor counts, is a fixed stability summary, not a tuning/selection mechanism. Never pick an advantageous omitted race.

Secondary model metrics: N, MAE, median absolute error, RMSE, canonical signed mean error, opposite-sign alias, maximum AE; paired N, issuance/abstention and full denominator tables. All R remain separate. Driver/source-stint/compound/episode/uninterrupted-sequence summaries retain N and explicit unknown groups; these are dependent descriptive strata.

Three reporting layers: race-specific; frozen four-race panel with primary/secondary roles and identical metrics; full-season macro/micro. Multi-role races count once per panel aggregate. Do not present seven role labels as seven independent races or treat panel results as a new holdout.

## 8. Missingness, context and S1 audit

Do not edit source observations. At the input boundary apply the already accepted Task 8.1 audited interpretation of exact nan/None compound tokens as unknown, retaining raw token, source-row identity, normalized value, transform version/reference and hashes. They cannot satisfy known-compound origin/history/scenario gates. Do not change policy to permit missing compound or remove the completed source lap. Apply the same interpretation to source query/history/target comparisons; no silent join-time resurrection of a raw token.

Spain missing weather/UTC/race-control context remains unknown. Session-time forecasting does not require fabricated UTC timestamps. Unknown rainfall/context affects issuance only through frozen required-state gates; existing track-status evidence remains available. Rainfall is not dry/wet track truth. No telemetry features, interpolation or new covariates.

For each S1 origin retain origin identity/cutoff/context, H_n keys, B0/B2/T availability, lambda value/source/identified/minimizer interval/loss tolerance, zero/nonzero training counts and exact training keys. Each pair must have prior origin<n, consecutive target<=n with completed end<=t, previously issued B0/B2, already confirmed scenario-compatible target under the same R, current suffix membership and same session/driver/stint/episode/compound/rain. Historical B2 must be its own origin-prefix forecast, never a revised whole-stint fit. Current n+1 and later targets are prohibited. Record target-completion equality versus strict-before t, maximum training target time and all source references. Preserve null T for B0_NO_TREND.

Report lambda distribution by race/R/source state and boundary/flat solutions descriptively, without retuning. Pooled diagnostics never feed subsequent session history; each race resets all learning state. Provide prefix, current-target, future-target, other-driver/stint/session, positive-past and oracle-unavailable tests before execution acceptance.

## 9. Interpretation and uncertainty

B1/B2/S1 are judged by frozen paired prediction comparisons, not slope appearance, oracle success or a favorable secondary metric. Interpret sign AND magnitude of MacroDelta, cross-race signs, all R, paired coverage, panel environments, concentration and macro/micro disagreement. There is no new binary significance/practical effect threshold or minimum N. A tiny difference cannot be called practically meaningful without context. B0 being a strong baseline is comparative, not an invented absolute error cutoff.

Predefined wording: negative MacroDelta with broadly consistent race directions can be described as lower average absolute error than B0 across contributing external races under this frozen evaluation. Near-zero magnitude or heterogeneous directions warrants 'No stable external improvement over B0 was demonstrated.' Positive MacroDelta warrants higher average absolute error than B0. Always name candidate, R, cohort, contributors/N and uncertainty limits. Do not claim universally superior, causal improvement or independent-race population significance.

No appropriate CI/bootstrap is preregistered in Task 8.1. Retain descriptive race-level distributions, paired distributions, leave-one-race-out macro variation and R sensitivity. No lap-IID SE/CI, automatic driver/race bootstrap, p-value or Bayesian precision claim. Any later dependence/sampling/inference procedure needs a separately accepted design before inspecting its relevant results. Predictive uncertainty remains UNAVAILABLE_NOT_ESTIMATED with null intervals.

N=0 => NOT_ESTIMABLE and null metrics, never zero. Small N stays visible without a new cutoff. One race or origin can provide a numeric descriptive statistic without reliable generalization.

## 10. Oracle isolation and execution order

Phase 1: freeze B0/B1/B2/S1 issuance payloads with origin-only information.
Phase 2: reveal actual numbered outcomes and finalize all primary/secondary evaluation and reconciliation.
Phase 3: validate and hash/freeze the complete primary output set, dependency/input/config manifests and completed status.
Only then Phase 4 may run a separately authorized retrospective oracle diagnostic. This design performs none of these external phases.

Oracle operates read-only on already hashed B0/B2-common exact paired rows, independently for each race x R. A constant lambda in [0,1] minimizes retrospective MAE by canonical breakpoints/endpoints/smallest-minimizer convention; RMSE-optimal clamp may be reported separately, with the existing display curve. N=0 => not estimable; all T=0 => unidentified, do not present lambda=0 as learned optimum. Report per-race lambda/potential, R sensitivity and S1-versus-oracle gap on identical B2-common keys. No shared cross-race lambda is learned or deployed. Oracle is an in-sample constant-family diagnostic, not a forecast-valid method or universal adaptive upper bound.

The future executor must enforce a state machine, verified primary-freeze manifest and no unresolved pipeline/integrity failures before oracle access. Use a disjoint oracle directory and separate process with read-only primary inputs, no references to mutable primary prediction state, and no model/oracle import during phases 1-3. Primary bytes/hashes must be verified before AND after phase 4; any mutation invalidates the oracle run and cannot replace primary artifacts. Preserve original snapshots/write-protection; an oracle process must have no write capability to the primary tree. Reject traversal/overlapping output roots. Synthetic tests below verify barrier/destination/drift checks only; OS-level isolation and full execution ordering still require future executor tests. No oracle columns enter primary issuance ledgers.

## 11. Output schemas and deterministic acceptance

output_schemas.json defines required artifact keys/types/invariants before execution. Planned artifacts: issuance ledger; scored forecast ledger; S1 learning audit; race metrics; paired comparisons; panel report; full-season macro; full-season micro; denominator/abstention; support/extrapolation; validation/reconciliation manifest; primary freeze manifest; disjoint later oracle diagnostic. No actual external forecast output exists in this delivery.

Deterministic acceptance requires unique proposal/scoring/pair keys, complete source/all-origin accounting, native and derived status separation, positive confirmed source target LapTime, forecastability/issuance/target/scenario/scored cross-tab reconciliation, exact candidate/B0 paired membership, independent B0/B1/B2 reconstruction, past-only S1 lambda/training reconstruction, prefix/mutation tests, independent race metrics and macro/micro arithmetic. Require field/schema/provenance validation and deterministic rebuild under a recorded fixed runtime/serialization. Across-runtime byte identity is not assumed. Stable artifact bytes omit runtime timestamps/run IDs where appropriate; execution receipts store volatile metadata separately.

Before external execution: prove Australian parity using frozen saved development inputs and old payloads without adding Australia to validation metrics; freeze the new path-only adapter/evaluator code and full output/config manifest; verify no oracle dependency; execute synthetic design tests. No performance-based panel or model amendment is permitted. If actual contract incompatibility appears, stop and document before changing semantics.

## 12. Current implemented boundary and preservation

Implemented here: written design, machine-readable configuration/dependency/input freeze, output schemas, synthetic-only evaluation/denominator/S1-filter/oracle-barrier contract helpers and unit tests. No multi-race forecast executor, new model, session adapter, actual scoring or oracle runner is implemented. Synthetic S1 tests invoke only the unchanged pure lambda-loss helper on synthetic prior pairs; they do not prove whole external-adapter prefix correctness.

Both verified Task 8.1 receipts represent the same accepted science. Preserve Sprint 1/Tasks 4-7, all acquisition/interrupted/continuation/characterization/rejected-panel/fix evidence and freezes. The design ledger hashes existing evidence without reading external model performance. The authorized next step is controlled canonical design application; subsequent executor implementation/execution needs separate authorization. Do not start external forecasting or 2024 validation automatically.