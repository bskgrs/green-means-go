# Task 3.5 — Comparison population and common support

Policy: `comparison-support/1.0.0`. Estimand contract version: `1.0.0`.
Status: COMPLETE upon application of final-review documentation. Statistical review PASS
for run task3_5_20261003T193121442373Z. See reports/task3_5_validation.md.
Sprint 1 remains ACTIVE. No model or outcome contrast is fitted or estimated.

## 1. Six distinct concepts

1. Eligibility: Task 3.2 criteria with an explicit Task 3.4 recovery definition.
2. Target population: the versioned session/profile/recovery population to which
   the proposed descriptive quantity refers. It is not all physical Formula 1 laps.
3. Comparison population: eligible members of the specified exposure groups with
   observable contextual support. Selection into it is separately recorded.
4. Empirical support: whether the required observed joint context admits contributions
   from both groups. Marginal counts and intersecting ranges alone are insufficient.
5. Dependence: repeated driver/stint sequences and shared session/control conditions.
6. Estimand: the precise future descriptive quantity and its population/weighting.

There is no universal valid_lap flag. Completion, eligibility, comparison inclusion,
observable support, precision adequacy and causal identification remain separate.

## 2. Explicit estimand and target contract

Every contract records estimand_id/version, analysis_profile, target population
ID/version/session/definition/transport boundary, the two compound groups, outcome
functional, conditioning/support variables, recovery definition, observation and
dependence units, weighting, missingness and interpretation.

For the initial case study the future functional is:

`F_group0(t | selected observed support population) - F_group1(t | selected observed support population)`

Here t is completed lap time in seconds. This is a contrast of descriptive
distributions in the selected observed populations, not a standardized compound
effect or a causal tyre advantage. `estimated=false`; no distribution, pace contrast
or other outcome statistic is calculated in Task 3.5. Outcome values are not used
to select support or tune thresholds.

The broad target is confirmed completed laps eligible for green_flag_pace under
the named R0/R1/R2/R3 in one specified session. The comparison target additionally
specifies compound groups and the operational same-recorded-age context below.
The observed common-support subset may represent only part of that target. Its
size, unsupported members and unresolved members are reported explicitly. Data-
dependent restriction changes the quantity a later analysis could describe.

No transport to all races, drivers, future sessions or a future strategy state
is authorized. A candidate-state target would require its own versioned contract;
no Lap32 strategy decision machinery is implemented here.

## 3. Initial support rules and why they are limited

The registry contains 36 explicit contracts: three compound pairs times four
recovery definitions times three comparison modes. No recovery policy is preferred.

| Role | Initial case-study dimension | Interpretation |
|---|---|---|
| Exposure | Compound | INTERMEDIATE/HARD, INTERMEDIATE/MEDIUM, HARD/MEDIUM |
| Exact | Recorded tyre age | Defines a same-source-age target; not a physical tolerance |
| Exact | Preceding control episode | Distinguishes observed post-neutralization phases |
| Exact | Observed rainfall context | Distinguishes sampled rainfall; never claims track wetness |
| Bounded interval | Positive intersection of actual lap clock intervals, between-driver mode | Contemporaneous observed running; no invented seconds threshold |
| Bounded distance | Within-driver lap-start separation | Maximum is unresolved (`null`) until scientifically justified |
| Scope-specific exact | Driver, only within-driver modes | Same-driver target, not driver adjustment |
| Scope-specific exact | Driver/source-stint, only within-driver-stint mode | Same recorded group, not verified physical tyre identity |
| Stratification | Episode and rainfall | Inspect support loss by observed regime |
| Descriptive/dependence | Lap number, source stint, driver | Do not mechanically require equality across every field |
| Unavailable | Fuel, traffic, tyre temperature, physical set, setup, grip, latent car performance, strategic intent | Limit interpretation; no fabricated proxies |

Recorded tyre age is the source lap-count axis. Exact age is a narrowly defined
estimand choice, not evidence that equal source age means equal wear/temperature.
No claim is made that nearby ages are scientifically incomparable; their permissible
distance remains unresolved. Tyre-age and time range intersections are diagnostics,
not an automatic permission to interpolate or extrapolate.

Between-driver support requires different drivers and positive intersection of
their [start,end) intervals. Sharing a leader lap number does not establish this.
Touching endpoints are not overlapping exposure. Within-driver laps cannot normally
be contemporaneous; that mode instead represents an unresolved temporal-distance
criterion. If all other conditions pass, this unresolved criterion gives UNKNOWN.
A known driver/age/episode failure still gives UNSUPPORTED. No arbitrary within-
driver time tolerance is introduced to make a comparison pass.

The general contract can express bounded-distance rules with explicit maximum,
justification and evidence reference. Missing maximum remains UNKNOWN; a supplied
maximum without justification/reference is rejected. Those fields make the assumption
auditable, not automatically scientifically sound. The initial real-data registry
contains no invented numeric distance limits.

## 4. Three-state support and population decisions

For each possible cross-group counterpart, evaluate all required conditions:

- Any known failure: UNSUPPORTED for that counterpart.
- No failure but required evidence missing/unresolved: UNKNOWN.
- All required observed conditions satisfied: SUPPORTED.

For each eligible member of a comparison group, any known supported counterpart
establishes observable support; otherwise a possible counterpart gives UNKNOWN;
otherwise it is UNSUPPORTED. Record all positive/possible witness keys and failure
and unknown criterion counts. This is an incidence audit, not a matching algorithm:
there is no selected one-to-one assignment, reused-reference weighting or estimate.

For a proposed comparison, known absence of a group gives UNSUPPORTED. Otherwise
an observed supported cross-group contribution establishes existence of a restricted
comparison population. Only possible support gives UNKNOWN; known failure of all
possibilities gives UNSUPPORTED. Unknown group membership/eligibility can prevent
calling a group definitively absent. Known required failures dominate uncertainty;
unknown criteria remain recorded rather than changed into False.

Population decisions cover every confirmed observation for every contract:

- INCLUDED: eligible, requested group and observed support.
- EXCLUDED: outside requested groups, ineligible, or known unsupported; reasons
  distinguish these. Outside-group/ineligible rows have support_status=null because
  support is not assessed for them, not because they are an UNKNOWN comparison.
- UNKNOWN: unresolved eligibility/group membership or contextual support.

Overall SUPPORTED means only that the explicitly restricted observed comparison
population exists. It does not certify precision, representativeness, all-target
coverage or readiness to fit a reliable model. `precision_adequacy=UNKNOWN` remains
explicit. Singleton-driver/group and one-event-context warnings expose weak support;
no arbitrary minimum cluster size or effective sample size is invented. Counts of
two nonempty groups alone never suffice: age, episode, rainfall and temporal/scope
criteria must also pass.

## 5. Diagnostics and missingness

Report eligible source population, eligible pair population, included/unsupported/
unknown observations, coverage, group sizes, driver IDs, joint driver/stint IDs,
episode IDs, temporal sequences, lap/age/time ranges, compound/stint/lap/episode/
rainfall/recovery distributions, and null counts. Report the same diagnostics for
the supported subset. Report drivers and driver/stint groups represented in both
exposure groups without treating that marginal overlap as full joint support.

Exact-context cells show both-group versus one-group presence and retain null
dimensions. Separate episode/rainfall strata report S/U/UNKNOWN observation counts.
Marginal range intersections explicitly state that they are not joint support.
Counts are actual observed counts; null measurements and empty ranges remain null.

Missing tyre age can leave both the incomplete row and a known-age opposite-group
row unresolved: an unknown counterpart age might supply its currently absent
support. Missingness is not handled by silently dropping incomplete rows. Stale or
unavailable weather yields unknown rainfall context under the existing Task 2
review flag. That flag is not reinterpreted as a physical weather tolerance.

An unobserved variable is not required merely because it could confound a causal
effect. It limits descriptive interpretation. If a new estimand explicitly requires
traffic or another unavailable field, that required criterion is UNKNOWN; no proxy
is manufactured. A known failure on another required dimension can still determine
UNSUPPORTED for that specific comparison.

## 6. Weighting and dependence

Every case-study estimand explicitly says `weighting_rule=unweighted` and
`weights_applied=false`. No numeric weight vector is generated. The contract also
recognizes equal_observation, future_cluster_aware, future_target_population and
future_balancing as declared rules. Future rules remain unimplemented adjustments;
no propensity model, matching estimator or inverse-probability weights are fitted.

Report observation counts separately from unique session, driver, driver/source-
stint and episode counts. Preserve ordered driver observation keys. Source stint
numbers pooled across drivers are not independent physical tyre sets. Repeated
support witnesses are not additional observations or independent matched pairs.
The same SC context is shared across drivers; common weather and temporal sequences
remain dependent. `effective_sample_size=null` and independence_assumed=false.
Neither equal observations nor many witness links proves independent information.

## 7. Integration, provenance and artifacts

`comparison_support.py` reads unchanged Task 2 completed observations and snapshot,
Task 3.2 eligibility artifacts, and Task 3.4 recovery artifacts. Historical manifests
are checked; both downstream layers must name the same completed/snapshot input
hashes. The frozen Task 2 builder verifies the completed source table. Recovery
links, versions, uniqueness and unchanged non-recovery criteria are validated.

New artifacts: estimands.json, populations.json, support.json, policy.json,
validation.json and manifest.json. Decision keys join observation identity to
estimand/version and explicit recovery. Decisions retain source row/hash, source
flags, support values, witness identities, policy/estimand hashes and reasons.
Manifests identify historical manifests, source files, current code and output
hashes. JSON serialization and ordering are stable, with timestamps only in the
outer acceptance-run status. Existing output directories are refused.

This version executes green_flag_pace compound contracts only. The contract structure
is extensible, but other profiles, future state targets and non-compound exposures
must not be claimed implemented. No historical decision or completion rule changes.

## 8. Validation and current evidence

Final review PASS: 136/136 tests, 36 reconciled contracts, six identical artifacts
under hash seeds 1/2. The ordering-only failed run remains preserved. Raw successful
status stays AWAITING_REVIEW as execution-time evidence; the final review is recorded
in reports/task3_5_validation.md. Acceptance is restricted to this descriptive
single-session framework and does not establish causal identification or precision.

## Retrospective interval selection limitation

Recorded lap interval overlap uses start and end times and therefore depends partly on lap duration. Longer intervals can overlap more counterpart intervals. Witness counts are not independent information or weights. This is a retrospective snapshot support definition, not an online decision rule; no outcome effect is estimated.


## Membership reconciliation

Membership-list order has no statistical meaning. The validator canonicalizes both independent and production supported_keys and unknown_keys using the same Python ordering. Duplicate keys on either side remain invalid, including identical duplicates on both sides. Missing or extra membership still fails acceptance. Comparison-level status and numeric counts remain strictly compared. This validation-only correction does not change comparison-support/1.0.0 or production support decisions.
