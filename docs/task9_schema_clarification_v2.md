# Task 9 — Schema clarification v2: rational serialization bounds

Version: `task9-schema-clarification/2.0.0`; 2026-10-11.
Authority: owner message TASK 9 SCHEMA CLARIFICATION V2: SAFE-INTEGER BOUNDS.
Scope: documentation and numeric-contract feasibility only; implementation not resumed.
Limits APPROVED. Mandatory binary-audit representation incompatibility IDENTIFIED.
Recommendation: STILL BLOCKED for complete required-record representation.

## 1. Immutable original chain

Effective chain: original frozen design + original evaluation manifest + original
owner approval receipt + schema clarification v1 + schema clarification v2.
Each clarification has its own receipt binding the document and predecessors.
Original design SHA-256:
`0dbec24d722876ed76c5c596f0181c98fb06c9d1a7b2d6813a7814c367e937ce`.
Original evaluation manifest SHA-256:
`c1fcb248592316b6c0e6c1cf048c816f5f3a94c8050937155b5a50cd2813632f`.
Original approval SHA-256:
`694a929e10cda50b7f630a9c743c93267a38d3e639045b77ed8b9135fa51b0e2`.
V1 document SHA-256:
`dcf60dfe4ba9085cf87875bb90c99f1017fc0744ba20702401369c1ecbde8f97`.
V1 receipt SHA-256:
`cd64d51037d609d08b5267571bcd5c63adcbc72642dd3ff6ee59b48ed2e9c273`.
All five originals remain byte-identical. Historical STOP receipts remain unchanged.

## 2. Approved exact limits and normalization order

Let M=9007199254740991 (=2^53-1). Serialized rational objects use JSON integer tokens:
numerator in [-M,+M]; denominator in [1,M]. The limits are interoperability
requirements, not source timing resolution, tail precision or statistical thresholds.
Decimal quantities remain exact decimal strings; original raw source tokens remain
separate provenance. Historical binary values and frozen results are never rewritten.

For an internal rational constructed using arbitrary-precision integers:
1. Reject zero denominator.
2. Normalize sign so denominator is positive.
3. Reduce numerator and denominator by their exact GCD; canonical zero is 0/1.
4. Check the normalized components against the approved bounds.
5. Serialize exact JSON integer tokens only if within bounds; otherwise explicitly
   reject. No float intermediate, rounding, clipping, coercion or string fallback.

This v2 explicitly supersedes v1 section 3's requirement to apply an interoperability
range check to raw components before normalization. Raw internal components may
exceed M and reduce into the supported range: 18014398509481982/2 reduces to
9007199254740991/1 and passes. This is exact normalization, not silent rounding.
Resource/invalid-token failures must still fail closed; no arbitrary resource limit
is reclassified as a statistical threshold. Canonical wire denominator is positive.
These stated bounds apply to rational components; no new bound on unrelated ID/count
fields is inferred. V1's rational-object/decimal-string interpretation remains intact.

## 3. Compatibility by field and numeric layer

| Field / layer | Assessment |
| --- | --- |
| Exact source subtraction, decimal residual ordering/ties, B0 anchor, Type 1 selected values and predictive quantiles | Compatible in principle: these experimental quantities serialize as exact decimal strings, without rational-component bounds |
| Fixed levels 1/10, 1/2, 9/10 and interval level 4/5 | Compatible: reduced integer components fit |
| rank_spacing=1/m | Fits if normalized denominator m<=M; not an effective-N statement or approved minimum-history rule |
| Exact rational score/mean/macro/micro fields planned for Phase C | Require individual checks after normalization; no universal guarantee for every possible input; Phase C remains prohibited here |
| residual_history.residuals[*].binary_reconstruction_difference_s | Mandatory exact rational audit field can exceed M even for finite positive millisecond-grid duration tokens; concrete incompatibility below |

The core decimal estimator's arithmetic is distinct from the binary-audit diagnostic.
The diagnostic is not a forecast input, tie tolerance or sensor-accuracy correction.
Its representational failure does not invalidate exact decimal values, but the
original approved schema makes the field mandatory and provides no alternate type.

## 4. Concrete normalized counterexample for the mandatory audit field

This is a mathematical numeric-contract witness, not a historical-data finding,
synthetic estimator run, fitted forecast or quantile computation. No race/session
source rows were read to construct it. Illustrative positive source tokens are
`50.000` and `50.001`, both on the observed stored 0.001-second grid.

Their exact decimal duration difference is 1/1000, output decimal string "0.001".
Binary64 parsing and subtraction give historical binary error token
`0.0009999999999976694`, whose exact binary rational is
`140737488355 / 140737488355328`.

Frozen design section 5 requires the audit field to contain binary error minus
exact decimal residual. Its exact value is:

`140737488355/140737488355328 - 1/1000`
`= -41/17592186044416000`.

The denominator is 2^47*125. GCD(41,2^47*125)=1, so reduction cannot shrink it.
`17592186044416000 > 9007199254740991`. Numerator fits; denominator fails.
This remains a failure AFTER exact normalization. Sign/zero rules cannot fix it.

Independent checks: decoding the double's exponent/significand and reducing via
BigInteger agrees with the separate integer derivation: 2^47/1000 has nearest
integer 140737488355; the difference is -328/(2^47*1000), reducing to the same
-41/(2^47*125). Neither path calculates a Type 1 value or issues any forecast.
The witness is recorded as documentary expressions, not as a purported valid
experimental rational object or an alternative wire encoding.

The counterexample shows lack of universal representability under the permitted
source domain. It does NOT prove that an actual authorized 2025 residual currently
fails, or count affected historical records. Historical integration was not run.

## 5. Required rejection and unresolved complete-record compatibility

Under v2 the witness must be explicitly rejected for out-of-range normalized audit
components. Original design sections 2/8 treat unsupported numeric capacity as
mandatory STOP, not ordinary scientific abstention. This task does not relax that.
There is no ambiguity about limits or normalization order now; the remaining blocker
is that mandatory exact binary-audit output is not always serializable under them.

No workaround is implemented or prescribed: do not remove the field, make it null,
approximate it, use strings, enlarge limits, relax STOP or modify historical binary
errors without a distinct owner-approved contract change. Fail-closed rejection is
well-defined, but does not demonstrate that every otherwise admissible complete
record can be emitted. Owner review must decide whether this incompatibility is
accepted or a further scoped contract amendment is required before resume readiness.
No additional data access or implementation is implicitly authorized by that review.

## 6. Current authorization and preservation

Phase A BLOCKED; implementation NOT_AUTHORIZED_TO_RESUME; scientific execution
NOT_AUTHORIZED; empirical validation NOT_VALIDATED. Task 8 CLOSED VERIFIED;
Sprint 2 ACTIVE. No Phase A source file, estimator tests, quantile forecast,
Phase B/C, fitting, calibration, oracle or 2024 access occurred here.
The v2 receipt binds exact document/predecessor hashes, the approved limits,
post-normalization rule and this compatibility decision. Independent documentation
verification checks the chain and only authorized documentation/status changes.
Historical v1 and STOP decisions remain unchanged; current capacity ambiguity is
resolved, current mandatory-field incompatibility is recorded separately.
