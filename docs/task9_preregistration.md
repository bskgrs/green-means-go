# Task 9 — Experimental preregistration and readiness proposal

Design version: `probabilistic-pace-preregistration/0.1.0`; 2026-10-11.
Status: PROPOSAL FOR OWNER REVIEW. Implementation gate: EVIDENCE REQUIRED.
Numeric convention: OWNER APPROVED, future experimental methodology only.
Task 8 CLOSED VERIFIED; Sprint 2 ACTIVE. No implementation or execution supplied.

## 1. Fixed experiment and authorization boundary

Retain the h=1 actual numbered next completed driver lap, the Task 4 conditional
estimand given Q_R=1 and C_R=1, recorded completion-time origin, zero-delay
cutoff equality, all four separate R0-R3 definitions and unchanged parent
support/history contracts. Final corrected snapshots remain retrospective proxies.
Current target C_R and target outcomes cannot enter issuance. Source missingness,
completion, eligibility, support, uncertainty availability and scoring are separate.

Locked baseline specification:
`B0_LOCATION_LEVEL0_TYPE1_DECIMAL`: origin source LapTime anchor plus the unweighted
Type 1 quantiles of the full admissible Level 0 signed prequential B0 residual set.
Levels are exactly 1/10, 1/2 and 9/10. No window selection, decay, symmetry,
recentering, outlier removal, normal fit, cross-context borrowing or recalibration.
The median can differ from B0. This defines a probabilistic reference baseline;
there is no distinct competing probabilistic method in this initial proposal.
B0 point MAE is descriptive, not a probabilistic skill comparison. Future
comparators need separate preregistration and exact matched issuance/scoring keys.

The specification is locked against discretionary model changes. Precision,
admission policy and evaluation manifest remain proposed until owner approval;
this document is not an execution-ready preregistration or an implementation permit.

## 2. Approved exact-decimal numeric convention

Read original JSON number tokens for source snapshot LapTime, keyed by snapshot
SHA-256, source row index, session, driver and lap. Interpret the full finite
JSON decimal number, including exponent if present, as an exact base-10 value.
Do not parse through float/double before creating the decimal. Numeric equality
ignores insignificant trailing zeros and equates signed zero. Preserve the original
token separately. A decimal implementation must reject unsupported precision,
scale, exponent or overflow; it must not silently truncate to runtime capacity.

Historical B0 is still the frozen original forecast. Verify its issued identity,
own-origin information cutoff and equality to the origin source value under the
existing provenance checks. For this persistence baseline the new experimental
residual is exact decimal target-source LapTime minus exact decimal origin-source
LapTime. Do not reinterpret a historical forecast token as higher-precision source
data or apply this rule to another model. Missing or conflicting source joins fail.

Keep distinct fields for original snapshot tokens, exact decimal anchor/residual,
historical binary forecast/error, their diagnostic difference, source/run identities
and numeric-policy version. Historical binary records and Task 8 scores stay intact.
Binary reconstruction tolerance is only an integrity check; it is never an equality,
measurement-resolution or quantile-precision rule.

Sort exact numeric residual values ascending, with repetitions retained at full
weight. For m>0, use exact rational rank arithmetic:
`k10=ceil(m/10)`, `k50=ceil(m/2)`, `k90=ceil(9*m/10)`.
Select the kth value, then add the exact source anchor. No interpolation, fuzzy
comparison, jitter, deduplication, artificial rounding or binary rank multiplication.
Tie order may use residual identity for deterministic provenance; it cannot change
values or weights. Report m, k, count strictly below/equal/above, distinct values
and the tie block's first/last rank for every level. m=0 produces null outputs.
Coincident quantiles are recorded as empirical collapse, never deterministic truth.
Crossing is a contract error. Nonpositive predictive quantiles require abstention;
numeric overflow/nonfinite values are errors, not clipping permission.

Future decimal output must use canonical decimal strings plus the original source
tokens and a schema numeric-policy identifier, avoiding a downstream float roundtrip.
Canonical strings have no redundant trailing zeros, normalized zero and explicit
seconds units. Runtime capacity and cross-runtime fixtures require later acceptance.
Time boundaries, Q/C, source completion and historical scoring are not redefined.

## 3. Precision distinctions and existing evidence

| Quantity | Established meaning | Unresolved boundary |
| --- | --- | --- |
| Stored LapTime representation | 25,479 non-null values in 23 saved external snapshots lie on observed 0.001 s grid | Not a guarantee for future inputs or a requested rounding grid |
| Upstream measurement | Timing/API-derived durations as processed by FastF1 | Sensor resolution, accuracy, revisions and per-row raw-message origin unverified |
| Parser representation | FastF1 3.8.3 string parser uses microseconds and truncates fractions beyond six places; laps use timedelta64[ns] | Occurrence of truncation in these sessions not established |
| Serialization | Snapshot converts duration to float seconds then JSON | Original timing lexeme and row-level reconstruction provenance lost |
| Historical arithmetic | Frozen B0/Task 8 binary subtraction and saved error values | Must remain unchanged |
| Experimental arithmetic | Approved exact decimal arithmetic on stored tokens | Describes stored source outcome, not latent true duration |

FastF1 can complete some LapTime values from sectors. The snapshots do not identify
all such rows. This limits source interpretation and live validity, but does not
prevent an explicitly stored-data exploratory experiment with unchanged confirmed
observation rules. No latent physical-time, sensor-accuracy or live feed claim is
permitted. A future measurement-resolution claim requires raw timing/provenance
and authoritative upstream evidence, separately authorized.

Prior read-only audit: 72,930 R-specific historical residual records; maximum
binary-versus-exact-decimal difference about 1.41e-14 s; 1,230 decimal error values
had multiple binary variants. Histories with repeated errors, binary versus decimal:
R0 953/1,284; R1 911/1,242; R2 879/1,201; R3 868/1,190. These histories overlap.
This is arithmetic bookkeeping evidence, not tail precision or independent N.
Audit was reported to the owner in conversation; no independent saved audit runner
or receipt is asserted. Future implementation tests must reproduce these diagnostics
from immutable tokens, not treat this narrative as executable acceptance.

## 4. Candidate exploratory tail-precision objectives

Separate a computational resolution objective, an origin-local sensitivity objective
and a predictive calibration objective. None establishes the others.

**Option A: exploratory resolution and stability admission (recommended for design).**
Prespecify a maximum probability-grid spacing g, required tail rank geometry and
an origin-local sensitivity budget delta in seconds. Require `1/m<=g`; report
tie blocks rather than pretending each rank is a distinct tail observation.
A candidate geometry screen requires at least one strictly lower residual than
the lower selected value and at least one strictly higher than the upper selected
value. This prevents direct extrema dependence, but proves neither independence
nor accurate tails; it may reject real discrete/constant histories. Owner must
approve whether this structural fragility screen is appropriate. No value of g
or delta has been selected from feasibility results.

For a dependence-respecting descriptive fragility diagnostic, compare the full-set
order statistic with those after removing each consecutive run of b residuals,
using only already revealed origin-local errors. Delta bounds the maximum absolute
change at each tail. The block length b needs prior substantive justification
from shared endpoints and additional dependence; one-step removal is incomplete.
This is a sensitivity stress test, not bootstrap, confidence interval or effective N.
It does not replace the full-set estimator or authorize a selected window. An
empty remaining set makes the diagnostic unavailable and requires abstention.
Values of g, delta, b and any age-span limit remain owner decisions. No stress
quantiles are computed during this documentation task.

**Option B: inferential precision admission (more demanding).**
Specify an acceptable uncertainty width in seconds for the conditional tail and
an approved dependence/sampling model providing a defensible estimation procedure.
Without such a model the precision state is UNASSESSED, not justified by large m.
This route remains unavailable; no iid binomial/order-statistic CI, effective-N
formula or automatic bootstrap is approved.

**Predictive evaluation objective, distinct from origin admission.**
For each quantile tau, report empirical proportions Y<q and Y<=q on the declared
scored population. A discrete quantile obeys the population bracket
`F(q-)<=tau<=F(q)`, not necessarily exactly tau strict exceedances. Propose a
tolerance epsilon for violations of this bracket, with lower/upper tails assessed
separately. Specify epsilon from acceptable probability error and the intended
research use before forecasts; it is not chosen to match observed coverage.
Any uncertainty around calibration estimates requires a separate dependence-aware
plan. Nominal central interval coverage is 80%; inclusive empirical coverage can
exceed 80% due to ties. Coverage is a diagnostic, not a standalone success test.

Seconds budgets should reflect the smallest tail-location difference meaningful
for the exploratory h=1 question. Probability budgets reflect tolerated tail
misstatement. No strategy utility, accuracy requirement, sufficient fresh sample
or monetary loss has yet been elicited, so numerical thresholds are not invented.

## 5. Proposed sufficiency and abstention decision

All checks use origin-permitted information, before evaluator access to target n+1.

1. Verify source/forecast identities and decimal parsing; ambiguity is an integrity
   STOP, not a smaller history or numeric fallback.
2. Require admitted origin and known required context under unchanged parent rules.
   UNKNOWN/outside cohort yields reasoned abstention with null uncertainty output.
3. Reconstruct the full maximal compatible suffix; both residual endpoints must
   lie inside it, their own B0 was issued, their target confirmed and C_R known
   conforming, completed <= cutoff. Report strict-before and equality separately.
4. Record raw m, unique physical transitions, distinct values, all three ranks and
   tail tie geometry, age min/max/span, origin-age extrapolation distance, sequence
   and episode identifiers, weather freshness and recovery distance. None is N_eff.
5. m=0: COLD_START. m=1: NO_TAIL_RESOLUTION. Record larger histories' extrema and
   empirical collapse. No minimum m beyond an approved geometrical/precision rule
   is inferred. Ties are not additional independent evidence.
6. Apply only the owner-approved Option A or B criterion. If a required diagnostic,
   numeric budget, block rule or interpretation is unresolved, precision remains
   UNASSESSED and probabilistic issuance abstains. Default is fail closed.
7. Tyre-age span must always be disclosed. If an owner-approved maximum span is
   exceeded, abstain on the whole suffix; do not truncate or select recent laps.
   If no cap is chosen, owner must explicitly accept full-suffix age transport as
   an exploratory assumption. Neither choice proves physical age comparability.
8. Require a separately authorized experimental transport path. Preserve strict
   support status. Passing descriptive screens sets at most
   PRECISION_SCREEN_PASSED_EXPLORATORY, never calibrated precision or strict support.

Abstention reasons must be nonexclusive and separate scientific insufficiency,
required-context unknown and pipeline failure. Support/precision/validation/issuance
fields must not be collapsed into a single success Boolean.

## 6. Dependence and transport assumptions

B0 errors share endpoints: e_j=Y_(j+1)-Y_j and e_(j+1)=Y_(j+2)-Y_(j+1).
The shared middle lap enters with opposite signs. Observed negative lag correlation
does not isolate this mechanism from additional temporal dependence. At origin n,
Y_n appears in both the latest observed residual and the future error with opposite
signs; a marginal historical ECDF need not equal the distribution conditional on I_t.
No fitted dependence correction or independence-based precision claim is authorized.

Required exploratory assumptions: useful local residual location/scale/asymmetry
transport to a later age; within-suffix regime compatibility; recovery episode
labels sufficiently informative for this exploratory task; weather class/freshness
adequate as a context screen; omission of fuel/traffic/management tolerable for this
bounded question; observed conforming outcomes not misleading for the conditional
target. These are hypotheses, not findings. Missing/nonconforming targets can be
informative; calibration applies only to the explicitly observed scored cohort.

Supported findings are reproducible memberships/cutoffs, observed local-history
counts, compatible metadata, mechanical endpoint sharing and representation/ties.
Stationarity, exchangeability, effective N, physical tyre identity, weather-state
equivalence, conditional calibration and cross-race transport remain unestablished.
No Level 1+ borrowing, cross-R pooling or claim of conformal coverage is permitted.

## 7. Proposed prospective computation/evaluation lock

Prospective here means each future experimental forecast record is finalized
before its evaluator reveals target n+1. Replaying inspected snapshots remains
retrospective pseudo-real-time, not fresh validation or live prospective evidence.

Before separately authorized execution, freeze an input allowlist/role ledger,
hashes, this approved design revision, numeric schema, admission parameters,
origin order, code identity and scoring specification. Permit only Australia
development and explicitly listed inspected 2025 sources; enumerate session
identities and existing source manifests without choosing races on performance.
For an all-23 historical internal review retain Spain and its weather UNKNOWN/N=0;
do not assume the future probabilistic scored set matches Task 8's 22 defined races.
Origin order is session schedule then origin completion time, driver/lap/R tie-break.
Reset history by session/driver/stint/episode and existing suffix break rules.

Separate origin adapter from evaluator: retain only admissible historical labels;
freeze issuance payload/hash first; then reveal actual numbered n+1. An unavailable,
quarantined or ambiguous target never becomes the next available lap. No future
mutation may alter an earlier payload; changing an admitted past value must affect
the relevant calculation. Hashing a full input file is provenance, not a predictor.

Primary per-origin score: mean of pinball losses at the three fixed levels,
`rho_tau(Y-q)=(Y-q)*(tau-1{Y-q<0})`, seconds; report each level too.
Secondary central interval score at alpha=0.20:
`(u-l)+10*(l-Y)*1{Y<l}+10*(Y-u)*1{Y>u}`.
Report width, median MAE, lower/upper misses, equality counts and inclusive coverage.
Scoring also needs an explicit exact-decimal calculation/aggregation serialization
contract before execution; pinball uses exact rational levels. Do not rewrite any
historical Task 8 scoring or quietly apply binary tolerances as tie equality.
Three quantiles support no full CDF, PIT, density, CRPS or other tail levels.

For each R and race separately publish all origins, retrospective eligible origins,
unknown cohort, required-context known, residual-available, precision-admitted,
forecastable, issued, observed, scenario-conforming and scored counts. Include a
full issuance x target status x C_R cross-tab and reason counts, preserving pipeline
failure/UNKNOWN/unsupported/abstention distinctly. Scored = admitted and issued
and confirmed observed numbered target and known conforming scenario. Publish all
intersection definitions; counts of separate margins are not scored denominators.
N=0 means null/NOT_ESTIMABLE. A future rule admitting few easy cases is not globally
better merely because conditional issued scores improve.

For R and metric separately, primary macro = equal mean of defined per-race mean
scores; micro = pooled mean over scored origins, secondary. Coverage is separately
macro per-race and micro, with numerators and denominators. List contributing and
undefined races. Future probabilistic paired deltas use exact keys and name the
reference; never compare unmatched cohorts or pretend point B0 has an interval.
Descriptive race stability/leave-one-race-out retain nulls and do not choose methods.
Predeclared diagnostics: R, race, driver/source-stint, compound, exact recorded age,
history length, age span, episode/recovery distance, rainfall and freshness. No
outcome-derived bins; new groupings need approval. Sparse strata are inconclusive.
Race macro does not make races independent; no iid lap CIs or automatic p-values.

Development: Australia and inspected 2025 findings, with contamination logged.
Calibration: none in the initial baseline; no mapping fitted. A later mapping needs
a disjoint chronological development/calibration/internal-evaluation plan frozen
before use, with complete session identities and no evaluation-label tuning.
Internal evaluation: locked inspected-data replay, explicitly exposed research.
Fresh validation: separately approved uninspected identities and precision/sampling
plan, still unselected and unexecuted. New splits cannot undo prior inspection.
2024 remains sealed; no oracle. No tuning, model selection or lambda optimization.

## 8. Labels, STOP and acceptance

Strict support path remains UNSUPPORTED/UNKNOWN -> ABSTAINED. Future authorized
experimental path is MODEL_BASED_EXPERIMENT / EXTRAPOLATED_AGE / LEVEL_0,
INTERNAL_RESEARCH_ONLY, live_validated=false. Preserve original support and record
the assumption/policy; a screen does not promote to VALIDATED. Abstention output
values are null. No estimator or forecasts are issued by this document.

Mandatory STOP: input/hash/version drift, duplicate/ambiguous provenance, source
token loss, unsupported decimal precision, future leakage, unauthorized borrowing,
support promotion, hidden threshold/window/tie rule, invalid output schema or
quantile crossing, forbidden oracle/2024 access, or frozen artifact mutation.
Normal scientific abstention is not pipeline failure. First mandatory failure
stops dependent work with NOT_RUN and retained evidence. Negative performance or
poor coverage is reported; it never authorizes tuning or evidence deletion.

## 9. Readiness and owner decisions

| Item | State | Required before implementation authorization |
| --- | --- | --- |
| h=1, 0.10/0.50/0.90, B0 anchor, Level 0, parent contracts | RESOLVED | Preserve in implementation tests |
| Exact-decimal token arithmetic, equality, Type 1 ranks and ties | OWNER APPROVED | Test runtime capacity, parsing and historical isolation |
| Residual membership and feasibility evidence | AVAILABLE; reviewed | Bind actual input/assessment hashes to later approved manifest |
| Stored grid vs upstream measurement | DISTINCTION RESOLVED; upstream evidence missing | Disclose stored-data scope; upstream uncertainty is not alone an exploratory blocker |
| Tail objective and Option A/B | OWNER APPROVAL REQUIRED | Select exploratory screen or inferential objective explicitly |
| g, delta, b, geometry and collapse rules | OWNER APPROVAL REQUIRED | Scientifically justify and lock; no data-pass threshold choice |
| Age-span rule or explicit full-suffix transport | OWNER APPROVAL REQUIRED | Record assumption; no adaptive suffix shortening |
| Conditional error transport/dependence | UNVERIFIED SCIENTIFIC ASSUMPTIONS | Owner accepts bounded exploration; no calibrated precision claim |
| Numeric output and scoring schema | PROPOSED | Approve exact-decimal/rational audit serialization |
| Internal input/session manifest and comparison scope | OWNER APPROVAL REQUIRED | Lock before forecast computation, no performance-selected panel |
| Fresh validation and inferential precision | EVIDENCE REQUIRED | Approve a plan or explicitly defer confirmatory scope; amend readiness boundary only by owner decision |
| Implementation/leakage/regression/reconciliation plan | DESIGN OBLIGATIONS SPECIFIED; NOT EXECUTED | Separate implementation authorization, then test before experiment |
| Implementation gate | EVIDENCE REQUIRED | Review all above; READY is never automatic execution permission |

Minimum implementation-design decision: approve an exact admission policy, limited
interpretation, internal evaluation manifest and future validation/deferment plan.
The current feasibility contract's fresh-data/precision gate is not silently waived.
If owner chooses exploratory-only implementation while deferring fresh validation,
record that bounded scope amendment explicitly before marking readiness.
Task 9 methodology may conclude negatively; Task 8 remains closed and Sprint 2 active.

## References

- [R official Type 1 quantile definition](https://search.r-project.org/R/refmans/stats/html/quantile.html).
- [Gneiting & Raftery (2007): proper quantile and interval scores](https://doi.org/10.1198/016214506000001437).
- [Gneiting, Balabdaoui & Raftery (2007): calibration and sharpness](https://doi.org/10.1111/j.1467-9868.2007.00587.x).

These establish statistical definitions, not F1-specific transport or calibration.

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
