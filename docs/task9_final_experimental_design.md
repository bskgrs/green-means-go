# Task 9 — Final exploratory experimental design specification

Version: `task9-exploratory-design/0.1.0`; 2026-10-11.
Status: FINAL SPECIFICATION PROPOSAL FOR OWNER APPROVAL, NOT IMPLEMENTED.
Implementation readiness: EVIDENCE REQUIRED pending the final choices in section 10.
Task 8 CLOSED VERIFIED; Sprint 2 ACTIVE. No experimental execution authorized here.

## 1. Authority, priority and fixed scientific scope

Owner selected Option A: exploratory rank resolution and sensitivity, approved
full compatible-suffix transport as an experimental assumption, preserved strict
support and deferred fresh validation. These decisions supersede unresolved
Option A/B, age-cap and fresh-validation-design choices in the earlier
[preregistration](task9_preregistration.md). Historical proposals remain intact.
The readiness boundary is explicitly bounded to inspected-data exploratory design;
inferential tail precision and calibrated uncertainty remain outside this scope.

Preserve the conditional actual numbered next completed driver lap h=1 target,
Q_R/C_R, information-time/pseudo-realtime/1.0.0, forecast-transition-support/1.0.0,
baseline-point-experiment/1.0.0 and recovery-sensitivity/1.0.0. Keep R0-R3 separate.
Latest origin LapTime is the B0 anchor; the experimental median may differ.
Method ID: B0_LOCATION_LEVEL0_TYPE1_DECIMAL. This is the initial probabilistic
reference itself, not an additional competitor to its own identical baseline.
B0 point accuracy is not a probabilistic reference or calibration certificate.

Only same session/driver/source-stint/R/episode/compound/rainfall compatible
residuals inside full H_n are admitted. No age cap, shortening, tuned window,
weighting, outlier removal, pooling, normal fit, recalibration or lambda change.
Full-suffix age transport is OWNER_APPROVED_EXPERIMENTAL_ASSUMPTION, not evidence
of stationary errors, physical tyre comparability or conditional exchangeability.
Source measurement resolution, live revisions, fuel and traffic remain unknown.
Exploration targets stored source LapTime, not latent true physical time.

## 2. Numeric convention and chronological boundary

Exact decimal source values come directly from original stored snapshot LapTime
JSON number tokens, never via float/double conversion. Retain token, row and hash.
Reject invalid JSON numeric grammar, overflow or precision loss; no truncation,
jitter, rounding or tolerance equality. Normalize signed zero and insignificant
trailing zeros only for numeric equality/canonical strings. Preserve raw tokens.
Experimental e_j = exact target source Y_(j+1) minus exact origin source Y_j,
after proving original historical B0 issuance equals its own source origin under
the inherited checks. Retain historical forecast/error without rewriting either.
The observed 0.001 s stored grid is not an imposed grid or upstream accuracy claim.

Sort with exact numeric comparison, retaining multiplicities. Rank indices for
tau=1/10,1/2,9/10 are ceil(m/10),ceil(m/2),ceil(9*m/10), using integer/rational
arithmetic. Type 1 selects kth residual; add exact origin anchor. No interpolation.
Each tied item has full weight; deterministic identity order within a tie is
provenance only. Decimal values serialize as strings; unknown is JSON null.

At origin n, only j<n, j+1<=n, target_end_(j+1)<=origin_end are eligible; equality
uses inherited zero-delay proxy and is separately counted. Historical forecasts
must have used their own allowed prefix. Both residual endpoints must be in H_n;
original B0 issued, target confirmed and historical C_R known conforming. Missing
historical B0 gives no residual, not permission to search past the suffix break.
H_n stops at its first failed/unknown/nonadjacent link; no skip/rejoin. Parent
pit/stint/compound/rainfall/episode/control reset and age+1 rules remain unchanged.
Current target n+1, target recovery/weather and C_R are evaluator-only information.
Final source/eligibility corrections retain their retrospective selection limitation.

## 3. Proposed admission policy: four independent dimensions

The following precise policy is proposed for final owner approval, not presumed
approved merely because Option A was selected. No criterion was selected by
computing forecast scores or counting which origins would pass it.

| Dimension | Decision | Meaning |
| --- | --- | --- |
| Structural eligibility | ELIGIBLE / OUTSIDE_COHORT / UNKNOWN | Confirmed origin, Q_R admitted and all required origin/history context verified |
| Numeric computability | COMPUTABLE / EMPTY | m>=1 permits mathematical Type 1 values; m=0 does not |
| Exploratory admission | ADMITTED / ABSTAINED / NOT_EVALUATED | Requires the rank/tie policy below plus valid positive predictive quantiles |
| Empirical validation | NOT_VALIDATED; evaluation_role=RETROSPECTIVE_INTERNAL_RESEARCH | Admission and scoring never establish calibrated or fresh-validation status |

An integrity error does not become numeric unavailability; it is mandatory STOP.
Strict-support issuance is an additional independent field: UNSUPPORTED/UNKNOWN
still abstains; even SUPPORTED does not imply precision or experimental admission.
Every origin/R remains in the ledger, including outside cohort and unknown rows.

Proposed exploratory rule:
1. Structural unknown -> abstain REQUIRED_CONTEXT_UNKNOWN; outside Q_R -> abstain
   OUTSIDE_COHORT. Record all applicable reasons. Missing weather never becomes DRY.
2. m=0 -> COLD_START; m=1 -> SINGLE_RESIDUAL_NO_TAIL_RESOLUTION. Numeric computability
   for m=1 stays COMPUTABLE, but published quantiles remain null on abstention.
3. For each lower and upper tail selected residual, record strict-below/equal/above
   counts and tie block positions. Require at least one strictly lower value than
   q10's residual AND at least one strictly higher value than q90's residual.
   Failure -> TAIL_AT_EXTREMUM. Repeated values do not satisfy a strict-side witness.
4. Require q10's residual < q90's residual; otherwise abstain COLLAPSED_TAIL_RANGE.
   Intermediate ties, including median/lower or median/upper coincidence, do not
   automatically exclude issuance if both strict-side witnesses remain and width>0.
5. Positive ordered finite predictive values -> ADMITTED; any value<=0 -> abstain
   NONPOSITIVE_PREDICTIVE_QUANTILE without clipping. Crossing/invalid numeric schema
   is STOP. The original B0 point can remain available when probabilistic output abstains.

Why this rule: tail extrema offer no observed strict-side rank support, and a collapsed
tail range is particularly easy to misread as certainty. This conservatively limits
the population of this exploratory experiment; real discrete distributions can
legitimately have extreme/coincident quantiles. Their exclusion is a design choice,
not evidence they are invalid observations. Publish resulting availability losses.

Without ties, the strict-lower-side condition needs ceil(m/10)>=2, hence m>=11.
This is a consequence of rank geometry, not an independently chosen minimum-history
threshold or proof that 11 observations suffice. m>=11 alone never admits an origin.
Report 1/m as descriptive grid spacing; do not introduce a second g cutoff.
All source/suffix ages and extrapolation distances remain visible, without an
unapproved age-span threshold. All weights remain equal.

## 4. Deterministic dependence-aware sensitivity protocol

Sensitivity is DIAGNOSTIC_ONLY and cannot select issuance, a window or a model.
There is no delta-seconds PASS cutoff, confidence interval or stability guarantee.
This explicit proposal resolves the earlier optional g/delta/b threshold route
by requesting descriptive full profiles rather than inventing numerical tolerances.

Order admissible residual identities by original numbered origin lap. Partition
them into maximal runs of genuine adjacent source transitions j->j+1: require
successive origin numbers differ by one and context/R match. Never create adjacency
by closing a missing-residual gap or by sorting residual values. Retain H_n as-is.

For every maximal run of length L, enumerate every consecutive block length
b=1,...,L and every start position 1,...,L-b+1. No wrapping, randomization or
selected subset of blocks. Remove those identities only from a diagnostic copy
of the residual multiset; retain the same origin anchor. Recompute the three
Type 1 residual order statistics on the remaining values solely for sensitivity.
The counterfactual multiset is not a valid reconstructed H_n or a new forecast.
An internal gap left by deletion cannot authorize rejoining source history.

If remaining count is zero, record EMPTY_REMAINDER with null sensitivity; never
zero. Otherwise retain removed keys, block origin/target span, b, remaining m,
remaining tie/rank geometry and signed/absolute change from full-set order
statistics. Sensitivity may remain defined even when the counterfactual remainder
would fail the issuance screen; mark its screen result, do not hide it.

Aggregate by b and quantile: attempted/defined/undefined block counts, exact min/max
signed change and maximum absolute change. Retain all block details. Do not average
block cases as independent replications. Explicitly show b=1 and b=2 where available:
b=1 gives single-error fragility; b=2 includes directly shared-endpoint neighboring
errors. Neither decorrelates retained errors or captures all dependence. Full b
profiles expose longer-run influence without estimating a valid dependence horizon.
Near-total deletion is expected to be destructive; its maximum is not a useful
automatic instability verdict. Tied values can give zero sensitivity without
independent information, conditional calibration or evidence of physical certainty.

Compute full diagnostics for admitted origins. For structurally eligible but
abstained origins retain m/rank/tie metadata; sensitivity status NOT_RUN_ABSTAINED,
with null full diagnostics, to avoid publishing forecasts for abstained origins.
At m=0,1 structural/numeric reasons remain explicit. Diagnostic output is a separate
artifact bound to issuance payload hash; it must never replace production outputs.
Missing required diagnostics on an admitted origin is an incomplete pipeline gate.

## 5. Exact experimental forecast record schema

Schema ID: `task9-experimental-forecast/0.1.0` (proposed). One object per unique
(experiment_id,session_id,driver_number,origin_lap,R,method_id).
Additional properties are forbidden except in separately versioned audit extensions.
All fields below are required; nullable fields use literal null. Decimal is a
canonical base-10 seconds string, rational is {numerator:integer,denominator:positive
integer}; count is nonnegative integer. Nonterminating aggregation uses rationals.
SHA-256 is 64 lowercase hex. Nullable Boolean never coerces unknown to false.

| Object / exact fields | Type / invariant |
| --- | --- |
| identity: experiment_id, session_id, driver_number, origin_lap, target_lap, horizon, R, method_id | IDs strings; laps positive integers; target=origin+1; horizon=1; R enum R0-R3; method fixed in section 1 |
| contracts: design_version, numeric_policy, forecast_schema, information_time, transition_support, baseline_policy, recovery_policy, admission_policy, sensitivity_policy, evaluation_manifest_sha256, code_manifest_sha256 | Version strings and two hashes; code identity bound only after later implementation acceptance |
| source: snapshot_path, snapshot_sha256, completed_path, completed_sha256, origin_source_row_index, origin_lap_time_token, origin_lap_time_decimal_s, source_run_id, historical_issuance_sha256, historical_scoring_sha256 | Paths/IDs, hashes, integer row; token and exact positive decimal; never target outcome token |
| origin: origin_time_s, max_admitted_time_s, information_mode, before_count, at_cutoff_count, retrospective_eligible, source_stint, compound, tyre_age, episode_id, track_status, rainfall, weather_time_s, weather_freshness_s, context_status, field_provenance | Nullable times decimal from existing stored boundary convention; counts integer; eligibility Boolean/null; context fields string/number/Boolean/null with reasons; field_provenance array of Task 4 as-of audit objects |
| support: direct_status, strict_issuance, strict_reasons, transport_scope, transport_assumption | Direct SUPPORTED/UNSUPPORTED/UNKNOWN unchanged; strict issuance ABSTAINED or UNAVAILABLE_NOT_VALIDATED; reason arrays; LEVEL_0; FULL_SUFFIX_EXPERIMENTAL |
| residual_history: suffix_lap_keys, residual_keys, residuals, m, distinct_decimal_values, age_min, age_max, age_span, extrapolation_distance, sequence_runs, history_stop_reason, rejection_reason_counts | Lists, counts, nullable numeric ages; residual list fully specified below; exact source identity membership, no duplicates |
| numeric: status, quantile_definition, levels, ranks, rank_spacing, tail_geometry, historical_binary_preserved, upstream_measurement_resolution | COMPUTABLE/EMPTY/NOT_EVALUATED; TYPE_1; fixed rational level array; nullable ranks/spacing; three tie summaries; preserved=true; UNKNOWN |
| prediction: b0_anchor_decimal_s, q10_decimal_s, q50_decimal_s, q90_decimal_s, lower_decimal_s, upper_decimal_s, interval_level | Anchor decimal/null; q/bounds decimal/null; interval_level rational 4/5; lower=q10, upper=q90 when issued; all q/bounds null on abstention |
| decision: structural_status, exploratory_admission, issued, issuance_status, abstention_reasons, numeric_computable, rank_screen_status, pipeline_status, failure_categories | Structural enum section 3; admission ADMITTED/ABSTAINED/NOT_EVALUATED; issued Boolean; ISSUED_EXPERIMENTAL/ABSTAINED; arrays; computable Boolean/null; PASSED/FAILED/NOT_EVALUATED; pipeline SUCCESS/FAILURE/NOT_RUN and category array |
| interpretation: forecast_kind, extrapolation_status, validation_status, evaluation_role, uncertainty_claim, live_validated, upstream_accuracy_known, fresh_validation | MODEL_BASED_EXPERIMENT; EXTRAPOLATED_AGE/NOT_EVALUATED; NOT_VALIDATED; RETROSPECTIVE_INTERNAL_RESEARCH; EXPLORATORY_EMPIRICAL_QUANTILES_NO_CALIBRATION_CLAIM; false; false; DEFERRED_NOT_AUTHORIZED |
| sensitivity: policy_version, status, diagnostic_ref, diagnostic_sha256 | Status PENDING_AT_ISSUANCE/NOT_RUN_ABSTAINED; refs/hashes null in immutable issuance record; later separate index binds diagnostic to issuance hash |

Each residuals item has exactly: residual_key, session_id, driver_number, origin_lap,
target_lap, R, source_stint, compound, episode_id, rainfall, origin_age,
historical_origin_time_s, target_end_s, cutoff_relation (BEFORE/EQUAL),
origin_source_row_index, target_source_row_index, origin_lap_time_token,
target_lap_time_token, origin_lap_time_decimal_s, target_lap_time_decimal_s,
error_decimal_s, historical_binary_forecast_token, historical_binary_error_token,
binary_reconstruction_difference_s, source_run_id, model_policy_version,
issuance_record_ref, scoring_record_ref, snapshot_sha256. Keys/context must match
query Level 0; own target is historical and completed <= current cutoff.
Binary fields are original token strings. The audit-only difference is the exact
rational value of the historical error token decoded as IEEE-754 binary64 minus
the exact decimal residual, serialized as a reduced rational. It never serves
as decimal equality tolerance or overwrites the historical token.

Each sequence_runs item: run_id, ordered_residual_keys, first_origin_lap,
last_origin_lap, residual_count. Each tie summary: tau (rational), k, below_count,
equal_count, above_count, first_tie_rank, last_tie_rank; counts sum to m.
If rank metadata exists and m>0, first_tie_rank=below+1, last_tie_rank=below+equal.
Field provenance objects use exact Task 4 field names and availability classes;
unknown values remain null. Count checks include m=list length and
before_count+at_cutoff_count=m. Times/ages retain their parent semantics; this
numeric policy does not change frozen time comparison or support rules.

Immutable issuance serialization: UTF-8 without BOM; canonical object-key ordering,
fixed field schema, deterministic arrays, no NaN/Infinity, decimal/rational strings
as above; hash exact bytes with SHA-256. No runtime DateTime coercion or float
roundtrip. Stable JSON canonicalization and capacity must pass later runtime tests.
Hash is stored externally to avoid self-reference. Experiment-level identities
never pretend a new code binding existed before implementation acceptance.

## 6. Locked internal evaluation manifest specification

Companion [manifest](task9_internal_evaluation_manifest.json) fixes the proposed
research universe, source identities/hashes, method and policies. Status is
DESIGN_LOCK_PROPOSED_PENDING_OWNER_APPROVAL, execution_authorized=false.
It enumerates 2025-02-R through 2025-24-R in round order, all 23, never a
performance-selected representative panel. Australia is existing development,
excluded from this internal aggregation; no Australian execution newly authorized.
All 2025 sources are already inspected research. Spain remains included with
unknown weather and any resulting undefined scores/abstentions, never imputed.

Manifest binds 253 frozen source/input files, 36 parent dependencies, four Task 8
design artifacts, current 24 executor bindings and all 59 frozen primary hashes as
integrity-only references. Scientific predictor reads are limited to source and
recovery/context, B0 issuance/scoring rows and historical completed transitions.
Task 8 primary performance, B1/B2/S1/oracle and prediction values of other methods
are not predictor/selection inputs. Hash verification may read bytes without
interpreting performance. Existing ledgers are immutable provenance, not reused
new probabilistic forecasts. Future implementation must independently reconstruct
membership from raw context and bind accepted code plus approved design hashes
in a new execution authorization manifest; this design manifest cannot authorize it.

Stable origin order: declared session order then recorded completion time, driver
number numerically, origin lap, R0-R3. Invalid time is retained as unknown metadata
and placed deterministically after finite-time origins, without issuance. Source
tie handling follows parent conflicts-as-UNKNOWN rule, not file-order preference.

For each origin/R retain Boolean/null evaluation predicates and all intersections:
ALL (every confirmed origin); E (Q_R=true); U (Q_R unknown); K (E and required
context known); H (K and m>=1); N (K and numeric computable); A (K and rank screen
passes and positive outputs); F (A, forecastable); I (issued); O (confirmed actual
numbered target, independently of issuance); C (known realized conforming target
scenario); S=E intersect F intersect I intersect O intersect C. Observation and
scenario counts are margins and never stand in for S. Retain outside-Q_R and
nonconforming/quarantined/absent/ambiguous targets, unknown context and pipeline
failure separately. Publish all-origin issuance x target-status x C_R cross-tabs,
reason counts and denominator fractions, plus predeclared E-conditional fractions.
Actual issuance/forecastable disagreement is a pipeline failure, not quiet attrition.

Pinball loss for each scored key is exact rho_tau(Y-q)=(Y-q)*(tau-1{Y-q<0});
primary per-origin loss is the equal mean at 1/10,1/2,9/10. Secondary interval score
is (u-l)+10*(l-Y)1{Y<l}+10*(Y-u)1{Y>u}, nominal level=4/5.
Also report interval width, median MAE, lower/upper strict misses, equality counts,
inclusive coverage and proportions Y<q/Y<=q. Evaluation Y is its original source
LapTime token; use exact-decimal/rational arithmetic, without changing old scoring.

Store per-level loss sums as exact decimals and primary three-level sums as exact
rationals; means and proportions as reduced integer
rationals in seconds/dimensionless units, plus N. Macro is equal mean of each
defined race mean, separately for each R/metric; pooled micro is sum/N, secondary.
Use exact rational aggregation, not a rounded race mean. Display values may be
rounded only with a declared display precision and mode, never for ties/admission/
stored science. Primary loss nonterminating per-origin /3 is stored rational;
retain per-level terminating decimal sums, exact summed numerator/denominator.
N=0 -> NOT_ESTIMABLE, null mean/proportion, with explicit zero denominator.
Name all contributing and undefined races; do not assume Task 8's 22 defined
races remain the new scored set. R comparisons are sensitivity, never best-R selection.

Predeclared descriptive strata use exact R/race/driver/source-stint/compound/
recorded age/m/age span/episode/rainfall/recovery distance/weather freshness;
no outcome-selected bins. Small groups stay inconclusive. Show race stability and
descriptive leave-one-race-out macro for each R, null if no defined races remain.
Single-method loss relative to a point B0 is not probabilistic skill. No IID CI,
p-value, estimated effective N, conformal guarantee or causal claim.

Pinball and interval scores assess declared quantiles; three values do not specify
a full CDF or authorize PIT/CRPS. Discrete calibration diagnostics use the bracket
F(q-)<=tau<=F(q); observed proportions are descriptions, not conditional calibration
proof. No epsilon-calibration PASS threshold is needed for this exploratory scope.
No interval or probability interpretation for block-deletion ranges is allowed.

## 7. Development, calibration and fresh validation boundary

Development evidence: existing Australia and inspected 2025 metadata/residual findings.
Internal evaluation: fixed all-23 historical replay, exposed research, not an
untouched external validation set. All known exposure is logged; a new split or
manifest does not undo prior inspection. There is no recalibration mapping,
training, tuning or model selection in this design. Calibration diagnostics
evaluate outputs; they do not fit a calibrator. Later recalibration requires an
explicit chronological disjoint-data design and new authorization.
Fresh validation authorization is DEFERRED by owner. It does not block approval of
this bounded exploratory implementation design, but blocks fresh-validation,
generalization, calibrated-uncertainty and live-readiness claims. No 2024 access.

## 8. Future integrity acceptance and mandatory STOP

Future implementation authorization is separate from owner approval of this design.
Before experimental execution, acceptance must prove decimal token preservation,
rank/tie fixtures (empty/singleton/extrema/partial ties/collapsed range), cutoff
equality, no suffix gap skipping, origin-only state, future/target mutation
invariance, admitted-past mutation responsiveness, no cross-Level/R pooling,
complete-block enumeration and undefined diagnostics, exact scoring/aggregation,
schema canonical bytes and runtime determinism, independent membership/scoring
reconciliation and historical scientific hash preservation. These tests are planned,
not executed, and no historical PASS is inherited as a new implementation PASS.

STOP immediately on first mandatory hash/identity mismatch, duplicate or conflicting
provenance, lost source tokens, invalid numeric grammar/capacity/precision,
future target leakage, forbidden transport or hidden threshold, support promotion,
schema/count inconsistency, quantile crossing, frozen-contract mutation, oracle/2024
access, unexpected source/output path or unauthorized execution. Retain evidence and
mark dependent stages NOT_RUN. Normal cold start/context/geometry/positivity
abstention is not STOP. Unfavorable scores never authorize policy adjustment.

## 9. Supported evidence versus assumptions

Reconciled memberships, cutoffs, compatible metadata, local-history distributions,
shared endpoints and arithmetic tie differences are existing evidence. They do not
establish conditional residual transport. Full-suffix borrowing assumes historical
location/scale/asymmetry remain useful as tyre age and race evolve; rainfall/episode
screens do not observe physical tyre state, fuel, traffic or management intent.
Shared endpoints plus additional dependence undermine independent tail-witness
interpretations. Long m may blur drift; duplicate errors do not add independent
information. Block sensitivity exposes influence, not stationarity or calibration.
Unknown upstream LapTime measurement/provenance limits interpretation, not the
mathematical stored-data experiment; original source duration is never replaced.

## 10. Final owner approval matrix and readiness recommendation

| Decision | Status | Boundary |
| --- | --- | --- |
| Option A exploratory scope | OWNER APPROVED | No inferential tail precision/calibrated uncertainty |
| Fixed quantiles, B0, Level 0, exact-decimal Type 1 | OWNER APPROVED | Historical binary results unchanged |
| Full compatible suffix transport; no age cap/window | OWNER APPROVED ASSUMPTION | Distributional transport still unverified |
| Strict support preservation | OWNER APPROVED | Experimental never strict-supported |
| Fresh validation deferment | OWNER APPROVED | Inspected 2025 only retrospective internal research |
| Strict-side tail witnesses and collapsed-tail abstention | PROPOSED; FINAL APPROVAL REQUIRED | Conservative rank screen, not validated minimum m |
| Diagnostic-only all-consecutive-block sensitivity | PROPOSED; FINAL APPROVAL REQUIRED | No sensitivity PASS threshold; no CI/effective N |
| Exact record schema and decimal/rational output | PROPOSED; FINAL APPROVAL REQUIRED | Runtime acceptance later required |
| All-23 internal input/metric manifest | PROPOSED LOCK; FINAL APPROVAL REQUIRED | No forecasts/execution authorized by manifest |
| Future implementation test and independent reconciliation obligations | SPECIFIED; NOT EXECUTED | Must pass after separate implementation authorization |

Recommendation: EVIDENCE REQUIRED until the final proposed rules/schema/manifest are
approved. Once approved, READY FOR EXPERIMENTAL IMPLEMENTATION DESIGN can be recorded
for this bounded scope only; separately authorized implementation is still needed.
Missing upstream measurement evidence and deferred fresh validation do not alone
block this exploratory design. Integrity defects would instead produce BLOCKED.
No calibration, useful uncertainty, Task 9 completion or Sprint 2 closure is claimed.

References: [Type 1 definition](https://search.r-project.org/R/refmans/stats/html/quantile.html);
[proper quantile/interval scoring](https://doi.org/10.1198/016214506000001437).
