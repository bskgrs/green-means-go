# Task 9 — Owner schema clarification amendment

Amendment version: `task9-schema-clarification/1.0.0`; 2026-10-11.
Authority: owner message TASK 9 PHASE A SCHEMA CLARIFICATION & CONTROLLED RESUME.
Scope: documentation only; no implementation authorization is resumed here.
Wire-format conflict: RESOLVED. Numeric capacity specification: OWNER DECISION REQUIRED.
Recommendation: STILL BLOCKED pending the explicit supported integer range.

## 1. Original immutable contract identity

| Original document | Original SHA-256 |
| --- | --- |
| docs/task9_final_experimental_design.md | 0dbec24d722876ed76c5c596f0181c98fb06c9d1a7b2d6813a7814c367e937ce |
| docs/task9_internal_evaluation_manifest.json | c1fcb248592316b6c0e6c1cf048c816f5f3a94c8050937155b5a50cd2813632f |

The original owner approval is reports/task9_design_approval.json, SHA-256
694a929e10cda50b7f630a9c743c93267a38d3e639045b77ed8b9135fa51b0e2.
All three files remain byte-identical. This amendment is additive, not a replacement.
The amendment receipt binds this document, these originals and historical STOP.

## 2. Exact conflicting clauses and authoritative interpretation

Original design section 5, lines 158-159:
`canonical base-10 seconds string, rational is {numerator:integer,denominator:positive`
`integer}; count is nonnegative integer. Nonterminating aggregation uses rationals.`

Original design section 5, lines 200-201:
`fixed field schema, deterministic arrays, no NaN/Infinity, decimal/rational strings`
`as above; hash exact bytes with SHA-256. No runtime DateTime coercion or float`

Implementation plan lines 154-155:
`integer numerator/denominator as exact JSON integer tokens; every consumer must`
`parse arbitrary-size integers without float conversion or reject unsupported capacity.`

Owner-approved interpretation: rational fields are JSON objects, for example
{"numerator":1,"denominator":10}. Both components are JSON integer tokens,
not strings and not floating-point JSON values. The ambiguous design phrase
"decimal/rational strings" refers only to decimal string values and does not
replace rational objects. The underlying statistical method and field names
remain unchanged. Original lines are not edited.

## 3. Effective schema constraints

- A rational has exactly numerator and denominator, with integer-token values;
  Boolean, null, string, decimal-point or exponent-form JSON values are invalid
  rational components, even if numerically integral. Denominator is strictly
  positive. A negative denominator is rejected, not accepted through coercion.
- Exact deterministic rational canonicalization keeps the sign in numerator,
  uses positive denominator and reduces by GCD wherever the original schema
  permits; canonical zero is {"numerator":0,"denominator":1}. No approximate
  conversion, float intermediate or alternate string encoding is permitted.
- Decimal quantities are JSON strings representing exact base-10 values. Source
  raw LapTime number tokens are retained separately as original lexical evidence.
  Source JSON numbers are not reinterpreted as experimental decimal output numbers.
- Decimal subtraction, comparison, equality, tie multiplicity and Type 1 order
  statistics use exact arithmetic, without jitter or artificial rounding.
- Integer serialization and parsing must be lossless. Unsupported values are
  rejected, never rounded/coerced or converted to strings as a fallback.
- Bounds checks must validate raw integer-token capacity as well as canonical
  output components; GCD reduction is not permission to accept an unsupported
  input representation silently. No runtime default safe range is assumed.
- Canonical object ordering, UTF-8/no BOM, deterministic arrays, null on
  abstention and all original scientific/support/time rules remain unchanged.

These describe the approved semantic constraints. Exact integer lower/upper bounds
are intentionally UNRESOLVED; they cannot be manufactured from implementation choice.

## 4. Remaining capacity decision

The owner requires an explicitly supported safe-integer range but has not supplied
numeric bounds. The original plan allowed exact arbitrary-size integer parsing or
capacity rejection; this amendment requires a declared range before implementation.
Do not silently assume a 32-bit, 64-bit, binary64 interoperable or arbitrary-size
range, or change the frozen method to make selected bounds convenient.

Owner must specify:
1. Supported rational numerator interval and positive denominator upper bound.
2. Whether the same range applies to other schema integer fields (counts/ranks/IDs).
3. A uniform rejection rule at parsing and output, including required audit rationals.

This matters especially for binary_reconstruction_difference_s: the original
contract requires the exact rational difference between a decoded historical
IEEE-754 binary64 error and exact decimal residual. Its denominator can be much
larger than the lap-count denominators. Small interoperability bounds may therefore
reject otherwise ordinary records. Do not omit this field, replace it with null,
approximate it or relax rejection without another owner-approved amendment.
No actual historical error values or forecasts were computed in this task.

The remaining question is a numeric-capacity boundary, not tail precision,
measurement accuracy or calibration. No new statistical threshold is proposed.

## 5. Effective contract chain and authorization

Original frozen design + original frozen evaluation manifest + original owner
approval receipt + this owner-approved interpretation + this amendment receipt.
Only the ambiguous rational wire-format interpretation is superseded. All other
original scientific, source, provenance, abstention and frozen-hash constraints
remain in force. Future implementation must verify every link by SHA-256 and
require the eventual owner-approved capacity specification and explicit resume.

Historical STOP remains FAIL_STOP, reason RATIONAL_WIRE_FORMAT_AMBIGUITY.
Current assessment resolves that historical ambiguity without editing its record.
Phase A implementation authorization had been granted by the owner but execution
is held at preflight; this documentation step does not resume it automatically.
No implementation files/tests/quantile forecasts are created or run here.
Scientific execution NOT_AUTHORIZED; empirical validation NOT_VALIDATED.
Task 8 CLOSED VERIFIED; Sprint 2 ACTIVE; oracle/2024 remain untouched.

Current recommendation: STILL BLOCKED until numeric capacity is explicitly approved,
then independently review whether RESUME READY can be recorded. Even RESUME READY
is not the separate owner instruction to resume implementation.
