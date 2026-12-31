# Task 9 — Schema clarification v3: dedicated binary-audit rational strings

Version: `task9-schema-clarification/3.0.0`; 2026-10-11.
Authority: explicit owner TASK 9 SCHEMA CLARIFICATION V3 decision.
Scope: documentation and independent numeric verification only.
Recommendation: RESUME READY for Phase A schema compatibility; implementation
remains NOT_AUTHORIZED_TO_RESUME until a separate owner instruction.

## 1. Immutable effective contract chain

Original frozen design + original evaluation manifest + original approval receipt
+ clarification v1 + clarification v2 + this clarification v3. The accompanying
receipt binds the exact hashes of all predecessor documents and receipts. V3
overrides only the wire type of the named diagnostic field; V2's bounds and
after-normalization rule continue to govern every estimator rational field.
Prior design, manifest, approval, V1, V2 and historical STOP files remain unchanged.
Their original status/recommendation text remains historical evidence.

## 2. Exact type definitions and field scope

### SafeIntegerRational — unchanged V2 estimator type

Exactly two members: numerator and denominator, both JSON integer tokens.
Numerator in [-9007199254740991,9007199254740991]; denominator in
[1,9007199254740991]. Reject Boolean, string, null, decimal-point and exponent
tokens. Internally normalize arbitrary-precision integers by sign/GCD first,
with zero 0/1, then check the normalized components before serialization.
Out-of-range values explicitly reject; no rounding, clipping or string fallback.
Canonical wire denominator is positive and fraction reduced.

### BinaryAuditRationalString — new dedicated diagnostic type

Only `residual_history.residuals[*].binary_reconstruction_difference_s` uses
this type. Exactly two members, both JSON strings:
`{"numerator":"-41","denominator":"17592186044416000"}`.
Numerator grammar: `0|-?[1-9][0-9]*`; denominator grammar: `[1-9][0-9]*`.
Patterns are whole-string matches, ASCII digits only. Reject whitespace, plus
sign, leading zeros, negative zero, decimal point, exponent, numeric tokens,
null, Boolean, additional/duplicate keys and nonpositive denominator.
Sign belongs only to numerator. Parse/operate with arbitrary-precision integers;
reduce exactly by GCD with positive denominator. Canonical zero is
`{"numerator":"0","denominator":"1"}`. A wire object must already be canonical;
equivalent noncanonical strings are not accepted through permissive coercion.
No V2 safe-integer bound applies to this dedicated type. Resource failure must
fail closed without truncation, approximation or silently changing type.

### ExactDecimalString — unchanged experimental values

LapTime, experimental residuals, B0 anchor and quantiles remain canonical exact
base-10 decimal strings under the original numeric policy. Raw source number
tokens remain separate lexical provenance. Historical binary forecast/error
tokens are retained without modification. Decimal comparison/equality/ties and
Type 1 selection never use binary-audit diagnostics or reconciliation tolerances.

The audit is decoded historical binary64 error minus exact decimal residual.
It cannot influence residual ordering, quantiles, admission, abstention or scoring.
Invalid mandatory diagnostic representation remains an integrity STOP; that is
schema enforcement, not a numerical diagnostic-driven scientific decision.

## 3. Independently verified counterexample

This is a numeric-contract witness, not an estimator run or historical finding.
Exact binary64 decoding gives:

- `50.000` -> 50/1.
- `50.001` -> 7037015155254755/140737488355328.
- Their exact binary operand difference and actual binary64 subtraction both
  equal 140737488355/140737488355328.
- Decoding the historical-style token `0.0009999999999976694` gives that same
  binary fraction.
- Exact decimal subtraction is 1/1000. Diagnostic difference is therefore
  -41/17592186044416000, GCD=1.

A separate integer proof computes floor(2^47/1000)=140737488355 and reduces
(1000*140737488355-2^47)/(1000*2^47) to the same fraction. No discrepancy found.
This denominator exceeds V2 but fits BinaryAuditRationalString exactly.
No historical residual rows were inspected or modified to construct the witness.
The stored 0.001-second grid does not prove upstream measurement resolution.

## 4. Other mandatory Phase A fields: capacity assessment

| Fields | Capacity conclusion |
| --- | --- |
| numeric.levels and numeric.tail_geometry[*].tau | Fixed 1/10,1/2,9/10 fit V2 |
| prediction.interval_level | Fixed 4/5 fits V2 |
| numeric.rank_spacing | 1/m fits when m<=M; m=0 has no rational spacing |
| LapTime/residual/anchor/quantile/time decimal quantities | Exact decimal strings; no rational safe-integer limit |
| Rank, tie counts, IDs, ages and provenance | Retain original types; no new rational encoding or unrelated count bound inferred |

The rank-spacing domain needs an explicit distinction: hypothetical m=2^53
would require 1/9007199254740992 and must reject under V2. V3 does not exempt
this field. This is not the ordinary-duration binary-audit incompatibility:
for the declared finite input set, source file byte lengths provide a conservative
upper bound on the number of distinct JSON lap rows and hence local residuals.
Each row occupies at least one byte; membership cannot duplicate rows or borrow
across sessions. The independent verification records those file lengths and
checks each against M, without reconstructing histories or calculating forecasts.
Synthetic future implementation must check actual m, list length and provenance,
and explicitly STOP on any out-of-capacity rational. No universal unbounded-history
representability claim is made; no empirical residual count is inferred from bytes.

No other mandatory Phase A rational quantity requires the large binary64/decimal
difference denominator. Phase B/C diagnostic scores and rational aggregates are
outside this amendment and need separate capacity checks/authorization later;
V3 does not broaden their schema. This audit is not runtime acceptance of code.

## 5. Readiness, preservation and remaining limits

V3 resolves the specifically identified mandatory binary-audit capacity blocker.
The effective Phase A numeric/schema contract is RESUME READY with fail-closed V2
capacity checks intact. Existing Phase A authorization is not automatically resumed.
Phase A remains held/BLOCKED pending explicit owner resume; scientific execution
NOT_AUTHORIZED; empirical validation NOT_VALIDATED. Task 8 CLOSED VERIFIED and
Sprint 2 ACTIVE. No source implementation, estimator tests, quantile forecasts,
Phase B/C, historical experiment, calibration, oracle or 2024 access.

Remaining implementation requirements: token-preserving exact decimal arithmetic,
lossless integer/string parsing, canonical validation, provenance/cutoff checks,
diagnostic isolation, deterministic serialization and synthetic acceptance tests.
Unknown source measurement accuracy, dependence and unverified full-suffix transport
remain scientific limitations; this schema amendment does not resolve them.
