# Task 3.4 — Recovery sensitivity evaluator

Policy: `recovery-sensitivity/1.0.0`. Schema: 1.
Status: **COMPLETE** after execution and final statistical acceptance of run
`task3_4_20260929T192458769773Z`; see the linked final review.
Contract: [Task 3.3](restart_recovery_framework.md). Base eligibility policy remains
`analysis-eligibility/1.0.0`; Task 2 completion rules and historical files are unchanged.

## Target and integration

`green_means_go.recovery` produces a separate sidecar for the existing legal-line
`green_flag_pace` descriptive population. It rebuilds/verifies the complete Task 2
input through the existing eligibility entry point, copies the base decisions,
and replaces only the `recovery_resolved` criterion in these new decisions.
Source flags, other required/advisory criteria, comparability=unknown, and causal
identification=not_assessed retain their existing meaning.

Every completed observation receives all four explicitly named definitions:

| Definition | Required prior consecutive clean completed laps |
|---|---:|
| R0 | 0 |
| R1 | 1 |
| R2 | 2 |
| R3 | 3 |

There is no selected primary definition. The CLI requires `--all-definitions`.
The decision key is the observation key plus `analysis_id`, which includes the
recovery policy version and R0/R1/R2/R3. `policy_version` is the retained base
eligibility version; `recovery_policy_version` identifies the extension.
Neither eligibility nor recovery qualification identifies physical recovery.

## History and cutoff

Assess each driver's recovery at the candidate's own `lap_start_session_s`.
Only earlier numbered driver laps ending at or before that cutoff can be clean
witnesses. The candidate is never a witness for itself. No shared leader clock,
time-duration substitution, lap-time threshold or interpolation is used.

A clean witness requires confirmed completion, positive source LapTime, coherent
raw/derived clear-only track coverage, and explicitly false inlap, outlap, race-start
and restart flags. Deleted, IsAccurate=False, compound, tyre age, missing sectors
and weather age are not independent history gates. Candidate deletion remains a
separate legal-line eligibility gate.

Intervals are half-open. A lap starting exactly at release can qualify; a lap
ending at release is not post-release clean exposure. A future-ended prior-numbered
lap cannot advance the counter. A boundary missing from a quarantined record stays
unknown unless another observed condition already establishes that it is non-clean.

Before attainment, non-clean laps reset the current consecutive streak. Unknown
members maintain lower/upper possible streaks and attained maxima. Required fail
dominates unknown for final eligibility. Attainment latches until a new interruption:
later yellow or pit passage does not erase an already attained recovery threshold.
It can still exclude the current candidate through the unchanged base criteria.

Counters saturate at 3 because no definition requires more. `bounds_capped_at`
declares this; `confirmed_clean_witness_count` and `witness_keys` retain the total
known witnesses. The ordered history includes source pointers, clean tests, breaks,
and lower/upper values, so consecutive runs and attainment remain inspectable.

## Episodes and uncertainty

SC uses status 4; VSC includes 6 and ending 7. Touching SC/VSC/red intervals are
united into continued neutralization with original episode references. VSC followed
by yellow waits for a supported clear transition. SC ending in known yellow ends
the SC interval, but yellow witnesses/candidates still fail the clear-track gate.
Unknown exit states and open ends do not establish release.

Track red and session Aborted/Started establish interruption context. Their union
does not infer a standing/rolling procedure; post-red qualification stays unknown
where that procedure is unresolved. Red race-control messages add explicit uncertainty
instead of overriding or averaging primary status timestamps. Pre-race ABORTED START
is not parsed as an in-race red flag. This schema contains no independently verified
restart-procedure field, so no post-red physical procedure is manufactured.

Unknown or contradictory event history after the relevant reset may hide another
intervention. More clean laps cannot repair that episode uncertainty. Unplaceable
control timestamps are conservative unknowns. Open ambiguous intervals remain open
when merged with later events, rather than inventing an end. A known new reset can
supersede earlier resolved history; unknown timing coverage cannot silently do so.

Missing/duplicate/quarantined lap members are represented in history. An observed
pre-release lap anchors driver numbering. Without that anchor or a first lap exactly
at release, the initial membership is unknown. Unassignable source identities are
explicit conservative uncertainty. A later known consecutive run can resolve ordinary
numbered missing-history uncertainty, but cannot locate an unassignable source row.
Incomplete SC membership does not automatically poison a fully observed post-release
driver sequence. Episode membership is accounting for the recorded source, never
proof of full physical race coverage.

## Reasons and provenance

Principal recovery reason codes:

- `recovery.no_prior_intervention`
- `recovery.threshold_attained`
- `recovery.threshold_not_yet_attained`
- `recovery.history_ambiguous`
- `recovery.neutralization_active`
- `recovery.release_unknown`
- `recovery.restart_procedure_unknown`
- `recovery.missing_candidate_start`
- `recovery.<track_status|session_status>_initial_coverage_unknown`
- `recovery.<track_status|session_status>_history_unknown`
- `recovery.<track_status|session_status>_unplaceable_event`
- `recovery.red_message_procedure_unknown:<source-message-index>`

History reasons distinguish clean/non-clean/unknown, before-release or mixed laps,
future-ended laps, unknown boundaries, missing/duplicate members, initial membership,
and unassignable identity. A decision retains all context reasons, not only the first
reason used by its criterion. Source indices resolve against the hashed snapshot.

Outputs: `recovery.json`, `episodes.json`, `validation.json`, `policy.json`,
`manifest.json`. The manifest hashes completed/snapshot inputs, all three evaluator
modules, policy definitions and outputs. Stable sorted JSON has no runtime timestamps.
The workflow records timestamps separately under a new run ID. Existing output
directories are refused. Base observations and old eligibility artifacts are read-only.

## Acceptance workflow

From `C:\Projects\green-means-go` after delivery:

```powershell
.\.venv\Scripts\python.exe -B scripts\validate_task3_4.py
```

The workflow uses saved Australian inputs, without network or new FastF1 loading:

1. Verify Task 3.3 evidence/input/code hashes.
2. Execute all tests and save exact discovered IDs and actual run counts.
3. Verify discovery of all original 26 Task 2 and 24 Task 3.2 tests plus recovery tests.
4. Rebuild Task 3.2 and compare all five historical artifact hashes.
5. Execute recovery twice, with hash seeds 1 and 2, and compare all five outputs.
6. Compare each production observation/definition/status/episode against research.
7. Compare compound, driver, lap, source-stint, joint driver/stint and episode
   distributions, and check actual nesting and R3 support losses.
8. Verify protected source/history/code/test files remain unchanged.

Successful execution writes AWAITING_REVIEW, never automatic COMPLETE. Failures and
row discrepancies remain evidence; rules must not be tuned to force the research
counts. Review `status.json`, `tests.json`, `research_comparison.json`, both output
manifests and distributions before documentation closure.

## Statistical limits and current evidence

All 94 tests executed and passed: 26 Task 2, 24 Task 3.2 and 44 recovery tests;
zero failures, errors or skips. Production R0/R1/R2/R3 E/I/U counts are
547/311/0, 500/358/0, 453/405/0 and 413/445/0. Every one of the 3,432 row-level
eligibility/recovery/episode comparisons matches the independent research.
Nesting holds; successive eligible losses are 47, 47 and 40. R3 has no eligible
Hard/Medium observations or second-SC candidates. Driver, lap, compound, source-
stint, joint driver/stint and episode distributions reproduce the research.
Five output hashes match original/rebuilt files under configured seeds 1/2;
historical Task 3.2 outputs also reproduce and 20 protected files remain unchanged.
Final review inspected the saved evidence without rerunning Python or changing
methodology. Raw run status remains immutable AWAITING_REVIEW. See
[final statistical acceptance](../reports/task3_4_validation.md) for hashes,
selection effects, temporal checks and remaining limits.

A stricter recovery definition is not automatically statistically superior. It
changes the analysis population. No definition resolves within-driver dependence,
within-stint dependence, common-event dependence, confounding, physical recovery,
fuel-load uncertainty or traffic observability. Three SC periods remain three
shared events. Australia provides no empirical VSC/red validation. Silent feed gaps,
upstream corrections, boundary error, retrospective availability and cross-race
transport remain limitations. No model or subsequent task is included.
