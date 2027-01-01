# pitwall

Forecasts a Formula 1 race lap by lap and says for one car: pit now, stay out, or stop in this window. It uses
only what was public at that moment, and learns again after every race.

**State on 1 January 2027: the engine works; its final exam has not been run.** Development stopped at this point. The full exam of 2025 was
stopped part way and the engine has not been tested on 2026, of which some things are known already (below). So there is no result on a new season. What is
measured:

Who of two cars within 3 seconds is ahead 5, 10 and 15 laps later, asked every 5 laps. Brier error, lower is better; 48 races of
2024-2025, 14,834 answers, every race and horizon counting the same; each forecast made before the engine learned from that race.
Measured before the networks got a fixed seed each, which draws them anew, so a new run gives slightly other numbers.

| forecast | error | engine minus this one, paired by race, 95 % |
|---|---|---|
| **this engine** | **0.1435** | |
| the engine before it, on the same questions | 0.1519 | -0.0084 [-0.0110, -0.0059] |
| simulation alone | 0.1577 | -0.0142 [-0.0180, -0.0106] |
| regression on tyres and gap | 0.1712 | -0.0277 [-0.0330, -0.0226] |
| the order stays as it is | 0.2080 | -0.0645 [-0.0739, -0.0550] |

These seasons were used for development, so the numbers are optimistic. Part of the lead comes from five more seasons of data and not from the
models. The side it favours is right 79.5 % of the time, races and horizons counting the same. Counted answer by answer, it is right in
1,071 of the 1,947 cases in which only the front car stops: 55 %, little better than a coin.

**The pit call** is always a legal plan and is tested against invented races whose best answer is known. That it beats a team's own call in real races
is not shown, and the better forecast of who is ahead was not shown to improve it.

The table of the exams goes here if they are run:

<!-- results:start -->
<!-- results:end -->

How everything was measured, with what failed: `docs/LOG.md`. No number here says how many places a car would have gained with
another stop: finished races cannot show that.

## Run it

A project of its own beside the rest of this repository; nothing outside this folder is used or changed. Run everything from this folder (`pitwall/`).
Tried on Linux only.

Python 3.13 and [uv](https://docs.astral.sh/uv/). A graphics card is optional and only speeds up learning.

```bash
uv sync --extra cpu            # or --extra rocm for an AMD card
uv run pitwall verify          # tests, a small real race, leakage, new season, known answers; no download, 66 minutes without a card
```

With data (OpenF1 from 2023, two other sources for 2018-2022):

```bash
uv run pitwall history         # 2018-2022, only for learning
uv run pitwall download        # 2023-2026
uv run pitwall decide --year 2025 --race Shanghai --driver PIA --lap 12
```

`decide` learns from the raw data of all earlier races, which took 2 minutes 20 seconds the first time and 6 seconds after that.
On a busy machine set `OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 POLARS_MAX_THREADS=2` before it: without them the same call took 20 minutes beside another long job. It needs no exam; if one has been run for that season, the warnings
it saved about drifting forecasts are added to the call.

### A forecast before a race of 2027

Works only when all of this is there: `seasons/2027.toml` with the tyres and rules of that season (not in this repository yet; `seasons/2026.toml`
shows the form), the published grid, and a race that has not started.

```bash
uv run pitwall download 2027   # the year has to be named; on race day, after the grid is out
uv run pitwall foresee --year 2027 --race Melbourne   # refused once the race has started
# after the race:
uv run pitwall download 2027
uv run pitwall grade
```

### The exam

Takes hours and is written once to `results/stacked/<year>/`. The report compares with the engine before this one and refuses to be written without its answers;
these come from its own code, which is in this repository's history as commit `637d22c1b0`.

```bash
uv run pitwall select          # once: the mixture, chosen on 2025
uv run pitwall exam 2025
git worktree add --detach .cache/old-clock 637d22c1b0    # once
PYTHONPATH=.cache/old-clock/pitwall/src uv run python scripts/old_engine.py data 2025 results/stacked/2025 data/forecasts-old
uv run pitwall report          # all tables again, from the saved forecasts
uv run pitwall page            # one web page that replays the saved calls
```


## How it works

1. **The race as it looked then.** `data/` rebuilds it for one moment: 30 seconds after the car crossed the line, from rows
   at least 3 seconds old. What the archive corrected later is an answer, never an input.
2. **Single forecasts.** `models/`: a tracker of pace and tyre wear, a simulation of the rest of the race, a network that reads
   the last laps, one that reads pairs of cars, regressions.
3. **One winner per question.** Who is ahead: boosted trees that read 180 variables, the single forecasts and who is likely to stop first. Gap
   and lap time: plain means. Finish: regression before the start; in the race the simulation for the place, trees for win, points and next stop. What lost is in
   `docs/LOG.md`, with its numbers.
4. **The call.** `sim/` lists the legal stop plans and drives each of them to the flag many times with the same luck, traffic, rivals that stop and safety cars.
   `decide/` names the best, the next best, the expected difference, its spread and what it depends on.

**Which forecasts steer the call.** Those of the simulation. The parts named here were closed in turn in invented races: tyres, traffic, uncertainty and rivals' stops are shown to
make the call better; for rivals' pace, their answer to our stop and coming safety cars that is not shown, and they stay in. The more accurate forecasts of step 3 do not steer the call. Two ways were tried and both are
off: rivals' next stop from trees made it slightly worse in invented races and was not shown to help in real ones; weighting the simulated races by who is
ahead was not shown to help in invented races and was not scored on real ones. Gap and lap time were not tried there.

**What did not work out.** No forecast of retirements beats the plain rate of the past. For lap times whatever happens (stops and safety cars included) the
mixture that the rule picked was not better than the engine before this one, so the old mixing stays, over models learned from more seasons. That was 0.12 s better on 2024-2025, but the rule had not
picked it, so it is not claimed as a gain.

**A long run that is cut off** goes on with the race it was at, with the same numbers (`tests/test_resume.py`).

**A new season** is a file in `seasons/`: tyre names, tyre rules, circuits, teams. A rule of an unknown kind stops with an error. A
new forecast is one file in `models/` that registers itself.

## What it does not know

- Fuel, engine power, battery, actual weight, tyre sets left, planned updates: not public, or not in a form that could be used. `docs/VARIABLES.md` lists
  every variable with source, unit, moment and evidence, and what was left out and why.
- Driver, team, engine and car change together from year to year. The data cannot tell their effects apart.
- No call on a wet track. Whether the pit lane is open is not in the archive for every race; it is assumed open.
- Publication times are not in the archive. 3 seconds is what OpenF1 states, not a measurement.
- Before the start the forecast is made on the published grid; a car that later does not start is asked about like all others
  and left out of the score only.

## How it was tested

Developed on 2023-2025, all three seen many times, so those numbers are optimistic. Settings for a season were chosen on earlier
seasons only. 2018-2022 teach and decide nothing. For who is ahead 39 settings were tried on the same three seasons, so the best one owes part of its lead to luck. 2026 has not been run. It is meant to be run once, after the tag `exam-freeze`, with everything that is compared in the same run.

**2026 is not untouched.** These things are known already:

- Row counts and tyre names of Melbourne, Hungaroring and Yas Marina, which are also the files of the leakage test, and the tyre and pit rows of one car in Melbourne.
- From news: about 70 % of races with one stop, no two-stop rule in Monaco, three stops by one driver in Hungary, an early red flag in Zandvoort, the winners in Madrid and Malaysia,
  and headlines about a December race and a pole.
- Season file: tyres brought to each race, teams, rules.
- The assistant that wrote this code may have read about part of 2026 in training.

Results are therefore to be given for all 23 races and again for the 16 of which no race was looked at.

**Taken back on the way.** An outside review found that the questions before the start had left out cars that, as it turned out
later, never started: future knowledge. Those results were withdrawn and everything that depended on them was run again. A fault in the
line-crossing times and one in the choice of training races were repaired the same way. One network turned out to depend on what had been trained
before it in the same process; it now starts every training from its own seed. All of it is in the log.

**Rule broken, and said.** PROTOCOL.md takes the simpler of two settings whose difference is not proven. The last rounds used a looser
rule, written before each score. Where the two differ the exam holds both.

## Data and terms

[OpenF1](https://openf1.org) and [Jolpica-F1](https://github.com/jolpica/jolpica-f1): CC BY-NC-SA 4.0, not for commercial use; results derived from them
carry the same licence. 2018-2022: [TracingInsights](https://github.com/TracingInsights). Rules, tyres and teams: single facts with a link each, from Formula1.com, Wikipedia, FIA, Pirelli and a few news pages. Raw data is not in this
repository, except small test files. The page uses the font Archivo (SIL Open Font License). Not affiliated with Formula 1.
