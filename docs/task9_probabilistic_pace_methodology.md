# Task 9 — Probabilistic pace estimation methodology

Design version: `probabilistic-pace-methodology/0.1.0`.
Prepared 2026-10-11 under explicit owner methodology authorization.
Status: METHODOLOGY DRAFT FOR OWNER REVIEW. Implementation gate: EVIDENCE REQUIRED.
No estimator, fitting, calibration, quantile forecast or new execution is supplied.
Task 8 remains CLOSED VERIFIED. Sprint 2 ACTIVE under its original probabilistic
pace objective (owner selected Option B); this is not Sprint 2 closure.

## 1. Fixed target and parent contracts

Target: F_r(y | I_t^P, Q_r=1, C_r=1) = P(Y_(d,n+1) <= y | I_t^P, Q_r=1, C_r=1).
Y is positive confirmed source LapTime for actual numbered n+1, not the next
available observation. Origin n is a confirmed completed driver lap ending at t.
The target is a new outcome distribution, not uncertainty around an estimated mean.
Missing, quarantined or ambiguous targets never receive substituted durations.

Preserve information-time/pseudo-realtime/1.0.0, forecast-transition-support/1.0.0,
baseline-point-experiment/1.0.0, recovery-sensitivity/1.0.0 and the frozen Q_r/C_r.
R0-R3 remain separate, with 0/1/2/3 prior clean witness laps respectively.
Eligibility labels are retrospective selection metadata. C_r is a future outcome
condition; its current-query realization is unavailable as a predictor.
This is observational, final-snapshot pseudo-real-time, h=1, same-stint conditional
forecasting. It is neither live validated, unconditional next-lap prediction,
physical tyre degradation nor the causal effect of a strategy action.

## 2. Owner-approved initial choices

- Fixed quantiles: tau = 0.10, 0.50, 0.90; equal weights in the proposed score.
- Frozen B0 is a location anchor; the probabilistic median is not forced to B0.
- Initial residual borrowing is Level 0 only.
- Strict support remains unchanged; experimental transport is explicitly separate.
- Task 9 ends at methodology acceptance and a feasibility/implementation gate.
- Fresh validation data and quantitative precision criteria require separate approval.

These are design choices, not empirical conclusions. The central 80% interval
is derived from q_0.10 and q_0.90 only when both are available. It is nominal,
not demonstrated 80% coverage. Three quantiles do not specify a full CDF, tails,
density or PIT. No interpolation between probability levels is authorized.

## 3. Exact residual identity and time rules

Historical residual key: (session_id, driver_number, origin_lap=j,
target_lap=j+1, R, model=B0, model_policy_version, source_run_id).
Join issuance and scoring by these identities; require exactly one of each.
The original frozen B0 forecast must have been issued from its own permitted
prefix. Define e_j = target_source_LapTime_(j+1) - frozen_B0_forecast_j.
Never use fitted full-stint residuals, S1 training counts, MAE, absolute errors,
revised historical fits or oracle quantities in place of signed B0 residuals.

For query origin n ending at t, require j < n, j+1 <= n and target_end_(j+1) <= t.
Equality is allowed under the inherited zero-delay convention and is recorded
separately from strictly-before. All historical forecast inputs/events must have
been permitted at their own historical origin. Historical target labels become
usable only after completion. Current n+1 and later outcomes are forbidden.
Final-source correction and retrospective historical selection biases persist;
event-time truncation is not proof of original feed arrival or revision parity.

## 4. Eligibility, context and contiguous history

Query requires admitted B0 origin, finite cutoff and known required origin fields:
driver/session, source stint, compound, recorded age, episode, AllClear track and
fresh unambiguous as-of rainfall. Missing or audited nan/None compound stays unknown.
Weather uses actual latest unambiguous measurement <= t; age >120 s is stale,
equality is allowed. No UTC, rainfall, DRY or time value is fabricated.

Use the unchanged maximal compatible contiguous suffix H_n. Its links obey the
parent history contract. A historical residual is usable only if both endpoints
belong to H_n, B0 was issued, target confirmed, C_r=SUPPORTED and target timing valid.
Session, driver, source stint, compound, R, released episode and rainfall must
match the query's permitted context. Age advances +1 on each link; historical
origin ages are retained and are not required to equal query age in the separate
experimental transport path. Exact-age direct-support rules remain unchanged.
The source stint is not a verified physical tyre-set identity.

The suffix stops at the first missing/quarantined/ambiguous lap, nonadjacent
boundary, known incompatible link or unresolved required link. Do not skip a break
and rejoin earlier matching data. Pit/stint/compound/rainfall/episode changes and
new interruptions reset the relevant history. A longer clean-witness count after
qualification alone is not a reset. Never cross R definitions.
An otherwise compatible historical link with unavailable B0 yields no residual;
record that absence without deleting its source lap or searching beyond H_n.

No cross-driver, cross-stint, cross-episode or cross-session residual pooling.
Aggregated feasibility descriptions across groups are not forecast inputs.

## 5. Proposed transport and quantile convention

Candidate relationship, not implemented:
q_tau(Y_(n+1)) = frozen_B0_n + Q_tau(permitted signed historical B0 residuals).
Use the full admissible residual set; no tuned window, decay, scaling, recentering,
symmetrization or selected outlier removal. The initial set is equally weighted.

For m>0 sorted residuals e_(1)<=...<=e_(m), the proposed empirical quantile is
Type 1: k=ceil(m*tau), Q_tau=e_(k), for the fixed tau strictly between 0 and 1.
This is the generalized inverse of the empirical CDF, with ties retained.
It differs from Type 7 used in descriptive Task 8 quartiles; those remain unchanged.
Record m and k for each tau. Do not interpolate synthetic tail values.
For m=0 all quantiles are null. One residual yields coincident mechanical
quantiles but is not evidence of deterministic outcomes or adequate precision.
The empirical-quantile convention is a proposed methodology decision for review.

B0 remains unchanged. A nonzero residual median shifts the proposed q_0.50 from
B0; both anchor and median must be named distinctly. If any proposed lap quantile
is nonfinite or nonpositive, abstain with INVALID_PREDICTIVE_QUANTILE; do not clip.
Crossing is a contract error, not permission for silent rearrangement.

Transport assumes historical prequential error location/shape/scale remain
informative at a later tyre age inside the same compatible suffix. Context match
does not prove this. Fuel, traffic, management and track evolution remain unobserved.
No normality, iid residuals, constant physical tyre state, exchangeability guarantee
or conformal finite-sample coverage claim follows from this construction.

## 6. Separate states and abstention

| Dimension | States / meaning |
| --- | --- |
| direct support | Original SUPPORTED / UNSUPPORTED / UNKNOWN; unchanged |
| required context | KNOWN / UNKNOWN with reasons |
| residual availability | NONE / AVAILABLE / UNVERIFIED; available means eligible records exist |
| precision justification | UNASSESSED / INSUFFICIENT / JUSTIFIED_WITHIN_APPROVED_SCOPE |
| validation | NOT_VALIDATED / INTERNAL_RESEARCH_ONLY / VALIDATED_WITHIN_DECLARED_SCOPE |
| issuance | NOT_IMPLEMENTED / ABSTAINED / ISSUED_EXPERIMENTAL |

Strict support UNSUPPORTED/UNKNOWN continues to abstain. Even SUPPORTED only proves
representation, not uncertainty precision. A separate future experimental path
requires explicit permission, known context, verified residual provenance and an
approved precision/transport rule. It never upgrades empirical support status.
An authorized experimental issuance must be MODEL_BASED_EXPERIMENT / EXTRAPOLATED_AGE,
Level 0 and live_validated=false, with validation status separate.

Cold start (m=0), unknown context, unverified residual membership, insufficient
precision or disallowed transport requires probabilistic abstention. The B0 point
may still exist. All quantile values and interval bounds remain null on abstention.
Nonempty m and an order statistic are not issuance authorization. No numerical
minimum-history or effective-N cutoff is approved. Coincident quantiles, scarce
tail ranks and a short serial sequence require assessment, not certainty labels.
Full CDF, arbitrary quantiles, tail risk, multi-lap joint uncertainty and strategy
recommendations remain unavailable. This task emits no uncertainty outputs.

## 7. Future scoring and calibration design

For issued, observed, C_r-conforming targets, u=Y-q_tau:
pinball_loss_tau = u*(tau - 1{u<0}). Primary proposed quantile score is the equal
mean of losses at 0.10/0.50/0.90, in seconds. Report each level separately.
This evaluates the declared quantiles, not a full distribution. For [l,u] from
0.10/0.90 and alpha=0.20, secondary interval score is
(u-l)+(2/alpha)*(l-Y)*1{Y<l}+(2/alpha)*(Y-u)*1{Y>u}.
Secondary: median MAE, interval width and lower/upper exceedance counts.
Boundaries count as covered (l<=Y<=u); retain quantile equality counts and both
below and at-or-below proportions because timing ties affect calibration plots.
No forced tie randomization or fabricated PIT. CRPS/PIT require a separately
specified full CDF and are not metrics for this three-quantile output.

Report all origins, eligible, unknown cohort, residual-available, precision-admitted,
issued, observed, scenario-conforming and scored separately, by R and race.
Availability/scenario cross-tabs retain abstention, unknown and pipeline failure.
N=0 => NOT_ESTIMABLE and null scores, not zero. Quantile comparisons need exact
matched keys and a declared probabilistic reference; B0 point alone is not that
reference, and treating it as zero-width certainty is not authorized.

Primary aggregation is equal-race mean of defined race scores or exact paired
score differences; pooled micro is secondary. Name contributing and N=0 races.
Raw coverage counts/proportions and macro per-race coverage are separately labeled.
Calibration is assessed across the issued conditional population; no claim about
missing or nonconforming targets. Good aggregate coverage can hide conditional
failure: report predeclared R, race, driver/stint, compound, age/history-length and
recovery/episode diagnostics with counts. Sparse strata stay inconclusive.
Sharpness is assessed together with coverage and proper scores; width alone cannot
select a model. No outcome-selected groups, quantile levels or best-R choice.

Serial/shared-endpoint, repeated driver/stint, overlapping R and shared episode/race
dependence are explicit. Report uninterrupted sequence lengths, time order and
lag diagnostics where sufficient pairs exist. Counts are not effective N.
No iid lap/binomial confidence intervals, p-values or automatic block/cluster
bootstrap. A justified dependence/sampling procedure and precision goal require
separate preregistration and owner approval before inferential acceptance.

## 8. Data separation and acceptance boundary

Use the companion [feasibility contract](task9_feasibility_contract.md).
The inspected 2025 external set is now research/development evidence for new
method choices, not an untouched confirmation set. Its historical Task 8 result
remains valid for its original locked methods. Australia remains development.
Fresh validation and quantitative tolerances remain owner decisions.

Task 9 methodology may be accepted with a negative feasibility result. Methodology
acceptance does not accept an estimator, calibration, deployability or Sprint 2.
No requirement to outperform B0 in every race is imposed. Integrity and honest
scientific scope are mandatory; empirical usefulness requires future matched
probabilistic comparisons and justified calibration/precision criteria.

## 9. Risks and STOP

Risks: scarce local tails; serial dependence; age/phase transport; context-dependent
scale/asymmetry; informative outcome loss; race shift; hindsight source corrections;
conditional selection; unobserved traffic/fuel; group imbalance; discrete timing ties.
STOP on hash/identity drift, target/future leakage, ambiguous joins, unapproved
pooling, missing-value coercion, support weakening, tuning on validation, hidden
thresholds, oracle/2024 access or new forecasts during methodology work.
Retain failure evidence; do not fix expected hashes to pass.

References: Gneiting & Raftery (2007), doi:10.1198/016214506000001437 (proper scores);
Gneiting, Balabdaoui & Raftery (2007), doi:10.1111/j.1467-9868.2007.00587.x
(calibration and sharpness). These references do not establish F1-specific validity.

## 10. Owner numeric decision and current readiness proposal (2026-10-11)

Methodology is CONDITIONALLY ACCEPTED FOR FEASIBILITY. The bounded read-only
assessment is complete; implementation gate remains EVIDENCE REQUIRED.
The owner approved exact-decimal subtraction, ordering, equality, ties and Type 1
quantiles from original stored snapshot LapTime number tokens for future
experimental methodology. This supersedes the earlier proposed-convention wording
only for this new scope; historical binary arithmetic and Task 8 artifacts stay intact.
See [preregistration/readiness proposal](task9_preregistration.md) for the normative
numeric contract, locked baseline and proposed admission/evaluation decisions.
Quantitative precision, transport acceptance and implementation remain unapproved.
Publication-time draft statements above are retained as historical design context.

## Current final exploratory design proposal (2026-10-11)

Owner selected Option A, full compatible-suffix experimental transport, unchanged
strict support and fresh-validation deferment. These decisions supersede earlier
unresolved alternatives only for bounded inspected-data exploration. They establish
no conditional calibration or inferential precision and do not authorize an estimator.
See docs/task9_final_experimental_design.md and docs/task9_internal_evaluation_manifest.json
from the repository root. The final proposal specifies separate structural/numeric/
issuance/validation states, strict-side tail geometry and collapsed-tail abstention,
diagnostic-only exhaustive consecutive-block sensitivity, exact forecast schema and
all-23 inspected 2025 internal evaluation with race macro primary/micro secondary.
No minimum-history threshold is selected to favor results; rank geometry can imply
a count requirement without implying statistical sufficiency. No sensitivity PASS
threshold or age-span cap is selected. Decimal/rational output and scoring are explicit.
Final admission/sensitivity/schema/manifest approval is still required.
Implementation gate EVIDENCE REQUIRED; Task 8 CLOSED VERIFIED; Sprint 2 ACTIVE.
No forecasts, estimator tests, tuning, calibration or new validation executed.
Fresh validation is DEFERRED by owner for this bounded scope, not silently waived;
it remains necessary before any future confirmatory/calibrated-uncertainty claim.
Historical text and receipts remain publication-time evidence.

## Owner-approved bounded design and implementation-design readiness (2026-10-11)

Owner APPROVED strict-side rank geometry, collapsed-tail abstention, diagnostic-only
exhaustive consecutive-block sensitivity, exact-decimal/rational forecast schema
and the all-23 retrospective internal manifest. The bounded gate is now
READY FOR EXPERIMENTAL IMPLEMENTATION DESIGN.
See reports/task9_design_approval.json for exact immutable approved contract hashes.
The two approved design files retain their proposal-time text byte-for-byte; the
separate receipt is authoritative for current owner approval, not empirical validity.
Earlier EVIDENCE REQUIRED/proposal/approval-pending labels are historical and superseded
only for this bounded design gate. Strict support remains unchanged and separate.
Validation stays NOT_VALIDATED; implementation NOT_AUTHORIZED; scientific execution
NOT_AUTHORIZED. Fresh validation remains DEFERRED, oracle NOT_EXECUTED, 2024 UNTOUCHED.
Task 8 CLOSED VERIFIED; Sprint 2 ACTIVE. No Task 9 or Sprint 2 closure is claimed.
The detailed implementation plan is docs/task9_experimental_implementation_plan.md;
its proposed file allowlist is docs/task9_implementation_file_manifest.json.
Phase A/B/C implementation and scientific execution each need separate owner authority.
All referenced paths are relative to the repository root. No estimator/tests/forecasts
or evaluation were executed by this governance update.
