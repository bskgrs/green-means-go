# Task 8.1 race characterization policy

Version: `multi-race-validation/1.0.0`. Frozen 2026-10-05 before external-race
forecast performance. One row is one 2025 Grand Prix Race session. JSON is
authoritative; CSV null cells are unknown and nested values are JSON strings.

## Source and lower-level contracts

Use the archived FastF1 schedule provider JSON referenced by installed FastF1
3.8.3 `events.py`. Include positive RoundNumber entries with exactly one `Race`
session. Testing, sprint, practice and qualifying are excluded. Validate unique
rounds/session IDs. Preserve schedule bytes and SHA-256; no hard-coded race list.

Australia round 1 is DEVELOPMENT, excluded from both external validation layers.
The other 23 schedule rows are UNSEEN_VALIDATION_CANDIDATE unless documented
development use is found. This is a repository-evidence classification, not proof
that no human has ever seen these races. Previously studied Australia is a
reference, never an external replication.

Load new races with the accepted project CLI, which invokes FastF1 session.laps,
then completed-driver-lap/1.0.0 and fastf1-snapshot/1.1.0 unchanged. Requesting
telemetry only obtains t0_date; do not derive telemetry features. Use FastF1 3.8.3.
Keep normalized snapshots, all confirmed and quarantined records and validation.
Offline rebuilds use the same snapshot. Recovery-sensitivity/1.0.0 supplies a
sidecar; no forecast code runs. No physical tyre, recovery or causal claims.

## Availability and integrity

Each scheduled race remains a row, including NOT_ATTEMPTED, load/build failure,
PARTIAL, and CHARACTERIZATION_FAILED. Retain error text and any available files.
An unloaded count is null, never zero. A present null pit timestamp means no
recorded event only when the column exists, under the accepted observation rule.
Unassessed external validation eligibility is null; development exclusion or a
known load/integrity failure is explicit false with a reason. Missing candidate
data is not silently classified as a substantive exclusion.

The source/confirmed/quarantine denominators are separate. Source missingness
reports column presence, null count and fraction for LapTime, sectors, compound,
age, stint, track status and pit times. Pit timestamp null fractions are source
storage descriptions, not missing-feed fractions. Confirmed missingness and
consistency warnings come directly from the accepted builder validation.

OBSERVATION_BUILD PASS requires every accepted builder structural check, a
nonempty confirmed dataset, unique confirmed keys, positive source durations,
explicit non-generated confirmation and complete source-row accounting.
DUPLICATE_INTEGRITY refers to confirmed keys. Raw duplicate groups are reported;
their correct quarantine is not a failure of confirmed-key integrity.
COMPLETION is PARTIAL when any row is quarantined, PASS when none are quarantined,
FAIL for accounting failure. It never asserts physical race completion.

TRACK_STATUS uses complete known SC/VSC/ending/red overlap values on confirmed
laps. PIT_CONTEXT requires known inlap AND outlap flags. TYRE_CONTEXT requires
known compound, source age AND source stint. These components are PASS if every
confirmed row is known, PARTIAL if some, UNKNOWN if none or denominator empty.
WEATHER uses known rainfall/time without stale/unavailable weather flags, with
the same PASS/PARTIAL/UNKNOWN rule. The existing stale convention (>120 seconds)
is retained, not calibrated physical persistence. Missing other weather variables
remain explicit in the field-level missingness.

Overall FAIL means structural failure; otherwise any non-PASS component makes
overall PARTIAL. No scalar quality score. The full-season minimum integrity
contract is structural PASS and no known development contamination. Partial
context does not exclude a race globally: future forecasts may abstain, even
everywhere. Descriptor roles require their relevant axis to be known. No
missingness percentage is tuned to model performance. Every exclusion has a reason.

## Descriptor definitions

- Pit-in/out: count explicit true confirmed flags separately. Pit-context is
  their union, counted once per lap; driver count is distinct recorded drivers.
  All-unknown pit context remains null. No stationary time or net loss estimate.
- Control exposure: positive interval overlap on [lap_start,lap_end), using
  accepted right-continuous states. VSC includes code 6 OR ending code 7, counted
  once per lap. SC=4, red=5. Positive counts use known overlaps. Fractions divide
  by all confirmed laps and are observed lower bounds when coverage is partial;
  full missingness is retained. Entirely unknown overlap gives null, not zero.
  Clear-only requires complete code set {1} and coherent source raw status '1'.
- Episodes: count observed entries into contiguous code-4 runs, code-{6,7}
  runs, or code-5 runs. Equal-time contradictory states are unknown. These are
  recorded episodes, not verified physical totals; silent gaps and unknown
  transitions can hide/split episodes. Untimed/absent timelines give null.
- Restart: count explicit true accepted Aborted-to-Started first-driver-lap
  flags; all unknown flags give null. This is not an SC release or physical
  restart-procedure classification. Quarantine positive/unknown control overlap
  counts remain separate, with no boundary/duration imputation.
- Rainfall linked to laps: report true/false/unknown counts, true/all-confirmed
  fraction and true/known-Boolean fraction. Raw and stale samples are retained.
  The weather category uses only non-stale linked samples: mixed=true and false;
  rainfall=true only; no-rainfall=false only; insufficient=no usable sample.
  These are observations, never wet/dry track claims. The source-table rainfall
  category is also reported and covers the captured session weather table.
  Usable true/false counts and true/usable fraction are separate; only that
  non-stale fraction orders representatives for the rainfall role.
- Temperature distributions use non-stale linked weather, not interpolated
  telemetry. Source sample reuse across laps does not create independent weather
  measurements; extrema are descriptive, with available counts.
- Compound: confirmed lap/driver/joint driver-stint counts by source compound;
  null has an explicit `<NULL>` bucket excluded from diversity count. A stint
  spanning source compound labels can count in more than one compound bucket.
- Tyre age: known fraction, range/quartiles and distinct values by compound.
  Age is a source counter, not measured wear.
- Source stint groups: distinct (driver_number, stint_number) in confirmed PLUS
  quarantined normalized records with known identity. Include zero-confirmed
  stints in length summaries. Unknown-identity/stint records are separate.
  Summarize source stints per source-represented driver (including drivers with
  only quarantine), separate source/confirmed driver counts, and confirmed laps per source
  stint. Report zero-confirmed source stints separately. Short means fewer than two confirmed laps: insufficient even for
  two-point geometry, not a reliability threshold or actual forecast availability.
- R0-R3: reuse accepted recovery validation counts, preserving E/I/U and the
  confirmed denominator. Verify sidecar input hashes/version/checks. Counts are
  retrospective origin-like eligibility, not issued forecasts, support or errors.

Quantiles use sorted finite known values with linear interpolation at
(N-1)*p (type 7). Empty denominators/distributions remain null. No discrete field
is numerically interpolated; quantiles summarize distributions only.

## New-state handling

Flag positive VSC, red and restart exposure as states not observed in Australia's
accepted snapshot. Existing recovery red semantics keep physical procedure
unknown and may make post-red populations unknown. Missing, conflicting or
novel source conditions are retained and reviewed as implementation bug,
legitimate new state, or methodological gap. Any frozen-model-affecting change
is a validation-contract issue: stop, preserve evidence, do not retune silently.
