# Task 8.1 blind multi-race validation design

Contract: `multi-race-validation/1.0.0`. Design frozen 2026-10-05.
Current status: INCOMPLETE, pending actual external-session acquisition and
statistical review. Task 8 ACTIVE; Task 8.2 NOT_STARTED; Sprint 2 ACTIVE.
Task 7 conclusion B and Task 6's negative result remain frozen.

## Question and blindness

Characterize the 2025 GP Race universe and fix a representative panel and
full-season validation plan before inspecting external-race model performance.
Use [the characterization policy](race_characterization_policy.md). No B0/B1/B2/S1
candidate forecast, target-versus-prediction metric, oracle optimum or learned
lambda performance may be computed or inspected in Task 8.1. Reading accepted
Australian development evidence and hashing frozen model code are permitted.
The characterization script imports none of the model/oracle helpers.

The schedule source supplies 24 races: Australia DEVELOPMENT, 23 initially
unseen candidates. Only Australia's accepted snapshot currently exists locally.
Failures cannot disappear from the candidate ledger. Context missingness and
source quarantine are described, not filled or used as outcome-based selection.

## Two future layers

1. Representative panel: descriptive scenario interpretation, at most seven
   unique races with no forced minimum. Overlapping roles are natural.
2. Full-season external validation: all structurally intact non-development
   candidates, including partial-context races and zero-forecast-availability
   races. Report exclusions and reasons against all 23 candidates. The panel is
   not an independent second holdout: it is a subset of the full-season layer.

## Descriptor strata and deterministic selection

The algorithm is frozen before descriptors are measured. Threshold numerical
values will be derived only from candidate descriptors, never model performance.
Process the following roles in this order:

| Role | Definition | Extremity order |
| --- | --- | --- |
| LOW_CONTROL_NO_RAINFALL | Full track coverage; zero SC/VSC/red exposures; NO_RAINFALL_OBSERVED category | Earlier round |
| SC_UPPER_QUARTILE | Full track coverage; positive SC fraction >= external Q3 | Larger SC fraction |
| VSC_EXPOSED | Full track coverage; positive VSC/ending exposure | Larger VSC fraction |
| RAINFALL_OBSERVED | Usable linked true rainfall, mixed or true-only | Larger true/usable linked rainfall fraction |
| COMPOUND_STINT_DIVERSITY | Compound count >= external Q3 AND source-stint count >= external Q3 | Larger compound count, then source-stint count |
| PIT_UPPER_QUARTILE | Known pit flags throughout; pit-context fraction >= external Q3 | Larger pit-context fraction |
| PIT_LOWER_QUARTILE | Known pit flags throughout; pit-context fraction <= external Q1 | Smaller pit-context fraction |

SC quartiles use only TRACK_STATUS PASS candidate races; pit quartiles only
PIT_CONTEXT PASS candidates. Compound/stint quartiles use known counts. All
quantiles use type 7; equality is included. Australia never sets thresholds.
Quartiles are relative scenario descriptors, not physical intensity thresholds.
Missing axes never satisfy a role. Ties/sparse distributions may collapse upper
and lower roles onto the same race; retain memberships and report that redundancy.
Do not manufacture distinct scenarios to reach 5-8 races.

For each role, reuse the earliest-round already-selected qualifying race if
possible. Otherwise choose the stated extremity, then earlier round, then ordinal
session ID. A session ID is unique, so the final tie is deterministic. Reuse
minimizes redundant selections without an opaque distance/scenario score.
Retain every qualifying race per role and all assignments; absent roles remain
UNREPRESENTED. The first assigned role is a race's primary role, later assignments
are secondary. Exact panel confirmation awaits the full availability audit and
manual methodological review. NOT_ATTEMPTED rows defer final panel selection.

These overlapping strata are design roles. Numeric thresholds and their actual
support must be frozen after blind characterization and before Task 8.2. A role
with no meaningful observed support stays unrepresented; no model-informed
replacement is allowed. Explicitly compare selected descriptors for overlap.

## Frozen models and experiment boundary

Freeze B0/B1 baseline-point-experiment/1.0.0, B2 local-pace-trend/1.0.0 and S1
trend-shrinkage-research/1.0.0, plus the exact implementation bytes and parent
contracts listed in reports/task8_1_design/model_freeze.json. The acquisition
workflow refuses changed hashes. Frozen specifications include h=1 actual
numbered n+1, recorded completion origin, pseudo-information-time, maximal
contiguous history, Q_r/C_r, R0-R3, abstention, Level-0 restrictions and λ learning.
No cross-race learning/pooling is added by validation. Each race resets history.
Direct empirical support and model-based extrapolation remain distinct. Do not
assume Australia's zero-support result numerically holds in every new race;
audit the unchanged support rule during Task 8.2. No interval, physical degradation,
causal Stay Out or live deployment claim.

The existing Task 4 audit and Task 5-7 runners have Australian paths embedded.
Task 8.1 does not edit or run them for candidates. A future Task 8.2 session
adapter must reproduce Australian frozen payloads/metrics and maintain all
prefix/mutation/cutoff/oracle-isolation checks before external scoring. Any
semantic change requires an explicit contract decision, not a path fix disguise.

## Pre-registered future questions

Q1: Does B0 remain a useful reference outside Australia? "Strong" has no invented
absolute cutoff; describe accuracy, availability and relative baseline results.
Q2: Does B1 continue to underperform B0 on identical evaluable origins?
Q3: Does B2 continue to lack incremental predictive value against B0?
Q4: Does retrospective constant-λ oracle potential recur, separately labeled?
Q5: Does forecast-valid S1 remain unable to realize oracle potential?
Q6: How do these findings vary by descriptor role and R policy?

No retuning, best-R selection or rewritten question after results. If a method
fails, retain that outcome. Oracle is a separate retrospective upper-bound
diagnostic and never feeds forecast λ, history, loss, panel or thresholds.

## Future metrics, denominators and aggregation

For each R and each race, compare B1/B2/S1 with B0 on identical issued,
confirmed-target, scenario-compatible keys. Primary mean paired change is
mean(|e_candidate|-|e_B0|), negative favoring candidate. B2 and S1 primary
comparisons remain separate questions, not an averaged winner. Preserve S1 full
B0-available, B2-common and learned-only cohorts plus cold-start/no-trend defaults.
Preserve pair-specific full/common baseline denominators; do not compare
unmatched MAEs. Missing next numbered targets remain missing, never skipped.

Secondary: MAE, median AE, RMSE, signed mean error (target minus forecast),
maximum AE; paired median/IQR/range and improvement/tie/worsening counts.
Use the inherited 1e-9-second display tie convention, not practical significance.
Report every all-origin, Q_r, issued/abstained, observed/unobserved, scenario
failed/unknown and scored denominator, plus driver/stint/compound/sequence strata.
No outlier deletion. Show zero-scored races with null metrics.

MICRO summarizes all scored observations, with explicit race contributions;
for RMSE take sqrt(total squared errors / total N), not mean race RMSE.
MACRO gives equal weight to each race with a defined metric for that exact
R/method pair/cohort; report count and identities of undefined/excluded races.
Mean paired changes and each scalar race metric are averaged separately.
Macro median AE is mean of race medians, distinct from pooled median AE.
Full-season results are primary for within-season breadth; the panel explains
scenarios. R policies are never pooled and nested cohorts are not independent.

Race is a higher-level group; histories, drivers, stints and common events remain
dependent. No IID lap tests, default bootstrap, p-values or confidence intervals
are authorized by this design. Performance differences are descriptive finite-
snapshot estimates; a future inferential extension needs an accepted dependence
and race-sampling contract. No claim of population significance from many laps.

## Bias, holdout and claims

Reviewed Task 4-7 acquisition/runner configuration and saved source provenance
identify only 2025-01-R as development. No other used race was found in that
reviewed scope. External forecast artifacts were not searched/read for performance.
Schedule names, human race reputation and known sporting outcomes do not select
the panel. The blindness manifest records actual executed scripts and hashes.
This is an audit trail, not a proof of unknowable human memory.

2024 remains sealed: no acquisition, descriptors or model results inspected here.
A future cross-season holdout is feasible after freezing the 2025 procedure and
recording a contamination audit; no untouched-human-knowledge claim is made.
2025 validation can support bounded within-season multi-race robustness only,
not cross-season, all-track, future-regulation, live or causal generalization.

## Execution and acceptance

Owner command from canonical root:

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\scripts\acquire_task8_1.ps1
```

This command invokes project-local Python solely for the existing regression
suite and accepted observation/recovery pipeline. It acquires candidates in
round order, reuses Australia, records all failures, preserves snapshots, checks
same-snapshot observation hash equality, and runs characterization twice.
It writes a new run only and never automatically marks COMPLETE or starts 8.2.
The assistant has not executed this Python-launching command.

Acceptance requires actual candidate availability audit, blind descriptors,
recovery/new-state review, supported numerical thresholds/panel, source/version
and preservation checks, executed tests and deterministic rebuild evidence.
The preliminary design/reference table is not full-season execution evidence.
