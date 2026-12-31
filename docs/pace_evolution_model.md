# Task 6 — Local pace evolution experiment

Green Means Go — A Robust Statistical Decision Support System for Formula 1 Race Strategy

Date: 2026-10-04. Policy: [local-pace-trend/1.0.0](pace_evolution_policy.md).
Statistical review PASS for the bounded experiment; canonical closure requires
verified delivery. Sprint 2 remains ACTIVE. Task 7 is not started.

## Question, target and implementation boundary

Does local temporal pace evolution estimated from permitted current-stint history
add predictive value beyond last-lap B0? The answer in this saved Australian
experiment is **NO: no demonstrated incremental predictive value**. This is a
negative result about this specification and population, not proof that every
trend method fails or that the population effect is statistically different from zero.

The target is final confirmed source LapTime of actual numbered lap n+1, h=1,
conditional on the unchanged Task 4 continuation scenario. Origin is recorded
completion of n. Q_r remains retrospective selection; admitted historical values
are final-snapshot, zero-delay proxies. No causal or live validity is claimed.

Phase A ran historical diagnostics first and issued no B2 target forecasts.
The [written gate](../reports/task6_pace_evolution/implementation_gate.md) then
authorized a deterministic OLS benchmark. B2 is implemented only in the existing
PowerShell research-evidence pattern, reusing the unchanged Task 5 origin/history
functions. The production Python package and all Sprint 1/Task 4/Task 5 policies
and evidence remain unchanged. Python was not executed.

## Specification and interpretation

Fit an intercept and recorded age slope on the maximal compatible contiguous
same-driver/current-stint suffix H_n. Use centered age and durations for arithmetic:

`beta = sum((age - mean_age)*(Y - mean_Y)) / sum((age - mean_age)^2)`

`location_at_origin = mean_Y + beta*(age_origin - mean_age)`

`forecast = location_at_origin + beta`

All identified histories have constant age-minus-numbered-lap. Replacing age with
lap and shifting the intercept gives the same forecast; separate age and lap
effects are unidentified. No joint fit of those coordinates is allowed.
`local_pace_slope_seconds_per_age_unit` means **combined local temporal pace
evolution**. Fuel, weather, traffic, track, management and tyre processes are not
separately observed or identified. It is not physical tyre degradation.

At least two finite durations at distinct ages and valid ordered, unique,
contiguous lap/+1-age geometry are required. Required origin state must be known.
Unknown origin, insufficient history, constant age or invalid geometry produces
an explicit null B2 abstention; no B0 fallback. Two-point fits remain visible with
residual df=0. There is no arbitrary reliability threshold or post-hoc window.

Every issued B2 is MODEL_BASED_EXPERIMENT / EXTRAPOLATED_AGE, with direct_support
false. Estimating a slope does not create an exact-age empirical witness. Strict
support still abstains. Cross-driver, cross-stint and session pooling remain closed.
Interval fields stay null; requests requiring uncertainty remain insufficient evidence.

## Paired evaluation and statistical unit

The primary quantity, fixed before B2 scoring, is mean paired absolute-error change:
`Delta = abs(actual - B2) - abs(actual - B0)`.
Negative favors B2. Its mean is the change in lap-weighted MAE on the identical
scoring keys; heavy-tail sensitivity is disclosed with median, IQR, range and
improvement/worsening counts. Secondary metrics are MAE, median AE, RMSE, signed
mean error and maximum AE. No metric was selected after inspecting B2 results.

Keep full Task 5 B0 results separate. Availability, target observability and
scenario membership are separate gates. A missing target is not skipped, and
a missing value is not zero. All 3,432 origin/R rows remain in forecast/evaluation
artifacts, including out-of-cohort rows and abstentions.

| R | Eligible | B2 issued | B2 abstained | Paired N | B0 MAE | B2 MAE | Mean Delta |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| R0 | 547 | 390 | 157 | 291 | 0.607907 | 1.061897 | +0.453990 |
| R1 | 500 | 344 | 156 | 261 | 0.523176 | 0.702850 | +0.179674 |
| R2 | 453 | 314 | 139 | 231 | 0.509147 | 0.632206 | +0.123058 |
| R3 | 413 | 284 | 129 | 201 | 0.484821 | 0.636047 | +0.151226 |

R policies select different, overlapping populations. These results do not say
that stricter recovery causes better forecasts. All paired populations here are
Intermediate-only, including R0. Fifteen R0 slick B2 points are issued but have
no evaluable continuation target; no slick prediction-performance claim follows.

## Dependence, uncertainty and next complexity

Each R has 17 drivers, 31 joint driver/source-stint groups and 65 uninterrupted
scored sequences. Sequence lengths are only 1–7. Driver/stints share weather,
race phase and control shocks, so they are not independent races. We report all
group and sequence summaries without an IID t-test or automatic cluster/block
bootstrap. No calibrated performance-difference CI or effective N is asserted.

Successive B2 forecast errors have descriptive lag correlations
0.657/0.361/0.255/0.214 from 226/196/166/136 adjacent pairs. No gaps are bridged.
These are pooled within-group adjacent pairs, not a fitted AR model or a test
of a universal autocorrelation parameter. Fitted historical residuals are
separately recorded and must not be confused with out-of-sample forecast errors.

Changing residual scale, short histories, influential endpoints and age
extrapolation do not support a normal ±1.96*s predictive interval. No intervals,
coverage, PIT or probabilistic calibration are produced. Scale differences may
reflect shape misspecification and selection as well as heteroskedastic noise;
the current design does not separate those mechanisms.

Observed failure: short-history slope changes are extrapolated too strongly,
and older declining segments can remain influential after the pace flattens or
reverses. A future, separately authorized design could assess trend damping
toward B0 against this observed overshoot, with its shrinkage rule chosen inside
past-only development data and validated on an untouched session. This is a
design recommendation, not a new implementation or an endorsement of a family.
No evidence presently requires a GAM, hierarchy, random effects or cross-driver pool.

## Files and reproducibility

- `reports/task6_pace_evolution/diagnostic_core.ps1`: historical shape/geometry.
- `reports/task6_pace_evolution/trend_core.ps1`: experimental B2 and paired summaries.
- `scripts/diagnose_task6.ps1`: Phase A with existing B0/B1 outcomes only.
- `scripts/validate_task6.ps1`: frozen-before-reveal B2 experiment.
- `tests/test_task6.ps1`: focused and real-data invariance checks.
- `reports/task6_pace_evolution/independent_review.ps1`: separate decimal normal equations.
- `reports/task6_pace_evolution/summarize_review.ps1`: descriptive review tables.
- `outputs/runs/task6_20261004/`: phase_a, phase_a_rebuilt, original and rebuilt.
- [Final validation](../reports/task6_validation.md): full findings and acceptance.

Scripts refuse to overwrite run/test evidence. Supply a **new** output path:

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\scripts\diagnose_task6.ps1 -OutputDirectory C:\path\to\new-phase-a
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\scripts\validate_task6.ps1 -OutputDirectory C:\path\to\new-b2-run
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\tests\test_task6.ps1 -ReportPath C:\path\to\new-tests.json
```

## Methodological references

[FPP3 rolling-origin evaluation](https://otexts.com/fpp3/tscv.html) distinguishes
past-only forecast evaluation from residual fit. [NIST residual variation diagnostics](https://www.itl.nist.gov/div898/handbook/pmd/section4/pmd442.htm)
explains why residual variation and functional-form adequacy must be assessed
together. Accessed 2026-10-04. Project-specific support, abstention and scope rules
come from the versioned local contracts; these references do not validate F1 forecasts.
