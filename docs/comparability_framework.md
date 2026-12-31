# Task 3.1 — Statistical comparability framework

Green Means Go — A Robust Statistical Decision Support System for Formula 1 Race Strategy

Date: 2026-09-27. Methodology version: comparability/0.1.0 (proposed).
Status: Task 3.1 COMPLETE as methodology; Task 3.2 NOT STARTED. Sprint 1 ACTIVE.
No eligibility code, models or statistical effect estimates were produced.
Task 2 completion rule remains completed-driver-lap/1.0.0.

## 1. Purpose and inspected evidence

Specify the population and statistical quantity before selecting observations.
There is no universal valid_lap flag. A completed SC lap can contribute to SC
analysis while being outside a pure-green pace population.

Inspected: AGENTS.md, PROJECT_CONTEXT.md, docs/observation_rules.md,
reports/task2_validation.md, src/green_means_go/completed_laps.py; successful run
status and actual source_snapshot.json/completed_laps.json; installed FastF1 3.8.3
core.py accuracy, tyre processing, schema and driver-ahead routines.
Evidence run: 20260927T181654726439Z; session 2025-01-R Australian GP.
Directories: reports/runs/<run> and outputs/runs/<run>/original and rebuilt.
Task 2 evidence: 927 source records, 858 confirmed, 69 quarantined; 26 passing tests;
five byte-identical rebuilt files. No new eligibility counts or Python execution.
Source snapshot file SHA-256:
697be8cc7fbaa0ce32d89a826181bc4cfd9bf57133eae605ab90cf3c3871778b.
Confirmed JSON SHA-256:
d92126219a5bde5ba2f7996252f3948a78063948b8483830b7de5b2c5b2c657d.

## 2. Completion, comparability and eligibility

Completion is evidence that a source row meets the frozen Task 2 contract.
Eligibility is admissibility for a named outcome, population, role, policy and
information cutoff. Comparability is relational: units or groups need aligned
contexts and common support for a contrast. Identification asks whether data and
assumptions determine the target quantity. These four concepts are separate.

Keep the completed table intact. Linked analytical units may be ordered stints,
pit episodes, SC windows or matched lap sets; record member keys and missing members.
They do not redefine the base driver-lap observation. Sectors are not independent
laps. Never select observations by being sufficiently fast, within 107% of a best
lap, or having small model residuals. An unusual observation is not invalid.

## 3. Estimands and profile contracts

Let Y denote source LapTime in seconds. Conditional mean E[Y|X, population],
median and quantiles are distinct targets. A standardized contrast averages
conditional differences over a declared context distribution. Specify lap-,
driver-, stint- or race-weighting: equal-lap weighting favors survivors/long stints.
No quantity below has been estimated. Global missingness/dependence policies apply
to every profile. Requirements concern the named analysis, not base-row deletion.

### A. Green-flag race pace

Target population: confirmed laps under clear control in a specified race/circuit,
with declared tyre/environment contexts. Green includes wet racing; it is not dry.
Unit: driver lap. Target: conditional running-time distribution.
Require known track coverage, pit context and start/recovery classification for a
steady-running profile. Exclude known SC/VSC/ending/red/yellow overlap, pit passage,
race start and a declared recovery window from that pure profile. Mixed laps stay
available to transition analyses. Status conflicts or required missing context give
unknown, not clear. Condition on compound, age, weather, progression and driver/car;
stratify session, compound and observed environment. Do not exclude rain, old tyres
or slower drivers. Legal-line pace excludes established track-limit deletions;
all-driven-time pace retains them as a separate sensitivity target. Accuracy=False
is a quality concern, not a global gate. Missing sectors need not exclude LapTime.
Free-air pace is a separate target and unknown without traffic exposure.
Selection favors uninterrupted surviving running. Driver/stint serial and shared
phase dependence remain. Interpretation is descriptive, not intrinsic ability.

### B. Tyre degradation / stint evolution

Target: conditional time change across tyre age within a tyre-use episode. Unit:
ordered driver laps grouped by episode. Physical wear at fixed fuel/track/thermal
state is a different, currently unidentified quantity. Require known compound,
age, continuity and at least two distinct ages for a local contrast; this minimum
is not evidence of adequate precision. Pure running-age curves exclude known
pit/start/recovery/neutralized contributions but keep them in tyre exposure history.
Do not reset age after SC or remove the intervening history. Missing age or uncertain
physical set identity gives unknown for age/set-specific analyses. A descriptive
source-stint profile can be less demanding. Condition on race time, weather,
driver/car, newness and observed traffic; stratify compound/episode. Do not remove
used or old tyres. Pit choice and retirement cause informative truncation. Within-
stint dependence is central. Age and race progression may be nearly collinear;
adding both as covariates does not separate fuel, grip and wear. Interpretation:
stint evolution association, not an isolated causal degradation rate.

### C. Pit-in / pit-out and pit loss

Separate targets: inlap/outlap duration distributions; linked entry-to-exit passage
duration; and net time lost over a fixed entry-to-recovery window versus staying
on track. Unit: linked driver pit episode and contributing laps. Require paired
chronological events for passage duration; complete windows, type and comparable
baseline for net loss. Full-lap time is not stationary service duration.
Exclude verified non-service passage only from a serviced-stop-specific population;
keep drive-through, penalty and SC routing strata. Unknown service type remains
unknown: pit timestamps/stint increments do not prove tyre service. Condition
on pre-entry pace, tyre state, weather, race phase, driver/car and observed traffic;
stratify control regime. New-tyre benefit after a stop may mediate total strategy
loss; adjusting it away changes the target. Missing neighboring laps prevents a
complete-window estimate; never bridge gaps silently. Strategic stop selection,
damage and congestion confound baselines. Episodes share serial/race dependence.
Observed passage can be descriptive; causal net loss and stationary service time
are not currently identified by the completed table.

### D. Safety Car effects

Targets: exposed time distributions, gap changes over event windows, and eventually
counterfactual event outcomes under SC versus no SC. Unit: driver-by-SC episode,
linked to laps. Require known exposure chronology; a contrast also needs onset,
release, pre-event context, a fixed horizon, references and gap data if gaps are the
outcome. Non-SC laps are excluded from the exposed role, not the reference role.
Stratify full, mixed onset/release, pit routing and recovery. Condition descriptive
contrasts on pre-event position, tyres and weather; downstream bunching or pit
choices are potential mediators of total effects. Do not exclude slow/accuracy=False
laps. Missing/quarantined member laps can make event totals unknown. Incident
severity and survival select observations. Shared deployment, interference between
cars and driver serial dependence preclude treating laps as independent exposures.
SC-green differences alone do not identify a causal SC effect.

### E. VSC effects

Targets/unit mirror D for VSC episodes, separating deployment, sustained VSC,
ending and recovery. Require codes 6/7 chronology, exposure and reference support.
Code 7 is not pure green. SC/red replacement phases are separate strata outside a
pure-VSC contrast; non-VSC laps may be references. Condition on pre-event phase,
tyres, weather and location if observed. Unknown compliance/delta or transition
coverage remains unknown. Missing transition data selects complete episodes.
Shared deployment and repeated driver observations imply dependence. No VSC in
Australia means no empirical support here, not a zero effect. Interpretation is
descriptive unless a separate causal design is justified.

### F. Track evolution

Target: standardized running-time differences across clock-time windows at matched
contexts; not automatically causal rubbering. Unit: lap within shared time window.
Require timestamps, comparable regimes and common support. Exclude known regime
mismatches for a pure-green comparison; keep other regimes separately. Condition
on age/compound, driver/car and weather; stratify circuit/environment. Use session
time as well as lap number because lapped drivers are not synchronized. Missing
fuel/wetness leaves confounding. Late survivors and nonoverlapping tyre phases
create selection. Shared track windows and serial laps are dependent. Fuel burn,
drying and rubber accumulation cannot be separated reliably from this one race.

### G. Weather effects

Target: conditional time distribution across measured weather exposures. Unit:
lap linked to a source weather window. Require exposure value/time and declared
alignment tolerance. Wrong-session or unplaceable measurements cannot contribute;
stale/missing required exposure gives unknown, not DRY. Retain rain/intermediates.
Condition descriptive running comparisons on driver, phase and tyre context;
stratify control/circuit. For total weather effects, tyre choice and SC may be
mediators; fixed-compound comparisons are different targets. One sample can miss
rapid changes; rainfall is not track wetness and 120 s is a review flag, not a
physical accuracy guarantee. Sample timing and surviving wet laps select data;
shared samples reduce independent information. No causal weather claim is justified.

### H. Traffic/context effects

Target: conditional time difference by measured following exposure; causal removal
of a car ahead is a separate intervention. Unit: lap with validated exposure
coverage, or separately defined future sector unit. Require headway/distance,
identity, alignment and pit/lapped-car handling. Position alone is insufficient.
Missing exposure means unknown for traffic/free-air profiles; observed pace can
retain the lap with traffic unadjusted explicitly stated. Exclude invalid exposure,
not slow laps. Stratify passing, blue flags, pit exits and control state; condition
on pre-exposure pace, tyres, driver/car and phase. Faster cars catch slower cars:
reverse causation matters. DRS/overtakes may mediate effects. Pair/race dependence
and interference remain. Current table has no validated traffic measure; telemetry
helpers are future possibilities. Causal traffic penalties are not identified.

### I. Compound comparisons

Target: standardized differences between compounds over common age, environment,
phase and driver/car support. Unit: lap contributions to a comparison set. Require
known compounds and support; exclude known target mismatches, not slower compounds.
Missing required age/weather gives unknown. Disjoint wet/dry or time regimes mean
unsupported contrast, not permission to extrapolate. Condition on age, newness and
pre-choice context; stratify driver/car, event and control. Strategic selection and
unknown set history confound results; stint/phase dependence remains. Within-driver
contrasts do not remove time-varying confounding. Raw means are not causal benefits.

### J. Within-driver comparisons

Target: conditional change for one driver across named contexts. Unit: paired laps
or weighted sets. Require shared driver identity and overlapping contexts; exclude
different-driver pairs. Condition on phase, tyres, weather, control and measured
traffic; stratify episode. Missing matching fields gives unknown balance. Selective
pair availability/survival affects target population; repeated reference use cannot
multiply independent evidence. Stable driver differences are controlled, but changing
setup, damage and strategy are not. Descriptive unless a causal design is justified.

### K. Between-driver comparisons

Target: standardized driver-car performance difference in contemporaneous contexts,
not isolated skill. Unit: matched driver-lap sets aligned in session time. Require
identities/context/support; exclude out-of-population sessions/regimes. Condition
on tyres, progression and observed weather/traffic; stratify event/team, with same-
team contrasts separately named. Missing setup, fuel or damage is not resolved by
team labels. Survivor/entry selection and shared phases/team dependence remain.
Driver and car are often inseparable; no causal driver-skill interpretation follows.

## 4. Comparability dimensions and variable-role matrix

Dimensions: timing quality, control exposure, pit/service phase, start/recovery,
tyre history, weather/surface, traffic, progression/clock time, driver-car identity,
circuit/event and provenance. No comparability score or distance metric is fitted.
Roles: E exclusion for named profile; C conditioning; S stratification; Q quality;
R sensitivity analysis; U unknown/not identifiable. Roles are analysis-specific.

| Variable | Proposed roles |
|---|---|
| SC | E pure-green; S/C and exposure for SC description; causal effect U without design |
| VSC / ending | E pure-green; S by phase; R transition boundaries |
| Red flag | E uninterrupted pace; S interruption episode; U unseparated stopped time |
| Restart | E declared steady-running window; S standing/rolling/red/SC/VSC recovery; U unknown type |
| Pit-in/out | E non-pit pace; S/target for pit effects; U service vs passage |
| Compound | C/S or target exposure; missing required compound U |
| Tyre age | C pace, target axis evolution; missing age U for age-specific contrast |
| Stint | Grouping/S; continuity conflicts Q; physical set identity U |
| FreshTyre | C/S tyre-newness context, history Q; not a replacement event per lap |
| Deleted | Q/R generally; E explicitly legal-line pace; retained pit/SC context |
| IsAccurate | Q/R; inspect components; False not universal E, True not certification |
| FastF1Generated | E under frozen completion gate; retain quarantine provenance |
| Missing sectors | Q whole-lap pace; U required sector outcome; never fill LapTime |
| Weather | C/S or exposure; alignment Q/R; missing required value U |
| Rainfall | C/S sampled rain; track wetness U; False is not DRY |
| Track status | E/S by profile; conflict/gap Q/U; message not proof of driver exposure |
| Lap number / progression | C/S/order; synchronize with clock time; not measured fuel |
| Driver | C/S/grouping/target; slow driver not an exclusion reason |
| Team/car | C/S; isolated driver/setup effects U |
| Traffic | C/S if measured; U currently; position not headway |
| Track evolution | Target or time-varying C; isolated physical grip U |
| Fuel load/evolution | Direct load/burn U; time is a confounded proxy; future scenario R |

Source Stint can increment with pit passage without a verified tyre change.
FreshTyre must not fill missing tyre age or establish a physical set identifier.
A red/restart lap is useful for interruption analysis even if outside steady pace.
Recovery definitions must separate SC release, VSC ending and Aborted-to-Started;
Task 2's is_restart_lap describes only the last of these.

## 5. Comparability matrix by analysis

P potential contribution after other requirements; E outside named pure profile;
S separate stratum/role; U additional evidence needed. P is not causal identification.

| Context | Pure-green pace | Age evolution | Pit episodes | SC/VSC description | Track/weather | Compound | Driver comparison |
|---|---|---|---|---|---|---|---|
| Clear non-pit | P | P if history known | Reference | Reference | P | P if support | P if support |
| SC/VSC mixed/full | E | S history | S regime | P exposed/S phase | S | S | S |
| Red interruption | E | S history | U/S | S separate exposure | S | U/S | U/S |
| Start/recovery | E declared window | S transient | S | S transition | S | S | S |
| Pit passage | E | S history | P; service U | S | S | S | S |
| Deleted | E legal-line only | Q/R | P/Q | P/Q | Q/R | Q/R | Q/R |
| Accuracy=False | Q/R | Q/R | Q/R | Q/R | Q/R | Q/R | Q/R |
| Sector missing | P/Q total time | P/Q | U if sector required | P/Q | P/Q | P/Q | P/Q |
| Age missing | Limited-adjustment P | U age contrast | P/S | P/S | U if required | U age-standardized | U if required |
| Traffic missing | P observed; free-air U | Confounding | Limited baseline | Gap outcome U if absent | Confounding | Confounding | Confounding |

## 6. Proposed eligibility and provenance structure

Use an analysis sidecar, not replacement rows. Proposed key: observation key +
analysis_id + profile_version + role. Link episodes/comparison sets separately.
Flattened green_flag_pace_eligible, tyre_degradation_eligible, pit_loss_eligible,
sc_effect_eligible, vsc_effect_eligible may be nullable convenience views only.
True means eligible, False ineligible, null unknown, with reasons always joined.
The richer status and profile are authoritative; an unnamed boolean is insufficient.

| Proposed field | Purpose |
|---|---|
| session_id, driver_number, lap_number | Immutable observation identity |
| analysis_id, estimand_id, profile_version | Named analysis/target/contract |
| target_population_id, outcome_definition, information_cutoff | Population, outcome and retrospective/as-of scope |
| role | exposed, reference, outcome contribution, history only |
| eligibility_status | eligible / ineligible / unknown |
| criteria | criterion_id, pass/fail/unknown, observed values, source references |
| reason_codes | Positive and negative explainable reasons, not only exclusions |
| required_missing_fields | Missing inputs blocking this profile |
| conditioning_fields, stratification_fields | Context retained without automatic exclusion |
| quality_flags, sensitivity_tags | Separate from source flags |
| episode_id, member_keys, completeness_status | Linked unit and explicit missing members |
| comparison_set_id, comparability_status | supported / unsupported / unknown, separate from eligibility |
| support_diagnostics | Counts, overlapping ranges and imbalance by declared strata |
| interpretation_status | descriptive / causal_not_identified / causal_assumptions_required |
| source_snapshot_hash, source_row_index, source_event_refs | Decision evidence |
| completion_rule_version, fastf1_version, normalization_version | Reused source provenance |
| policy_hash, evaluator_version, decision_time, reviewer_note | Reproduction and review trail |

Proposed logic: a known required violation makes that profile ineligible; otherwise
any unknown required criterion makes it unknown; otherwise eligible. Record every
criterion even after a decisive failure. Optional covariate missingness can limit
comparability without blocking descriptive eligibility. Eligible description can
coexist with unsupported causal contrast. No rule converts null to zero or False.
Task 2 comparison_exclusion_reasons are context hints, not Task 3 eligibility;
an empty list is not a pass. Do not overwrite source flags or completed status.

Example reason codes: completion_confirmed, timing_source_available,
known_sc_overlap, known_pit_passage, restart_type_unknown, required_age_missing,
traffic_unobserved, source_status_conflict, legal_line_deleted,
weather_alignment_uncertain, comparison_support_absent, episode_member_missing.
Every reason cites values, thresholds/windows and a source pointer. Every change
to thresholds, population or semantics needs a new policy version.

## 7. Missing-data policy

Separate unconfirmed completion, missing outcome, missing exposure/confounder,
structural no-event, invalid measurement and unresolved semantics. No imputation
of duration, age, wetness, fuel or discrete state is authorized here. No numeric
interpolation of categorical fields. Available-column null pit timestamp means
no recorded event under Task 2, not independently verified feed completeness.
Report flows/null rates by driver, compound, phase and event with both source and
confirmed denominators. Missingness in Australia clusters in SC/pit contexts;
MCAR cannot be assumed. MAR versus MNAR is not established by observed data alone.
Future imputation/weighting requires an explicit design and sensitivity analysis;
it cannot manufacture completion or create unsupported treatment comparisons.

## 8. Temporal and repeated-observation dependence

Driver laps are ordered within tyre episodes; track/weather events are shared
across drivers. This is crossed dependence, not 858 IID observations. Reusing one
reference lap does not create independent references. Report driver, episode and
event counts alongside laps. Later resampling must preserve sequences and shared
race/event blocks. One race cannot establish between-race uncertainty. Multiway
clustering/hierarchical methods need enough groups; neither is implemented now.
Future evaluation should use forward blocks or held-out races, retain complete
episodes and account for carryover. Random lap splits leak shared conditions.
Do not choose recovery length by searching for when observed times look normal.

The snapshot is retrospective. Deletion, corrected tyres and final source flags
may be learned after the lap. Future decision support needs as-of provenance;
this dataset does not establish what was known live. A within-lap weather sample
can be available at completion without being available at the lap's start.

## 9. Selection bias and causal interpretation

Filtering slow laps trims the outcome; requiring IsAccurate selects against pit/SC;
complete sectors select against starts; long stints select survivors. Completion
itself may depend on weather/traffic/incidents. Complete-case inference describes
retained observations unless transport assumptions are justified. Endogenous pit
choices and retirement cause informative truncation.

For causal claims first define intervention, comparator, timing and horizon.
Exchangeability, positivity and consistency are identification requirements, not
properties guaranteed by cleaning or matching [S2]. In F1, interference also matters:
one car's strategy can affect others. Conditioning on post-treatment tyres or gaps
may remove part of a total effect. These are project-specific identification risks;
no causal strategy effect is identified by the current evidence.

## 10. Uncertainty, sensitivity and distribution shift

Separate measurement/alignment, missingness, finite-sample, identification and
transport uncertainty. Many dependent laps and a narrow interval do not resolve
the other uncertainties. No numerical uncertainty score is proposed here.
Predeclare sensitivity variants: deleted retained/restricted; all timed/source-
accurate subset; timing warnings retained/restricted; weather sample-age limits;
full/partial control exposure; restart recovery windows; provisional/verified tyre
continuity; complete-case/missingness scenarios; equal-lap/equal-driver weighting.
State how each restriction changes the population. Existing 3 ms/120 s values are
review settings, not validated physical thresholds. Exact-boundary disagreements
need source-precision review; no arbitrary epsilon or recovery threshold is adopted.
Check overlap before standardization; report unsupported and sparse strata. Future
leave-one-driver/event/race sensitivity needs sufficient groups and must reveal
single-event dependence. Circuit, tyre specification, regulations, weather and
FastF1 processing changes can shift distributions. Deterministic Australia rebuild
is not cross-race validity. Preserve source, policy and analysis hashes.

## 11. Actual Australian examples

Illustrations only, not computed eligibility labels. Session 2025-01-R throughout.

| Key driver/lap (number) | Saved evidence | Methodological interpretation |
|---|---|---|
| NOR1 (4) | 117.099 s; SC48.772 s; sector1 null; boundary error +0.272 s; start | Confirmed; outside pure-green; mixed-SC/start contribution with quality caveats; sector1 analysis unknown |
| NOR5 (4) | 143.648 s; full SC; outlap; stint4; age5; FreshTyre=False; weather age140.715 s | SC/pit passage retained; service unknown; weather alignment review; not pure-green |
| NOR20 (4) | 90.710 s; clear; non-pit; INTERMEDIATE age20; rainfall=True; no quality flags | Candidate observed green pace, not automatically dry/free-air or comparable to slick laps |
| NOR44 (4) | 105.587 s; inlap; yellow23.657 s; deleted turn12; accuracy=False | Outside pure-green legal-line pace; useful pit/event context despite deletion |
| BEA40 (87) | 113.822 s; full SC; outlap; MEDIUM; age null; FreshTyre=True | Age-specific analysis unknown; SC/outlap description possible; newness cannot fill age |

The 271 SC-context laps come from three SC periods, not 271 independent deployments.
Of 69 quarantined records, 68 have SC context and 51 are laps 2–4 for 17 drivers.
Whole-event totals can therefore be incomplete. The source message SAFETY CAR
THROUGH THE PIT LANE explains why passage must be separated from serviced stops.
No VSC/red/restart examples occur under Task 2's definitions; do not invent them.
Zero Aborted-to-Started restart flags do not mean no SC release occurred.

## 12. FastF1 limitations and unverified assumptions

Installed FastF1 3.8.3 is the version-specific source inspected [S1]. Its accuracy
check combines pit absence, permitted track status, non-generated timing, sector
availability/sums and prior-lap conditions. IsAccurate is consequently a composite
selection flag, not an independent measurement-error diagnosis. FastF1 normalizes
and corrects upstream data; the snapshot is not an untouched official timing feed.

Completed fields cover timing/identity/tyres/pit/control/weather/flags/provenance.
Snapshot-only fields also include Position, sector session times and speed traps;
none supplies validated traffic headway. Direct fuel load/burn, tyre temperatures,
wear, physical set IDs, stationary service duration, setup, damage and driver intent
are not observed in the analytical table. Team is not a complete car specification.
FastF1's driver-ahead helper warns about pit-lane cars and integration error [S1].
Telemetry loading for the UTC origin does not establish traffic features or new
independent observations. No telemetry feature work is performed here.

Cannot currently verify: physical tyre continuity; pit/control feed completeness;
rainfall-to-wetness mapping; exact restart procedure; fuel/energy-saving effects;
absence of damage; causal exchangeability; context overlap outside this race;
stable measurement across source versions; live availability of final flags.

## 13. Unresolved questions and next task

Open decisions: race population and weighting; descriptive versus causal target;
physical tyre-episode evidence; service-stop classification; standing/rolling/SC/
VSC restart semantics; recovery horizons; weather/wetness alignment; traffic
measurement; minimum support/precision requirements; defensible fuel scenarios.
These unknowns must remain explicit. They do not justify invented cutoffs.

Exact recommended Task 3.2: specify versioned executable contracts and implement
a derived eligibility sidecar for currently observable descriptive profiles,
with eligible/ineligible/unknown decisions and criterion-level provenance. Freeze
each profile's semantics and thresholds before implementing it; unsupported
traffic, physical-degradation and causal-pit/SC/VSC targets remain explicitly
unknown. Validate synthetic missingness/boundaries and an Australian eligibility
flow audit while preserving all 858 base rows and the 69 quarantined records.
No models. Task 3.2 has NOT been implemented or started in this task.

## 14. Research sources and evidence boundaries

[S1] FastF1 official source: https://github.com/theOehrly/Fast-F1/blob/main/fastf1/core.py
Version-specific evidence is the inspected local .venv/Lib/site-packages/fastf1/core.py
3.8.3: _check_lap_accuracy, tyre-life/newness processing, Laps._COLUMNS and
add_driver_ahead. Public main can differ. The official docs endpoint returned 403;
local installed primary source supplies the implementation claims above.

[S2] Hernan and Robins, Causal Inference: What If, author-hosted text:
https://www.hsph.harvard.edu/miguel-hernan/wp-content/uploads/sites/1268/2024/04/hernanrobins_WhatIf_26apr24.pdf
Used for identification concepts, not proof that F1 assumptions hold. The F1
estimands, policies and risk assessments are project methodology proposals grounded
in inspected artifacts. They are not presented as implemented or empirically fitted.

Task 3.1 COMPLETE as methodology. Task 2 remains COMPLETE. Sprint 1 ACTIVE.
