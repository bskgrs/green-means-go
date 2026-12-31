# Task 7 — Adaptive pace forecasting and trend shrinkage

Review date: 2026-10-05. Experiment: task7_20261004, saved 2025 Australian GP
Race (2025-01-R, FastF1 3.8.3). Parent observation, information-time, continuation,
R and direct-support contracts are unchanged. Task 6's accepted conclusion
remains NO incremental predictive value for B2.

**Conclusion B: ORACLE SHRINKAGE VALUE ONLY.** There is retrospective constant-
lambda potential, mainly in R0/R1. The prespecified past-only Level-0 S1 learner
does not improve B0 in any R. This is failure of this learner to demonstrate
learnability, not proof that every adaptive rule is impossible. B0 remains the
preferred tested reference. Review PASS; formal closure follows verified application.

At completion of n, can unstable local pace evolution be carried forward safely
by partially shrinking it toward last-lap persistence? Define
`T_n = B2_prediction_n - B0_prediction_n` and
`S_n = B0_prediction_n + lambda_n*T_n`.
T includes both the fitted-origin level correction and the local slope. Shrinking
the slope alone would not nest the canonical B2. Lambda=0 and1 reproduce B0/B2
within1e-9 s for all 1,332 issued B2 points, including 984 paired observations.
The slope and T are observational combined local temporal evolution, not physical
tyre degradation. The exact rules are in [the policy](trend_shrinkage_policy.md).

The phase sequence was: frozen protocol; Phase A direction/magnitude/error
diagnostics; written Phase A gate; separate oracle analysis; written Phase C
gate; S1 shadow prequential experiment. The specification of the S1 candidate
and mean paired absolute-error difference preceded oracle results. No oracle
optimum supplies the forecast lambda or a history/window threshold.

Oracle uses [0,1] as a convex-shrinkage design restriction: it keeps the adjustment
direction and limits amplification. Negative values reverse the direction;
values above1 amplify it. Neither action is justified here. This restriction
does not identify the unrestricted population optimum. Exact MAE optimization
evaluates endpoints and interior d/T breakpoints; squared error uses constrained
sum(T*d)/sum(T*T). A 0.05-spaced full curve is retained for display, not tuning.
Oracle outputs are RETROSPECTIVE ORACLE / NOT FORECAST-VALID / NOT DEPLOYABLE.

S1 fits one lambda from already revealed prior issued B0/B2 pairs inside the
current compatible suffix. Each historical B2 uses its own origin cutoff.
Learning stays in the same driver, current source stint, R, episode and rainfall
regime. A pair's target must end at or before the current origin, and its
continuation membership must already be evaluable. Current n+1 never trains
lambda. Compatible breaks reset history. No pooling or reliability predictor
is added; S2/S3 were not implemented.

Mathematical identification needs one nonzero historical T, but this is not a
precision threshold. Available training histories contain only0–7 pairs. With
no usable pairs, COLD_START_B0 explicitly records lambda0. If B0 exists but B2
does not, B0_NO_TREND records T=null and lambda0; it does not fabricate T=0.
Unknown required origin state abstains. MAE minimizer ties select the smallest
lambda; the entire flat-minimizer interval is recorded, with1e-12 s loss tolerance.
This is continuous shrinkage, with boundary solutions also possible; it is not
a separately trained hard model-selection rule.

The previous forecast error of n is available at origin n under the inherited
zero-delay final-value proxy if that forecast was issued and its target is now
confirmed. Equality at origin completion is allowed. Previous errors are
diagnostic only in S1; no AR correction is fitted. Their availability does not
prove stable predictive use or live arrival parity.

All origin/R entries remain visible. Forecast payloads freeze before target
reveal; target/scenario/error fields are in a separate evaluator. Primary
`mean(abs(e_S)-abs(e_B0))` is fixed, lap-weighted and calculated on identical
keys. Full B0-available, B2-common and learned-only cohorts are reported separately.
Every issued S1 is shadow/model-based age extrapolation with direct_support=false,
Level 0 and live_validated=false. Intervals remain unavailable.

| R | Full paired N | B0 MAE | S1 MAE | Mean paired Delta |
| --- | ---: | ---: | ---: | ---: |
| R0 | 390 | 0.829805 | 0.862670 | +0.032865 |
| R1 | 344 | 0.583416 | 0.595367 | +0.011951 |
| R2 | 314 | 0.510646 | 0.522764 | +0.012118 |
| R3 | 284 | 0.497912 | 0.514018 | +0.016106 |

On the B2-common cohorts (N291/261/231/201), mean Delta is
+0.044045/+0.015752/+0.016472/+0.022757. Learned-only means are
+0.056713/+0.020976/+0.022921/+0.033634 (N226/196/166/136).
Cold-start and no-trend defaults therefore do not hide a successful learned subset.

R0 full scoring includes375 Intermediate,8 Hard,7 Medium; the slick cases use
the B0_NO_TREND default. All adaptive B2-common and learned-only scoring is
Intermediate-only. R1–R3 full scoring is also Intermediate-only. No general slick
or compound-performance conclusion follows. R populations differ and overlap.

The oracle's R0/R1 MAE gains do not persist under S1; R2/R3 oracle MAE gains are
already tiny. Local lambda estimates often hit0 or1 because training samples are
short. Shared race shocks and short sequences limit inference. Pooled adjacent
error correlations are not stable within-sequence AR parameters; the review
reports within-sequence, leave-one-sequence-out and magnitude/recovery strata.
No IID tests, random split, bootstrap CI or effective-N claim is supplied.

See [final validation](../reports/task7_validation.md) for complete evidence,
distribution tables, secondary metrics, heterogeneity, limitations and status.
Code follows the accepted PowerShell research pattern under reports/task7_shrinkage,
scripts and tests. The production Python package is unchanged; Python was not run.
Oracle and rolling-origin outputs have separate directories. Rebuild from a
code package containing no Task 7 oracle artifacts matches all six rolling outputs.

The next recommended statistical work, requiring a separate task authorization,
is a locked multi-race prequential validation design for B0 and this S1 rule.
The current single-race oracle/learner gap and unstable R/sequence results require
fresh independent sessions before adding another tuned rule. Preserve Level 0
within each session; this recommendation does not enable pooling. Task 8 not started.

