# Public source snapshot

Green Means Go is a statistical decision-support research prototype for Formula 1 race strategy. It is not an official F1 tool. Python 3.11: create a virtual environment, install the project with pip install -e ., and run source tests with pytest. For the Windows desktop entry point see desktop/README.md and desktop/Launch.cmd. Third-party race data, caches, rehearsal reports, archive/holdout data and private workspace files are deliberately absent; data-dependent features require authorized source data and some tests may not run. No claim of validation on the omitted holdout is made. The detailed historical notes below may refer to private reproducibility artifacts not distributed here.

# Green Means Go
## A Robust Statistical Decision Support System for Formula 1 Race Strategy

## Task 9 — Authorized methodology and feasibility (2026-10-11)

Sprint 2 continues under its original probabilistic pace estimation objective
(owner Option B); it remains ACTIVE. Task 8 remains CLOSED VERIFIED for its
authorized external primary scope.

Task 9 methodology documentation is prepared for owner review. Feasibility
assessment NOT_EXECUTED; implementation gate EVIDENCE REQUIRED. Initial design:
quantiles 0.10/0.50/0.90; frozen B0 location anchor without forcing the median;
Level 0 residual history; unchanged strict support and separately labeled
experimental transport. These choices are not validated calibration conclusions.
Fresh validation data and quantitative precision require separate owner approval.

See [methodology](docs/task9_probabilistic_pace_methodology.md),
[read-only feasibility plan](docs/task9_feasibility_contract.md), and
[methodology validation checklist](reports/task9_methodology_validation.md).
No estimator, fitting, tuning, new forecasts, oracle or 2024 access is authorized
by publication. Task 9 is not marked COMPLETE; Sprint 2 is not closed.


## Current status — Task 8 authorized primary closure (2026-10-11)

Task 8.1 = COMPLETE.
Task 8.2 = COMPLETE (frozen external primary scope).
Task 8 = COMPLETE — authorized external primary scope.
Sprint 2 = ACTIVE / SEPARATE CLOSURE REVIEW REQUIRED.

Installation is verified and external primary execution is PRIMARY_FROZEN for
run task8_2_external_20261009T1815285875472Z. All 23 external 2025 races were
processed; 22 defined races contribute to each primary macro comparison.
Spain remains NOT_ESTIMABLE (paired N=0, null metrics), with unknown weather
preserved. Australia remains development and is excluded from external metrics.

B0 retains lower frozen external primary macro absolute error than B1, B2 and
S1 under every R0-R3 definition on each exact paired cohort. Macro gives equal
weight to defined races; pooled micro is secondary. This negative forecasting
finding is preserved, without tuning, significance or causal claims.

Oracle Q4/Q5 = DEFERRED / NOT_EXECUTED. 2024 holdout = UNTOUCHED.
Historical ancestry remains UNVERIFIED; global process blindness is not claimed.
Predictive uncertainty and live validity remain unestablished.

This current-status section supersedes earlier installation-pending, external
NOT_STARTED and Task 8 ACTIVE statements below. Those statements are retained
as dated historical acceptance evidence, not current status or authorization.
Historical receipt and frozen run status fields are not rewritten.
See [Task 8 closure report](reports/task8_closure.md).


> No hesitation. No excuses. Just race.

Green Means Go uses statistics to support race strategy under uncertainty.
It aims to connect race-state evidence, interpretable estimates, risk and
uncertainty, strategic alternatives, and estimated consequences. The human
strategist makes the final decision.

Robustness is a methodological objective: assumptions and reliability under
missing data, noise, dependence, changing conditions, and limited samples must
be investigated when relevant. This title is not a claim that those properties
have already been established.

## Sprint 1 closure — current status

**Sprint 1 — Statistical Observation Unit: COMPLETE on canonical application of
this closure delivery.** Closure review PASS, 2026-10-03. Tasks 1–3.5 are COMPLETE.
Scope: the saved 2025 Australian GP Race and the versioned single-session observation,
eligibility, recovery and comparison-support framework. This is not cross-race or
live-decision validity. See the Task 4 closure status below for the next phase.

Latest accepted suite: 136/136 PASS; 858 confirmed laps from 927 source records,
69 quarantined; 36 reconciled support contracts. Completed observations remain
separate from eligibility, recovery, support, precision and causal identification.
See [Sprint 1 closure](reports/sprint_1_closure.md) for acceptance criteria, the
information boundary, evidence history and downstream obligations.

The task-level chronology below retains acceptance-time findings. Earlier ACTIVE
or next-task statements in historical task documents are not current sprint status.
Sprint 1 and Task 4 closure applications are verified. Sprint 2 is ACTIVE.
Task 5 is COMPLETE for the bounded B0/B1 experimental point benchmark: its
2026-10-04 canonical receipt was verified (all 36 hashes). Full probabilistic
forecasting and Sprint 2 are not complete.
See [Task 5 validation](reports/task5_validation.md) and
[baseline framework](docs/baseline_forecasting_framework.md).

## Task 6 — Local pace evolution

Statistical review PASS for the experimental Level-0 B2 local linear trend.
Task 6 COMPLETE: its canonical receipt was verified (47 applied hashes).
Sprint 2 ACTIVE. Task 7 completion is recorded below.

On identical B0/B2 scoring origins, B2 increases MAE by 0.453990/0.179674/
0.123058/0.151226 seconds under R0/R1/R2/R3 (N=291/261/231/201). Conclusion:
NO demonstrated incremental predictive value in this experiment. All paired
outcomes are Intermediate-only. Age and numbered lap are perfectly aliased in
the admitted histories; the slope is combined local temporal pace evolution,
not physical tyre degradation. Direct support remains zero; every issued point
is model-based age extrapolation, without cross-driver/stint borrowing.

23 focused checks, 1,913 prefix comparisons, 1,839 target mutations, 1,790
later-future mutations and 80,260 independent assertions pass. Fourteen
original/rebuilt artifact hashes match. Python and the historical 136-test suite
were not rerun. Intervals remain unavailable. No live service or next model added.
See [pace evolution design](docs/pace_evolution_model.md),
[policy](docs/pace_evolution_policy.md) and [final review](reports/task6_validation.md).
The verified Task 6 receipt supersedes its historical pre-application reports.

## Implemented observation foundation

**Sprint 1 — Statistical Observation Unit**

ONE ROW = ONE CONFIRMED COMPLETED DRIVER LAP.

The implemented builder uses FastF1 `session.laps`, preserves race context,
separates completion from comparability, and records missingness and provenance.
Task 2 is **COMPLETE**, following the successful acceptance run
`20260927T181654726439Z` and final statistical data-quality review.
All 26 synthetic/regression tests passed. The 2025 Australian GP Race snapshot
contains 927 source records: 858 confirmed completed laps and 69 quarantined
records. All five output files match the offline rebuild byte-for-byte (SHA-256).
Completion does not imply comparability or complete race coverage: 69 missing
LapTime records remain quarantined, and documented quality flags remain visible.
The following task acceptance history is retained; current sprint status is above.
See [the validation report](reports/task2_validation.md).

Tasks 5 and 6 add research-only B0/B1/B2 point experiments with explicit model-based age
extrapolation and unavailable uncertainty. No production/live forecasting service,
pace detector, Safety Car predictor, risk score, dashboard or decision engine is included.

## Repository

```text
green-means-go/
  AGENTS.md
  PROJECT_CONTEXT.md
  pyproject.toml
  .python-version
  src/green_means_go/        # Statistical pipeline and CLI
  tests/                    # 136 accepted observation/eligibility/recovery/support tests
  scripts/                  # Local environment and acceptance workflow
  docs/                     # Observation rules and provenance
  proof_of_concept/telemetry/# Preserved collector, CSV, plots, upstream license
  archive/pre_consolidation/# Historical source and documentation
  reports/                  # Diagnosis, evidence, and validation status
  outputs/                  # Generated datasets and source snapshots
```

The active/canonical repository is `C:\Projects\green-means-go`. Reconciliation
confirmed that all three documents in the original OneDrive `f1/gmg` workspace
are preserved byte-for-byte under `archive/pre_consolidation/gmg`; all 14
previously recorded evidence copies also match their sources and recorded hashes.
The original workspaces remain untouched. Open Pit Wall is a separate upstream
and replay reference, not a merged production dependency. See
[workspace reconciliation](reports/workspace_reconciliation.md).

## Create the project environment

Use an executable CPython 3.11 installation. Version 3.11.9 is recorded to match
the inspected earlier environment. From this repository root, on Windows:

```powershell
.\scripts\bootstrap.ps1 -PythonPath 'C:\path\to\Python311\python.exe'
```

The script first verifies the base interpreter, creates `.venv` here, installs
the package and pinned direct dependencies, checks dependency compatibility,
and saves `requirements.resolved.txt` after success. It does not delete existing
environments or alter machine-wide Python configuration.

Direct dependencies and build tools are pinned in `pyproject.toml`. The working
Python 3.11.9 environment has FastF1 3.8.3 and pandas 2.3.3. Resolved versions
were saved in `reports/runs/20260927T181654726439Z/resolved_dependencies.stdout.log`;
that run's dependency check passed. A clean environment rebuild has not been
verified. Do not infer a broken project installation from a restricted assistant
session's inability to launch its interpreter.

## Run the tests

```powershell
.\.venv\Scripts\python.exe -B -m unittest discover -s tests -v
```

## Execute Task 2 validation

```powershell
.\.venv\Scripts\python.exe -B scripts\validate_task2.py --year 2025 --round 1 --session R
```

This requires network access or sufficient FastF1 cache contents. The workflow
checks the project-local environment, runs the synthetic tests, loads the 2025
Australian GP race, creates the dataset, rebuilds from the saved snapshot with a
different Python hash seed, and compares the SHA-256 values of all output files.
Logs and status are saved under `reports/runs/`; datasets under `outputs/runs/`.
Review the data-quality report before declaring the task complete.

FastF1 telemetry is requested to obtain its `t0_date` UTC/session-time origin.
No telemetry features are computed, and lap boundaries and completed durations
remain exclusively based on `session.laps`. If the origin is unavailable, raw
UTC messages are preserved and their lap association is explicitly unknown.

Individual CLI usage:

```powershell
.\.venv\Scripts\python.exe -B -m green_means_go --year 2025 --round 1 --session R --cache .cache/fastf1 --output outputs/runs/australia
.\.venv\Scripts\python.exe -B -m green_means_go --snapshot outputs/runs/australia/source_snapshot.json --output outputs/runs/australia-rebuilt
```

Output directories must be new. JSON retains nulls and types; CSV is a convenience
export. Source snapshots, rejected/ambiguous records, and validation reports are
retained with the completed observations. See [observation rules](docs/observation_rules.md).

## Preserved evidence and upstream boundaries

The legacy VER collector, 100-frame CSV, and four plots are retained under
`proof_of_concept/telemetry`. They demonstrate ingestion, not a completed-lap
dataset. Their known DRS and interpolation limitations are documented; the
legacy script is not imported or automatically run.

Open Pit Wall supplies the historical replay infrastructure. FastF1 is the
current timing dependency. No Open Pit Wall engine was copied into `src/`.
See [third-party attribution](docs/third_party.md) and the preservation manifest.

Read `AGENTS.md` and `PROJECT_CONTEXT.md` before further work. Architecture
refactoring is authorized; the statistical identity and Sprint 1 scope remain fixed.


## Task 3.2 eligibility layer

Task 3.2 is **COMPLETE** for six descriptive profiles, reviewed against run
`task3_20260927T185344509506Z`. All 50 tests passed, counts reconcile for 858 laps
per profile, and all five original/rebuilt files match by SHA-256. Task 2 data
remain unchanged. See [final statistical review](reports/task3_validation.md)
and [eligibility policy](docs/eligibility_policy.md).

Green-flag pace has 0 eligible, 311 ineligible and 547 unknown observations because
recovery is unresolved. This is not an estimation-ready pace sample. All three SC
episodes have quarantined members; all 60 weather unknowns overlap SC. Eligibility
is descriptive and separate from comparability, physical tyre identity and causality.
Sprint 1 remains active. Tasks 3.3 and 3.4 are COMPLETE within their documented scope.

Offline acceptance command:

```powershell
.\.venv\Scripts\python.exe -B scripts\validate_task3.py
```

Raw run status preserves execution-time AWAITING_REVIEW; the linked report records
completed manual review. No eligibility rule was changed to improve distributions.


## Task 3.4 recovery sensitivity — COMPLETE

Policy `recovery-sensitivity/1.0.0` evaluates explicit R0/R1/R2/R3 definitions in a
separate sidecar, preserving the Task 2 observations and base eligibility policy.
Owner-executed run `task3_4_20260929T192458769773Z` passed all 94 tests:
26 Task 2, 24 Task 3.2 and 44 recovery tests, with no failures, errors or skips.

For 858 observations per definition, production eligible/ineligible/unknown counts
are R0 547/311/0, R1 500/358/0, R2 453/405/0 and R3 413/445/0. All 3,432 row-level
status/episode comparisons and the inspected distributions match Task 3.3 research.
Eligible sets nest. R3 removes all eligible Hard/Medium observations and the entire
second-SC candidate block; stricter recovery changes population support.

All five recovery artifact hashes match between original and rebuilt outputs.
The old Task 3.2 evidence also reproduces, and protected inputs remain unchanged.
The final statistical review is recorded in [the acceptance report](reports/task3_4_validation.md).
Raw run status remains AWAITING_REVIEW as execution-time evidence. See also
[recovery policy](docs/recovery_sensitivity_policy.md).

R0-R3 are sensitivity definitions, not measured physical recovery times. Eligibility
does not establish tyre-temperature recovery, traffic normalization, fuel equality,
causality, IID observations or universal comparability. Sprint 1 remains ACTIVE.
Task 3.5 has passed final statistical review; see the completion record below. No model is included.

Offline reproduction entry point (already executed for this acceptance):

```powershell
.\.venv\Scripts\python.exe -B scripts\validate_task3_4.py
```

## Task 3.5 comparison support — COMPLETE

Task 3.5: COMPLETE; final-review canonical application verified on 2026-10-03.
Statistical review PASS (2026-10-03), run task3_5_20261003T193121442373Z.
All 136 tests passed: 26 Task 2, 24 eligibility, 44 recovery, 39 support and
3 reconciliation regressions. All 36 contracts reconcile; 30,888 decisions cover
858 confirmed observations. Policy comparison-support/1.0.0 is unchanged.
Six artifacts match under hash seeds 1/2 and match the pre-fix production outputs.
The prior failed run task3_5_20261003T190556996251Z is preserved as an ordering-only
reconciliation failure. No statistical rules or raw run evidence changed.
Hard/Medium between-driver support counts are 29/15/3/0 under R0/R1/R2/R3;
unknown counts are 4/3/0/0. R2 is only LEC46, TSU46 and LAW46, recorded age13,
rainfall=true, source stint5 and the shared sc:13 context. Precision remains UNKNOWN.
All within-driver and within-driver/stint comparisons are UNSUPPORTED; no causal
or compound-performance inference is authorized. Intermediate contrasts are unsupported.
See reports/task3_5_validation.md for the final statistical review and all contracts.
Sprint 1 closure review PASS; canonical application closes the bounded sprint.
See reports/sprint_1_closure.md. Sprint 2 is not started.

## Task 7 — Adaptive pace forecasting and trend shrinkage

Task 7 COMPLETE after statistical acceptance and verified canonical application
on 2026-10-05. Sprint 2 ACTIVE; Task 8 NOT_STARTED. Conclusion B: ORACLE SHRINKAGE
VALUE ONLY; the permitted past-only S1 rule did not demonstrate learning that
improves B0. Task 6's accepted negative result remains unchanged.

Policy trend-shrinkage-research/1.0.0 defines T=B2-B0 and learns a constrained
lambda in [0,1] from already revealed same-driver/current-stint compatible
forecast pairs. Cold-start/no-trend B0 defaults are explicit. No cross-driver,
cross-stint or R pooling. Oracle results are physically separated and never
inputs to valid forecasts. All points remain shadow, model-based age extrapolation;
direct support zero, no live validation or predictive interval.

Paired B0/S1 MAE for R0/R1/R2/R3 is 0.829805/0.862670, 0.583416/0.595367,
0.510646/0.522764, 0.497912/0.514018 seconds, on N=390/344/314/284.
Mean paired penalties are +0.032865/+0.011951/+0.012118/+0.016106 seconds.
The B2-common and learned-only comparisons also favor B0 under every R.
All adaptive scoring is Intermediate; R0's 15 slick observations use B0 defaults.

18 focused checks; 1,913 real prefix, 1,839 target and 1,790 future mutations;
2,748 training provenance checks and 984 independent lambda checks pass.
Independent review passes 57,134 assertions. Seventeen artifact SHA-256 values
match rebuilds, including a rolling rebuild without Task 7 oracle artifacts.
Python was not executed; the historical 136 Python tests were not rerun.

See docs/adaptive_pace_forecasting.md, docs/trend_shrinkage_policy.md and
reports/task7_validation.md. One previously studied wet race, scarce 0–7 local
learning pairs, shared shocks and retrospective source selection limit inference.
Recommended next task: a locked multi-race prequential validation design for
B0/S1 under Level 0. It requires separate authorization. Task 8 has not started.

## Task 8.1 — Blind multi-race validation design: INCOMPLETE

Current status on 2026-10-05: Task 8 ACTIVE; Task 8.1 INCOMPLETE; Task 8.2
NOT_STARTED; Sprint 2 ACTIVE. Task 7's accepted conclusion B remains frozen.
The owner separately authorized Task 8.1 only. Earlier Task 8 NOT_STARTED
statements above describe Task 7 closure, not the current authorization.

multi-race-validation/1.0.0 defines a programmatically sourced 2025 GP Race
universe (24 races; Australia DEVELOPMENT, 23 validation candidates), component
data quality, model-independent descriptors, overlapping scenario roles and a
deterministic representative-panel rule. B0/B1/B2/S1 and parent policies/code
are hash-frozen. Questions, paired metrics, macro/micro reporting and a sealed
2024 holdout are specified before external forecast results.

Only the Australian saved snapshot was reused. All 23 external sessions are
NOT_ATTEMPTED with null descriptors AND unassessed eligibility. No panel or
numerical external thresholds are finalized. Thirty-four focused PowerShell
checks pass under Windows PowerShell 5.1; five schedule/reference artifact hashes
match rebuilds. No Python, candidate forecast model, forecast metric or oracle
was executed. The historical 136 Python tests were not rerun.

See docs/multi_race_validation_design.md, docs/race_characterization_policy.md,
reports/race_characterization_2025.md and reports/task8_1_design/model_freeze.json.
The current table is outputs/task8_1_design/locked_original/race_characterization_2025.json.
The owner-executed scripts/acquire_task8_1.ps1 uses only accepted observation and
recovery modules, saves new evidence and requires statistical review. Actual
external acquisition/descriptors, new-state review, numeric strata/panel and
multi-race reproducibility remain unresolved. Do not start Task 8.2.

## Task 8.1 — Accepted blind characterization and representative-panel reconciliation

This is the latest Task 8.1 status; earlier design/acquisition statements above are historical.
Task 8.1 is COMPLETE only after the controlled panel-fix delivery is applied and
its receipt verifies every expected output hash. Before that application it remains
INCOMPLETE. Task 8.2 is NOT_STARTED; Task 8 and Sprint 2 remain ACTIVE.

Continuation acceptance PASS. All 23 external 2025 races meet structural integrity:
25,762 source records, 25,479 confirmed completed laps, 283 quarantined; no structural
exclusions. Australia remains DEVELOPMENT. Accepted Type-7 thresholds and all role
candidate sets are unchanged. The panel sort captures the race object explicitly
before switch($role); this is an implementation reconciliation, not a design amendment.

Independent reconciliation passes all seven roles. The four-race panel is China,
Miami, Britain and Netherlands. Netherlands covers SC/VSC/diversity; Britain covers
rainfall/pit-upper; China covers low-control; Miami covers pit-lower. Full-season
validation remains all 23 external races. No forecasts, external performance or
oracle quantities were generated or inspected; Task 7's conclusion remains frozen.

The 52 characterization/regression checks and 53 independent reconciliation checks
pass. Twelve final artifact hashes match two builds under PowerShell 7.6.5. Windows
PowerShell 5.1 synthetic selection tests also pass; cross-runtime serialization
identity is not claimed. The historical 136 Python tests were not rerun.

Spain's missing context and the audited 354 Miami nan / 57 Belgium None compound
tokens remain unknown. Source observations, interrupted/continuation evidence,
rejected provisional outputs and frozen models are unchanged. Historical freezes
retain old implementation hashes; reports/task8_1_panel_fix/effective_freeze.json
records the two authorized implementation/test replacements without policy changes.

See reports/task8_1_panel_fix/review.md and outputs/task8_1_panel_fix/locked_original/.
The next task requires separate Task 8.2 authorization after application verification.
## Task 8.2 — Frozen external-validation execution design

The Task 8.2 design delivery is preregistration only. On verified application,
design_status=FROZEN and execution_status=NOT_STARTED; Task 8.2 retains the existing
NOT_STARTED task vocabulary. Task 8.1 COMPLETE; Task 8 ACTIVE; Sprint 2 ACTIVE.
No external B0/B1/B2/S1 forecasts, MAE/RMSE, errors or oracle were executed or inspected.

The 23-race universe and China/Miami/Britain/Netherlands panel are unchanged.
B0/B1/B2/S1, Q_R/C_R/history/support and R0-R3 remain hash-frozen. Primary external
season comparison is equal-race MacroDelta of exact paired absolute-error changes;
MicroDelta is secondary and observation-weighted. Denominators, unknowns, N=0,
S1 prior-pair audit, oracle-after-primary-freeze isolation and output schemas are
preregistered. Canonical target-minus-forecast bias is preserved; an explicitly
named opposite-sign alias accommodates forecast-minus-target notation.

64 synthetic design tests pass on PowerShell 7.6.5 and Windows PowerShell 5.1,
with deterministic synthetic rebuild. All 1,041 prior evidence/source/contract
files, 36 frozen dependencies and 253 frozen inputs were verified unchanged.
Whole-session adapter parity/leakage and OS oracle isolation are future executor
gates, not claimed complete. No multi-race forecast executor was built.

See docs/external_validation_execution_contract.md and reports/task8_2_design/.
The historical Task 7 result remains development evidence. 2024 remains sealed.
Design application and any later executor implementation/execution are separate;
do not start external validation automatically.

## Task 8.2 — Executor acceptance (latest status, 2026-10-07)

The new CLI harness reconciliation passed all 32 final pre-execution acceptance
conditions. Two fresh independent Australian CLI runs reached PRIMARY_FROZEN;
3,432 transitions and 13,728 native payloads matched canonical historical evidence
per run, with exact key sets and unchanged tolerances. All 14 primary files match
SHA-256 across runs. Two 13-family fixture builds also match. The actual native
Python historical suite ran and passed 136/136 tests.

Executor installation is established only by the subsequent controlled delivery's
APPLIED_HASH_VERIFIED receipt. After verified application the frozen readiness phase
is EXECUTOR_ACCEPTED. This does not authorize or execute the 23 external races or oracle.
Task 8.1 COMPLETE; Task 8.2 design FROZEN; external execution NOT_STARTED;
Task 8 ACTIVE; Sprint 2 ACTIVE. Earlier executor-future statements above are historical.

No statistical/model rule changed. PS5.1/PS7.6.5 logical JSON-array reader parity is
verified; cross-runtime forecast-byte identity is not claimed. Australian development
validation does not establish external predictive value or live validity. Prior failed
attempts retain their FAIL/STOP status and original hashes. See docs/executor_acceptance.md,
reports/task8_2_executor_validation.md and reports/task8_2_executor/acceptance/.
## Task 8.2 — execution-flow correction acceptance (2026-10-08)

Fresh sequential acceptance PASS: all22 groups, including the actual136 Python
regressions. The controlled correction requires independent run-specific
reconciliation before PRIMARY_VALIDATED/PRIMARY_FROZEN and binds its hash in the
freeze. Source/error validation preserves N=0/null metrics and rejects invalid
observations before unchanged arithmetic. Child PS5 module discovery is restored
in the acceptance runner. Models, frozen design and numerical tolerances unchanged.

Installation is pending the new APPLIED_HASH_VERIFIED delivery receipt. Until verified,
the execution-flow fix remains INCOMPLETE and the old executor identity remains
installed. The new seal is a controlled correction, not a rewrite of historical
acceptance. External execution and oracle remain NOT_STARTED; no authorization
is issued. Task8.1 COMPLETE; Task8.2 design FROZEN; Task8 and Sprint2 ACTIVE.
Scientific determinism covers10 byte-identical files and two ledgers differing
only in verified run_id; run-specific reconciliation/freeze metadata is separately
validated. See reports/task8_2_executor/flow_acceptance/REVIEW.md and acceptance.json.