# Task 9 — Bounded experimental implementation plan

Plan version: `task9-implementation-plan/0.1.0`; 2026-10-11.
Status: PLAN FOR OWNER REVIEW. No estimator, scientific execution or tests supplied.
Owner-approved design gate: READY FOR EXPERIMENTAL IMPLEMENTATION DESIGN.
Implementation authorization: NOT_GRANTED. Scientific execution: NOT_AUTHORIZED.
Empirical validation: NOT_VALIDATED. Task 8 CLOSED VERIFIED; Sprint 2 ACTIVE.

## 1. Approved scientific authority and immutable contract identity

The owner explicitly approved strict-side tail geometry, collapsed-tail abstention,
diagnostic-only exhaustive consecutive-block sensitivity, exact-decimal/rational
forecast schema and the all-23 retrospective internal manifest. See
[approved-design receipt](../reports/task9_design_approval.json).
That receipt binds the exact bytes of task9_final_experimental_design.md and
task9_internal_evaluation_manifest.json. They retain their approval-time proposal
labels as immutable historical content; the separate owner approval receipt is the
current authorization/maturity authority. Do not edit their embedded design hash,
scientific specifications or historical labels to make them appear newly validated.

The receipt also binds the Task 9 supporting methodology/governance revision.
Approval establishes a bounded design, not tested code, probabilistic calibration,
fresh validation or permission to launch an experiment. This implementation plan
and file-change manifest are newly proposed engineering plans, not retrospectively
claimed owner-approved scientific contracts. Approval of those plans can occur
with a later explicit implementation authorization.

Preserve Option A, exact token decimals, B0 anchor, fixed Type 1 1/10,1/2,9/10,
Level 0/full compatible suffix as an unverified transport assumption, R0-R3,
strict-support separation, chronological cutoff, Q_R/C_R and source missingness.
No probabilistic distribution beyond three quantiles, fitted calibration, normality,
effective-N/CI claim, additional borrowing, age cap, window or tuned threshold.
Fresh validation remains deferred. Unknown upstream measurement resolution limits
interpretation; storage grid is not physical accuracy. Existing frozen Task 8 stays intact.

## 2. Repository placement and proposed interfaces

Use an opt-in `src/green_means_go/task9_experiment/` package. Existing observation,
recovery/support modules, __main__, pyproject and frozen PowerShell executables
remain unchanged. Project-local Python 3.11 and standard-library decimal/fractions/
json/unittest are proposed; no dependency installation or upstream fetch is needed.
This placement follows existing src/tests/scripts layout without creating a new
service, dashboard, strategy engine or automatic CLI entry point.

| Module | Proposed interface / responsibility | Phase |
| --- | --- | --- |
| decimal_numeric.py | parse_json_token(token)->exact decimal coefficient/exponent; canonical_decimal(value)->str; subtract_exact(a,b); type1_ranks(m); type1_values(values); rational_to_record(Fraction) | A |
| provenance.py | load_bound_sources(manifest)->token-preserving source index; construct_origin_view(key,cutoff)->restricted origin/history; reconstruct_residuals(view)->provenance records; verify_frozen_b0(record,origin_token) | A |
| issuance.py | assess_origin(view,residuals)->four-state decision; issue_experimental(view,residuals)->approved schema record; no target/evaluator parameter | A |
| schemas.py | validate_record(record); canonical_bytes(record); hash_record(record); validate_manifest_binding(approval_receipt,manifest) | A |
| sensitivity.py | enumerate_blocks(chronological_residuals)->every within-run block; diagnose(immutable_issuance)->separate full profile and summary; bind_diagnostics(issuance_hash,artifact_hash) | B |
| evaluation.py | reveal_target(key,source_index)->evaluator-only labels; score_exact(record,target)->pinball/interval fields; denominator_ledger(all_records,labels); aggregate_races(scored)->exact macro/micro/LOO | C |
| independent_reconciliation.py | reconcile(manifest,issuance,diagnostics,evaluation)->independent membership, ranks, admission, block enumeration, labels, scores, denominator and hash checks | C |

Interfaces are planning contracts, not implemented functions. A's origin view
must not contain current target LapTime/C_R/pit/weather or later fields. The loader
may own raw source files but only the restricted view enters issuance. Historical
target metadata is permitted only after its recorded completion. Keep input hash
metadata outside predictive features. Read B0 rows only from existing ledgers;
do not decode B1/B2/S1 performance or oracle artifacts for method selection.

## 3. Phase A — deterministic estimator and issuance logic

### Calculation and decision order

1. Verify owner receipt, exact approved contract hashes, source allowlist, parent
   identities and historical freeze bindings before reading scientific rows.
2. Preserve original JSON numeric tokens and reject duplicate object keys, invalid
   grammar, nonfinite tokens or any silent numeric capacity/precision loss. Never
   use a default float loader for LapTime. Decimal context must trap inexact/rounded
   operations or use exact integer coefficients; no default-context rounding.
3. Traverse sessions in the manifest order and origins by approved time/driver/lap/R
   order. Keep invalid-time origins as UNKNOWN with deterministic placement.
4. Reconstruct unchanged context and maximal H_n; terminate at first missing,
   unknown/nonadjacent/incompatible link, never skip/rejoin. Independently compare
   parent recovery/context with saved records; do not modify parent algorithms.
5. For each historical link verify B0's own prefix and issuance; source target
   confirmed, historical C_R supported, both endpoints inside H_n, j<n, j+1<=n,
   target_end<=cutoff. Record equality separately under zero-delay convention.
6. Exact experimental error is original target token minus origin token; preserve
   historical forecast/error token separately. IEEE-754 audit difference is an
   exact rational diagnostic, never an equality or sensor-resolution threshold.
7. Apply structural eligibility/UNKNOWN first; then empty/singleton, exact ranks
   and tie geometry, strict-side witnesses, collapsed tails and positivity.
   Collect applicable abstention reasons without consulting current target labels.
8. Retain original support and NOT_VALIDATED labels; issued records are only
   MODEL_BASED_EXPERIMENT/EXTRAPOLATED_AGE. Null all quantile/interval fields on
   abstention; no fallback to earlier stint, different R or a normal interval.
9. Validate schema/counts/canonical strings and serialize immutable issuance bytes
   before a separate evaluator can reveal n+1. Hash externally, not self-referentially.

### Proposed artifacts and acceptance

Phase A synthetic-test output root: `reports/task9_implementation/phase_a/<attempt_id>/`.
Files: test_results.json, numeric_cases.json, synthetic_issuance.jsonl,
synthetic_issuance_index.json, provenance_cases.json, gate_state.json,
preservation.json, code_manifest.json and acceptance.json; STOP.json only on failure.
No real 23-race issuance artifact is authorized by Phase A implementation/testing.
Read-only historical provenance integration, if separately included in owner
authorization, produces identity/count checks only; no real quantile forecasts.

Require all current unit/property/integration checks PASS with explicit counts,
independent hand/exact-arithmetic fixtures, deterministic bytes, complete all-origin
accounting and unchanged protected hashes. Empty, singleton, extrema, ties,
collapsed range and nonpositive outputs must give the intended distinct reason.
Invalid sources/numeric schema/leakage must STOP, not pass as abstention.
No production Phase A acceptance claim from existing feasibility or Task 8 tests.

## 4. Phase B — sensitivity diagnostics

Prerequisite: separately reviewed Phase A acceptance and new Phase B authorization.
Consume immutable issuance/residual provenance, never relaunch A or alter its bytes.
Partition by genuine adjacent numbered residual links; do not close gaps or sort
values to discover temporal blocks. Enumerate all b=1..L and all start positions
inside each maximal run, without wrapping. Remove keys from diagnostic multiset,
keep original anchor, calculate exact Type 1 differences and all tie/rank metadata.
Empty remainder is null/EMPTY_REMAINDER. Record counterfactual failed admission,
not a filtered subset. Summarize per b/quantile with defined/undefined counts and
exact extrema; no CI, stability threshold, weighting or model/window selection.
Abstained origin status is NOT_RUN_ABSTAINED. Diagnostics bind to issuance hash
via a new index; do not fill the original issuance's null diagnostic fields.

Synthetic output root: `reports/task9_implementation/phase_b/<attempt_id>/`.
Files: sensitivity_blocks.jsonl, sensitivity_summary.json,
sensitivity_binding_index.json, test_results.json, gate_state.json,
preservation.json, code_manifest.json and acceptance.json; STOP.json on failure.
Acceptance: exact block count for each run L is L*(L+1)/2; no duplicate/missing
blocks; no block crosses a gap; empty remainder not zero; all signed differences
and summaries independently checked; repeated/tied values and near-total deletion
reported faithfully; original A artifact hashes unchanged. No scientific real-run
sensitivity computation is enabled by this implementation-test acceptance.

## 5. Phase C — retrospective internal evaluation

Prerequisite: accepted A/B code and explicit C implementation/test authorization.
First implement evaluator/reconciler and test using synthetic targets. Actual
all-23 retrospective issuance, sensitivity and evaluation require a further
scientific execution authorization binding accepted code and frozen design hashes.
Do not treat approval of the input manifest as a launch seal.

Target reader is isolated from issuance. It reveals actual numbered n+1 only after
record hash commitment, retaining CONFIRMED/QUARANTINED/ABSENT/AMBIGUOUS and C_R.
Retain all denominator predicates ALL,E,U,K,H,N,A,F,I,O,C,S and all-origin cross-tabs.
S=E & F & I & O & C. Unknowns, failed pipelines, normal abstentions and unobserved
targets are distinct. Incomplete required pipeline work blocks acceptance; do not
quietly evaluate a favorable partial run. Spain remains in the universe, with
missing weather UNKNOWN and any undefined scores null. No inference of fixed 22
contributing races for this new experiment.

Score 1/10,1/2,9/10 pinball exactly; equal three-level mean primary. Interval
score alpha=1/5, inclusive coverage, width, median MAE, equality and strict miss
counts secondary. Per-level loss sums use exact decimals; three-level sums,
means/proportions/macro/micro use reduced rationals. Preserve the approved schema's
integer numerator/denominator as exact JSON integer tokens; every consumer must
parse arbitrary-size integers without float conversion or reject unsupported capacity.
Do not silently replace approved integer fields with strings or truncate their values.
Propose six decimals, HALF_EVEN, for display only; never feed display rounding
back into scoring/admission. Owner can review this presentation choice separately.
No fitted calibration, performance selection, best-R choice or IID intervals.

Synthetic output root: `reports/task9_implementation/phase_c/<attempt_id>/`.
Files: target_revelation.jsonl, scored_quantiles.jsonl, denominator_ledger.jsonl,
denominator_summary.json, race_scores.json, macro_scores.json, micro_scores.json,
coverage_sharpness.json, leave_one_race_out.json, test_results.json,
reconciliation_result.json, gate_state.json, preservation.json,
code_manifest.json and acceptance.json; STOP.json on failure.

Only after separately authorized real execution, proposed immutable new root is
`outputs/task9_internal/<new_run_id>/`. Artifacts: run_manifest.json,
phase_a/issuance.jsonl, phase_a/issuance_index.json,
phase_b/sensitivity_blocks.jsonl, phase_b/sensitivity_summary.json,
phase_b/sensitivity_binding_index.json, phase_c/target_revelation.jsonl,
phase_c/scored_quantiles.jsonl, phase_c/denominator_ledger.jsonl,
phase_c/denominator_summary.json, phase_c/race_scores.json,
phase_c/macro_scores.json, phase_c/micro_scores.json,
phase_c/coverage_sharpness.json, phase_c/leave_one_race_out.json,
reconciliation/reconciliation_result.json, input_manifest.json,
code_manifest.json, gate_state.json, preservation.json,
internal_research_freeze_manifest.json and internal_research_receipt.json.
Every phase keeps attempt/log/failure metadata; no old output directory reuse.

Acceptance: exact scored membership, source accounting and all denominator cells;
proper-loss hand fixtures including exact zero, signs, boundary ties and N=0/null;
macro equal-race versus micro pooled fixture deliberately giving different answers;
null propagation in leave-one-race-out; independent reconciliation PASS; stale/wrong
identity/mutated artifact refusal; deterministic rebuild; protected preservation.
Acceptance is execution-integrity acceptance, not a calibration/performance threshold.

## 6. Required tests and independent verification

Use standard unittest and deterministic exhaustive small-fixture property checks;
no new property-testing dependency is necessary. A seeded finite generator may
extend fixtures with seed/range recorded, not supply inferential evidence.

Unit tests: exact JSON token parsing/exponent/negative zero/trailing zeros/invalid
grammar/overflow protection; integer rational rank boundaries m=0,1,9,10,11;
all ties/partial ties/collapsed tail/nonpositive candidate; source joins/duplicates;
own-prefix/cutoff before/equal/after; gap/episode/weather/stint/compound/R reset;
schema/null/canonical bytes; binary-audit difference without rewriting originals.

Properties: Type 1 permutation invariance, order monotonicity, multiplicity
preservation, positive translation equivariance and exact scale-equivariance
for core numeric values (not a permission to scale the estimator); equivalent
decimal lexical forms give equal values but keep their original tokens; repeated
serialization round-trips exact values. Mutation of query target/future information
cannot alter earlier issuance; admitted past mutation must affect appropriate
numeric values. New source row order must not resolve contradictory event ties.

B tests: brute-force subsets versus block enumeration on small runs, sum L(L+1)/2
identity, multi-run gaps, b=1/b=2/full-run deletion, duplicate errors, counterfactual
screen failure, empty remainder, immutable issuance/index binding and determinism.

C integration/negative tests: source-target discrepancy; missing/null error reject;
valid numeric zero accept; absent/malformed/stale/wrong-run reconciliation reject;
post-reconciliation mutation reject; hash/contract/authorization drift; partial
run refuses finalization; output path collision; first failure prevents later gate.
Any relevant historical suite rerun needs recorded actual counts; never inherit PASS.

Independent reconciliation must not import production numeric/provenance/issuance/
sensitivity/evaluation functions or merely reread their summaries. Proposed
independent path uses raw-token parsing and Fraction/integer arithmetic, separate
source/context membership reconstruction, rank-by-count checks and small-fixture
reference enumeration. It derives denominators and labels from source/evaluator
identities independently and recalculates all metric sums/macro/micro/LOO.
Schema utilities may be shared only for transport, not for scientific decisions.
Bind experiment, approved-design receipt, input hashes, accepted code, output
hashes and evaluator identities; reject anti-replay/mutation with distinct reasons.

Proposed Task 9 stages: ISSUANCE_COMPLETE -> SENSITIVITY_COMPLETE ->
INTERNAL_EVALUATION_COMPLETE -> INDEPENDENT_RECONCILIATION_PASS ->
INTERNAL_RESEARCH_FROZEN. New Task 9 states do not rewrite Task 8 PRIMARY_FROZEN.
No freeze before mandatory independent PASS; freeze binds reconciliation hash.

## 7. STOP, recovery and phase handoff

Each mandatory gate runs separately and is awaited; explicit result, timeout and
missing/malformed-result handling. First failure writes STOP where possible;
subsequent dependent gates NOT_RUN. No prequeued acceptance batch. Read-only inputs
remain unchanged on any failure. Normal rank/context abstention remains distinct.

Mandatory STOP includes future leakage, source/hash/provenance ambiguity, numeric
precision loss, unsupported transport, support promotion, hidden threshold,
schema/count/contract mismatch, forbidden oracle/2024 access or unauthorized launch.
Rollback strategy: isolated candidate/code checkout plus new output root, no
automatic canonical installation and no source writes. Preserve failed artifacts;
do not delete or overwrite a failed run. Code delivery, if later authorized, uses
exact allowlist, pre/post hashes, verified backups, mutation journal and restoration
verification. Restore code only under explicit delivery scope; never rewrite
scientific evidence to make it pass. No restart/import of failed scientific output
without separate audited continuation authorization.

Phase handoff receipt binds accepted code, tests actually executed, protected
hashes and output identities. B does not start when A fails or lacks approval;
C does not start when B fails or lacks approval. Implementation can finish with
unfavorable feasibility or performance; no tuning is implied.

## 8. Authorization states and exact next owner decision

| State | Current value | Permission |
| --- | --- | --- |
| READY FOR EXPERIMENTAL IMPLEMENTATION DESIGN | YES, owner-approved bounded design | Planning/readiness only |
| IMPLEMENTATION AUTHORIZED | NO | Requires explicit phase and file allowlist approval |
| EXECUTION AUTHORIZED | NO for scientific historical issuance/evaluation | Requires accepted implementation and separate execution seal |
| EMPIRICALLY VALIDATED | NO / NOT_VALIDATED | Fresh data/calibration criteria not authorized or demonstrated |

Next requested authorization: Phase A implementation only, under the proposed
file-change manifest, with synthetic unit/property tests and, if explicitly
included, read-only historical provenance/membership integration without real
quantile output. No B/C implementation or all-23 scientific execution follows
automatically. Owner reviews the implementation plan before granting that scope.

Remaining risks: conditional age/state transport, shared-endpoint/additional
dependence, scarce local tails, availability selection from geometry/collapse,
weather/recovery proxies, hindsight corrections, upstream measurement unknown,
decimal runtime capacity and expensive full block output. Performance/storage
optimizations may preserve exact results but cannot prune blocks or shorten history.
These are risks to investigate, not permission for model changes or calibrated claims.
