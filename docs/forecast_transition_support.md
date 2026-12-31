# Task 4.2 — Forecast transition-support contract

Policy: `forecast-transition-support/1.0.0` (methodological contract).
Information contract: `information-time/pseudo-realtime/1.0.0`.
This is separate from and does not modify `comparison-support/1.0.0`.

## Unit, observed transition and scenario

A transition key is `(session_id, driver_number, origin_lap_number,
target_lap_number=origin_lap_number+1, R_definition, policy_version)`.
One transition is not one independent completed lap. Its endpoints remain
references to the unchanged completed-lap dataset.

`target_observation_status` is CONFIRMED, QUARANTINED, ABSENT or AMBIGUOUS.
An empirically observed h=1 outcome requires unique origin and target confirmed
records, same driver/session, consecutive numbers, known positive source target
LapTime, target end > origin end, and known boundary ordering. A missing or
quarantined n+1 is not skipped. ABSENT does not establish retirement or a
completed race; do not infer either from absence alone.

Define retrospective origin cohort Q_r as existing R-r eligible completed laps.
For that cohort, `realized_transition_status` describes scenario C_r:

1. Unique confirmed target with start exactly origin end and end > start.
2. Origin and target both eligible under the **same** existing R-r definition.
3. Same known recorded source stint and compound; source age advances by exactly
   one recorded lap. A different increment is a different/ambiguous recorded
   transition, not evidence of physical ageing; no correction is invented.
4. No pit/start/restart/non-clear exposure on either endpoint, already enforced
   by existing eligibility. Track state at origin must explicitly be AllClear.
5. Same known neutralization/release episode context for both endpoints; a
   change is a regime-transition scenario, not the initial same-regime target.
6. Origin rainfall measurement is known and fresh. The latest measurement at
   target end and every intervening actual measurement must be known, fresh
   under the same 120 s screen, and have the origin's Boolean value. A changed
   value is a rainfall-regime transition. This is observed-sensor continuity,
   not continuous knowledge of actual rain between samples.

The initial target is deliberately narrower than Task 4's provisional scenario:
same recorded source stint/compound, same observed rainfall class and control
episode, both endpoints qualified under R. Physical continuity is not inferred.
Weather temperatures, humidity and wind may vary within this scenario and are
not fixed at their eventual values. Their origin readings are descriptive.

Known violations produce UNSUPPORTED **for this scenario**, even if the lap is
confirmed. Missing required information produces UNKNOWN. Known failure dominates
an additional unknown in this conjunction, but all reasons remain recorded.
Missing target outcome is UNKNOWN unless an independently known source condition
already rules out the scenario; the descriptive audit conservatively leaves
quarantined/absent target scenarios UNKNOWN without inventing their completion.
SUPPORTED here means a retrospectively observed scenario-conforming transition;
it is not yet support for predicting a different future transition.

## Forecast-origin support: a separate decision

`origin_support_status` is computed **without looking at the query's target**.
It asks whether already observed history represents the query's required
origin-to-next-age transition. Keep it separate from realized_transition_status.
Do not call the query supported just because its target later completes well.

Reference candidates are earlier numbered transitions of the same session,
driver and recorded stint, whose target ends <= query origin time. Use only
their retrospective C_r=1 outcomes under the same R, with the same compound,
released episode and origin rainfall class. Maintain UNKNOWN historical
candidates when missing fields could change membership. Missing source records
within the numbered history are possible unknown transitions, never silently
removed from the support search.

The initial empirical support contract uses **exact recorded origin tyre age
and the recorded +1 target-age transition**. It deliberately authorizes no age
smoothing or tolerance. SUPPORTED requires at least one matching, known
scenario-conforming reference transition. One witness proves representation,
not precision or an adequate independent sample size. Additional missing
candidates do not erase a known witness, but are reported.

If no known witness exists and an unresolved candidate could match, status is
UNKNOWN. If all required query dimensions are known and there is no matching
reference (or a known required regime fails), status is UNSUPPORTED. A missing
required query dimension is UNKNOWN before reference matching. No arbitrary
sample-size or temporal-distance cutoff is introduced.

### Important consequence of the conservative initial contract

With strictly increasing tyre age in a single stint, earlier transitions have
smaller origin ages. They do **not** directly support the next, older-age query
under this exact-age contract. Therefore there can be many observed continuous
transitions and **zero directly supported forecasts**. This is a legitimate
negative support finding, not a reason to drop tyre age or relabel extrapolation.
The contract closes the rule choice; it does not promise a useful nonempty
baseline forecasting population. A later proposal to forecast age evolution
must explicitly authorize and validate model-based transport/extrapolation.

## Support dimensions and borrowing

| Dimension | Initial rule |
| --- | --- |
| session, driver, current recorded stint | Exact; direct history only |
| compound | Exact; missing is unknown |
| recorded age transition | Exact origin age and target increment +1 |
| recovery definition | Exact R0/R1/R2/R3; both endpoints eligible; never mix R evidence |
| control/release context | Exact released episode; known pre-intervention context is an explicit NONE, not a missing episode |
| observed rainfall | Exact Boolean stratum, origin as-of sample and observed transition continuity |
| chronological availability | Reference target end <= query origin; no future reference |
| race lap / elapsed time / history distance | Descriptive; no arbitrary closeness threshold or assumption of exchangeability |
| other weather / position | Descriptive as-of context, not extra support dimensions in 1.0.0 |
| fuel, traffic, physical tyre state | Unavailable; no claim to control them |

Age values between observed ages are not automatically authorized interpolation
under this exact-state policy; they are unrepresented states. Values outside
the past reference age range are explicit age extrapolation. Record range and
distance where known, but do not convert these diagnostics into support.
Even a represented state does not establish temporal stationarity.

Same-driver/different-stint, other-driver/same-compound, other-driver/different-
stint and different-phase borrowing are all **disabled in 1.0.0**. A later
contract must name the target, overlap, transport/exchangeability assumptions,
unobserved differences, temporal restrictions and suitable holdouts. A hierarchy
may express such assumptions; its existence does not justify them. Label any
later borrowed predictions MODEL_BORROWED, never DIRECT_EMPIRICAL support.

## Changes, missingness, recovery and abstention

Pit entry/exit, compound/stint changes, SC start/end, VSC, red/restart and recovery
qualification changes are valid observed events but are outside the initial
same-regime scenario where a required condition fails. Unknown red restart
procedure stays unknown. Passing from a lower to a higher clean-witness count
after R qualification is not itself a regime violation; switching R labels is.
Observed rainfall change alters the scenario; ordinary temperature/wind change
does not automatically exclude a transition. No new source completion filter.

Missing origin state, missing age, stale/no weather, ambiguous episode membership,
unplaced source records or quarantined intermediate outcomes remain explicit
unknowns. Failure and unknown reasons are separate arrays. Missing is never
zero/False/dry. A missing target is never replaced with the next available lap.

Forecasts must abstain for UNSUPPORTED/UNKNOWN origin support, unknown required
information, out-of-contract borrowing/extrapolation, or unvalidated precision.
Support and precision are distinct: this policy defines no minimum effective N,
confidence cutoff or performance acceptance threshold. No LapTime estimate is
returned by this metadata audit.

## Dependence and validation record

Transitions n-1→n and n→n+1 share an endpoint and history. Repeated driver/stint,
time and common session/episode effects add dependence. Counts are not effective
sample sizes. Chronological validation must separate origin inputs from later
labels and retain target absence, quarantine, scenario failure and abstention.

Retain each key, origin time, target status, Q_r selection, realized scenario
status/reasons, same-stint status, episode/compound/age/rainfall, as-of field
provenance, information policy, origin support/status/reasons, reference keys,
direct vs borrowed role, extrapolation diagnostics and all source/policy hashes.
Do not score only issued predictions without publishing all-origin denominators.

Task 3.5 asks whether observed populations are comparable for a specified
comparison estimand. Task 4.2 asks whether **already available history** supports
a forecast transition. Neither status can substitute for the other.

## Final estimand

Let Q_r be the explicitly retrospective R-specific eligible-origin population;
t the recorded end of origin n; I_t^P the permitted pseudo-time history; and C_r
the realized scenario above. Define

`F_r^P(y | I_t^P, Q_r=1, C_r=1) = P(Y_(d,n+1) <= y | I_t^P, Q_r=1, C_r=1)`.

Y is final confirmed source LapTime in seconds. The support gate S_r(I_t^P)
governs whether an estimator may issue this distribution, not whether the
population outcome exists. C_r and Q_r are selection conditions, not an action
intervention or origin-known target labels. This is h=1, same-session,
current-stint-oriented, observational and non-causal. It is not live-validated,
an unconditional forecast, or the causal effect of choosing Stay Out.

The empty supported-query population, if found, precludes issuing forecasts
under this policy; it does not invalidate the definition. No model is fitted.
