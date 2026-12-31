# Pace Estimand & Statistical Design

Green Means Go — A Robust Statistical Decision Support System for Formula 1 Race Strategy

Review date: 2026-10-03. Task 4 closure design: PASS, pending canonical application.
Task 4 remains INCOMPLETE and Sprint 2 NOT STARTED until this delivery is applied
and verified. After verified application: Task 4 COMPLETE, Sprint 2 ACTIVE,
Task 5 NOT STARTED. Sprint 1 remains COMPLETE.
No model was fitted. No Python or existing statistical test suite was rerun.

Authoritative closure contracts:
- [Information-time contract](information_time_contract.md)
- [Forecast transition support](forecast_transition_support.md)
- [Descriptive validation and closure review](../reports/task4_closure_review.md)

## 1. Evidence boundary

The canonical Sprint 1 closure receipt is
`reports/deliveries/sprint_1_closure_20261003T2000154105017Z/receipt.json`.
Its three applied documentation hashes were checked against canonical files.
The review inspected AGENTS.md, PROJECT_CONTEXT.md, README.md,
`reports/sprint_1_closure.md`, the observation, comparability, eligibility,
restart/recovery, recovery-sensitivity and comparison-population documents,
their validation reports, and relevant source, tests and saved artifacts.

Accepted evidence anchors:

| Layer | Run / evidence | What it establishes |
| --- | --- | --- |
| Completed laps | `20260927T181654726439Z` | 927 source records; 858 confirmed completed laps; 69 quarantine; snapshot/rebuild agreement |
| Eligibility | `task3_20260927T185344509506Z` | Analysis-specific decisions; no universal comparability flag |
| Recovery research | `reports/task3_3_recovery/` | Explicit clean-witness and episode semantics |
| Recovery evaluator | `task3_4_20260929T192458769773Z` | 3,432 decisions; R0–R3 populations reproduce independent research |
| Comparison support | `task3_5_20261003T193121442373Z` | 36 contracts, 30,888 decisions; 136/136 tests; six deterministic rebuilt artifacts |

Run logs live under `reports/runs/`; production artifacts under `outputs/runs/`.
The 136 tests are existing accepted evidence, not a new Task 4 execution.
Policies `analysis-eligibility/1.0.0`, `recovery-sensitivity/1.0.0` and
`comparison-support/1.0.0` remain unchanged. AGENTS.md's Task 2 assignment is
historical; the explicit Task 4 request authorizes this methodological review.
There is no conflict with the accepted observation or support semantics.

The sole accepted race is the 2025 Australian GP, FastF1 3.8.3, session
`2025-01-R`. There is no live-feed arrival/revision audit and no cross-race
validation. Final snapshot event times do not establish decision-time availability.

## 2. What race pace means here

Race pace is a distribution of completed driver-lap durations for a declared
population and context. It is not an intrinsic driver, car or tyre property.
Sprint 2 needs a predictive distribution eventually; retrospective descriptions
are diagnostic evidence. A causal strategy effect is a different estimand and
is outside this design's identification claims.

### Descriptive estimand

For recovery policy r, let E_r be confirmed laps eligible under the existing
green/recovery definition. The finite-snapshot empirical CDF is

`D_r(y) = count(i in E_r with LapTime_i <= y) / count(E_r)`.

Any subgroup adds its explicit population restriction and denominator. This is
a description of the selected observed laps, not a driver-balanced or causal
quantity. Empty groups have undefined distributions, never a zero-valued CDF.
No values of this distribution are estimated in Task 4.

### Final predictive estimand

`F_r^P(y | I_t^P, Q_r=1, C_r=1) = P(Y_(d,n+1) <= y | I_t^P, Q_r=1, C_r=1)`.

Y is confirmed source LapTime in seconds for the actual next numbered driver
lap. t is the recorded end of origin lap n. I_t^P is the explicit final-snapshot,
event-time-truncated pseudo history; it does not reproduce original arrival or
revision times. Q_r is the retrospective R-specific eligible-origin cohort.
C_r is the observed continuation/green/recovery/rainfall scenario in the
transition contract. Neither Q_r nor future C_r is an origin-known target input.
The forecast support gate uses only completed historical transitions.

C_r requires adjacent continuous boundaries, same recorded stint and compound,
recorded age increment +1, both endpoints eligible under the same R, unchanged
control/release episode and observed rainfall Boolean. Other weather variation
remains in the outcome distribution. This narrows the provisional Task 4 target
explicitly; it does not change the completed-lap or Sprint 1 eligible populations.

This is h=1, same-session, current-stint-oriented, scenario-conditional and
non-causal. It is not an unconditional forecast or P(Y | do(stay_out), I_t).
Missing targets are never replaced with a later completed lap. Conditioning
on observed continuation and completion introduces selection; publish the
all-origin ledger and reasons alongside any future conditional evaluation.

## 3. Estimand contract

| Item | Closed methodological rule |
| --- | --- |
| Outcome | Positive confirmed source LapTime in seconds |
| Unit | Completed driver lap for outcomes; origin n -> exact target n+1 for forecasts |
| Horizon | h=1; longer horizons require separate joint-trajectory validation |
| Population | Q_r retrospective eligible origins and C_r declared continuation scenario |
| Information | information-time/pseudo-realtime/1.0.0; explicit zero-delay final-value proxy |
| Eligibility/recovery | Existing R0-R3 decisions retained, separate for origin and target |
| Support | forecast-transition-support/1.0.0; exact-state past same-driver/current-stint representation |
| Borrowing | Disabled across stints/drivers/episodes in the initial contract |
| Extrapolation | Never relabeled empirical support; no forecast issuance under 1.0.0 |
| Missingness | Explicit UNKNOWN; no zero/False/dry fill or skipped target |
| Dependence | Overlapping transitions, repeated driver/stint and common race context |
| Uncertainty | Conditional new-lap predictive distribution; support is not precision |
| Interpretation | Retrospective pseudo-time prediction experiment, not live validation or strategy intervention |

A monotonically ageing current stint can have no exact past age-transition
witness for the next origin. An empty supported-query population is a possible
and reportable outcome of this conservative contract. It does not authorize
silent age transport. A useful baseline may require a separately accepted
model-based transport proposal; that work is not started here.

## 4. Outcome alternatives

| Candidate | Observability and use | Risk / decision |
| --- | --- | --- |
| Raw completed LapTime | Observed for confirmed laps; retains interpretable seconds and Sprint 1 provenance | Selected primary response; special completed laps stay in base data even when outside this target |
| Context-adjusted LapTime | Derived from a fitted adjustment and a chosen reference population | Future-context leakage and model dependence; possible later diagnostic, not a separately observed outcome |
| Deviation from driver/stint baseline | Observable only after declaring baseline construction | Whole-stint means leak future laps; past-only deviation may be a modelling transform, with predictions returned to seconds |
| Latent clean-air / true pace | Not directly observed | Fuel, traffic, management and tyre state are insufficiently observed; not identified |
| Future realized LapTime | Observed later only for completed laps | An unconditional forecast must account for pit/control changes and noncompletion; outside the initial conditional target |

Deletion or poor source accuracy does not erase completion. Target exclusion
follows the existing analysis profile, with counts and reasons, rather than an
outlier filter invented after viewing LapTime.

## 5. Decision-time information audit

The information-time contract defines classes A (permitted pseudo-time proxy),
B (retrospective selection/audit), C (unknown) and D (future/target leakage).
Past final LapTime/sectors/stint/compound/age are permitted only after their
recorded completion cutoff, with explicit unverified revision history. Weather
uses the latest timestamp <= origin, never a future target-lap sample. Final
quality/deletion labels select the retrospective cohort but are not live inputs.

This deliberately replaces the earlier unresolved live-I_t requirement with
an explicitly authorized pseudo-time experiment. Original availability remains
UNKNOWN. Event-time truncation is reproducible but does not establish live parity.
See the complete per-field table and audit record in the information contract.

## 6. Learning population and transport

Same-driver/current-stint history is the only direct reference population in
1.0.0. Exact origin age, recorded +1 age transition, compound, R, released episode
and rainfall context must match, and reference outcomes must end <= origin.
No numerical age/time tolerance, exchangeability or cross-stint/driver borrowing
is silently authorized. Exact representation is not adequate precision.

Origin support is distinct from retrospective scenario conformity. A query's
realized target cannot establish its origin support. SUPPORTED permits later
validation/precision checks, whereas UNSUPPORTED/UNKNOWN require abstention.
Unknown support is not repaired by widening a prediction interval.

Task 3.5 compound-comparison support is preserved and cannot substitute for this
forecast contract. A future model-based transport proposal must identify its
scope, assumptions and validation and remain distinct from direct support.

## 7. Tyre evolution and dependence

An age association is a relationship between recorded TyreLife and duration in
a selected observed population. Physical degradation is a latent process;
the counterfactual extra stay-out lap is an intervention question. None follows
from a fitted age coefficient. Do not assume a linear age response.

Fuel burn, track evolution, persistent traffic, driver management, weather,
race phase, compound, car characteristics and strategic intent co-vary with age.
Several are unobserved. Stint termination also selects which old-age laps exist.
Source stint identifies a recorded group, not a proven physical tyre-set history.

Statistical structure and possible roles:

| Structure | Role and limitation |
| --- | --- |
| Session | Population boundary; one race cannot identify between-session variation |
| Driver/car | Repeated history; fixed conditioning or later pooling hypothesis; driver and car performance are not separately identified |
| Driver/source-stint | Joint grouping and sequential history; raw stint number alone is not a global group |
| Lap sequence / race time | Ordering, trend and serial dependence |
| SC/VSC episode / phase | Shared shocks across drivers; crossed context, support and stratification |
| Compound / source age | Observed context and support variables; not causal effects |

Before any independent-error assumption, examine out-of-sample residual and PIT
sequences within driver/stint, lag relationships, drift, changing dispersion,
and contemporaneous cross-driver dependence around weather/control changes.
AR structure requires repeatable lag dependence and suitable stationarity
assumptions; a state-space model requires evidence of evolving state and
identifiability; hierarchical time models require credible pooling and enough
groups. Failure to detect correlation in tiny groups is not evidence of IID.

## 8. Recovery and the empirical support boundary

| Policy | Eligible laps | Intermediate | Hard | Medium |
| --- | ---: | ---: | ---: | ---: |
| R0 | 547 | 511 | 18 | 18 |
| R1 | 500 | 480 | 10 | 10 |
| R2 | 453 | 449 | 2 | 2 |
| R3 | 413 | 413 | 0 | 0 |

Use separate r-specific targets, eligibility and evaluation panels. Recovery
uses witnesses completed before the candidate starts; the candidate cannot
qualify itself. Retain the existing consecutive-attainment/latching/episode
reset semantics, including unknown-state behavior.

Do not hide the above population changes behind an R covariate or average the
four outputs as if they were posterior draws. Compare full target populations
and, where useful, a clearly labeled common-origin intersection. A sensitivity
range is not a confidence interval. No R is established as physical recovery.

Task 3.5 Hard/Medium between-driver SUPPORTED counts are 29/15/3/0 for R0–R3;
UNKNOWN counts are 4/3/0/0. R2 consists of LEC46, TSU46 and LAW46. All
within-driver and within-driver/stint contrasts and Intermediate contrasts
are unsupported. All contracts are unweighted, precision UNKNOWN, ESS null.
These facts prohibit a general compound-performance conclusion and do not
establish future-lap predictive support.

## 9. Horizon and uncertainty

Validate h=1 first because it is the smallest future observational unit and
tests the information boundary before accumulating unvalidated transitions.
This is not evidence that next-lap forecasting is already possible. No arbitrary
three-lap or remaining-stint horizon is selected.

For h>1 define the joint vector of numbered-lap outcomes and the scenario on
every lap. A cumulative-time target needs their joint dependence; summing
marginal quantiles does not give a valid interval. Remaining-stint duration has
an endogenous stopping time and needs a separate stopping/action definition.
Uncertainty generally accumulates with horizon, but monotone interval width
must not be imposed as a universal fact across different scenarios.

The primary uncertainty target is the conditional distribution of a new target
lap, not a confidence interval for a mean. Distinguish finite-sample parameter
uncertainty, outcome variability, model specification, source measurement and
revision error, support uncertainty, and R-policy sensitivity. Unknown support
and unobserved availability are gates, not invented variance terms. Provide a
median and selected quantiles/intervals only from a validated distribution;
an expected value is optional and must identify its target explicitly.

## 10. Validation and calibration contract

Maintain an origin ledger including issued forecasts, abstentions, scenario
failures, unknown scenario membership and missing targets. Score only the
declared C_r population, but publish all denominators. Conditioning evaluation
on future scenario membership does not make it a forecast of that membership.
Do not discard inconvenient origins after observing their durations.

Use chronological rolling origins. Fit transformations, tune parameters and
select features using training history only. At each origin, freeze inputs
and the model. A final untouched temporal block tests the locked procedure;
split boundaries and minimum-history rules must be registered before examining
held-out outcomes. Do not use random row splits.

Distinct questions require distinct validation:

- Within-session prequential evaluation: new future laps of represented drivers.
- Stint holdout: transport to a new stint; purge target/feature overlap and obey
  chronology; no access to that stint's later laps.
- Driver holdout: transfer to an unseen driver, only if such borrowing is claimed;
  training observations still must precede each test origin.
- Race holdout: transfer to an unseen race; requires additional independent
  sessions, with development choices locked before the test race.
- Broader F1 validity: several genuinely held-out races spanning claimed regimes;
  one Australian race cannot demonstrate this.

For initial model-development acceptance require verified origin construction,
no future features, supported issued targets, a frozen baseline comparison,
temporal holdout scoring, R-specific denominators, calibration and dependence
diagnostics. This could establish only bounded within-session performance.
Practical tolerances and data sufficiency must be declared with a statistical
precision justification before acceptance testing, not invented after results.

Evaluate distributions using CRPS as a primary proper score when a full CDF is
provided; use pinball losses for quantile outputs. Report prediction-interval
coverage, width and interval scores, PIT calibration and PIT dependence, with
conditional diagnostics by R, phase, driver/stint and supported context where
sample sizes permit. Report raw counts for sparse panels instead of claiming
conditional calibration. Compare on matched origins and report issuance rates.

Coverage uncertainty and score differences require dependence-aware analysis
(time blocks and driver/stint/episode structure as justified). One shared race
does not become many independent races through resampling. IID binomial coverage
intervals and IID residual bootstrap are not the default. PIT uniformity alone
does not establish independence or useful sharpness.

## 11. Baseline and candidate families

Candidate baselines: last available qualifying same-stint duration, expanding
past-only same-stint median, or a local past-history summary with its window
selected inside training. Each must obey the same information, support and R
gates. Distributional baselines require past forecast-error evidence and an
explicit dependence/scale treatment; an arbitrary fixed error band is invalid.

Choose a baseline later using interpretability, deterministic reproduction,
availability, coverage of supported origins and honest temporal scores. Complex
models must improve the same declared target and evaluation origins, with
calibration and uncertainty considered alongside average error. No family wins
by sophistication or in-sample fit.

| Family | Problem / assumptions | Sprint 1 limitation addressed; new risk; required evidence |
| --- | --- | --- |
| Linear regression | Conditional mean with specified additive shape | Observed context adjustment; confounding, collinearity and misspecification; stable residual patterns and held-out adequacy |
| Robust regression | Sensitivity of location to large residuals; chosen loss | Measurement extremes; may suppress legitimate special regimes; source audit and sensitivity evidence |
| GAM | Smooth nonlinear associations | Age/time shape; sparse support and concurvity; adequate supported coverage and temporal gains |
| Mixed effects | Partial pooling across groups; exchangeability and random-effect structure | Repeated driver/stint data; few groups and driver/car confounding; justified groups and holdout calibration |
| Hierarchical Bayesian | Explicit pooling and parameter uncertainty under priors | Sparse groups; prior dominance and unidentifiable latent effects; prior predictive checks, sensitivity and calibration |
| AR / time-series errors | Conditional serial dependence | Sequential laps; unstable phase transitions; repeated out-of-sample lag evidence |
| State-space | Evolving latent state and observation process | Local race evolution; latent-state nonidentifiability and filtering leakage; identifiable dynamics and strictly forward validation |
| Quantile regression | Conditional quantiles | Nonconstant dispersion/asymmetric outcomes; crossing and weak tail support; quantile calibration and sufficient supported tails |

These are candidate statistical roles, not implementation instructions or a
ranking. None repairs lack of causal identification or empirical support.

## 12. Robustness requirements

Demonstrate sensitivity to missing-history patterns and informative loss of
target laps; preserve unknown-state reasons. Compare source-warning strata and
document measurement perturbations justified by actual timing precision.
Investigate outliers with provenance; do not remove special laps because they
are slow. Report R-specific populations and shared-origin comparisons.

Audit support restrictions under explicitly versioned alternative assumptions,
without silently weakening the accepted policy. Examine driver/stint influence,
small groups, compound imbalance, phase composition and SC selection. Compare
plausible model specifications on locked evaluation origins. Publish failures
and abstentions. A robust loss function alone does not demonstrate robustness.

## 13. Conceptual output contract

No serialization is implemented. Every future result needs:

| Group | Required conceptual fields |
| --- | --- |
| Identity | estimand_id/version, session_id, driver_number, origin_lap_number, target_lap_number, origin_time, horizon_laps |
| Scenario | scenario_definition/version, source_stint/compound assumption, completion/eligibility conditioning, action_interpretation=`observational_condition` |
| Information | information_mode, event-time cutoff, availability cutoff, revision provenance, data_freshness, required-input unknowns |
| Population | training period, driver/stint/episode scope, eligible counts, R policy, exclusion counts, transport assumptions |
| Support | support_contract/version, SUPPORTED/UNSUPPORTED/UNKNOWN, reasons, transition coverage, extrapolation flag |
| Prediction | status, median_s, optional mean_s, quantiles/CDF or distribution reference, interval levels and bounds, uncertainty interpretation |
| Validation | model/version, training snapshot hashes, feature-policy version, validation scope/reference, calibration limitations |
| Audit | source/policy versions, warnings, abstention reasons, creation time, provenance hashes |

For abstention, prediction values are null, never zero. An empty CDF or missing
interval must not be displayed as certainty. A scenario-conditional output must
not be labeled simply 'stay-out benefit'.

## 14. Abstention

Abstain for unknown as-of inputs, unidentified current stint, unresolved required
recovery state, unsupported/unknown transition support, unvalidated extrapolation,
or insufficient evidence for the requested precision/calibration scope. Model
failure also abstains with a separate reason. No arbitrary minimum lap count,
age tolerance, time window or confidence cutoff is authorized here.

Future numerical thresholds must be justified from development-only evidence,
declared target precision and held-out validation. Diagnostic descriptive counts
may still be reported without a predictive output. Do not hide an unsupported
prediction behind 'low confidence'.

## 15. Strategy boundary and prohibited claims

A validated scenario-conditional pace distribution could later inform one
component of a stay-out trajectory. Pit Now versus Stay Out additionally needs
pit-lane/service-time distributions, post-pit compound/age and warm-up trajectory,
traffic/rejoin effects, strategy-dependent regime/retirement probabilities,
joint future dependence, action/confounding identification, a comparison horizon,
objective/utility and human decision context. None is supplied by this task.

Current evidence must not support claims of causal compound superiority,
physical tyre degradation, driver ability, car performance, optimal pit lap,
SC/VSC probability, future race outcome, clean-air truth, or cross-race validity.
An associational forecast is not the effect of changing strategy.

## 16. Statistically important current limitations

The Australian data include 77 pit-context laps and 271 SC-context laps, six
deleted laps and 290 IsAccurate=False laps. They remain in the completed table.
All 69 quarantined records lack LapTime; six are source-generated. Seventeen
sector/boundary consistency warnings, five tyre-age anomalies (BEA40–44), and
60 stale-weather laps restrict interpretation. SC episodes are incomplete in
confirmed timing; VSC/red handling lacks real-session examples in this race.
These are accepted source findings, not new modelling exclusions.

The narrow R2 Hard/Medium support, absent R3 slicks and disjoint compound-driver
composition preclude a broad tyre-performance interpretation. More rows or a
hierarchical model cannot by themselves identify missing effects.

## 17. Methodological references

Primary methodological background, distinct from project-specific decisions:

- Hyndman and Athanasopoulos, [Time series cross-validation](https://otexts.com/fpp3/tscv.html):
  train on earlier observations and evaluate rolling forecast origins.
- Gneiting and Raftery (2007), [Strictly Proper Scoring Rules, Prediction, and Estimation](https://sites.stat.washington.edu/people/raftery/Research/PDF/Gneiting2007jasa.pdf):
  proper distributional scoring and calibration/sharpness principles.
- Hyndman and Athanasopoulos, [Prediction intervals](https://otexts.com/fpp3/prediction-intervals.html):
  future-observation uncertainty and assumptions behind interval constructions.

Consulted 2026-10-03. These references do not establish empirical F1 validity.

## 18. Closure decision

Both methodological blockers are resolved by the two explicit contracts linked
above. The 18 acceptance requirements are reviewed in reports/task4_closure_review.md.
The initial contract intentionally abstains outside exact observed transition
support. A nonempty useful forecast population is not claimed and is not manufactured.

Closure review: PASS, pending canonical application. Task 4 must remain INCOMPLETE
until the required documentation and evidence delivery is actually applied and
hash-verified. Successful application records Task 4 COMPLETE, Sprint 2 ACTIVE,
Task 5 NOT STARTED. Do not start Task 5 automatically.

The immediate action is controlled delivery application and receipt verification.
Any subsequent baseline design, including a proposal for model-based age transport,
requires a separate owner decision. No model or pace estimate is included here.