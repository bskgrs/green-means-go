# Task 4.1 — Information-time contract

Contract: `information-time/pseudo-realtime/1.0.0`.
Experiment: **RETROSPECTIVE PSEUDO-REAL-TIME**, never LIVE-VALIDATED.
This contract closes the information-experiment choice in Task 4. It does not
claim to recover actual field arrival or correction history.

## Origin and cutoff

An origin is `(session_id, driver_number, origin_lap_number=n)` for a confirmed
completed source lap with a finite recorded `lap_end_session_s=t`.
The target is the actual numbered lap n+1. Never replace a missing n+1 with
the next available completed row. Forecast horizon is one numbered driver lap.

The pseudo clock takes the final saved values of already realized observations
as available with zero delay at their recorded event/completion time. This is
an explicit experimental approximation, not a fact about live timing feeds.
Fields from driver laps require lap_number <= n AND lap_end_session_s <= t.
Other drivers' completed laps require end <= t, but borrowing is disabled in
the initial support contract. An outcome completed exactly at t is permitted.
An event/message/weather record requires event_time <= t. No future endpoint
is consulted to extend an interval into the past. Conflicting values at the
same timestamp are UNKNOWN; file ordering does not resolve contradictory ties.

`known_before_origin` means event/completion time < t; `known_at_origin` means
equal to t under the zero-delay convention. Neither means known live. The
target's recorded start is an outcome-side boundary check, not an origin input.
If target start != t, the recorded continuous-boundary scenario fails; no
tolerance or adjusted origin is invented. Times are compared as stored decimals.
No duration is reconstructed as a substitute for LapTime.

## Field permissions

Classes: A = permitted pseudo-time proxy with a qualifying timestamp;
B = retrospective audit/selection only; C = required availability/value UNKNOWN;
D = prohibited future/target leakage. A never implies verified live availability.
Optional missing fields stay null and cannot become implicit model covariates.

| Field | Class and exact permission |
| --- | --- |
| session / driver / lap number | A as observation identity and query configuration, from admitted rows; live identity provenance remains unverified |
| prior completed LapTime / sectors | A only from rows ended <= t and numbered <= n; null sectors stay null |
| compound / source stint / tyre age | A final-snapshot proxies attached to the admitted origin/past rows; no claim of original assignment or physical tyre identity |
| prior pit context | A for admitted completed rows; future target pit classification is D as input |
| track status | A from timestamped stream truncated at t, last unambiguous status; absent coverage is C; target aggregate status is D |
| SC/VSC episode state | A only from past starts and releases already timestamped <= t; future release/end/duration is D |
| weather and rainfall | A from latest unambiguous actual measurement <= t; no interpolation; if missing/stale then C |
| recovery | A only when computed from admitted history and truncated control events under the selected R; final target recovery is D as input |
| eligibility | Final source deletion/generated/accuracy corrections and final per-lap eligibility are B; a prospective state must be independently reconstructed from admitted data |
| forecast support | A only from historical transitions whose target already ended <= t and the origin query; no query target lookup allowed |
| final target support/scenario membership | B as later evaluation labels; D if used to issue a forecast |
| position / other observed context | A only if attached to an admitted row; optional descriptive proxy, not measured traffic gap; no target position |
| final corrected flags / deleted reason | B as quality/selection metadata, never assumed to have arrived at the lap boundary |
| target LapTime/sectors/tyre age/compound/stint/pit/weather exposure | D as predictors, B only after origin for auditing realized scenario/outcome |
| fuel / physical wear / management intent | C unavailable, not fabricated or inferred as measured state |

Weather origin selection is **latest measurement at or before t**, not the
completed-lap builder's first-within-lap sample. A measurement older than 120 s
is marked stale/UNKNOWN: this reuses the existing weather-quality convention
as a reproducible screen, not a validated physical persistence horizon. Equality
at 120 s is not stale. Equal-time duplicates must agree on the field being used.
Rainfall is a sensor Boolean, never proof of a dry or uniformly wet circuit.

## Retrospective selection versus information

The existing R-specific eligible completed origin laps define the *retrospective
analysis cohort* Q_r. Their final deletion/quality labels are B and do not enter
I_t. Keep an all-origin ledger, including origins outside Q_r; filter only for
the declared evaluation population. This is selection with hindsight and must
be reported. It does not reproduce a live issuance policy. Query support may
use B labels of historical training outcomes only as a retrospective reference
sample selection; it must declare that selection explicitly.

Previously saved recovery decisions are suitable for this descriptive cohort
audit, not automatically for a future model's I_t. In the audit the origin's
own already-qualified R state (computed at its start) is the conservative
required regime. First qualifying origin laps are retained, but no forecast
uses knowledge that the target later qualifies. New interruptions known by t
override an earlier state. Target recovery is an after-origin scenario label.
An implementation of prospective recovery must replay the existing rule with
truncated events/history; Task 4 does not change that algorithm.

## As-of audit record

For every proposed field retain: `field_name`, `source_ref`, `source_event_time`,
`source_lap_end`, `origin_time`, `cutoff_relation` (before/equal/after/unknown),
`availability_class`, `permission_reason`, `value`, `revision_history_known=false`,
`information_mode`, and `contract_version`. Derived fields carry upstream refs
and the maximum admitted event time. Configured assumptions are distinguishable
from observed values. Receipt time is null, never copied from event time.

## Leakage prohibitions

No target outcome, future lap, future sampled weather, future control exposure,
future episode release, realized pit/compound choice, or target-dependent
eligibility/recovery/support may enter I_t. Whole-stint normalization, smoothing
with future observations and training on transitions finishing after t are
prohibited. Final corrected values of *past* permitted fields remain an explicit
snapshot bias; truncation cannot remove it. No claim of leakage-free live parity
is permitted merely because an event-time cutoff passes.

## Requirements for a future LIVE-VALIDATED contract

Obtain source/feed identifiers, event and receipt timestamps, first-seen values,
revision timestamps and versions, ordering/tie rules, clock synchronization and
latency evidence, missing/out-of-order message behavior, and persisted actual
decision-time snapshots. Reconstruct exactly what the consumer could see and
test replay/live parity. Record decisions made before later corrections.
That is a new validation scope and version, not enabled by this document.
