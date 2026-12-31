# Completed-driver-lap observation contract

Rule version: `completed-driver-lap/1.0.0`.

Source normalization version: `fastf1-snapshot/1.1.0`. Completion rules have not
been changed by the UTC-origin fix.

ONE ROW = ONE CONFIRMED COMPLETED DRIVER LAP.

## Source and completion

The primary source is FastF1 `session.laps`. A candidate is confirmed only with:

1. A driver number and positive integer lap number.
2. A unique driver/lap key within the session. All duplicate candidates are
   quarantined instead of selecting an arbitrary record.
3. Explicit `FastF1Generated=False`.
4. A finite, positive source `LapTime`.
5. A finite, nonnegative source `Time`.
6. A nonnegative start strictly before the end, if a start is available.
7. No detected reversal/equality in consecutive driver lap-end timestamps;
   both conflicting records are quarantined.

Missing start or sectors do not independently invalidate a timed lap. They
make related checks unavailable. No missing duration is filled from sector
sums, replay `current_lap_time`, or boundary subtraction. Unconfirmed means
insufficient/conflicting evidence under this rule, not proven non-completion.

Pit, SC, VSC, red flag, deletion, and `IsAccurate=False` do not independently
remove a confirmed observation. Slow lap times are not an exclusion criterion.
The rule was validated on the 2025 Australian GP Race in run
20260927T181654726439Z; see reports/task2_validation.md. Analysis-specific
comparability is proposed separately in docs/comparability_framework.md.

## Schema groups

| Group | Content |
|---|---|
| Identity | Session, season, round, type, event, driver number/code, team, lap number |
| Timing | Start, end, completed duration, three sector durations in seconds |
| Tyre | Compound, source tyre-life laps, stint, fresh-tyre flag |
| Pit | Entry/exit times, derived inlap/outlap indicators |
| Race context | Raw status, interval-derived codes/durations, start/restart indicators, message references |
| Environment | Actual weather sample values, timestamp, age, alignment method |
| Source flags | Source accuracy, generation, deletion, deletion reason |
| Assessment | Completion evidence/reasons, derived quality flags, comparability context |
| Consistency | Sector sum minus LapTime; boundary duration minus LapTime |
| Traceability | FastF1 version, session reference, row index, source hash, rule version |

The unique key is `(session_id, driver_number, lap_number)`. Source snapshots
retain the complete normalized input tables. Race-control references are row
indices into the captured message table. The report records the builder hash.

JSON is authoritative for nulls, booleans, and list fields. CSV empty cells mean
null; lists are JSON-encoded strings. CSV readers must preserve driver IDs as
strings. No independent-lap assumption is made.

## Track context

Lap intervals and state intervals use `[start, end)`. States take effect at
their timestamp until the next event; the final state remains effective to the
queried lap end. Codes: 1 clear, 2 yellow, 4 SC, 5 red, 6 VSC, 7 VSC ending.
Duration is the sum of intersections with the driver's lap interval.

Missing initial coverage, conflicting simultaneous states, unknown codes, or
invalid boundaries produce null duration estimates. Zero means a known absence
of overlap. This assumes the event stream has not silently lost transitions;
the builder cannot independently establish that assumption.

The source `TrackStatus` is retained. Its endpoint convention can differ from
the builder's half-open convention. A membership difference at an exact boundary
is not silently overwritten. Replay leader lap numbers and simulated Safety Car
positions are never used to determine the driver's observation.

## Pit, restart, and comparison

When a pit-event column exists, a null timestamp means no recorded event on that
lap. An absent column means unknown. This is not proof the pit feed is complete.

A restart is a `Started` event following `Aborted`. The first source lap starting
at or after it is flagged per driver. This is a context heuristic; source gaps
can affect it and it does not establish the physical restart procedure.

`comparison_exclusion_reasons` records contexts requiring separate treatment in
a later analysis. It does not remove rows, and an empty list does not certify
comparability. Inspect quality flags and missing context separately.

## Weather and race-control messages

Use the first actual weather sample within the lap interval; if none exists,
use the last sample before the lap starts. Preserve missing fields. No future
sample or interpolation is used. Sample age over 120 seconds at lap end is a
documented review flag, not a validated physical limit. One measurement does not
describe every change during a lap. Rainfall is not track wetness; wind direction
is not numerically averaged.

Messages are matched by half-open time interval. Driver messages require matching
racing numbers; sector messages provide context, not proof of driver exposure.
Persistent track conditions come from track-status events, not only messages
inside the lap. An unavailable message table stays distinguishable from an
available empty table.

### UTC/session-time alignment

FastF1 3.8.3 exposes `t0_date` after telemetry loading. The CLI requests that
loading to align UTC race-control timestamps with session-relative lap times.
Telemetry frames do not define observations, boundaries, or completed duration.
This adds data-download/memory cost, not a statistical feature.

Raw UTC message timestamps are preserved as `TimeUtc`; normalized `Time` holds
session seconds. The snapshot records the origin and normalization version.
FastF1's timezone-naive UTC timestamps are explicitly localized to UTC; aware
timestamps are converted to UTC before subtraction.

If the origin is absent, unloaded, or NaT, `Time` remains null. If any message
cannot be placed on the session timeline, per-lap message references remain
null and `race_control_context_unknown` is recorded. No race-start-time guess,
zero fill, dropped message, or empty-list claim is used as a replacement.
Track-status durations still use their independent session-relative timestamps.

## Consistency and limitations

Both errors are signed. A 3 ms absolute threshold mirrors inspected FastF1
checks; it is a review threshold, not a claim of measurement precision. Errors
do not overwrite LapTime or automatically invalidate completion. Missing or
nonpositive sectors and missing starts require review.

The pipeline does not recover missing laps, confirm data against independent
official results, infer traffic/fuel load, identify physical tyre sets, or compute
telemetry summaries. FastF1 may already have applied defaults and corrections;
preserving nulls cannot reverse those upstream decisions.

Synthetic tests and a saved, reproduced real-session run are required before
the implementation is considered verified. See `reports/task2_validation.md`.

