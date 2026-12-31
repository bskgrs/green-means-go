# Green Means Go

**A Robust Statistical Decision Support System for Formula 1 Race Strategy**

How should a race strategist compare alternative pit-stop plans while accounting for imperfect information, uncertainty, tyre behaviour and traffic? Green Means Go is an independent research prototype that estimates conditional alternatives and explicitly reports unsupported decisions instead of forcing recommendations.

![Race replay and decision-support workflow](docs/overview.svg)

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

## Run from source

Windows with Python 3.11 is the development environment. From the repository root:

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e .
.\.venv\Scripts\python.exe -B desktop/app.py
```

Alternatively use the desktop's `Launch.cmd` after preparing the environment. See [desktop instructions](desktop/README.md) for the actual replay controls, local data status and development commands. To inspect available unit tests:

```powershell
cd desktop
..\.venv\Scripts\python.exe -B -m unittest discover -v
```

The public source snapshot excludes frozen race inputs, timing bundles, generated audit outputs and archive/holdout data. Some data-dependent entry points and tests require authorized matching local inputs. No complete public-data replay or new test run is claimed here.

## Important boundaries

- Historical first reception, revisions, actual tyre stock and full pit-lane access may be unknown.
- Tyre and traffic sensitivities are conditional scenario analyses, not causal estimates or calibrated confidence intervals.
- No claim is made about performance on a sealed holdout or live race outcomes.
- The goal is **statistical decision support**, not a general telemetry dashboard or a substitute for team judgment.

[Method and assumptions](desktop/V06_METHOD.md) · [Replay audit](desktop/V06_FINDINGS.md) · [Information-time contract](docs/information_time_contract.md) · [Comparability](docs/comparability_framework.md)

Independent student research; not affiliated with Formula 1, any team or driver.
