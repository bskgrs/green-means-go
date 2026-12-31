# Task 9 — Read-only feasibility assessment contract

Version: `probabilistic-pace-feasibility/0.1.0`; 2026-10-11.
ASSESSMENT DESIGNED, NOT EXECUTED. Implementation gate: EVIDENCE REQUIRED.
See [methodology](task9_probabilistic_pace_methodology.md) and
[validation checklist](../reports/task9_methodology_validation.md).
This document plans metadata/residual diagnostics, not probabilistic forecasting.
No numerical usable-residual count or tail-feasibility result is claimed.

## 1. Evidence inventory and contamination ledger

| Evidence | Permitted proposed use | Validation status |
| --- | --- | --- |
| Accepted 2025 Australia source/history and B0 artifacts | Development/provenance and count audit | Previously studied development |
| Task 8 frozen run task8_2_external_20261009T1815285875472Z | Read-only B0 residual membership and context diagnostics | Already inspected; new-method development evidence |
| Task 8.1 saved 2025 sources/recovery | Identity, context, missingness and parent-rule reconciliation | Already characterized |
| Task 8 primary macro/micro and performance review | Record prior selection exposure, not local predictor input | Previously inspected |
| 2024 | No reads, acquisition, characterization or results | Sealed; separate authorization required |
| Future fresh validation | None selected or acquired | Separate owner decision required |

Before any later assessment, bind an explicit allowlist of input paths and hashes,
including parent policies, source snapshots, B0 issuance/scoring and transitions.
Use only rows for B0; do not read oracle quantities or import old failed-run packets.
Record actual files read, script identity, analysis decisions, dates and prior
inspection. Never call a 2025 split pristine because a new filename was created.

Known Task 8 input structure (field names inspected, not counted for feasibility):
forecast_issuance.jsonl: session_id, driver_number, origin_lap, target_lap, R, model,
origin_time, issued, point_forecast_s, history_keys, origin_state, source_trace.
scored_forecasts.jsonl: same identity, target_status, target_end, target_time_s,
scenario_status, scored, error_target_minus_forecast_s, target_source_ref.
prediction_phase/*-transitions.json: per-transition context and outcome metadata.
Source snapshots and recovery records are authoritative for membership/context.
S1 training_count is not the number of usable B0 residuals; it selects B2 pairs.
The Task 8 scoring ledger retains unscored rows: filter explicitly, never equate
ledger line count with usable residual N.

## 2. Proposed assessment sequence and products

1. Verify frozen execution receipt, validation/freeze/reconciliation bindings,
   all primary hashes and selected source/code hashes. Mismatch => STOP.
2. Validate unique B0 issuance/scoring/source joins and reproduce signed historical
   errors from existing values; no new B0 execution or fitted estimator.
3. For every query origin and R, enumerate only methodology-admissible residual
   keys inside H_n, with before/equal cutoff and rejection/unknown reasons.
4. Independently reconcile membership using saved source/transition identities;
   do not validate a derived count merely by rereading the same count.
5. Describe local-history availability and tail information, with explicit group
   denominators and all-origin retention. No forecast quantiles are computed.
6. Examine transport risks through prespecified descriptive diagnostics; no model
   fit, selected window, threshold optimization or fitted correction.
7. Preserve new assessment evidence outside immutable source/primary directories;
   verify input hashes after assessment. No overwriting historical evidence.
8. Issue an explicit feasibility decision; no automatic implementation launch.

The current authorization creates this plan. No assessment execution has occurred.
A later bounded execution request should confirm the read-only assessment scope
and its input/diagnostic allowlist before constructing an assessment runner.

## 3. Questions A-E and evidence requirements

### A. How many usable residuals?
Report per-origin m including zeros and unknown counts, session/R and driver/stint/
episode/compound distributions, min/max age/time, unique residual count, contiguous
sequence lengths and how often a residual is reused across query origins.
Report losses at each provenance, time, scenario and context gate. Origin count,
unique residual count and residual-use count are different denominators. The sum
over overlapping R is not independent sample size. Do not infer m from paired N.

### B. Is 0.10/0.90 tail resolution defensible?
For m>0 describe Type-1 ranks ceil(0.10*m), ceil(0.90*m), inverse-m rank spacing,
ties and numbers of observations beyond/at those ranks. Report how often the
ranks sit at extrema and how few sequences supply them. Do not compute new
forecast quantiles or invoke iid order-statistic guarantees. Even many repeated
origins may reuse the same residuals. Rank resolution is not calibration evidence.
No minimum m or tail-support cutoff is approved. If precision remains unjustified,
quantile issuance remains unavailable and implementation gate EVIDENCE REQUIRED.

### C. What transport assumptions remain?
Prespecify signed error and absolute error summaries by recorded age/time,
uninterrupted sequence, recovery distance, compound, episode and observed weather
availability. Examine adjacent residual-pair dependence without bridging gaps.
Use recorded raw context and counts; no post-hoc bins or new covariates.
If bins are needed, approve their definitions before diagnostics. No fuel/traffic/
tyre-temperature values are inferred. Descriptive differences may challenge local
transport; similarity does not prove stationarity or exchangeability.
Cross-race comparisons reset local histories and do not pool predictor residuals.

### D. Which outputs remain unavailable?
Report cold start, required context UNKNOWN, unresolved residual membership,
inadequate precision and unsupported strict queries separately. In Spain, null
weather stays UNKNOWN; finite LapTime does not authorize rainfall-dependent output.
No fallback to normal +/-1.96*scale, earlier stint, another driver or dry context.
Full CDF, PIT, tails outside the fixed levels and multi-lap intervals remain absent.

### E. Evidence to permit experimental implementation?
Require independently reconciled residual identities/counts and cutoff membership;
an owner-reviewed transport-risk report; defensible tail/precision rules; explicit
cold-start coverage/abstention; approved data split and a probabilistic reference;
and a locked implementation/evaluation test plan. Fresh validation and quantitative
precision are unresolved owner decisions. No calibration claim follows from counts.

## 4. Development, tuning, calibration and validation

Assign every evidence set a declared role before assessment and log exposure.
The inspected 2025 set can support development and exploratory internal chronology,
but not new untouched external confirmation. Any numerical method choice belongs
to development; no current tuning is authorized. If future tuning is necessary,
use a finite preregistered choice set with inner chronological splits only.
Reserve a separate later chronological calibration segment for any recalibration
mapping; do not estimate a mapping on validation labels. Recalibration is not
implemented or selected in Task 9. Any outer internal evaluation must use frozen
configuration, disclose prior inspection and reset learning by session.

Fresh validation identity, acquisition, split boundaries and contamination audit
need separate owner approval. No particular fresh season/race is claimed available.
An earlier race's labels cannot set a later race's local residual pool under Level 0;
frozen design choices learned in development are distinct from prediction histories.
At an evaluation origin, legitimate online past-only updates follow the locked
rule, including already revealed targets; future validation outcomes never select it.

## 5. Gate decisions

- EVIDENCE REQUIRED: assessment not executed, precision/validation decisions open,
  or unresolved membership/transport/tail questions. Current state.
- BLOCKED: verified incompatibility/integrity defect or Level 0 information cannot
  justify the declared output within proposed assumptions. No automatic pooling.
- READY FOR SEPARATE EXPERIMENTAL IMPLEMENTATION AUTHORIZATION: all required evidence
  reviewed and contracts/tests/precision plan approved. Not deployment readiness,
  calibration success, or automatic permission to train/forecast.

A negative feasibility result can close the methodology task after owner review.
An unchanged strict-support empty population is a legitimate result. Mandatory
failures stop subsequent dependent assessment steps; preserve evidence and NOT_RUN.

## 6. Subsequent authorized assessment and precision review (2026-10-11)

The publication-time NOT_EXECUTED statements above are historical. The owner later
authorized and reviewed the completed read-only assessment in
`C:\Users\<USER>\Documents\Codex\task9-feasibility-assessment-20261011`.
It remains inspected 2025 development/research evidence, not untouched validation.
Implementation gate remains EVIDENCE REQUIRED. The subsequent source/ties audit
distinguished the observed stored 0.001 s grid from unknown upstream measurement
resolution and confirmed binary subtraction can split exact decimal ties.
The owner approved future experimental exact-decimal token arithmetic only.
See [preregistration](task9_preregistration.md) for precision options, assumptions,
abstention and readiness decisions; these proposals do not waive section 3E/5.
Original assessment, source, historical binary residuals and Task 8 are unchanged.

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
