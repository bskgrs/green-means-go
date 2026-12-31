# Task 7 investigation protocol

Version: trend-shrinkage-research/1.0.0. Frozen before Task 7 numerical results.
Task 6's negative B2 result is accepted and unchanged. Parent information,
continuation, history, support and R contracts remain binding.

## Phase A

Define T_n = B2_n - B0_n, not the slope alone. An OLS origin fitted level
need not equal Y_n, so its level correction is part of T. Verify endpoints
B0 + 0*T = B0 and B0 + T = B2 with 1e-9 second arithmetic tolerance.
Define actual change d_n = Y_(n+1) - Y_n, equal to B0 error.
Report issued and paired distributions separately; signed/absolute T, mean,
median, IQR, extrema and sign counts. Exact zero is a separate category.
Use predeclared descriptive |T| bins [0,.25), [.25,.5), [.5,1), [1,2), [2,infinity)
seconds. These are readable scales, not model gates or validated reliability
thresholds. Do not use d/T near zero or select bins from outcomes.

Direction agreement compares nonzero T and d; report both-zero, T-zero-only
and d-zero-only separately. Investigate T, recent differences, second differences,
history N, LOO slope change, scale and origin release distance against d.
Describe groups and correlation without IID significance or causal attribution.

Prior error at n means a previously issued forecast of n, whose confirmed
target ends <= origin time n. For continuation learning require that previous
transition is already evaluable under the same R, same driver/stint/episode/rain,
inside current compatible suffix. Do not use the current n+1 target or future
scenario label. This is final-snapshot pseudo availability, not live feed validity.
Reproduce Task 6 adjacent-error series; report within-sequence, leave-one-sequence-
out, magnitude-stratified and clean-witness-position-stratified correlations.
Stratification is descriptive, not causal control or a fitted correction.

## Phase B (only after written Phase A gate)

Oracle is RETROSPECTIVE ORACLE / NOT FORECAST-VALID / NOT DEPLOYABLE.
Use [0,1] because the scientific action is convex shrinkage toward B0: it retains
the direction and does not amplify T. Negative lambda reverses direction and
lambda>1 amplifies an already unstable adjustment; neither is justified here.
This is a design restriction, not a claim that the population optimum lies there.

MAE is convex piecewise-linear in lambda. Evaluate endpoints and all interior
breakpoints d/T; the smallest minimizer breaks ties. Zero-T rows contribute
constant loss. If all T=0, lambda is unidentified. For squared error, clamp
sum(T*d)/sum(T*T) to [0,1], unless denominator zero. Also publish the complete
0,.05,...,1 curve; 0.05 is display resolution, not optimization precision.
Report R, driver/stint and uninterrupted-sequence optima without choosing a
global winner. Oracle improvement is an upper bound for this constant-lambda
family on its own data, not for every conceivable adaptive model.

## Phase C candidate design, subject to learnability gate

Only S1 is eligible for later implementation. At each origin, re-estimate a
single lambda by the MAE rule above on prior **issued B0/B2** transitions that
have become evaluable within the current compatible suffix H_n. Same driver,
current source stint, episode, rainfall and exact R; no session/other-stint pool.
Each historical B2 must itself have been constructed from history available at
its own origin. No revised full-stint refit masquerading as a historical forecast.

No arbitrary minimum reliability N. At least one nonzero T mathematically
identifies a constrained loss problem but does not establish precision or stable
learnability. Record flat minimizer intervals and boundary solutions. Cold start
(no usable pair/all T zero) may explicitly use lambda=0, COLD_START_B0, never
claim learned shrinkage. If B0 exists but B2 does not, record B0_NO_TREND, T=null,
lambda=0; do not impute T=0. Unknown required origin state abstains.

Freeze this candidate before oracle scores so oracle cannot supply its lambda,
history length, loss or tuning threshold. A written Phase C decision determines
whether evidence justifies evaluating this candidate at all. No S2/S3 is authorized.

## Phase D if justified

Construct origin-only inputs, B0/B2, permissible prior frozen forecasts and their
already revealed targets; estimate lambda; freeze the complete payload; then
reveal n+1 for evaluation. Oracle artifacts are never an input/dependency.
Primary mean paired Delta_S = abs(e_S)-abs(e_B0), fixed now. Report median Delta,
IQR, MAE, median AE, RMSE, signed mean and maximum AE on identical keys.
Separate full B0-available and B2-common cohorts, learned versus cold-start rows.
No random splits, hyperparameter searches or best-R selection. No intervals/CI
without a new defensible uncertainty design; shared single-race dependence remains.
Every issued point is SHADOW/model-based, direct support false, age extrapolation,
live_validated false. Unknown support stays null on abstentions.

Test full payload prefix invariance, target/future mutation, ordering, past
positive control, oracle-unavailable execution, lambda provenance and deterministic
rebuild. If no Phase D, clearly distinguish diagnostic tests from forecast tests
and do not claim unimplemented forecast checks passed. A justified negative
gate may close the scientific task; canonical delivery still gates official closure.
