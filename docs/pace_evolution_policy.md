# Task 6 — Local pace evolution policy

Policy: `local-pace-trend/1.0.0`. Specification frozen before B2 target scoring,
2026-10-04. Parent estimand, pseudo-time information, R-specific scenario and
direct empirical support contracts are unchanged. The experiment is a same-
session h=1 point experiment, not causal or live-validated forecasting.

## Question and gates

Does a local linear trend in the accepted current-stint past add predictive
information beyond last-lap persistence on identical evaluable origins?
Phase A describes histories, B0/B1 errors and historical-only linear-fit diagnostics.
Historical diagnostic slopes/residuals are not issued forecasts and are never
scored against the future target in Phase A. Phase B may issue B2 only after a
written gate decision. No adaptive choice of method or history is permitted.

## History and coordinate

Reuse the unchanged Task 5 Get-Origin/Get-History functions and exact maximal
compatible contiguous suffix H_n. Do not select windows, discard unusual times,
pool R, cross drivers/stints, or add covariates. Final corrected source values
and retrospective cohort selection retain their previously documented limitations.

Age is a recorded ordered coordinate, not physical wear. Audit Age_j - Lap_j
within each history. If constant, age and numbered lap are perfectly aliased
with an intercept: their separate effects are not identifiable. In that case
using lap instead of age gives the same linear prediction after recentering.
Do not fit both. The coefficient is combined local temporal pace evolution,
which can include fuel, track, traffic, management, weather and strategic intent.

## Candidate B2

Use deterministic ordinary least squares with an intercept on H_n:

`beta = sum((age_j - mean_age) * (Y_j - mean_Y)) / sum((age_j - mean_age)^2)`

`location_at_origin = mean_Y + beta * (age_origin - mean_age)`

`point_(n+1) = location_at_origin + beta`

Center the coordinate for arithmetic. Store centered location at the origin,
mean age, Sxx and `local_pace_slope_seconds_per_age_unit`. An age-zero intercept
is optional audit metadata, not physically meaningful. The target coordinate
is the **scenario** age age_origin+1, never the realized target age.

At least two observations and positive Sxx are mathematical requirements. All
required source values must be finite and history geometry valid (unique,
contiguous numbered laps, strictly ordered completed times, age increments +1).
Missing required origin state, no age variation or invalid geometry abstains.
No automatic B0 fallback. Two-point fits have residual df=0 and must be flagged;
zero fitted residual is not certainty. No minimum reliability N is invented.
Known fragile fits remain visible for the experiment, not silently filtered.

## Diagnostic obligations

For each R/history retain length, distinct age count, age/lap/time span, breaks,
age-minus-lap offsets, first/second differences, fitted residuals, SSE and df.
For n>=3 calculate leave-one-history-point-out slope range/deviation; n=2 leave-
one-out slope is undefined. Record largest residual and endpoint leverage.
Compare the slope with median first difference as a descriptive robustness
contrast; do not replace the estimator based on that comparison.
Compare full-history slope with the slope before the newest observation when
identifiable. These are overlapping diagnostic fits, not independent replicates.

B0/B1 diagnostics use accepted historical evaluation artifacts: error by exact
history length, age, driver/stint, compound, R and released SC episode; paired
previous-change versus B0 error and B1-minus-B0 location gaps. A release-distance
field must state its clock: origin completion minus known release time. A clean-
witness count at origin-lap start is not physical recovery duration.

Describe residual serial relationships only for ordered within-history or
adjacent scored same-driver/stint/episode origins. Tiny-history ACFs, correlations
of fitted residuals and pooled lag correlations are diagnostics, not IID tests.
Never bridge an unobserved/unevaluable origin in an error-lag pair.

## Primary comparison fixed before scoring

On the identical B0/B2 issued, observed, C_r-compatible origins define
`Delta_i = abs(error_B2_i) - abs(error_B0_i)`.
The **mean paired Delta** is primary: it equals the difference in MAE on the
declared lap-weighted population and measures average absolute-error change in
seconds. It is tail-sensitive; report median Delta, IQR/range, improvement/tie/
worsening counts, and maximum loss as mandatory complements. Do not change the
primary to whichever favors B2. No post-hoc practical-significance threshold.

Secondary metrics are paired-population MAE, median AE, RMSE, signed mean error
and maximum AE. Preserve full Task 5 B0 results separately. R populations must
not be compared as though stricter recovery caused better performance.

Report all driver/stint and uninterrupted-sequence summaries, including small
groups with counts, and driver-level direction counts. These are dependence-
aware descriptive summaries, not independent sampling units by declaration.
Assess whether row-weighted gains concentrate in a few sequences. One race and
shared episode/weather shocks do not justify a default driver/stint bootstrap.
No IID t-test, automatic bootstrap, p-value or CI is authorized in 1.0.0.
Any uncertainty about population-level incremental value remains explicit.

## Forecast metadata, uncertainty and interpretation

Reuse Task 5 identity, history, source/time provenance, availability and evaluator
separation. Add slope, origin-centered location, centering age, Sxx, residual df,
geometry flags, and interpretation=`combined_local_temporal_pace_evolution`.
Every issued B2 remains MODEL_BASED_EXPERIMENT / EXTRAPOLATED_AGE with direct
support false. Strict empirical support remains zero and its path abstains.
No weather/compound/driver coefficients, random effects or session trend.

Predictive intervals remain unavailable unless a separate accepted design can
justify residual scale, dependence, tails and extrapolation uncertainty. A
formula using 1.96 times a fitted scale is not authorized. Point-fit residual
scale, especially df=0, cannot establish new-observation coverage.

## Validation and conclusions

After a Phase A gate, freeze B2 at each chronological origin, then reveal target.
Test prefix invariance of forecasts AND parameters/history/metadata, target and
later-future mutation, legitimate-past perturbation, input ordering, age/lap
aliasing, geometry/abstention, hand-calculated fit and metric examples. Use no
unnecessary randomness. Rebuild and verify hashes; preserve all prior evidence.

This is an exploratory prequential analysis of an already studied Australian
race, not an untouched confirmatory holdout. Report YES/NO/INCONCLUSIVE for
credible incremental predictive value separately from the sign of the observed
mean Delta. Consistent descriptive gains alone do not establish cross-race
validity; heterogeneous or fragile findings must not be hidden.

Task 6 does not require B2 to win. Any next complexity must address an observed
failure mode and needs a separate decision. Do not start Task 7.
