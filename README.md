# Green Means Go

**A Robust Statistical Decision Support System for Formula 1 Race Strategy**

How should a race strategist compare alternative pit-stop plans while accounting for imperfect information, uncertainty, tyre behaviour and traffic? Green Means Go is an independent research prototype that estimates conditional alternatives and explicitly reports unsupported decisions instead of forcing recommendations.

![Race replay and decision-support workflow](docs/overview.svg)

## Quickstart: run the public synthetic demo

From a fresh clone on Windows (Python 3.11):

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e .
.\.venv\Scripts\python.exe -B desktop/app.py
```

The default launch opens a **synthetic-only native demo**. It runs the unchanged
v0.6 adaptive model and decision frontier on six invented laps without reading
a race archive, making a network request, or requiring a private data bundle.
The historical pit-wall replay is a separate, opt-in entry point.

![Actual output produced by the v0.6 synthetic decision frontier](docs/demo-frontier.png)

*Generated directly from the demo engine (not a GUI screenshot). Example: at lap
6 of an invented 18-lap race, the conditional plan is L7 HARD, about 1.74 s
lower expected remaining model time than the L8 HARD reference. Assumptions:
open pit lane, known synthetic spare sets, fixed 2.5 s service component, 192
paired scenario worlds. Shared drift is unresolved; age extrapolation and
compound effects are scenario assumptions. No historical F1 validation is implied.*

For a headless, reproducible output and the same chart:

```powershell
.\.venv\Scripts\python.exe -B desktop/app.py --json --plot docs/demo-frontier.png
.\.venv\Scripts\python.exe -B scripts/run_public_checks.py
```

## What the system does

| Layer | Input | Role |
|---|---|---|
| Evidence | Authorized timing/replay inputs and completed crossings | Bind a released information prefix; quarantine or withhold unsupported observations |
| Comparability | Stint, compound, traffic, weather and event context | Establish which observations can support a pace estimate |
| Forecast | Comparable released-history pace and degradation contrasts | Estimate conditional trajectories and sensitivities; mark extrapolation |
| Strategy | Feasible pit windows, tyre assumptions and stress paths | Compare distinct routes, including stop timing and stop count |
| Decision and journal | Screened scenario costs, support flags and dispersion | Record recommendation, assumptions, alternative route and subsequent replan |

The desktop (v0.6) manages the next in-lap decision plus a conditional continuation to scheduled distance. It replans at the next historical crossing using the released prefix; it is not a live deployment.

## How to interpret a decision

| Output | What it means | What it does not mean |
|---|---|---|
| Supported recommendation | The model can price an alternative under its stated assumptions | Guaranteed access, race outcome or better performance |
| Conditional PIT NOW | A pit-now option under an assumed available lane | Permission to enter the pit lane |
| Scenario P10–P90 | Dispersion over paired stress scenarios | Calibrated statistical confidence interval |
| Unsupported / unavailable | A necessary input, contrast or constraint is not established | Evidence that the alternative is inferior |

## Recorded development replay evidence

The included [v0.6 development audit](desktop/V06_FINDINGS.md) reports three managed drivers across eight 2025 races, 1,313 crossings and 711 supported calls under v0.6 versus 607 under the earlier version. The comparisons are **support counts**, not win rates, realized time savings or independent trials. The 690 supported origins with a distinct alternative route are not causal estimates against the historical team's action.

These numbers were recorded during project development with local replay inputs. The public source snapshot does not include the frozen historical dataset or the private replay journals, and this README update does not reproduce the audit.

## Repository map

| Path | Responsibility |
|---|---|
| `src/green_means_go/` | Completed-lap validation, eligibility, comparison population and recovery logic |
| `desktop/app.py`, `desktop/replay.py` | Windows desktop interface, replay state and event controls |
| `desktop/strategy.py`, `desktop/planner.py` | Strategy candidate generation and comparison |
| `desktop/tyres.py`, `desktop/adaptive.py` | Pace/tyre assumptions and adaptation |
| `desktop/journal.py`, `desktop/reviewer.py` | Local decision journal and retrospective review |
| `tests/`, `desktop/test_*.py` | Provided automated test source |
| `docs/`, `desktop/V06_METHOD.md` | Statistical contracts, scenario methodology and documented limitations |

## Reproducibility and historical replay

The public checks cover the synthetic desktop frontier, completed-lap validation,
eligibility, comparison population, recovery, and Task 9 numerical, issuance,
provenance, schema and sensitivity tests. They are also run in GitHub Actions.
A clean Windows Python 3.11 environment passed 249 selected tests; this is
software and contract evidence, not statistical validation on real races.

The full historical replay requires the original authorized, hash-matching
season manifest and local source bundles, including `desktop/season_2025.json`,
`desktop/season_pit/`, `desktop/pit_sources/` and source timing inputs as
described in [desktop instructions](desktop/README.md). Those files are not
included in the public repository. When authorized matching inputs have been
placed locally, use `desktop/app.py --historical`. Historical integration
tests are deliberately not part of public CI; they are not counted as passed.
No original private data, holdout or journal was accessed to generate the
public demo.

## Important boundaries

- Historical first reception, revisions, actual tyre stock and full pit-lane access may be unknown.
- Tyre and traffic sensitivities are conditional scenario analyses, not causal estimates or calibrated confidence intervals.
- No claim is made about performance on a sealed holdout or live race outcomes.
- The goal is **statistical decision support**, not a general telemetry dashboard or a substitute for team judgment.

[Method and assumptions](desktop/V06_METHOD.md) · [Replay audit](desktop/V06_FINDINGS.md) · [Information-time contract](docs/information_time_contract.md) · [Comparability](docs/comparability_framework.md)

Independent student research; not affiliated with Formula 1, any team or driver.
