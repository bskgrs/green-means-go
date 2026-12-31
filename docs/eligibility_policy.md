# Task 3.2 eligibility policy

Policy: analysis-eligibility/1.0.0. Schema: 1.
Methodology: [Task 3.1](comparability_framework.md).
Implementation, execution and real-data review are COMPLETE for the scoped profiles.
Evidence: task3_20260927T185344509506Z; reports/task3_validation.md.

## Scope classification of the 11 methodological profiles

A = implementable descriptive scope now; B = partial, requiring a narrower target;
C = not currently identifiable. This is feasibility, not a claim of successful tests.

| Task 3.1 profile | Class | Implemented scope / deferred part |
|---|---|---|
| Green-flag pace | B | Legal-line steady running criteria; recovery horizon unresolved -> unknown after prior neutralization. No free-air claim |
| Stint evolution/degradation | B | source_stint_description of timed contributions; age optional. No evolution curve or verified tyre-set/degradation eligibility |
| Pit effects/loss | B | pit_context_description, entry/exit lap membership; no service classification, paired passage duration or net loss |
| SC effects | B | sc_exposure_description; positive overlap, linked source episode. No event totals/gap effect/causal inference |
| VSC effects | B | vsc_exposure_description including ending phase; no causal effect or unsupported empirical comparison |
| Track evolution | B | Deferred: comparison windows, common support and fuel/track separation unresolved |
| Weather | B | weather_observed_description with source alignment review; no wetness or causal effect |
| Compound comparison | B | Deferred: comparison population and common support contract required |
| Within-driver comparison | B | Deferred: paired contexts/target/horizon not specified |
| Between-driver comparison | B | Deferred: comparison sets and driver-car separation unresolved |
| Traffic | C | Deferred: no validated traffic exposure |

The three narrow pit/SC/VSC *descriptions* are A at the contribution level; their
parent effect profiles remain B. Not all 11 profiles receive fabricated decisions.
Six implemented profiles evaluate each confirmed row, including ineligible/unknown.
Source-stint description must never be displayed as tyre_degradation_eligible.

## Criteria and three-state semantics

Every profile requires confirmed completion, positive LapTime and explicit non-
generated source. Input must exactly match Task 2 reconstruction from the supplied
snapshot; altered, partial or mismatched datasets are rejected, not silently relabeled.
This is a provenance gate using unchanged Task 2 rules, not a new completion rule.

| Profile | Required criteria after base criteria |
|---|---|
| green_flag_pace | clear_track, no_pit, not_start, not_restart, recovery_resolved, not_deleted |
| source_stint_description | stint_known, compound_known, stint_member |
| pit_context_description | pit_present |
| sc_exposure_description | sc_present, sc_member |
| vsc_exposure_description | vsc_present, vsc_member |
| weather_observed_description | weather_available, weather_alignment |

Criterion results: pass, fail, unknown, not_applicable. Required fail dominates
unknown; absent required failures plus any required unknown means unknown; otherwise
eligible. Advisory failures never gate eligibility. not_applicable is used for the
advisory causal-identification criterion, not to bypass a required condition.

Clear means complete known interval coverage, coherent raw/interval status and no
positive yellow/SC/VSC/ending/red exposure. Status disagreement gives unknown.
Exposure descriptions require coherent coverage and positive relevant duration.
Absent exposure is ineligible only for the exposed descriptive population. It is
not a declaration that the lap cannot be a future reference observation.

Pit-present passes if either inlap or outlap is True, fails if both are False,
and otherwise is unknown. This means recorded passage, not service. Null source
pit time semantics remain Task 2's semantics. Compound/stint missingness blocks
source-stint description; missing tyre age is advisory because no age-specific
curve is claimed. Sector absence, source accuracy, timing consistency and deletion
are explicit advisory criteria except deletion in the legal-line green profile.
The legal-line profile conservatively excludes a source-deleted lap; unknown
source deletion remains unknown, without parsing a reason into a new invented fact.

Recovery: no physical duration is chosen. Known first restart lap fails the named
steady-running profile. Otherwise prior SC/VSC/red/Aborted/unknown timeline state
leaves recovery_resolved unknown for all later laps. This deliberate limitation can
leave zero eligible green laps in a race with early SC. It does NOT assert that
all subsequent laps are physically affected; it states the policy is unresolved.
Before any such history, covered track/session timelines permit pass. No arbitrary
one-lap or N-second recovery window is invented.

Weather requires sample time and all recorded weather variables; missing inputs
produce unknown. Alignment uses the existing Task 2 stale review flag, not a new
physical threshold. Stale/unavailable alignment is unknown, not an ineligible lap
for other profiles. Rainfall False is a measured category, never inferred DRY.

Reason codes are criterion_id.result, including positive reasons. Each criterion
records required/advisory status, actual values and snapshot hash/source row pointer.
blocking_reason_codes separately lists required fail/unknown reasons. Required
missingness can be inspected through criterion evidence; nulls are preserved.

## Artifacts, schema and dependence

CLI: python -B -m green_means_go.eligibility --completed PATH --snapshot PATH --output NEW_DIR
Outputs: eligibility.json, episodes.json, validation.json, policy.json, manifest.json.
Each decision carries observation identity, profile/target/role, three-state result,
comparability_status=unknown (no comparison set), source flags, criteria/reasons,
conditioning/stratification values, episode IDs, policy/hash/schema, completion rule,
FastF1/normalization versions and snapshot reference. Information is retrospective.
No valid_lap or causal effect is produced. Policy hash covers the registry/settings;
evaluator hash additionally identifies exact criterion code. Changes to semantics
require a policy version bump, not just a new hash.

Episodes group all source laps by reported driver/stint or intersect them with SC
and VSC/ending timeline intervals using [start,end). They preserve confirmed,
unconfirmed and internal-gap member keys. Open-ended control periods are marked.
complete_for_observed_source is only accounting against recorded source members;
physical coverage remains unknown, as does physical tyre-set identity. Unplaceable
source laps cannot be assigned to an interval and never prove physical completeness.
No event-total outcome is calculated. A lap may link to several episodes.
Pit description is deliberately lap-level; pit-loss episodes are deferred rather
than pairing arbitrary entries/exits. This does not claim complete pit events.
Source stint groups and shared event IDs expose dependence; observations are not IID.

Validation reports all six profiles' counts/percentages and nonexclusive blockers,
important null counts, and distributions by driver, stint, exact lap number (phase),
compound, sampled rainfall, track status, pit-in/out and SC/VSC episode. Distribution
keys encode null as JSON null and keep it distinct from False/zero. Episode strata
can overlap; counts across episodes must not be summed as distinct observations.

## Reproducible acceptance and review

From the canonical repository:

```powershell
.\.venv\Scripts\python.exe -B scripts\validate_task3.py
```

Offline workflow uses existing validated Australia data, runs all old/new tests,
generates separate outputs twice with different hash seeds, compares five hashes
and checks all five Task 2 input file hashes remain unchanged. New output directories
are mandatory. Raw status is AWAITING_REVIEW after successful execution, never
COMPLETE automatically. Review the generated profile/distribution report before
marking completion. Run directories follow the existing ignored runs convention;
preserve them with the source evidence when moving the project.

All 50 tests passed in the owner-executed acceptance workflow; original/rebuilt
artifacts match. Manual selection review is recorded in reports/task3_validation.md.

## Selection review obligations

Known selection direction: green removes neutralized/pit/start/deleted contexts;
its unresolved recovery gate may dominate unknowns. SC/pit descriptions select
exposed records and inherit Task 2's missing-duration concentration. Stint description
selects reported compound/stint availability, not physical continuity. Weather
selection may preferentially lose long/SC laps because sample age is evaluated at
lap end. Accuracy and missing sectors are retained with warnings, avoiding a blanket
selection against special states. Actual review confirms recovery unknowns dominate green pace, all three SC
episodes have unconfirmed members and all 60 stale-weather unknowns overlap SC.
No rule is called statistically robust because its tests pass.

