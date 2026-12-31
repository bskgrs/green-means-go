# Task 5 — Experimental baseline policy

Policy: `baseline-point-experiment/1.0.0`. Date: 2026-10-04.
Design is frozen before numerical evaluation. Implementation gate initially
PENDING metadata feasibility; any later gate decision is recorded in the report.

## Scope and unchanged contracts

Retain Task 4's h=1, actual numbered n+1, same-session/current-stint conditional
distribution F_r^P, origin at recorded completion of n, and retrospective Q_r/C_r
selection. This initial experiment assesses **point functionals/benchmarks** of
that target, not a full predictive distribution or an actionable strategy result.
Its natural point target is conditional median/location; B0 is a persistence
benchmark, not a proven conditional mean or median estimator in this race.

`forecast-transition-support/1.0.0` stays unchanged: direct support is zero.
The strict-support forecast path still abstains. A separate experimental point
path may be evaluated under explicit Level-0 model assumptions; its outputs
are `MODEL_BASED_EXPERIMENT`, never SUPPORTED. This is an explicitly named
experimental transport assumption, not a relabeling of empirical support.
UNKNOWN required origin state blocks even this path. Point availability is not
permission to emit a probability distribution. If a consumer requires predictive
uncertainty, the result is INSUFFICIENT EVIDENCE even when a point exists.

## As-of origin and history H_n

Use the frozen Task 4 ledger to define the retrospective origin cohort Q_r and
origin context. This does not implement live recovery replay. Only whitelisted
origin fields enter the feature adapter: session/driver/n, time, R, Q_r cohort
membership, recorded stint/compound/age, origin episode, as-of rainfall/weather
timestamp/status, origin track state, and origin-only direct-support metadata.
Do not pass the query row's target metadata or realized scenario to the predictor.

Lap values are read from the confirmed table only when their end <= origin time
and lap number <= n. Start H_n with origin n itself, if required state is known,
weather fresh under Task 4, current track clear and source LapTime positive.
Then walk n-1,n-2,... backwards. Add predecessor j only if:

- it is confirmed and selected under the same R;
- j -> j+1 is an already completed Task 4 scenario-conforming transition;
- its target end <= current origin time;
- session/driver/recorded stint/compound/episode/rainfall match the query;
- its source LapTime and age are known, and source age increases by one across
  each admitted link.

Stop at the first failed, unknown, missing or nonadjacent link. Do not skip gaps,
cross a regime break and later rejoin an older matching rainfall class. H_n is
the maximal contiguous compatible suffix, not an arbitrary fixed-lap window.
The current origin outcome Y_n is past information at this forecast origin.
Historical scenario labels may be used only once their target has completed.
Final source corrections/eligibility remain the declared retrospective selection
limitation. Full snapshot hashes are provenance, not predictor inputs.

## Baseline ladder and mathematical requirements

| Candidate | Definition | Required history | Decision before feasibility |
| --- | --- | --- | --- |
| B0 | Point = Y_n | One admitted origin observation | Candidate for implementation |
| B1 | Point = median of H_n; even count uses midpoint of the two central values | At least one admitted observation | Candidate for implementation |
| B2 | Proposed local linear age trend on H_n | At least two distinct ages and full-rank intercept/age design | Feasibility metadata only; do not fit |
| B3 | Proposed distribution from earlier genuinely prequential errors in the same uninterrupted context | Prior evaluable errors plus a justified residual-transport/scale contract | Deferred; no interval or distribution implementation |

No 'five laps' or other reliability threshold is invented. Two age points can
identify a line but leave zero residual degrees of freedom; they do not establish
a trustworthy slope or interval. A one-value B1 equals B0 by definition, not a
fallback. No fallback is implemented; requested and used methods remain explicit.

B0 transports the latest duration to the next recorded age under a local
persistence hypothesis. B1 assumes the current compatible suffix provides a
useful stable location benchmark across its recorded ages. These are falsifiable
baseline assumptions, not supported facts about tyre dynamics. They justify an
exploratory benchmark experiment, not deployment or calibrated confidence.
Long suffixes can blur drift; rainfall/phase agreement does not remove fuel,
traffic, management, track evolution, car and intent confounding.

B2's linearity and window shape have not been justified by diagnostics. A
nonlinear trend introduces more unsupported choices. B0/B1 make no explicit age
slope, but they still extrapolate to a higher-age target; record that fact.

## Borrowing ladder

| Level | Evidence | Required assumptions / risk | Initial decision |
| --- | --- | --- | --- |
| 0 | Same driver/stint, compatible completed past only | Local persistence or stable location across ages; serial/shared-endpoint dependence and unobserved drift | Allow only B0/B1 experimental point path after gate |
| 1 | Same driver, earlier stint | Transport over changed fuel, phase, tyre set and conditions | Not allowed |
| 2 | Other driver, same compound/context | Driver/car transport and joint support; shared race shocks and confounding | Not allowed |
| 3 | Broader session | Strong population/phase exchangeability, composition and survival selection | Not allowed |

No hierarchy or pooling is authorized to enlarge N. Level 0 is still model-based
age transport. Strict direct empirical support does not become true.

## Forecast and target availability

Keep every completed origin and each R, including Q_r=false rows with an explicit
outside-cohort reason. Report Q_r denominators separately. Required unknown
origin age/stint/compound/episode/rainfall/time/track, stale weather, unavailable
Y_n or missing allowed history produces point abstention. B2 additionally needs
rank identification but is never actually issued in this version.

Freeze the point record before a separate evaluator reads actual n+1. Preserve
CONFIRMED/QUARANTINED/ABSENT/AMBIGUOUS target status and scenario status separately.
A confirmed target outside C_r is observed but not evaluable for this estimand.
Use four availability cells (point available/unavailable x target observed/not
observed), plus an independent scenario-evaluable flag. No missing duration fill.

## Rolling-origin evaluation and metrics

Process recorded origin times chronologically with a stable session/driver/lap/R
tie-break. No random splitting. No tuning on future outcomes, no fitted full-stint
normalization. Each prediction is frozen; the later label is revealed separately.
This is a within-session prequential benchmark after prior methodological work
on the same race, **not an untouched confirmatory test set**. No superiority or
cross-race acceptance follows. A new locked holdout is required for those claims.

For issued points with a confirmed scenario-compatible n+1, define error as
target minus point. Report count, MAE, median absolute error and RMSE in seconds.
MAE is the primary location summary, median absolute error is descriptive and
can conceal tails, and RMSE exposes large errors. Also retain maximum absolute
error and signed mean error for audit. Do not drop outliers to improve metrics.
Use the same evaluable origins for paired B0/B1 comparison and show per-driver,
stint, compound and R populations. No IID significance or standard-error claim.

## Uncertainty and calibration

All interval bounds/levels and distribution parameters are null in 1.0.0;
`uncertainty_status=UNAVAILABLE_NOT_ESTIMATED`. A point benchmark is not a
degenerate predictive distribution. No 95% or coverage claim is permitted.

The simplest next uncertainty candidate is an empirical distribution of strictly
past prequential errors for the same baseline and context. It would assume error
transport across ages and stable scale, in addition to the point assumptions.
One observed error gives a degenerate empirical distribution and no reliability
proof. Robust residual scale alone does not identify tails. These choices require
separate diagnostics and acceptance; this task does not fabricate a cutoff.

If subsequently implemented, evaluate empirical coverage, width and interval
score, levels fixed before outcomes; handle dependence and sparse groups, and
report availability denominators. PIT may be deferred for point-only outputs.

## Output and provenance

The frozen point record contains identity, origin/target lap, origin time,
horizon=1, R, estimand/policy versions, baseline requested/used, point/null,
interval nulls, history keys/count/range, origin age, **scenario** target age
origin+1 (never actual target age), direct-support status and direct_support=false,
borrow scope/assumption, extrapolation status, source-row pointers, maximum
admitted time, origin weather timestamp, abstention reasons and uncertainty status.

All B0/B1 issued queries with target scenario age above used history maximum are
`EXTRAPOLATED_AGE`; they are not interpolation simply because no age coefficient
was fitted. A missing age is UNKNOWN and abstains. Evidence provenance separates
same_stint_history from other_stint/other_driver/session_history, which remain
empty. `baseline_used` is null on abstention; no silent B2->B1 substitution.

Evaluation records alone add target status/value, C_r, error and evaluability.
Input hashes/run provenance are outside the predictive feature payload. Support,
forecast availability, target observability, evaluability and uncertainty are
distinct fields. R policies are never pooled.

## Leakage, sanity and determinism obligations

Tests must mutate/remove/append query-target and future values (LapTime, sectors,
pit, weather, recovery, eligibility, support) and verify unchanged frozen point
payloads at earlier origins. Removing future rows should **not** change an earlier
forecast; the opposite wording in a suggested diagnostic would indicate leakage.
Changing admitted Y_n should change B0, demonstrating that the invariant check is
not merely comparing constants. Reordering input rows must preserve results.
Test missing history/age, regime breaks, gap stopping, exact timestamp equality,
future-ended historical links, even median, no fallback and metric arithmetic.

No oracle or shuffled-time model becomes production evidence. Predictions must
not be evaluated using their own values as labels. Repeat the whole frozen run
and compare content hashes; no randomness is required. Mutation tests establish
causal separation in the code, not live arrival/revision validity.
