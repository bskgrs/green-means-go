# Experiment log

One entry per step: idea, measurement, result, decision. Lower is better for every score.

Commits, branches, working copies and `GOAL.md` (the task as it was set) named here belong to the development history, which is not in this repository. The old engine
(`baseline-v1` with the repaired clock, branch `fix/baseline-clock`) is: commit `637d22c1b0`.

## 2027-01-01 Starting point: baseline-v1 (tag, commit 97a0ac9)

Recomputed from its saved forecasts with the new main measure (mean Brier over 5/10/15 laps,
races equal). "Best simple" is the logistic regression on gap and tyres.

| season | races | baseline-v1 | best simple | difference [95 %] |
|---|---|---|---|---|
| 2023 | 22 | 0.1662 | 0.1842 | -0.0180 [-0.0225, -0.0135] |
| 2024 | 24 | 0.1562 | 0.1757 | -0.0194 [-0.0257, -0.0135] |
| 2025 | 24 | 0.1481 | 0.1649 | -0.0167 [-0.0229, -0.0109] |

Its settings were chosen on 2025, so the 2025 row is optimistic.

**Errors shared by the whole field.** Share of the lap-time error 15 laps ahead that is the same
for every car of a race: 0.46 of 0.97 s for the structural model, 0.52 of 0.95 s for the
network. A driver's own error persists from race to race with correlation 0.12-0.22
(structural) and 0.03-0.07 (network). Decision: look first at race-wide causes.

**Two faults in the first variable study** (`.probe_study.py`): it hung, and it described the
front car of a pair at a different moment than the car behind. Both fixed before any result.

## 2027-01-01 Are both cars of a pair described at one moment?

The question is asked 30 s after the car *behind* crosses the line. The study first described the
front car 30 s after its own crossing. Check on the rebuilt table: 8,355 pairs of 2023-2025, race-wide facts
(status, weather, stops and tyre age of the field) differ within a pair in 0. In a sample of 10
races the old timing would have shown a different race in 180 of 1,260 pairs (14 %). Decision:
one view per pair; locked by a test with an event between the two moments.

## 2027-01-01 Variable groups on median error: not used for any decision

The study `.probe_study2.py` scores median error of lap time and gap only. It also corrects a
mixture with other settings than baseline-v1 (memory and restart were typed in by hand).
Decision: no group is kept or dropped on it. Repeated on the main measure, below.

## 2027-01-01 How much of baseline-v1 is hindsight?

The written rule run on the season before only (`baseline-past`), mean Brier of who is ahead:

| season | settings chosen on | chosen | baseline-v1 | baseline-past | difference [95 %] |
|---|---|---|---|---|---|
| 2023 | nothing | equal mixture | 0.1662 | 0.1710 | -0.0048 [-0.0077, -0.0022] |
| 2024 | 2023 | adaptive all, rate 2, keep 1 | 0.1562 | 0.1562 | 0 |
| 2025 | 2024 | adaptive all, rate 2, keep 1 | 0.1481 | 0.1481 | 0 |

The rule picks the same settings from the past alone, so for 2024 and 2025 the two are the same
forecast. Hindsight in the structure of the single models is not measured by this.

## 2027-01-01 Do more variables tell who will be ahead? (first study on the main measure)

**Idea.** What the old engine gets wrong can be learned from variables it does not use.
**Measurement.** A small tree model (three seeds) learns outcome minus forecast with squared
error, on earlier races only, in blocks of 6 races after the first 12; 6,922 pairs in 58 races.
Groups of random numbers fixed within a row, car, team or race are the control. Run on
baseline-v1 and on baseline-past, 29 comparisons each. 2026 was not opened.

Difference in mean Brier against baseline-past (negative is better):

| comparison | 58 races [95 %] | only 2024+2025, 48 races [95 %] |
|---|---|---|
| correction with the variables the engine already has | -0.0034 [-0.0063, -0.0006] | -0.0005 [-0.0030, +0.0021] |
| linear correction, same variables | -0.0037 [-0.0059, -0.0015] | -0.0016 [-0.0035, +0.0005] |
| all ten groups, trees | -0.0036 [-0.0066, -0.0004] | -0.0010 [-0.0038, +0.0023] |
| all ten groups, linear | -0.0042 [-0.0069, -0.0015] | -0.0016 [-0.0041, +0.0011] |

Added one at a time to the correction, 2024+2025: situation -0.0004, season -0.0006, pace
-0.0002, weather +0.0001, nominated tyres +0.0002, circuit +0.0002, team +0.0003, unit +0.0004,
speed +0.0005, driver +0.0006. Every interval contains zero. Random numbers per car +0.0005, per
race +0.0008 and per team +0.0015 made it worse. Removed one at a time from the full set, one of
ten intervals excludes zero (without weather +0.0003 [+0.0000, +0.0006]); on baseline-v1 none
does, so it is read as chance.

**Result.** No win. The gain over 58 races comes from the ten late races of 2023, when the old
engine had learned from few races; it is not there in 2024 and 2025 together.
**Decision.** No group is accepted, and none is dropped: the intervals are 0.001 to 0.004 wide,
so gains of a few ten-thousandths cannot be seen, and correcting a finished forecast is only one
way to use a variable. The groups go into the required comparisons of new model families.
**Limits.** Horizons are corrected separately; form of drivers and teams is a crude mean of
past errors; tyre nominations come from one secondary source; 2024 and 2025 were looked at.

## 2027-01-01 Direct pair model: settings listed before any score

**Idea.** The old engine is corrected after the fact above. A model that predicts who is ahead
directly, from both cars at one moment, can use the variables better, and does not inherit the
simulator's errors. First family of part A for the main target; same data as baseline-v1.
**Settings** (one model per horizon, races weighted equally, trained on earlier races):

| no. | family | inputs | setting |
|---|---|---|---|
| L1, L2 | logistic regression, standardised, flag for missing | all | penalty 0.003, 0.0003 (C) |
| T1, T2 | boosted trees, 3 seeds, log loss | all | depth 3, 150 or 300 rounds at 0.03 |
| T3 | as T1 | without names (driver, team, unit) | |
| T4 | as T1 | all, plus the probabilities of the old single models | |
| M1 | equal mean of baseline-past and T1 | | |
| M2 | equal mean of baseline-past, L1 and T1 | | |

**Choice.** The lowest mean on the season before decides what is used for a season: 2023 (after
the first 8 races) for 2024, 2024 for 2025. That choice is compared with baseline-past over the
48 races. The single rows are shown too, but do not decide.

**Result** (trained from 2023 on; mean Brier; difference over the 48 races of 2024-2025 against
baseline-past, negative is better):

| no. | 2023 late | 2024 | 2025 | difference [95 %] |
|---|---|---|---|---|
| baseline-past | 0.1653 | 0.1562 | 0.1481 | |
| L1 | 0.1666 | 0.1692 | 0.1512 | +0.0080 [+0.0047, +0.0114] |
| L2 | 0.1913 | 0.1785 | 0.1626 | +0.0183 [+0.0143, +0.0223] |
| T1 | 0.1590 | 0.1696 | 0.1540 | +0.0096 [+0.0064, +0.0129] |
| T2 | 0.1550 | 0.1683 | 0.1508 | +0.0074 [+0.0041, +0.0106] |
| T3 | 0.1587 | 0.1677 | 0.1539 | +0.0086 [+0.0054, +0.0118] |
| T4 | 0.1492 | 0.1576 | 0.1435 | -0.0016 [-0.0038, +0.0005] |
| M1 | 0.1585 | 0.1588 | 0.1483 | +0.0014 [-0.0001, +0.0029] |
| M2 | 0.1590 | 0.1600 | 0.1477 | +0.0016 [-0.0002, +0.0035] |

By the written rule 2023 picks T4 for 2024 and 2024 picks baseline-past for 2025: +0.0007
[-0.0007, +0.0021]. **Direct models on their own lose clearly.** Leaving out names changes
little (T3 against T1). T4 is not a win either: its interval contains zero.
**Decision.** baseline-v1 stays for now. Required comparison still open: the same models with
the races of 2018-2022 added (this one used 8 to 69 training races), and the other families.

## 2027-01-01 More history: 99 races of 2018-2022 for training

**Source.** TracingInsights files at fixed commits, grid from the Jolpica dump
(`src/pitwall/data/history.py`). The official live archive answers 401 without an account and was
not used. Values are final, corrected ones: this history only teaches, nothing is scored on it.
**Check.** 108,446 laps of cars; whether a lap was neutralised agrees with the source's own mark
on 99.7 % of them. 3,196 tyre changes, 1,938 grid places. Largest disagreement: Suzuka 2022
(laps behind the safety car after the red flag). Left out: Australia and Bahrain 2018, Austria
2020, Belgium 2021, with reasons in the module.
**Missing.** Practice and qualifying of these seasons, and pit loss on laps under a red flag.

**Idea.** Old models and direct pair models learn race-wide effects from few races; 99 more
should help, unless older cars and tyres mislead them.
**Measurement, fixed before the run.** (a) The seven single models of baseline-v1, unchanged, walk
through 2018-2025; the mixture settings follow the baseline-past rule; compared with
baseline-past on 2024-2025. This is the gain from data alone. (b) L1, L2, T1-T4, M1, M2 as listed
above, trained with the older races, with the same rule of choice. This is the gain in total.

## 2027-01-01 Is the network trained as fast as this machine can?

**Question** (raised from outside). It trains on the GPU through ROCm, but a 30 s sample saw the
GPU busy in 48 of 150 readings. So "as fast as possible" is not claimed.
**Measurement, written before it ran** (`.probe_speed.py`, first 12 races of 2023, after the
running walk has ended so that neither disturbs the other): seconds of the whole walk by part;
one training step in pieces, waiting for the GPU after each; then 400 steps from the same start
with the same draws, three runs each: 32-bit as now, draws made and sent once, fused optimiser,
bf16, compiled encoder, all compiled.
**Rule.** A setting is used only if it is faster beyond the spread of its runs and the time to
compile pays off at our 80 to 2,500 steps; and the loss and the score on a race not trained on
stay within the difference between two identical runs of today's code. bf16 changes the
arithmetic, so its forecasts would count as another model and be compared as such.

## 2027-01-01 Two faults in the lap-time tracker, also in baseline-v1

**How it was found.** An outside check of the walk over 2018-2022 counted invalid forecasts of
`hierarchical` although the answers exist: 125 at Monza 2020, 9 at Mugello, 8 at Sakhir; our own
count adds 52 at Imola 2021 and 3 at Baku 2021. Each is counted once for `pace` and once for
`pace_any`.
**Causes.**
1. `fit_noise` passed the wet step (1.0) by position into the field for spells (0.15). With spells
   that large every other noise level fell to zero (lap noise 1e-27 s and less), with a worse fit
   than the starting values. A fit starts from the last one, so it stayed in all later seasons.
2. For a car the leader has lapped, the distance to its next lap is zero or negative, and
   the variance then shrank instead of growing. All 197 (142 in 2020, 55 in 2021) invalid forecasts are such cars; with
   healthy noise this stays hidden but makes the range too narrow.
**Reach.** The collapsed noise is in baseline-v1 for **all of 2024 and 2025** (read from its saved
models), in the hierarchical model and the simulator; 2023 ran on the starting values. Its saved
forecasts of 70 races contain no invalid number. The invalid ones of 2020-2021 do not enter the
measured race effects, but were silently left out in three places: the error quantiles, the
weights of the mixture and the scores, each for that model only.
**Withdrawn.** The tables of the direct pair models above used variables from this tracker. They
are to be repeated; until then they say nothing. baseline-v1 stays frozen as it is.
**Repair.** Named fields in the fit; distance in both directions; an invalid forecast now stops
the walk, the mixture and the scoring with the model, race and count. Tests in
`tests/test_noise.py`; each fault put back makes them fail.
**Next measurement, fixed before the run.** hierarchical and simulator repaired, forecasting
2018-2025 twice: learning from 2023 on (same data as baseline-v1) and from 2018 on. The other
models do not use the tracker, so their saved forecasts are kept. Same mixture rule as
baseline-past. "R" replaces the old engine only under rule 2; the repair itself stays either way.

**Result** (same data as baseline-v1; 48 races of 2024-2025; negative is better; the rule picks
the same mixture settings; no invalid number in the 70 races):

| target | baseline-past 2024 / 2025 | repaired 2024 / 2025 | difference [95 %] |
|---|---|---|---|
| who is ahead, engine | 0.1562 / 0.1481 | 0.1563 / 0.1484 | +0.0002 [-0.0011, +0.0015] |
| who is ahead, simulator alone | 0.1648 / 0.1549 | 0.1630 / 0.1564 | -0.0001 [-0.0038, +0.0037] |
| gap, engine | 6.365 / 5.249 | 6.406 / 5.273 | +0.032 [-0.003, +0.070] |
| lap time, engine | 0.604 / 0.497 | 0.624 / 0.491 | +0.007 [-0.004, +0.019] |
| lap time as driven, engine | 2.549 / 2.534 | 2.550 / 2.539 | +0.003 [-0.006, +0.011] |

2023 is identical, as expected: no fit had taken place yet.
**Reading.** The faults did not carry a measurable error into the scored races, and repairing them
gains nothing measurable: no win, and gap and lap time lean the wrong way. The faulty setting
acted like a very quick forgetting of a car's pace. **Decision.** The repair stays, because the
old state gives no answer for some lapped cars. The speed of forgetting is now a setting that has
to be learned, not left to an accident: the spell level joins the listed settings of the
hierarchical family. Learning from 2018 on is still running.

## 2027-01-01 Correction: the older races had a wrong clock after red flags

**How it was found.** With invalid forecasts now an error, the repaired walk from 2018 stopped at
Silverstone 2022: no simulated gap for 15 of 87 questions, all asked after lap 5.
**Cause.** In the TracingInsights files a lap stopped by a red flag starts at the restart, and its
official time also holds the whole wait. Our conversion added both, so the wait counted twice and
cars crossed the line "before" their previous lap. A scan of all 169 races finds crossings that
run backwards in 8 of them, all converted: Monza, Mugello and Sakhir 2020; Imola, Silverstone,
Hungaroring and Jeddah 2021; Silverstone 2022. Baku 2021, Nürburgring 2020, Monte Carlo and Suzuka
2022 have the same contradiction without going backwards. In 2023-2025 (OpenF1) none runs backwards.
**This corrects the entry above.** It said that all 197 invalid forecasts are cars lapped by the
leader. With the right clock the leader is past the asked lap in **none** of the 197. They were
three faults together: wrong clock, collapsed noise, variance shrinking with negative distance.
The third is still a real fault: in a sample of 12 scored races 1,900 of 11,788 questions are
asked of a car the leader has passed.
**A silent gap in the simulator.** A missing simulated gap compared as "not ahead" became a chance
of 1 %, not an error. The simulator now stops with the race, cars and lap.
**Repair.** A lap time that differs by more than 2 s from the clock at its two ends is unknown.
After it, no converted race has more than one crossing out of order (Stroll, lap 5, Spielberg
2021: equal times, two laps without a time). Tests in `tests/test_history.py`; without the clock
check both fail.
**Reach.** Only what learned from 2018-2022: the walk `history-v1`, `repaired-from-2018` (86 races)
and the direct models "from 2018 on". None of these counts; they are repeated on the new
conversion. Results on the common data (2023-2025) are not affected.

## 2027-01-01 Direct pair models again, with the repaired tracker (replaces the withdrawn tables)

Same data as baseline-v1, settings L1-M2 as listed before any score. "Who is ahead", Brier, mean of
5/10/15 laps; difference to baseline-past over the 48 races of 2024-2025, negative is better:

| setting | 2024 | 2025 | difference [95 %] |
|---|---|---|---|
| L1 | 0.1683 | 0.1529 | +0.0084 [+0.0053, +0.0118] |
| L2 | 0.1781 | 0.1634 | +0.0186 [+0.0145, +0.0225] |
| T1 | 0.1678 | 0.1518 | +0.0076 [+0.0043, +0.0111] |
| T2 | 0.1670 | 0.1495 | +0.0061 [+0.0027, +0.0096] |
| T3 | 0.1672 | 0.1524 | +0.0076 [+0.0043, +0.0109] |
| T4 | 0.1572 | 0.1434 | -0.0019 [-0.0039, +0.0001] |
| M1 | 0.1583 | 0.1472 | +0.0006 [-0.0009, +0.0022] |
| M2 | 0.1595 | 0.1472 | +0.0011 [-0.0008, +0.0031] |
| chosen on the season before | 0.1572 | 0.1481 | +0.0005 [-0.0010, +0.0019] |

**Reading.** The verdict of the withdrawn table holds: L1, L2, T1, T2 and T3 are worse than the
old engine, M1 and M2 not distinguishable. T4 is lowest on average, but its interval
touches zero, and choosing by the season before takes it for 2024, where it lost, and drops it for
2025, where it was lowest. **Decision.** No win; baseline-past stays for this target. T4 goes on
to the required comparison with more data, without new settings.

## 2027-01-01 Fourth independent review: the clock again, and what else it found

A fresh reader went through the whole change since baseline-v1 and the clock fix. Findings, each
measured again here before it was accepted:

| finding | checked | action |
|---|---|---|
| High: after the clock fix the lap **before** a red flag still got the restart as its end | 104 of 108,445 car-laps over 2 s off against the source's own clock, up to 7,579 s, in 6 races | the stopped lap now starts when the lap before it ended: **0** off |
| Outside the change: crossings in scored races are off too | 2023-2025: one wrong lap start entered the mean of ten laps (Russell at Sakhir 2025; the lap after the finish at Monza 2023) | starts that contradict the others by over 2 s are left out |
| Medium: conversion dropped messages on penalties and on the safety car in the pit lane | read from the code and the list of 2018-2022 messages | kept |
| Medium: a follower still on the lap counted as 60 s away | the new test fails with the old gap | estimated from its last lap and the time gone |
| Medium: leakage test let four of five planted leaks through | penalties, rain and sectors planted again: now caught | uses the cut of the leakage exam |
| Low: an undercut without a simulated finish read as "behind"; no questions raised an error | read from the code | error; no error |
| Low: a penalty while the crossing is unknown | gives the right answer, 0, already | none |

Open, older design: for lapped cars the simulator uses at least one lap of trend, the tracker the
signed distance; it adds no new spell noise. Kept for the simulation family of part A.

**Effect on the questions of 2023-2025.** 110 crossings move by more than 0.05 s in 6 races. Of
8,355 pair questions 12 go and 13 come; 7 of the answers "who is ahead" and 32 gaps change. No
lap time answer changes; 3 car questions come.
**Rule, fixed before any score with it, corrected after an outside review note.** The first
version scored the saved forecasts of baseline-v1 on corrected answers. That mixes two things:
those forecasts saw the wrong crossings, so a gain could come from the data and not the model.
1. The frozen result of baseline-v1 stays as it is: its forecasts, its questions, its answers.
2. The algorithm of baseline-v1 is run again with one change, the corrected crossings (tag
   baseline-v1 plus that patch): "old engine, right clock". Both engines are asked at the
   corrected moments; cutoffs come from the crossings, so 98 of the car questions and 6 of the
   pair questions move by over 0.05 s, up to 39 s. **Model gain** is measured against this run,
   on all questions with corrected answers, with both settings rules: the settings of baseline-v1
   and those chosen on the season before. Replacing the old engine needs both, as in PROTOCOL.
3. **Gain from the data fix** is run 2 against run 1 on the common questions with the corrected
   answers, so that only the forecasts differ. Changed answers and questions are counted apart.
4. Saved forecasts of baseline-v1 on common questions are shown as a second view only. The line
   without the 6 races with moved crossings (Monza 2023; Suzuka and Montreal 2024; Sakhir,
   Silverstone and Zandvoort 2025) is a sensitivity check, not an isolated effect: the saved
   models of later races had still learned from the wrong crossings.

Points 2-4 were made precise after the fifth review, when the results of run 2 had been seen. The
data-fix table below already used the common questions; no number changes because of it.

**A run that does not count.** The direct models with the races of 2018-2022 finished on the wrong
clock. Seen anyway: every setting was better than without the older races, and M2 was at -0.0022
[-0.0041, -0.0003] to baseline-past. It is repeated with the same settings and choice rule;
nothing was changed because of it.

**Final count of invalid forecasts in `history-v1`** (169 races, answer finite). The 197 above was
counted while the walk was still running and is too low:

| race | pace | pace_any | gap |
|---|---|---|---|
| Monza 2020 | 125 | 125 | |
| Mugello 2020 | 9 | 9 | |
| Sakhir 2020 | 8 | 8 | |
| Imola 2021 | 52 | 52 | |
| Baku 2021 | 3 | 3 | |
| Silverstone 2021 | 154 | 154 | |
| Hungaroring 2021 | 104 | 105 | |
| Jeddah 2021 | 57 | 80 | |
| Silverstone 2022 | 148 | 156 | 15 |
| **total** | **660** | **692** | **15** |

`pace` and `pace_any` are those of the hierarchical model, `gap` that of the simulator. All nine
races are on the list of races with a wrong clock; none is in 2023-2025. That the leader had in
truth not passed the asked lap was checked for the first five races only.

## 2027-01-01 Gain from the data fix alone, and direct models with the older races

**Old engine, right clock.** The code of baseline-v1 with only the crossings corrected (branch
`deney/old-engine-right-clock`), same models, fits, order and moments; no invalid number in 70
races; the settings rule picks the same settings. 48 races of 2024-2025, negative is better:

| target | frozen 2024 / 2025 | right clock 2024 / 2025 | same questions, right answers | without the 6 races |
|---|---|---|---|---|
| who is ahead | 0.1562 / 0.1481 | 0.1561 / 0.1477 | -0.0001 [-0.0004, +0.0001] | -0.0002 [-0.0005, -0.0000] |
| gap | 6.365 / 5.249 | 6.381 / 5.240 | +0.0019 [-0.0043, +0.0091] | +0.0017 [-0.0051, +0.0099] |
| lap time | 0.6038 / 0.4966 | 0.6037 / 0.4948 | -0.0010 [-0.0025, -0.0001] | -0.0010 [-0.0027, -0.0000] |
| lap time as driven | 2.549 / 2.534 | 2.545 / 2.537 | -0.0009 [-0.0066, +0.0045] | -0.0017 [-0.0079, +0.0040] |

The frozen result has 12 pair questions of its own, the rerun 13. The runs also differ a little
where no crossing moved by 0.05 s. An earlier version of this entry blamed training on the GPU for
that; **this was wrong**. The untouched code of baseline-v1, run again on the first four races,
repeats the frozen forecasts to 1.2e-7 (rounding when saved). The differences are the smaller
corrections of the crossings, which the network sees. So the table holds the data fix alone.
**Reading:** the data fix is worth almost nothing on the main target.

**Direct models on the right clock**, common questions (8,343; 13 and 12 left out), difference to
the frozen baseline-past over 48 races. First column trained from 2023, second from 2018:

| setting | same data as baseline-v1 | with 2018-2022 | gain from the older races | with 2018-2022, without the 6 races |
|---|---|---|---|---|
| L1 | +0.0083 [+0.0051, +0.0117] | +0.0024 [-0.0009, +0.0055] | -0.0060 [-0.0091, -0.0034] | +0.0027 [-0.0008, +0.0062] |
| L2 | +0.0185 [+0.0144, +0.0225] | +0.0083 [+0.0052, +0.0114] | -0.0102 [-0.0123, -0.0081] | +0.0093 [+0.0063, +0.0124] |
| T1 | +0.0076 [+0.0043, +0.0111] | +0.0027 [-0.0005, +0.0057] | -0.0049 [-0.0070, -0.0029] | +0.0031 [-0.0001, +0.0063] |
| T2 | +0.0060 [+0.0026, +0.0095] | -0.0007 [-0.0040, +0.0026] | -0.0066 [-0.0095, -0.0042] | -0.0009 [-0.0044, +0.0025] |
| T3 | +0.0076 [+0.0042, +0.0110] | +0.0028 [-0.0003, +0.0058] | -0.0048 [-0.0071, -0.0027] | +0.0033 [+0.0002, +0.0065] |
| T4 | -0.0018 [-0.0038, +0.0003] | not run yet | | |
| M1 | +0.0005 [-0.0010, +0.0021] | -0.0014 [-0.0029, +0.0001] | -0.0019 [-0.0029, -0.0010] | -0.0011 [-0.0026, +0.0004] |
| M2 | +0.0011 [-0.0008, +0.0030] | -0.0022 [-0.0041, -0.0003] | -0.0033 [-0.0048, -0.0021] | -0.0019 [-0.0039, +0.0000] |
| **chosen on the season before** | +0.0006 [-0.0009, +0.0020] | **-0.0009 [-0.0038, +0.0019]** | | -0.0006 [-0.0037, +0.0022] |

**Reading.** The older races help every direct model, with intervals clear of zero: the first
gain in this study that holds. It is a gain from **more data**, not from a better model: on the
same data none of them beats the old engine. M2 is the best single row with the older races, but
the written rule chooses T2 for 2024 and M2 for 2025, and that is not distinguishable from the old
engine. **Decision.** No win yet. The races of 2018-2022 go into the training of every family.
Next: the same rows against "old engine, right clock" on all questions, the old engine itself
trained from 2018 on, and T4 on top of that.

## 2027-01-01 Training speed, second part: compiling without the fused optimiser

**Why.** The first part always measured the compiled encoder together with the fused optimiser.
The fused optimiser alone moves the losses by 2.9e-4, both together by 2.7e-4, so the share of
compiling is unknown (outside note).
**Measurement, written before it ran** (`.probe_speed2.py`, first 12 races of 2023):
1. 400 steps in 32 bit, same start, same draws, plain optimiser: encoder as it is, twice, and
   compiled. Largest difference of the losses and of the forecasts for a race not trained on.
2. The real sequence, race by race: 250 steps after the first race, 80 after each later one, with
   packing, sampling and the first compilation in the time. As now and compiled, each in processes
   of its own with an empty compiler cache, twice.
**Rule, unchanged.** Same arithmetic means: within the difference of two runs of today's code. If
compiling is outside it, it is a new model and has to be scored as one, not a mere speed-up.

## 2027-01-01 Fifth independent review: the fixes of the fourth

A fresh reader converted all 99 older races again and checked the seven points. No high finding.

| finding | action |
|---|---|
| Medium: the cut of the leakage exam left sectors and speeds of a lap still being driven, so a leak of them could not be seen by the exam or the test | they are removed or garbled now |
| Medium: the scoring rule mixed changed answers into the gain from the data fix, and named one settings rule only | rule made precise above |
| Low: five planted leaks passed the test of the variables | the test compares every field of the leakage exam and plants a stop, a served penalty and a safety car in the pit lane |
| Low: with only two contradicting starts the newest wins, wrong once (Suzuka 2024, car 18, lap 2: 98 s late, before 49 s) | kept: one car-lap, and right from the next lap on |
| Low: a car that has just retired counts as a follower at about 27 s, 162 of 70,854 car questions | kept: true as a lower bound at that moment |
| Low: a penalty message naming a deployed safety car would set the status | does not occur in 2018-2025; to be handled with the live path |

The leak of sectors and four of the five others (finished, safety car in the pit lane, stop without
the lag, served penalty) were planted again in a scratch copy: all five are caught, the unchanged
code passes. These fixes have not been reviewed again yet.

## 2027-01-01 Training speed: result

AMD GPU through ROCm, torch 2.14.1; other work was running on the machine, so times are not exact.

**Where the time goes** (walk of 12 races, five models, 5 workers): 116.7 s, of which training the
network on the GPU 41.5 s, all questions of the exam on the CPU 43.0 s, inputs and answers of the
network 10.5 s, learning of the other models 3.0 s. In one step of about 28 ms choosing and
sending the samples takes 0.8 ms: moving data is not the brake.

| setting, 400 steps | ms a step | first 40 steps | largest loss difference |
|---|---|---|---|
| 32 bit as now, twice | 28.3 / 28.2 | 1.2 s | 0 |
| draws sent once | 28.1 | 1.3 s | 0 |
| + fused optimiser | 28.0 | 1.3 s | 2.9e-4 |
| + fused + bf16 | 22.0 | 24.7 s | 2.3e-2 |
| + fused + encoder compiled | 10.8 | 10.6 s | 2.7e-4 |
| + fused + all compiled | 8.4 | 16.0 s | 1.9e-2 |
| + fused + all compiled + bf16 | 5.1 | 37.4 s | 1.9e-2 |

**Compiled encoder without the fused optimiser** (outside note): largest loss difference 2.7e-4, so
compiling alone changes the arithmetic. Forecasts for a race not trained on differ by up to 0.0004
in the chance of being ahead and up to 0.45 s in one lap-time quantile; the scores are the same
to four digits (0.1856; 0.8949).

**Real sequence, 11 races, first compilation included, own process and empty cache, twice each:**

| | total | first race (250 steps) | later race (80 steps, median) |
|---|---|---|---|
| as now | 33.3 / 32.3 s | 10.6 / 9.8 s | 2.27 / 2.25 s |
| encoder compiled | 21.5 / 21.1 s | 11.2 / 11.1 s | 0.88 / 0.88 s |

Each version repeats exactly in a second process; the two versions differ (0.0007 in the chance).

**Decision, by the written rule.** We were not training as fast as this machine can: with the
compilation paid, compiling saves about a third over 11 races and 1.4 s for each later one, roughly
4 minutes over 169 races (computed, not measured). It is not the same arithmetic, so the network of
baseline-v1 and every comparison with it stay as they are, uncompiled. The new network with more
context has to be scored as a new model anyway; it is compiled from the start. bf16, the fused
optimiser and compiling everything are not used: more difference for at most a few minutes.

## 2027-01-01 Direct models against the old engine on the right clock

All 5,762 questions, corrected answers, 48 races of 2024-2025; difference to "old engine, right
clock" with settings chosen on the season before (0.1561 / 0.1477):

| setting | same data | with 2018-2022 | gain from the older races |
|---|---|---|---|
| L1 | +0.0085 [+0.0053, +0.0119] | +0.0026 [-0.0006, +0.0057] | -0.0059 [-0.0091, -0.0034] |
| L2 | +0.0186 [+0.0145, +0.0226] | +0.0085 [+0.0054, +0.0117] | -0.0101 [-0.0123, -0.0080] |
| T1 | +0.0076 [+0.0043, +0.0111] | +0.0027 [-0.0004, +0.0057] | -0.0049 [-0.0070, -0.0028] |
| T2 | +0.0060 [+0.0027, +0.0095] | -0.0006 [-0.0039, +0.0026] | -0.0066 [-0.0095, -0.0042] |
| T3 | +0.0076 [+0.0042, +0.0111] | +0.0028 [-0.0003, +0.0059] | -0.0048 [-0.0070, -0.0027] |
| T4 | -0.0018 [-0.0038, +0.0001] | | |
| M1 | +0.0005 [-0.0010, +0.0021] | -0.0013 [-0.0028, +0.0002] | -0.0019 [-0.0029, -0.0010] |
| M2 | +0.0011 [-0.0008, +0.0031] | -0.0021 [-0.0040, -0.0002] | -0.0032 [-0.0048, -0.0020] |
| **chosen on the season before** | +0.0005 [-0.0009, +0.0019] | **-0.0008 [-0.0038, +0.0020]** | |

**Decision.** Same verdict as with the frozen forecasts: no model gain on the same data, a clear gain
from more data, no win by the rule. The old engine stays for this target.

## 2027-01-01 Combining all models: settings and choice listed before any score

**Why.** The choice for 2024 rested on the last 14 races of 2023. With the races from 2018 on, every
model can be asked race by race from 2019, so settings can be chosen on 80 to 145 earlier races.
**Members** (each learned only from earlier races, all from 2018 on, right clock): the old single
models simulator, network and tyre_logistic; L1, T1 and T2 of the direct family.
**Settings** (probability of being ahead, per horizon, races weighted equally):

| no. | combination |
|---|---|
| C1 | equal mean of the three old models: the old engine with more data |
| C2 | equal mean of all six |
| C3 | equal mean of the old three, L1 and T2 |
| C4 | logistic regression on the logits of all six, pulled towards C2 (strength 10 races) |
| C5 | as C4, strength 40 races |
| C6 | T4: trees with all variables and the forecasts of the old three as inputs |
| C7 | equal mean of C2 and C6 |
| C8 | the weights rule of the old engine (adaptive, rate 2, keep 1) over all six |

In C4 and C5 each race's mean log loss counts one, the penalty is strength / 2 times the squared
distance of the coefficients from 1/6 each (intercept from 0). C4, C5 and C8 learn only from
forecasts made before the race they are used for. First scored race:
the first of 2019.
**Choice.** For season Y the setting with the lowest mean over all races of 2019 to Y-1. A tie
within 0.0001 goes to the lower number. The chosen sequence for 2024-2025 is compared with "old
engine, right clock" under both of its settings rules; single rows are shown but do not decide.
No further setting is added to this list after the scores are seen.
**Known beforehand, so not blind:** M2 and T4 looked good on 2024-2025, and both resemble settings in
this list. The rule cannot see those seasons beyond Y-1, but the list was written by someone who
had. The last check is the exam of 2026, which is itself *partly seen* (list in "Selection goes back
to the protocol" below); it is not an untouched one.
**What it can show.** C1 against the old engine: gain from data alone. Chosen against C1: gain from
the new models on the same data.

## 2027-01-01 Practice, qualifying and tyre nominations for 2018-2022: plan before the data is used

**Why.** `docs/VARIABLES.md` measured what the older races lack: qualifying, practice, long runs,
trap speed in qualifying, lap length and practice temperature are missing in 100 % of their pair
questions, and the nominated tyres everywhere. A model trained on 99 races without and 70 with
them can learn little from them.
**Change.** The same source has those sessions; they are converted like the race
(`history.py`, `BEFORE`). Teams, power units and nominations of 2018-2026 come from the season
files. No other change.
**Measurement.** The list C1-C8 is first scored as written, on the present data. Then the members and
the list are repeated with the added data and nothing else changed.
**Rule.** The added data is used if C2, the plain mean of all six models, has a lower mean over the
races of 2019-2023 with it than without. 2024-2025 do not decide; their difference is reported
with its interval as the gain from this data.

## 2027-01-01 Denser training rows and a network with all variables: plan before any score

**Hypotheses.** (a) The direct models learn from questions of every fifth lap, neighbours up to 3 s.
Rows of every lap up to 5 s apart are strongly alike, but give each race more moments. (b) The old
network sees 14 variables besides the laps; with all variables, and with the other cars of the
race, it may find what trees with single rows cannot.
**Data.** `history4` (with practice, qualifying, nominations). Training rows: every lap, gap up to
5 s. Scored rows: only the exam's questions, the same as before. Each race counts one in training.
**Models.** Learned from 2018 on, asked race by race from the first race of 2019:

| no. | model |
|---|---|
| E1 | T2 (300 trees of depth 3) on the denser rows, smallest leaf 400 instead of 80 |
| E2 | L1 on the denser rows |
| N1 | network over the pair's variables only: two layers of 128, dropout 0.3 |
| N2 | N1 and a recurrent encoder of both cars' last 12 laps |
| N3 | N1 and attention over the variables of all running cars, pair marked |

N1-N3: 8 members each, inputs scaled by the training median and spread with a flag for missing,
cut at 4 spreads, AdamW 1e-3 with weight decay 0.05, 1,200 steps of 1,024 rows, cross-entropy of
"ahead" plus 0.3 of the pinball loss of the gap. Retrained from nothing before every fourth race
on all earlier races. Trees and linear model as before, every second race, three seeds.
**Comparison.** Each against its parent on the same `history4` questions (E1-T2, E2-L1, N1-E2, N2-N1,
N3-N1), mean per race, paired interval, first on 2019-2023. N1-N3 are repeated with two more
seeds; a difference smaller than the spread between seeds is no difference.
**Use.** A model joins the list of combinations if the equal mean of C2's members and this model has a
lower mean over 2019-2023 than C2 by more than 0.0001 for all three seeds. 2024-2025 are reported,
they do not decide. No other sizes, rates or lengths are tried after the scores are seen.
**Correction of an earlier promise.** "More history" says nothing is scored on 2018-2022. Since the
list C1-C8 the choice between settings does use forecasts of 2019-2022. Those races hold final,
corrected values, so their scores may be a little too good for every model alike; they decide
between settings only and are never reported as a result.

## 2027-01-01 Selection goes back to the protocol, before any of these scores were seen

An outside review found that three plans above choose on 2019-2022 although `PROTOCOL.md` keeps those
seasons for training. The addendum there has the reason and the rule. It replaces these parts:

| plan | main rule for season Y | sensitivity, decides nothing |
|---|---|---|
| C1-C8 | lowest mean over 2023 to Y-1; weights of C4, C5, C8 learned from 2023 on | from 2019 on |
| practice, qualifying, nominations | used for Y if C2 is better with them over 2023 to Y-1 | 2019 to Y-1 |
| E1, E2, N1-N3 | joins for Y if C2 with it is better by more than 0.0001 over 2023 to Y-1, networks for all three seeds | 2019 to Y-1 |

So 22 races decide for 2024 and 46 for 2025: a weak choice, and the price of the rule. "They favour
every model alike" in the correction above is withdrawn: nobody measured it.

**2026 is partly seen, not untouched.** Opened before: counts of rows and tyres of Melbourne,
Hungaroring and Yas Marina, which are also the leakage fixtures; message formats of race control;
tyre and pit rows of one car in Melbourne; news on the number of stops, on Hungary and Zandvoort, on
the winners of Madrid and Malaysia; a headline of December. The forecaster's author may also know
parts of the season from training. The exam gives its result for all races and without these.

## 2027-01-01 Outcome targets: questions, rivals and settings before any score

**Questions.** At the scheduled start, with the grid as last published, and 30 s after the leader ends 25, 50 and 75 % of the
scheduled laps: for every car still running, its finishing place, win, podium, points (top 10) and
whether it is out before the flag. Every 5 laps: the lap of its next tyre stop, scored as "within
5 laps", "within 10 laps" (Brier) and the distribution over 0-15 laps and "later or never" (RPS).
**Answers.** Order of laps done, then time at the line, as in the timing. Penalties given after the
flag and disqualifications are not in it. A shortened race counts as it ended. A car that does
not start is left out and counted. Next stop: tyre changes in the pit lane under green, VSC or
safety car; a car that retires first counts as "later or never" with a flag, and the score is also
given without those.
**Rivals.** S0: the place now (grid before the start), with the share of past cars that went from
that place to each result, smoothed, by phase of the race. S1: logistic regression on place, gap to
the leader, pace level and tyre need. Next stop: S0 share of past cars by tyre age and laps left,
S1 the stop model of the old engine.
**Models.** The same rows for all:

| no. | model |
|---|---|
| R1 | the simulator of the old engine run to the flag, nobody retires |
| R2 | R1 with retirements: each car's chance from a logistic model of driver, team, unit, circuit and laps left |
| R3 | trees with all variables, one per target; place by "at or above k" for each k |
| R4 | R3 with the results of R2 as further inputs |
| R5 | equal mean of S1, R2 and R3 |
| R6 | hierarchical: driver, team and unit effects shrunk by race history, ordered places by a Plackett-Luce model on level, grid and gap |

**Choice.** Per target, the main rule of the protocol: lowest mean per race over 2023 to Y-1, a tie
within 0.5 % goes to the lower number; judged on 2024-2025 against S0 and S1 with paired
intervals. Coverage of the 80 % range of places and calibration by tenths are reported.
baseline-v1 has no answer to these questions; R1 stands for it.
**Detail of E1 and E2, fixed before the run.** Five to seven times as many rows would weaken penalties
that count per row. The linear penalty and the trees' l2 (100 instead of 20) grow with the rows, so
that a race pulls as hard as in the parent model.

## 2027-01-01 The added data: what came in and what was checked

- 383 practice and qualifying sessions of 2018-2022. Three practice sessions (Budapest 2018, two;
  Mexico City 2019) have no date: their clock starts at the announced time.
- The races themselves did not change: line crossings and distance are equal for all 99.
- Share of cars with a qualifying time 98-100 %, with practice 100 %, with a long run 85-92 %. Order
  in qualifying against the grid: rank correlation 0.87-0.97 a season. Spa 2022 (0.31) and Monza 2022
  (0.34) are low, as expected from many grid penalties there; not checked car by car.
- Rows of every lap, gap up to 5 s: 123,580. All 18,826 exam questions are among them with equal
  inputs and answers (largest difference 0).
- **Gap in the archive:** Miami 2025 has no lap records for laps 2 to 24 or 25; OpenF1 returns the
  same today. 42 pair questions instead of about 120, and the outcome questions at 25 % of
  that race cannot be asked. It is left as it is.
- The five old models answered all questions of 169 races from 2018 on with finite numbers.

## 2027-01-01 Combining all models: main result (choices and weights from 2023 on)

Brier score of who is ahead, mean over 5, 10 and 15 laps and over races; 48 races of 2024-2025,
5,762 questions with 14,834 answers, the same for all. Old engine on the right clock: 0.1561 (2024), 0.1477 (2025).

| setting | 2023 | 2024 | 2025 | against the old engine, paired 95 % |
|---|---|---|---|---|
| C1 old models, more data | 0.1532 | 0.1547 | 0.1455 | -0.0018 [-0.0035, -0.0001] |
| C2 mean of six | 0.1511 | 0.1538 | 0.1433 | -0.0033 [-0.0052, -0.0015] |
| C3 mean of five | 0.1510 | 0.1531 | 0.1431 | -0.0038 [-0.0055, -0.0021] |
| C4 learned weights, 10 | 0.1482 | 0.1514 | 0.1400 | -0.0062 [-0.0081, -0.0042] |
| C5 learned weights, 40 | 0.1489 | 0.1520 | 0.1405 | -0.0056 [-0.0075, -0.0037] |
| C6 trees on variables and forecasts | 0.1459 | 0.1512 | 0.1409 | -0.0059 [-0.0080, -0.0038] |
| C7 mean of C2 and C6 | 0.1476 | 0.1516 | 0.1412 | -0.0055 [-0.0073, -0.0037] |
| C8 old weights rule | 0.1498 | 0.1526 | 0.1427 | -0.0043 [-0.0063, -0.0023] |

**Choice by the rule:** C6 for 2024 (2023: 0.1459, next C7 0.1476) and for 2025. **Chosen against the old
engine: -0.0059 [-0.0079, -0.0038]** (2024 -0.0049 [-0.0081, -0.0020], 2025 -0.0068 [-0.0095, -0.0040]), the same under
its other settings rule. C4 is a little lower over the two seasons; the rule did not choose it.
**What the total does not say.** An outside check confirmed the questions and C6 (0.14605), and found
that C1 against the old engine is *not* the gain from data, as first written here and as planned
in the list above: C1 is an equal mean of three models, the old engine an adaptive mixture that
also holds `same_order`, and the repair of the lap-time noise lies between the two runs. The
same three models at equal weight on both sides give 0.15179 and 0.15011, still with the repair
inside. So the total stands and is not split. C6 against C1 (-0.0041 [-0.0063, -0.0019]) uses the same
code, data and forecasts on both sides and is the gain from the new way to combine and the new
variables together.
**To split it:** the same repaired code from 2023 and from 2018, the same three models at equal
weight, and C6 built on each. Only the first season of training differs.
**Decision.** First candidate that passes rule 2. Before it is used: checks with shuffled
answers and shifted forecasts, independent review, and the leakage test on the built model.
**Sensitivity (choices and weights from 2019 on; decides nothing).** It would choose C4 for both
seasons: -0.0063 [-0.0083, -0.0043] against the old engine. The choice differs from the main analysis (C6),
the size of the gain does not. The main one stands.
**Is C6 too good? Checks on the 48 races, one seed, refitted every fourth race** (0.1463 then, C1 0.1501):

| check | score | |
|---|---|---|
| training answers shuffled within each race | 0.2053 | the past share for every pair gives 0.2080: nothing is learned |
| forecasts of another question of the race | 0.1549 | +0.0048 [+0.0019, +0.0075] against C1: the gain needs the right rows |
| training ends five races earlier | 0.1462 | -0.0039 [-0.0063, -0.0018] against C1: no help from neighbouring races |

No sign of a leak. They do not replace the leakage test on the built model.

## 2027-01-01 Letting the pit call use the forecast: method and rule before any score

**Finding.** The pit call of the old engine uses only its simulator. None of the other models, and so
none of the forecast that now wins, reaches a decision.
**Method.** A call simulates the rest of the race in some hundred possible worlds. The same worlds
are first run without an order, everybody stopping as teams usually do; that says in which worlds
each car within 3 s ahead or behind is in front after 5, 10 and 15 laps. The worlds then get weights:
as close to equal as possible while the weighted shares meet the forecast, with a penalty of 0.02
per squared unit so that a doubtful forecast does not rule out worlds. Every option is judged with
the same weights. No neighbour within 3 s, or weights of one: the old call, number for number.
**Hypothesis.** The forecast knows things about pace and passing the simulator does not. Weighting
should improve what the simulator says about stops it was not asked about.
**Measurement.** Four separate questions; only the first two decide.

| | question | data | role |
|---|---|---|---|
| A | Do weighted worlds foresee the rest of a race better? | real races, moments of the exam, no later stop known | decides |
| B | Does a call lose less? | invented races, full search, second simulator | decides |
| C | Given the laps on which both really stopped, who is ahead? (C2, `undercut.py`) | real races | diagnosis, report only |
| D | Does the forecast that won change real calls at all? | real races | report only |

*A.* Pair questions of 2023-2025, every fifth lap. Both cars run to the flag in the simulator of that
moment, weights from the forecast of that moment on and off, same worlds. Score: finishing place of the
two cars (RPS), mean per race. The weights were made from 5 to 15 laps ahead; the finish is not
what they were fitted to.
*B.* 600 random races with at least one rival (`exam/believed.py`), driven to the flag by the second
simulator, asked again before every lap. Loss of a race = its cost above the best plan of the
full search, in seconds with places. The engine is unsure: pace of each rival with an error
of 0.5 s a lap, ease of passing with 0.4 s. Three forecasts: *honest*, the chance given the
simulator's own beliefs and one more noisy look at the rivals' pace; *same*, the simulator's own share;
*wrong*, a look that is off by 1 s a lap. The noise of the extra look is set so that *honest* beats
the simulator's share by 7 % in Brier score, the gain measured on real races (0.157 to 0.146), on
the forecasts alone and on other races, before any loss is computed.
*C.* `GOAL.md` keeps C2 out of every choice, because the stop laps are known only afterwards.
*D.* The same moments as A, as calls for the car behind and the car in front: how many calls are
made, how many change (stop or not, tyre, planned lap), in which situations.

**Shown for B:** mean paired difference of the loss, on minus off, with a 95 % interval from resampling whole
races; laps asked; calls changed; races changed, better, worse.
**Rule.** `PROTOCOL.md` (Choosing 8, part A 5) asks for a gain of decisions. Weights enter the engine only if
B with the *honest* forecast lies below zero with its whole interval **and** A does too, A by the
rule for outer seasons (2024-2025; 2023 is shown). Equal or uncertain in either: off, and reported as
not shown.
**What B cannot say.** Its better forecast is made by hand. It shows that the way to use a forecast
works when the forecast is that good, not that the real one makes real calls better. D says only
whether the real one changes calls. Nothing here measures whether a changed real call was the
better one: that race was not run.
**Before any score** two outside notes changed this rule: a first version asked of B only to be no
worse, a second let C2 decide. Neither was scored. Seen so far: the time of four throwaway races, with
no changed call among 41, and Brier scores of one noise level on 100 calibration races.
**First run of B: void.** All 6,022 calls were equal with and without weights, also with the *wrong*
forecast. The code took a forecast made before lap 1 for a missing one, so every weight was one. Fixed in
`believe.py`, with a test that a forecast reaches the comparison of orders. It said nothing
about the question; the test is run again on the same 600 races. Error of the extra look: 1.557 s
(Brier 0.0771 to about 0.0717), found before and not affected.

**Result of B (600 races, 6,022 calls each, loss without weights 1.094 s).**

| forecast | difference of the loss, on minus off | calls changed | races with another call | better | worse |
|---|---|---|---|---|---|
| honest | -0.016 s [-0.044, +0.00001] | 21 | 11 | 6 | 2 |
| same | -0.005 s [-0.014, 0.000] | 7 | 4 | 2 | 0 |
| wrong | -0.015 s [-0.043, +0.0015] | 17 | 9 | 5 | 2 |

**Verdict: not shown, weights stay off.** The interval of *honest* reaches zero, and a forecast made wrong
on purpose does as well: what moved the calls was not the quality of the forecast. Hardly any call
depends on it. A is not needed for the decision any more; C and D stay as reports. The mechanism is
not tuned further on these races. The call needs another way to use the forecast, or none.

## 2027-01-01 Pit states of the pair: plan before any score

**Where the idea comes from.** An outside look at the errors of C6 on 2024-2025 (14,834 answers, 0.14605
confirmed): with only the front car entering the pit lane within the horizon, 1,947 answers have a
mean error of 0.2837 and carry 25.9 % of the whole loss; both entering, 2,668 answers, 28.0 %. This
is hindsight on the outer seasons, so those are no longer blind to the idea.
**Hypothesis.** C6 has to guess stops and their effect in one step. Learning them apart, with the stops of
old races as an extra label, gives more to learn from. In theory one model can express the
same; the gain, if any, is from better learning with few races.
**States within the horizon,** from the laps the cars really ended in the pit lane, labels for
training only: none, front only, behind only, both with the front car first (or on the same lap),
both with the car behind first. So reaction to a stop is part of the state; traffic after a stop is
in the inputs (`rejoin_gap_*`, `places_lost`, `undercut_threat`, `rival_answered`).
**Settings.** P(state) is a five-class tree model, P(ahead | state) a tree model with the state as input;
both as large as C6 (150 trees of depth 3, three seeds), learned on earlier races only.

| no. | setting |
|---|---|
| G0 | C6 as it is |
| G1 | sum over states of P(state) x P(ahead given state); inputs of C6 |
| G2 | G1 on rows of every lap, variables only |
| G3 | C6 with the five P(state) as further inputs |
| G4 | C6 with P(state), P(ahead given state) and G1 as further inputs |
| G5 | equal mean of C6 and G1 |
| G6 | equal mean of C6 and G4 |

What G3 and G4 learn from is always said before the race in question, from the first race of 2019 on.
**Choice.** As in the protocol: lowest mean over 2023 to Y-1, G0 among them, a tie within 0.0001 goes to the
lower number. Chosen against C6 on 2024 and 2025, same questions, paired by race, each year shown.
**Also shown, no candidate:** the score if the true state were known (the most this idea could give), the
loss by true state before and after, and how well P(state) is calibrated.
If nothing is gained it ends here and the numbers stay. 2026 stays closed.

## 2027-01-01 What the live feed says between the line and the question: check and plan

**Finding from outside, measured again here.** The question is asked 30 s after the car behind crosses
the line, but the models know the order only as it was at the line. OpenF1's `position` rows were
used for the grid alone. Rows dated up to 3 s before the question show the front car already
behind in 733 of the 14,834 answers of 2024-2025: C6 says 0.3569 there, 0.1910 is true. One
coefficient on that flag, learned on earlier races from 2023 on, moves C6 from 0.14605 by
-0.00132 [-0.00190, -0.00075] (2024 -0.00146 [-0.00208, -0.00085], 2025 -0.00118 [-0.00218, -0.00025]).
With rows at least 10 s old: -0.00099 [-0.00144, -0.00056]. With rows up to the line only:
+0.00006, no gain. So the gain is news from the 27 seconds, as it should be.
**Is the date honest?** 2,069 passes on track, bracketed by the line and sector times of both cars. The
row turns after the last point in the old order in 98.3 %; the rest is 1 % by more than 3.8 s, the size
of errors in the lap clock. Half the rows come 17.8 s or more before both cars reach the next
timing point, which fits marshalling sectors. Of 32,704 pairs without a pass the feed shows one in
0.05 %. So no sign that rows were dated back. **Not provable with open data:** when a row was really
published, and whether rows were removed or corrected later. Results at 10 s are shown for that.
**More in the same place.** `intervals` has the live gap about every 4 s. Downloaded for 2023-2025, 2026 not
touched. Neither feed exists for 2018-2022, and calls without a feed must still work.

**Settings,** learned on earlier races; the small ones on races from 2023 on with at least 8 of them,
before that C6:

| no. | setting |
|---|---|
| F0 | C6 |
| F1 | logit of C6 plus one coefficient on "order already reversed", penalty 2 b^2 |
| F2 | F1 and: change of the gap since the line (cut at 3 s), gap now (cut at 5 s), both known or not; same penalty each |
| F3 | C6 refitted with the live variables as further inputs, missing before 2023 |
| F4 | small trees (60, depth 3, leaf 150, l2 50) on the logit of C6, the live variables and the gap at the line |
| F5 | equal mean of F2 and F3 |

Live variables: reversed; gap now; change since the line; change in the last 15 s; gap of the front car
to the one before it now; gap of the follower behind the pair now; age of the newest row.
**Choice** as in the protocol, over 2023 to Y-1, F0 among them. Then the same step on the best of the pit-state
settings if one of those is chosen. Checks before use: rows after the question deleted and
garbled, no feed at all, delay of 10 s.
**G2 as first run is not a fair candidate.** Its training rows come from `history4` (with practice and
qualifying of the older races), its test rows from `history3`. An outside check found at least one
different input in all 5,762 questions of 2024-2025 (`front_stop_15` by up to 0.161, `front_planned_in`
by up to 19 laps, `front_pit_gain` by up to 8.33 s), answers equal. That run is kept as "mixed data,
exploration only". The choice uses G2 with the same conversion on both sides, rows matched by lap and both
cars, answers and states checked for equality. It still learns from more data than C6, so its
difference to C6 is not a gain of the method alone.

**Result, live variables on C6.** Scored on 48 races of 2024-2025: 5,762 questions, 14,834 answers. With 2023, 70
races and 8,356 questions; of these the flag is set in 5.2 % and live gaps are known in 94 %.
How often things learn: F1-F5 before every race; C6 under F0, F1, F2 and F4 before every *second*
race, as in `.probe_combine.py`. F3 refits the trees before every race. The built model (`stack.py`)
relearns both steps before every race, so this table is not the score of the engine; that is
measured on its own below.

| no. | 2023 | 2024 | 2025 | against C6, paired 95 % |
|---|---|---|---|---|
| F0 C6 | 0.14593 | 0.15121 | 0.14089 | |
| F1 reversed, one coefficient | 0.14551 | 0.14954 | 0.13971 | -0.00143 [-0.00207, -0.00080] |
| F2 with live gaps | 0.14566 | 0.14923 | 0.13948 | -0.00170 [-0.00250, -0.00089] |
| F3 inputs of the trees | 0.14590 | 0.15041 | 0.13956 | -0.00106 [-0.00150, -0.00064] |
| F4 small trees | 0.15591 | 0.15701 | 0.14472 | +0.00482 [+0.00304, +0.00661] |
| F5 mean of F2, F3 | 0.14558 | 0.14957 | 0.13923 | -0.00165 [-0.00219, -0.00112] |

**Choice:** F1 for both seasons (for 2025 F2 is lower by 0.00009, a tie by the rule). **F1 against C6:
-0.00143 [-0.00207, -0.00080]**, 2024 -0.00167 [-0.00246, -0.00088], 2025 -0.00119 [-0.00221, -0.00022].
This is a gain from data read later than before, still before the question, not from a better model.
(Wrong counts stood here and in two older sections until an outside check: 8,356 was given for
48 races, it belongs to the 70 with 2023.)
The last coefficients fall with the horizon (-1.5, -0.8, -0.6 in F2): a pass seen now says less
about lap 15 than about lap 5.
**Decision.** F1 goes into the engine; without a feed it is C6 unchanged. Open: 10 s delay, deleted and
garbled rows on the built model.

## 2027-01-01 Who is ahead, next round: list before any score

E1, E2, N1-N3 are judged by their own plan first ("joined" below = passed that rule for the season).
Then, with trees as in C6 relearned before every race and step two F1 on each:

| no. | setting |
|---|---|
| J0 | the built model: C6 and F1 on `history3` |
| J1 | the same on `history4` (practice and qualifying of 2018-2022, nominations) |
| J2 | J1 with the forecasts of the joined models as further inputs (all seeds averaged) |
| J3 | J1 with the forecasts of L1, T1, T2 and the joined models as further inputs |
| J4 | equal mean of J1 and the joined models, each after step two |
| J5 | J1 with the chosen pit-state inputs, only if a setting other than G0 is chosen there |

With no joined model J2 and J4 equal J1 and are dropped. **Choice** over 2023 to Y-1, J0 among them, tie within
0.0001 to the lower number. Reported against J0 and against the old engine, 2024 and 2025 apart. This
replaces the use of C2 as the yardstick for the added data: C2 is no longer what would be used. The
comparison of C2 with and without the added data is still reported as planned.

## 2027-01-01 Gap and lap time: list before any score

Targets `gap` (5, 10, 15 laps), `pace` and `pace_any` (1, 5, 10, 15 laps), CRPS in seconds, questions as in the
exam. Chosen per target, over 2023 to Y-1, tie within 0.5 % to the lower number.

| no. | setting |
|---|---|
| K0 | the old engine on the right clock, mixture settings chosen on Y-1 |
| K1 | the same rule over single models learned from 2018 on, repaired code; weights from 2023 on |
| K2 | equal mean of the structure model (simulator or hierarchical) and the network, from 2018 on |
| K3 | gap only: middle of K1 moved by trees (absolute error, size of C6) on all variables and the middles of the single models; spread from the trees' own past errors, scaled by the width of K1 |
| K4 | K3 with the flag "already passed" as a further input |
| K5 | lap times: K3 with the variables of one car and the race |

K3 to K5 learn on earlier races only; the errors behind their spread come from forecasts made before
each race. The gain of K1 over K0 mixes more data with the repaired code, as said for C1; it is
reported as the total.

## 2027-01-01 Correction before any outcome score was read

An independent reviewer read the plan and the scripts. Found and changed while no score of the
outcome targets had been printed; the forecasts made until then are void and are made again:

- **Cars out on lap 1 were missing from the questions before the start** (28 car entries in 2024-2025 finished no lap).
  Every forecast before the race was therefore silently "if the car survives lap 1". Now every car on
  the grid that took the start is asked about, and a car out on lap 1 counts as retired. Cars that
  officially did not start (status "did not start", "withdrew" and the like, with no lap done) are left out and counted.
- **The answer is the official result**, not the order on the line: time penalties and
  disqualifications count. Both agree for 87 % of the cars. Source: Jolpica dump (CC BY-NC-SA 4.0),
  used only as the answer after the race, never as an input. A disqualified car is placed last and
  is not "retired".
- After the single columns (win, podium, points) are replaced in R3 and R4 the chances by place are
  made rising again.
- "Next stop" is scored at laps 5, 10, 15, ... only, as planned; the column "without cars that retired first" now
  leaves out only cars that retire within 15 laps without a stop.
- For "next stop" R5 is the mean of S1, R1 and R3, since R2 says nothing about stops; R6 has no
  retirement forecast of its own and borrows that of R2.

**Number of settings.** PROTOCOL allows eight per target and family and twelve more in part B. For
"who is ahead" the trees alone have now had 15 (T, E1, G, F3-F4, J), mixtures 13, and part A was still
open when G, F and J were listed. That is more than the protocol allowed. From here on: G, F
and J count as **extra exploration beyond the limit**; the count of all settings tried per target is
printed beside every chosen number in the final report; the confirmation is the 2026 exam, once.
An interval over 48 races that have been looked at this often is too narrow, by an unknown amount.

**G2** uses a leaf of 400 and a penalty of 100 (G1: 80 and 20), as E1 does for the five times denser
table. This was in the script and not in the list; G2 against G1 is therefore "more rows and trees
sized for them". **K3 and K4** get three seeds, as C6.

## 2027-01-01 The built forecast at its real rhythm

`stack.py` relearning both steps before every race, same 48 races: **0.14466**, the experiment with
C6 relearned every second race 0.14462; 2024 0.14952 / 0.14954, 2025 0.13979 / 0.13971; largest difference in one
race 0.00149. The flag from the built view equals the experiment's in all 169 races. Learning twice
as often brings nothing measurable; the number of the engine is 0.14466.

**Count of changed calls (decision test B), corrected meaning.** "21 of 6,022 calls changed" counts every lap on
which the two strategists differ, also after their races have gone apart. Independent changes are the
11 races with a first different call. The verdict (not shown, stays off) does not rest on it.

## 2027-01-01 Settings tried for "who is ahead", both tracks

| track | listed | count | chosen | difference to the old engine, 2024-2025 |
|---|---|---|---|---|
| 1, within the limits | T1-T4, L1, C1-C8 | 13 | C6 | -0.0059 [-0.0079, -0.0038] |
| 2, extra exploration | E1, E2, N1-N3, F1-F5, G1-G6, J1-J5 | 21 | open; so far F1 on C6 | F1 to C6: -0.00143 [-0.00207, -0.00080] |

Not counted: shuffled and random controls, seeds, the same setting run on other data. To be completed
before the freeze.

## 2027-01-01 What each part of the forecast is worth to the pit call: plan before any score

Invented races of the second simulator (`known.py`), full search as the best possible race. The engine is
told a *noisy* version of the truth, with the errors its tracker reports half way through the
fixture races: pace of a rival 0.35 s a lap, wear 0.03 s per lap, offset of a tyre type 0.3 s, ease
of passing 0.4 s. It knows these spreads and draws its possible races from them. The same 600 races
are driven again with one part switched off, same luck:

| off | the engine then uses |
|---|---|
| rivals' pace | every rival as quick as the own car |
| tyres | wear and offsets of an average invented race, not of this one |
| safety car | no safety car that is not out yet |
| traffic | only the own car |
| uncertainty | one race drawn at the middle of what it believes, instead of many |

Measure: seconds and places lost against the best race, **difference to the full engine paired by race, 95 %**.
Part counts as useful for the call only if the interval is wholly above zero. Number of races with a
different first call is reported. Rivals never stop in this simulator, so the value of foreseeing
their stops is not measured here; it is measured on real races as the forecast error without it.

**Leakage on the built model.** `tests/test_real_races.py` with the stacked forecast, its variables and the live
places: raw rows after the moment deleted, then garbled; features, forecasts and calls bit for bit
the same in three races each of 2024, 2025 and 2026. 25 tests passed (661 s on a loaded machine). Without a
feed the forecast is that of step one (`tests/test_stack.py`).

## 2027-01-01 Season change: carry over, forget or start again. List before any score

Forecast of who is ahead, step one of the built model on `history3`, relearned before every race. What changes is
only the say of an old race in the trees; the single models below stay as they are.

| no. | weight of a race |
|---|---|
| Y0 | all races alike (the built model) |
| Y1 | halves every 24 races |
| Y2 | halves every 48 races |
| Y3 | races of earlier seasons count half |
| Y4 | this season only, from its sixth race on; before that the mean of the members |

Shown for races 1-5, 6-12 and 13 on of 2023, 2024 and 2025. A setting replaces Y0 only by the usual rule
(2023 to Y-1, better by more than 0.0001); these four count as settings of track 2. The choice
says nothing about 2026, whose cars and rules change more than in any of these years: there Y0 to Y4
are all run in the exam and shown, the chosen one is the engine's.

**Result, parts of the forecast and the pit call** (600 invented races with rivals, `exam/without.py`). The full engine
loses 1.640 s against the best race found with hindsight, safety cars known.

| off | loss | worse by, paired 95 % | worse / better races | races with any other call |
|---|---|---|---|---|
| tyres of this race | 2.081 s | **+0.441 [+0.215, +0.678]** | 251 / 169 | 472 |
| traffic | 1.972 s | **+0.332 [+0.149, +0.527]** | 173 / 147 | 371 |
| uncertainty | 1.886 s | **+0.246 [+0.080, +0.423]** | 130 / 116 | 289 |
| rivals' pace | 1.774 s | +0.134 [-0.014, +0.286] | 115 / 85 | 241 |
| coming safety cars | 1.674 s | +0.034 [-0.084, +0.159] | 87 / 110 | 246 |

**Decision.** The tyre forecast, traffic and carrying uncertainty are shown to be worth something for the call. For
rivals' pace and coming safety cars it is not shown; they stay in because nothing speaks against them
and the forecasts on real races need them, and this is said in the report. Limits: errors are those
the tracker states, not measured ones; the world of the second simulator shares the idea of racing
with the first; **rivals never stop, and with rivals the best race is searched among plans with at most
three further stops** (a bounded search). The last column compares whole races: after the first
different call the two races are no longer the same, so it is not a count of first-lap changes.

## 2027-01-01 Rivals that stop and answer, every plan searched: plan before any score

What the test above cannot show: an unbounded search and a rival's reaction. New small races (`exam/duel.py`), rules of
racing as in the second simulator:

- 6 to 8 laps, 2 to 4 cars, all must still use a second compound. **Every legal plan of the own car
  is driven**, any number of stops, with the rivals acting in each of them: the best race is exact.
- A rival has one stop planned at a fixed lap. Kind *fixed* keeps it. Kind *answers* also
  stops one lap after the own car's stop if it was within 2.5 s and has not stopped yet.
- The engine knows pace and tyres and that no safety car comes, so that only the rivals' future is unknown. It
  is never told a rival's plan or kind. How rivals stop it learns, with its own stop model, from 400
  other races (other seeds, both kinds mixed, own car stopping at random laps).
- Three engines in the same races: **full**; **reaction off**: stop model learned again without "pressed" and
  "answered"; **rivals' stops off**: rivals stop only when the rules leave them no later lap.
- 300 races of each kind. Measures: loss against the exact best race; difference to full, paired 95 %; races
  in which the calls part, the lap of the first different call, and how often that is the very first lap.

"Shown" only if the interval lies wholly above zero, for the kind it is claimed for.

**First result, and a fault of the test.** 300 races of each kind, loss against the exact best race:

| rivals | full | reaction off | rivals' stops off |
|---|---|---|---|
| fixed | 0.218 s | 0.216, [-0.007, +0.001] | 0.315, [-0.014, +0.220] |
| answers | 0.286 s | 0.284, [-0.005, +0.001] | 0.431, **[+0.028, +0.275]** |

The stop model lets a race fade with a half-life of 24 races. In these races of a few laps it therefore learned
from about 35 of the 400, and the weight of "answered" stayed small (0.43) although a rival stops in 67 % of such
laps against 27 % otherwise. The plan said "learns from 400 races"; now it does (taught as one block). Run again on
1,000 **new** races of each kind (seeds 300-1299); this table stays.

**Result on 1,000 new races of each kind**, loss in seconds against the exact best race:

| rivals | engine | loss | worse by, paired 95 % | worse / better | calls part in | on the first lap |
|---|---|---|---|---|---|---|
| fixed | full | 0.233 | | | | |
| fixed | reaction off | 0.226 | -0.007 [-0.024, +0.008] | 19 / 18 | 40 | 27 |
| fixed | rivals' stops off | 0.334 | **+0.102 [+0.037, +0.171]** | 91 / 86 | 185 | 132 |
| answers | full | 0.252 | | | | |
| answers | reaction off | 0.269 | +0.017 [-0.008, +0.042] | 26 / 11 | 40 | 27 |
| answers | rivals' stops off | 0.409 | **+0.156 [+0.083, +0.232]** | 104 / 75 | 185 | 132 |

**Decision.** Foreseeing that rivals will stop is shown to make calls better, whether or not they answer. That a rival
answers *our* stop is in the model and points the right way where rivals do answer, but its own
worth is **not shown**. Both stay. The engine loses a quarter of a second against a plan that knows
every rival's future, in races of 6 to 8 laps with known pace; longer races are not covered by this
complete search.

## 2027-01-01 Pure gain from the older races

Same repaired code, same members and weights, same 48 races (5,762 questions, 14,834 answers); only the first season learned
from differs. Brier, who is ahead:

| forecast | from 2018 | from 2023 | difference, paired 95 % | 2024 | 2025 |
|---|---|---|---|---|---|
| equal mean of three | 0.15011 | 0.15202 | **-0.00191 [-0.00302, -0.00083]** | -0.00208 | -0.00174 |
| simulator | 0.15705 | 0.15953 | -0.00248 [-0.00398, -0.00103] | -0.00344 | -0.00151 |
| network | 0.15572 | 0.16393 | -0.00822 [-0.01231, -0.00464] | -0.00734 | -0.00909 |
| gap and tyre regression | 0.17123 | 0.17013 | +0.00110 [-0.00049, +0.00258] | +0.00177 | +0.00044 |
| stacked (C6) | 0.14609 | 0.14994 | **-0.00385 [-0.00556, -0.00222]** | -0.00594 [-0.00832, -0.00367] | -0.00175 [-0.00398, +0.00013] |

What the *model* adds over the equal mean: learned from 2018 -0.00402 [-0.00632, -0.00193], from 2023 -0.00208
[-0.00456, +0.00029], so not shown without the older races. The gain of the older races is shown over both
seasons together; for the stacked model it is smaller in 2025 and there the interval just includes zero.
The network gains most, the regression with few coefficients nothing. This replaces every earlier statement about "data gain".

## 2027-01-01 Dense table and networks: result

Brier, who is ahead, 48 races of 2024-2025, learned race by race on `history4`:

| no. | 2023 | 2024 | 2025 | against its parent, 2024-2025 | added to C2, 2024-2025 |
|---|---|---|---|---|---|
| E1 (trees, rows of every lap) | 0.1506 | 0.1577 | 0.1436 | T2: -0.00083 [-0.00160, -0.00007] | -0.00017 [-0.00046, +0.00009] |
| E2 (regression, rows of every lap) | 0.1607 | 0.1599 | 0.1494 | L1: -0.00023 [-0.00114, +0.00063] | +0.00014 [-0.00021, +0.00049] |
| N1, three seeds | 0.1594-0.1601 | 0.1617-0.1638 | 0.1452-0.1469 | E2: none shown | -0.0014 to -0.0016, all three intervals below zero |
| N2, three seeds | 0.1562-0.1573 | 0.1629-0.1636 | 0.1419-0.1425 | N1: -0.0009 to -0.0020, one of three intervals below zero | **-0.0020 [-0.0026, -0.0014]** in all three |
| N3, three seeds | 0.1651-0.1655 | 0.1650-0.1668 | 0.1432-0.1446 | N1: none shown | -0.0015 to -0.0016, all three below zero |

**By the rule** (better than C2 by more than 0.0001 over 2023 to Y-1, all seeds) E1, N1, N2 and N3 join the next
round for both seasons; E2 does not. Alone no network beats the best trees of 2024, but each errs
differently, and the mixture gains. In 2019-2022 the networks were far worse (0.17 to 0.19): they
need the years. **Added data** (practice and qualifying of 2018-2022): C2 +0.00019 [-0.00014, +0.00051]: no gain shown.

## 2027-01-01 Gap and lap time: result

CRPS in seconds, races equal, 70 races; differences on the 48 races of 2024-2025 to K0, the old engine on the right clock.

| target | no. | 2023 | 2024 | 2025 | against K0, paired 95 % |
|---|---|---|---|---|---|
| lap time, same tyre, green | K0 | 1.073 | 0.604 | 0.495 | |
| | K1 | 1.058 | 0.560 | 0.461 | -0.039 [-0.085, -0.003] |
| | **K2, chosen** | 0.502 | 0.552 | 0.464 | **-0.041 [-0.087, -0.009]** |
| lap time, whatever happens | K0 | 3.482 | 2.545 | 2.537 | |
| | K1 | 3.478 | 2.345 | 2.494 | -0.122 [-0.230, -0.045] |
| | K2, chosen | 2.676 | 2.485 | 2.599 | +0.001 [-0.114, +0.090], **not shown** |
| gap | K0 | 8.433 | 6.381 | 5.240 | |
| | K1 | 8.226 | 6.295 | 5.207 | -0.060 [-0.102, -0.015] |
| | **K2, chosen** | 7.967 | 6.291 | 5.202 | **-0.064 [-0.117, -0.008]** |
| | K3 | 8.045 | 6.326 | 5.185 | -0.055 [-0.122, +0.012] |
| | K4 | 8.043 | 6.326 | 5.181 | -0.057 [-0.125, +0.010] |

Share of answers inside the 80 % range, 2024-2025: K2 0.82-0.85 (lap time), 0.80-0.84 (gap); K1 0.80-0.86.

**Decision.** Lap time on the same tyre and gap: **K2**, the equal mean of the structure model and the network. Lap time
whatever happens: the rule picked K2 and K2 is not better than the old engine, so **the old rule
stays** there (adaptive mixture). It runs on models learned from 2018 on, which is K1. K1 against K0 is
better on these races, but it was not the rule's choice, so this is a remark and not a proven win. **Open: K5.** It was first
skipped here because the trees did not help the gap. That was wrong: PROTOCOL part A forbids dropping a
listed setting because of another target's result. It is run as listed, for both lap time targets, and the
choice for them is open until then.
A weakness of the yardstick: in 2023 K0 and K1 start with equal weights and include the last lap as driven,
which makes their 2023 look bad and favours K2 in the choice.

**Result, season change** (who is ahead, step one; negative = better than Y0; paired 95 %, 48 races of 2024-2025; the
columns by race number hold 2023-2025):

| no. | 2023 | 2024 | 2025 | 2024-2025 against Y0 | races 1-5 | 6-12 | 13 on |
|---|---|---|---|---|---|---|---|
| **Y0** all alike | 0.14607 | 0.15121 | 0.14096 | | | | |
| Y1 half every 24 | 0.14613 | 0.15233 | 0.14200 | +0.00108 [+0.00020, +0.00210] | +0.00142 | +0.00122 | +0.00018 |
| Y2 half every 48 | 0.14612 | 0.15167 | 0.14119 | +0.00035 [-0.00019, +0.00094] | +0.00091 | +0.00042 | -0.00013 |
| Y3 old seasons half | 0.14600 | 0.15113 | 0.14114 | +0.00005 [-0.00020, +0.00027] | +0.00021 | +0.00042 | -0.00033 |
| Y4 this season only | 0.15159 | 0.15627 | 0.14746 | +0.00578 [+0.00323, +0.00864] | +0.00286 | +0.01229 | +0.00289 |
| mean of the members | 0.15323 | 0.15467 | 0.14555 | +0.00402 [+0.00193, +0.00632] | +0.00286 | +0.00510 | +0.00590 |

**Decision.** Y0 stays for both seasons: old races count fully. Dropping old seasons *from the trees*
is clearly worse, and worst in races 6 to 12, when they have few races. This is **not** a whole system that starts
again: in Y4 the single models, their variables and the mean used for the first five races have still learned from
earlier seasons. What a system without any past would do is part F below. Even after the rule change before 2022 was behind
and the 2023-2025 cars were alike, nothing could be gained by forgetting; 2026 is a bigger break and is not
covered by this. Y0 to Y4 run in the exam beside each other as planned.

## 2027-01-01 Part F, whole system: plan before any score

Y0-Y4 only change the trees. The question of GOAL.md F is about everything. With the final engine, for 2025 as the
rehearsal and for 2026 in the exam, same questions, from the first race of the season on:

| version | learned before the season | learns during it |
|---|---|---|
| updated | all seasons from 2018 | yes, after every race |
| frozen | all seasons from 2018 | nothing: no model, no variable, no mixture, no trees |
| season only | **nothing** | yes, after every race |

Season only means every single model, every learned variable (driver, team, circuit effects, pit loss, passing, stop habits),
the mixture and both steps of the stacked forecast start from the priors written in the code. Proof by test: the raw
files of all earlier seasons are removed, and the season-only forecasts must come out the same, number for number.
Shown by race number (1, 2, 3, 4-8, 9 on), with what the first race alone looks like.

## 2027-01-01 Next round for who is ahead: result

48 races of 2024-2025, trees and step two relearned before every race. Joined by their own rule: E1, N1, N2, N3.

| no. | 2023 | 2024 | 2025 | against J0 | against C6 (track 1) |
|---|---|---|---|---|---|
| J0 built model | 0.14565 | 0.14952 | 0.13979 | | -0.00139 [-0.00204, -0.00076] |
| J1 added data | 0.14522 | 0.14979 | 0.13983 | +0.00016 [-0.00055, +0.00083] | -0.00124 [-0.00222, -0.00030] |
| **J2** joined models as inputs | 0.14362 | 0.14944 | 0.13802 | -0.00093 [-0.00198, +0.00012] | **-0.00232 [-0.00356, -0.00105]** |
| J3 and L1, T1, T2 | 0.14405 | 0.14962 | 0.13836 | -0.00067 [-0.00173, +0.00039] | -0.00206 [-0.00331, -0.00078] |
| J4 mean with the joined | 0.14724 | 0.15271 | 0.13713 | +0.00026 [-0.00203, +0.00241] | -0.00113 [-0.00342, +0.00107] |

**Choice:** J2 for both seasons. J2 is better than C6 in both seasons. Against J0, the model built so far, the gain of 0.0009 is **not
shown** (2024 -0.00008, 2025 -0.00177 [-0.00334, -0.00019]).

J2 needs four more models. One more setting is listed before its score, to see whether one is enough:
**J6**, J1 with N2 alone as further input (N2 had the largest gain in C2). It takes the place of J2 if it is within 0.0001
of it, or better, over 2023 to Y-1. It counts as setting 22 of track 2.

**Proof for "season only"** (`tests/test_exam.py`): with the raw files of the earlier season removed, all models, the
variables of every question, the mixture and the stacked forecast of an invented season come out the
same (network within 0.0001, everything else exactly). It will be run on the final set of models again.

**J6, N2 alone as further input.** 2023 0.14398, 2024 0.14918, 2025 0.13772; 2024-2025 **0.14345**.

| J6 against | 2024-2025 | 2024 | 2025 |
|---|---|---|---|
| J0, the model built so far | **-0.00121 [-0.00214, -0.00031]** | -0.00034 [-0.00172, +0.00089] | -0.00207 [-0.00325, -0.00096] |
| J2, four more models | -0.00028 [-0.00097, +0.00050] | -0.00025 | -0.00030 |
| C6, track 1 | **-0.00260 [-0.00370, -0.00151]** | -0.00202 [-0.00388, -0.00034] | -0.00317 [-0.00445, -0.00193] |

**Choice by the rule:** for 2024 J2 (J6 was 0.00036 behind over 2023), for 2025 J6 (0.00003 behind J2 over 2023-2024, a tie, and
simpler), for 2026 J6 (lowest over 2023-2025). The honest number of the *procedure* on 2024-2025 is
therefore J2 in 2024 and J6 in 2025: 0.14358. **J6 goes into the engine** as `models/pair_network.py` and
becomes the candidate for the primary model; E1, N1 and N3 are not needed. Setting 22 of track 2.

## 2027-01-01 Finishing place, win, podium, points, retirement, next stop: result

Official results as answers; cars on the grid and at a quarter, half and three quarters of the race (191 of 192 moments of
2024-2025; 6 cars that never started left out); next stop every five laps. Brier, for place the mean over all place
limits. Differences on 2024-2025, paired by race, 95 %.

| target | chosen for 2024 / 2025 | its score 2024 / 2025 | against S0 table | against S1 regression | against R1 old simulator |
|---|---|---|---|---|---|
| place | R1 / R1 | 0.0621 / 0.0747 | -0.0058 [-0.0091, -0.0023] | -0.0024 [-0.0048, +0.0001] **not shown** | same |
| win | R4 / R4 | 0.0276 / 0.0209 | -0.0056 [-0.0089, -0.0021] | -0.0019 [-0.0048, +0.0011] **not shown** | -0.0006 [-0.0035, +0.0023] |
| podium | R4 / R5 | 0.0572 / 0.0470 | -0.0035 [-0.0070, +0.0002] | -0.0004 [-0.0036, +0.0030] **not shown** | -0.0010 |
| points | R4 / R4 | 0.0890 / 0.1213 | -0.0146 [-0.0223, -0.0069] | **-0.0061 [-0.0109, -0.0013]** | -0.0034 [-0.0071, -0.0000] |
| retired | S1 / R2 | 0.0588 / 0.0590 | +0.0003 | +0.0003 **not shown** | -0.0038 [-0.0075, -0.0002] |
| next stop (15 laps) | R4 / R4 | 0.1119 / 0.1114 | **-0.0189 [-0.0255, -0.0123]** | **-0.0224 [-0.0350, -0.0111]** | **-0.0231 [-0.0404, -0.0112]** |
| stop within 5 | R3 / R3 | 0.0999 / 0.0978 | -0.0137 [-0.0189, -0.0087] | -0.0134 [-0.0210, -0.0065] | -0.0162 [-0.0276, -0.0076] |
| stop within 10 | R4 / R4 | 0.1377 / 0.1363 | -0.0255 [-0.0351, -0.0160] | -0.0300 [-0.0473, -0.0146] | -0.0298 [-0.0515, -0.0148] |

The chosen place range meant to hold 80 % holds 86 % (too wide). Calibration in tenths is in
`.outtable.out`; the worst filled bins: win said 0.25, happened 0.39 (44 cases); podium said 0.75, happened
0.85 (130); retired said 0.21, happened 0.16 (79).

**Where it loses.** Before the start the chosen place forecast is *worse* than S1, +0.0078 [+0.0051, +0.0107], and the podium one
too, +0.0041 [+0.0001, +0.0081]. In the race it is better: place -0.0058 [-0.0087, -0.0027], points -0.0091 [-0.0139, -0.0041].
A simulation of a whole race from the grid spreads the cars too much. Retirement: nothing tried beats the base rate.

**Further look, track 2, listed before its score but after the split above was seen:** the same eight forecasts, chosen
*separately* before the start and in the race by the same rule over 2023 to Y-1. That the two differ was seen on
2024-2025, so this result is a little too good; the choices themselves use only earlier seasons.

**Chosen separately** (2024-2025, paired, 95 %):

| target | before the start, for 2024 / 2025 / 2026 | in the race | all four moments against S1 |
|---|---|---|---|
| place | R4 / R4 / S1 | R1 / R1 / R1 | **-0.0040 [-0.0064, -0.0015]** |
| win | R4 / R4 / R4 | R4 / R4 / R4 | -0.0018 [-0.0048, +0.0011] |
| podium | R4 / S1 / S1 | R1 / R1 / R1 | -0.0022 [-0.0057, +0.0014] |
| points | R4 / R4 / S1 | R4 / R4 / R4 | **-0.0061 [-0.0109, -0.0013]** |
| retired | R2 / R2 / S0 | S1 / S1 / S1 | +0.0001 [-0.0002, +0.0004] |

**What is built** (`models/finish.py`): a model beyond S1 only where it is shown to be better. Before the start S1 for everything: no
candidate beat it there. In the race: place from the simulation (R1), points from trees (R4), win, podium and
retirement from S1. Next stop from trees (R4). For win and podium the trees were the rule's choice but are
not shown to be better than S1, so the simple one stays and they are reported as "not beaten".

## 2027-01-01 Is the built engine the chosen experiment? (found by an outside review)

Three differences between J6 and the first version of the engine, and a fourth found while checking: the three
columns of the pair network stood elsewhere (each tree looks at a random 30 % of the columns, so order matters); before
its first training the experiment gave the trees "missing", the engine 0.7; the experiment trained three
groups of eight with a limit on the step per group, the engine 24 under one limit; the experiment counted all
races for its training rhythm, the engine only races with pairs. **Decision:** the engine was changed to be the experiment, not
the other way round. On the experiment's own inputs the built network now answers the same: races 19 to 27,
largest difference 0.00016. The whole engine is scored again from its own walk, and *that* number is the engine's.

**Finish model, same risk, written before its score.** The points forecast to be built is simpler than R4: one set of trees
for "in the points", read the raw simulation instead of the one thinned by retirements, learned only on questions in the
race, again before every race. It is therefore a new setting (**R7**, number 23 of track 2), not R4. It is used only if on
2024-2025 it is better than S1 in the race with the whole interval below zero; otherwise S1 stays. The next-stop trees are R4's
with a new fit before every race instead of every second; the same condition against S0, S1 and R1.

**R7 result, the finish model as built** (2024-2025, paired, 95 %; negative is better):

| target | 2023 / 2024 / 2025 | against S0 table | against S1 regression | against R1 simulation |
|---|---|---|---|---|
| points, in the race | 0.0931 / 0.0763 / 0.1046 | -0.0192 [-0.0271, -0.0115] | **-0.0100 [-0.0150, -0.0049]** | -0.0020 [-0.0053, +0.0012] |
| points, all four moments | 0.1085 / 0.0880 / 0.1196 | -0.0159 [-0.0226, -0.0092] | **-0.0075 [-0.0113, -0.0036]** | -0.0048 [-0.0082, -0.0015] |
| next stop | 0.1263 / 0.1116 / 0.1116 | -0.0189 [-0.0257, -0.0122] | **-0.0224 [-0.0345, -0.0115]** | -0.0231 [-0.0400, -0.0113] |

Both conditions are met: R7 and the next-stop trees are used. R7 against R4: -0.0009 [-0.0020, +0.0002] in the race, no
clear difference, and simpler. Before the start every answer is S1, by design, so nothing is claimed there: for points
S1 itself is not clearly better than the table (-0.0058 [-0.0122, +0.0007]). The regression inside the model equals S1 of the experiment (difference
0.0000), a check that the questions were read the same way.

## 2027-01-01 Future knowledge in the questions before the start (found by an outside review): results withdrawn

The outcome experiment dropped cars that never started **before** forecasting, using the official result. So the
questions on the grid, the order of the cars and the simulation knew who would not start. In 2023-2025 nine cars:
three in 2023; in 2024 Silverstone 10, Interlagos 18 and 23; in 2025 Spielberg 55, Silverstone 43, Monza 27.

**Withdrawn:** every "before the start" number of S0-S6, R1-R7 above, all "all four moments" numbers, and the choices made
with them. In-race questions were asked of running cars only, but their models were learned together with the
wrong questions, so they are scored again too.

**Correction.** Forecasts are made for every car on the published grid. Who did not start is dropped only when answers are
compared and when a finished race is learned from. Test: with the official result removed, or a car's "did not
start" changed, the questions and forecasts on the grid stay the same bit for bit. The whole chain runs again with the same
settings, the same rule and the same condition for R7; no setting is added.

## 2027-01-01 Pit states (G0-G6): result, and the last settings for who is ahead

Brier, races and horizons equal; differences to G0 = C6 on 2024-2025, paired, 95 %.

| no. | 2023 | 2024 | 2025 | against C6 |
|---|---|---|---|---|
| G1 states, then order given the state | 0.1464 | 0.1510 | 0.1403 | -0.0004 [-0.0014, +0.0007] |
| G2 the same on dense rows, matched run | 0.1557 | 0.1604 | 0.1467 | +0.0075 [+0.0047, +0.0103] |
| G3 states as inputs | 0.1458 | 0.1513 | 0.1403 | -0.0003 [-0.0006, +0.0001] |
| **G4** states, order given the state and G1 as inputs | 0.1452 | 0.1509 | 0.1401 | **-0.0006 [-0.0010, -0.0001]** |
| G5 mean of C6 and G1 | 0.1459 | 0.1509 | 0.1403 | -0.0005 [-0.0009, +0.0001] |
| G6 mean of C6 and G4 | 0.1454 | 0.1509 | 0.1404 | -0.0004 [-0.0006, -0.0002] |
| oracle: the real pit state given (not a forecast) | 0.1164 | 0.1129 | 0.1032 | -0.0380 [-0.0420, -0.0341] |

G4 is chosen for both seasons. Knowing who *will* stop would take a quarter off the error; forecasting it
from public data gives back 0.0006 of those 0.0380.

G4 is not G0, so **J5** (J1 with the inputs of G4) is run as listed. J6 has since taken the lead, so one more is listed
here before its score: **J7**, J6 with the inputs of G4 (number 24 of track 2). Same rule: lowest over 2023 to Y-1,
within 0.0001 the simpler one, order J0, J1, J6, J5, J7, J2, J3, J4. **This is the last round for who is ahead**, whatever comes out.

**Built and checked** (`models/finish.py`, `exam/outcome.py`, `data/official.py`). The engine's own questions were compared with the
experiment's for the 19 races of 2018: all variables, retirements and next stops equal; the simulated
shares differ by 0.006-0.013 on average (other random numbers). Two finishing orders differ and the engine's are right or
equally good: Monza 2018 counts a car that stopped before its first timed lap; Melbourne 2025 (car 6, out on the
formation lap) is "did not start" in OpenF1 and a starter in Jolpica. Austin 2023: OpenF1 keeps two cars that were
disqualified later, so the season file names them. Test: official result deleted or "did not start"
changed for any car: questions and forecasts bit for bit the same.

**Forecast before the result** (`pitwall foresee`, `pitwall grade`). Tested on an invented race that has only an entry
list and a grid: the forecast is written, a second one and a late one are refused, and the complete files give
the same forecast afterwards. Limit: only the forecast on the grid; laps of a race being driven are not free to read live.

## 2027-01-01 Do the winning forecasts steer the pit call? Plan before any score

So far the calls use the structural models and the simulation only. The next-stop trees (R4) forecast rivals' stops much better
than the simulation's own stop model (-0.023 Brier), and closing rivals' stops costs 0.10-0.16 s a race in the small
invented races. So this is the link to try.

**How.** For every car the simulation's chance to stop on each of the next 15 laps is moved, on the log-odds scale, so that it
says what the trees say. Later laps, the second stop, tyres, and the answer to a safety car stay with the
simulation. Own orders are not touched. One setting: V1. V0 is the engine as it is.

**Judge.** Real moments of 2023-2025: cars on grid slots 1, 5, 10, 15, every five laps, dry. Both versions make their call.
Then every option both considered is simulated in 512 worlds where each rival's next stop is the one it *really* made (lap and
tyre). Loss = cost of the chosen option minus the best of them. The judge knows more than either version,
shares their pace model, and lets rivals not react: it measures the worth of knowing rivals' stops, not places in a real race.

**Rule.** V1 steers the calls only if its loss is lower with the whole paired 95 % interval below zero on 2024-2025, and on
average lower in 2023. Otherwise it stays off and is reported as not proven. Also reported: how many calls change, who
is ahead (Brier) by the simulation with V1, and the same within first calls of a race only.

**How the link is made (fixed before any score).** The first form added one number per car and lap, worked out beforehand from a
plain simulation. It missed the forecast by up to 0.3: where no simulated car was still waiting, its chance to stop was taken as zero
instead of unknown, and steering changes which worlds are left. Now the shift is found inside the simulation on every lap, so that
the mean over the worlds still waiting is the forecast. Tests: all 15 laps within 0.06 for steered and untouched cars, with the laps
on which the tyre rule leaves no choice told by the plan itself; a forecast of "never" still stops on the last legal lap; the
second stop is not touched; with the pit lane closed the call stays legal.

**Second condition, added before any score** (outside review). The judge above knows the real stops. V1 must also lower the decision loss in
the small invented races of `exam/duel.py`, where every legal plan is driven: rivals that stop on a fixed lap and rivals that
answer, same seeds on and off, paired 95 % interval of both kinds together below zero. There the trees cannot be used as they are (other
tracks, other race length), so the same link is fed by next-stop trees of the same kind, taught on other invented races. Both conditions, or V1 stays off.

## 2027-01-01 Last round for who is ahead: J7 is chosen

Brier error, 0-3 s neighbours, races and horizons equal. Interval: paired by race, 2024-2025.

| | 2023 | 2024 | 2025 | minus J6 | minus C6 |
|---|---|---|---|---|---|
| J0 | 0.14565 | 0.14952 | 0.13979 | +0.00121 [+0.00031, +0.00214] | -0.00139 [-0.00204, -0.00076] |
| J6 | 0.14398 | 0.14918 | 0.13772 | 0 | -0.00260 [-0.00370, -0.00151] |
| J5 = J1 + pit states | 0.14442 | 0.14938 | 0.13872 | +0.00060 [-0.00005, +0.00129] | -0.00200 [-0.00294, -0.00104] |
| **J7 = J6 + pit states** | 0.14360 | 0.14887 | 0.13755 | -0.00024 [-0.00062, +0.00014] | -0.00284 [-0.00385, -0.00184] |
| C6 | 0.14593 | 0.15121 | 0.14089 | +0.00260 [+0.00151, +0.00370] | 0 |

**How it was chosen.** By the rule written for this round before its scores: lowest mean over 2023 to Y-1, within 0.0001 the
simpler in the written order (J7 stands before J2 there). For 2024 (on 2023) J7 0.14360 and J2 0.14362 differ by 0.00002, a tie, and J7 is
taken **by the order**, not by its score; J6 is 0.00038 behind. For 2025 (on 2023-2024) J7 0.14635, next J2 0.14666. For 2026 (on 2023-2025) J7
0.14333, next J6 0.14362. So J7 is the setting in all three cases.

**Outer result, the one that counts: 2024-2025, 48 races, chosen on earlier seasons only: 0.14321**; right 79.7 % of the time; against
the old engine -0.00870 [-0.01119, -0.00611], lower in 41 of 48 races (recomputed by an outside reviewer from the saved forecasts, same numbers).
The mean of all three seasons is 0.14333; it includes 2023, on which the first choice was made, and is no outer result.

**This is not the rule of PROTOCOL.md.** "Choosing", point 3, says: if the interval between two candidates holds zero, take the simpler.
J7 minus J6 is -0.00024 [-0.00062, +0.00014], so that rule gives **J6**. The rounds G, J and the later ones were run with the
0.0001 rule instead, written here before each of their scores. It is looser: it can take a more complex setting for a gain that is not proven.
Kept as it was written, because changing it after the scores would be a choice by result. What follows:
J7 is the one primary setting for 2026; J6, the choice of the strict rule, is scored in the same single run and shown beside it;
nothing is claimed for J7 over J6. Settings tried on this question: 39 (16 and 23) on the same three seasons, so
the real size of the gain is likely a little smaller than shown. The search for who is ahead ends here.

## 2027-01-01 Independent review of the built engine (commit 2b79fb3, a fresh agent) and what was done

| | Finding | Done |
|---|---|---|
| high | `download` kept files written before the race for ever, so a race stayed empty afterwards | until the official result is out every file is fetched again; only weekends from 4 days ahead on |
| medium | the order-only forecast on the grid depended on how many cars ran on later laps | spread from the number of cars entered; test: grid questions alone give the same |
| medium | built win and podium were averages with the simulation, which nobody had chosen | the chosen forecasts stay untouched, the limits between give way; test |
| medium | limits assumed 20 cars; 2026 has 22 | certain only from the last place on; test with a larger field than ever learned from |
| medium | version in the register and the cache left out two files that build the model | both are in |
| medium | the register promised more than a hash chain shows | promise corrected; grading checks that the forecast was made before the start |
| medium | LOG said Y0-Y4 run in the exam; finish exam not reachable from a command | open, next step |

Low ones: retirement chance is now graded; the rest is listed in the review and handled with the exam step.

## 2027-01-01 K5, trees for lap times: result

Run as listed for both lap-time targets. CRPS in seconds, races equal; differences on the 48 races of 2024-2025.

| target | no. | 2023 | 2024 | 2025 | against K0 | against K2 |
|---|---|---|---|---|---|---|
| same tyre, green | K5 | 0.978 | 0.569 | 0.447 | -0.042 [-0.099, +0.003] | -0.000 [-0.028, +0.023] |
| whatever happens | K5 | 3.247 | 2.428 | 2.519 | -0.067 [-0.185, +0.032] | -0.068 [-0.134, -0.004] |

The rule picks K2 for both seasons and both targets, as before. **Decision unchanged:** same tyre K2; whatever happens the old rule
(K2 is not shown to be better than the old engine). K5 would have been better than K2 in the second target; it was not the
rule's choice. K5 is not built. Settings K0-K5: 6.

## 2027-01-01 Variable groups on the chosen trees: list before any score

PROTOCOL part A, point 2, for the trees as they are now (size of C6, three seeds, forecasts of the three single models as further inputs,
variables of 2018-2025 from the repaired code). Pair network and pit states are left out here: they read all variables themselves and would
hide what a removed group is worth. Learned again every 4 races, all arms alike. Brier, 2024-2025 paired by race, 2023 shown.

- all variables; only the single models' forecasts; only the variables
- each of the 15 groups of `features.py` removed from all; each added alone to the single models' forecasts
- ten random numbers, constant within a question, a car's race, a team's race, or a race, added to all and to the single models' forecasts
- no interactions at all; only interactions of two
- all variables with two other sets of three seeds: how much is luck

45 arms. **Nothing in the chosen setting changes by this**, the search for who is ahead is closed. It is evidence for VARIABLES.md. A group counts as
useful only if its interval excludes zero *and* its gain is larger than that of every random group; with 45 comparisons about two
intervals would exclude zero by luck alone.

## 2027-01-01 V1, forecast rival stops in the pit call: the second condition fails, V1 stays off

1,500 small races of each kind, seeds not used before, same seeds on and off. Next-stop trees taught on 4,000 other invented races are
clearly better forecasters than the simulation's own stop model (Brier on held-out races 0.1106 against 0.1276, about the same
step as in real races), and still:

| rivals | V0 loss, s | V1 loss, s | V1 minus V0, paired 95 % | races better / worse | races with another call |
|---|---|---|---|---|---|
| stop on a fixed lap | 0.196 | 0.204 | [-0.007, +0.024] | 27 / 21 | 51 |
| answer a stop | 0.211 | 0.225 | [+0.001, +0.030] | 27 / 22 | 51 |
| both | 0.204 | 0.215 | **[+0.001, +0.022]** | 54 / 43 | 102 |

**Decision by the written rule: off.** The judge with the real stops is still run to its end and reported, but it cannot change this. Likely
reason (not tested): the trees say how often a rival stops *on average*; the own stop model says how it answers *this* option of ours, and that difference
is what a call is made of. A better forecast is not by itself a better decision. So calls keep the simulation's own rivals, whose worth is
shown by closing them (+0.10 and +0.16 s). The code of the link is taken out again; it stays in commit 44c1328.

## 2027-01-01 Old engine in the same exam, races seen before (outside review)

`scripts/old_engine.py` runs the old engine by its own code (branch `fix/baseline-clock`: `baseline-v1` and only the repaired clock) and
writes its answers as one more table. The report joins every outside table by target, horizon, race, circuit, lap and both
cars, and stops if a question is missing, unknown, doubled or has another answer; without the old engine there is no report. Rehearsed on
2025: 155,402 questions of all four targets are the same with the same answers. The races seen before are names in
the season file; a name without a race stops the exam and the report. Checked against the calendar only: 2026 has 23 races, all 7 names match, **16 races were
not looked at**.

## 2027-01-01 Finish and next stop on the whole published grid: corrected result

Everything of the withdrawn part again, same settings, same rule, every car on the published grid asked about; cars that did not start dropped only when
scoring and learning (6 in 2024-2025). Paired by race, 2024-2025, 95 %. Chosen separately before the start and in the race:

| target | before the start: choice 2024 / 2025 / 2026, against S1 | in the race: choice, against S1 |
|---|---|---|
| place | R4 / R4 / S1, +0.0012 [-0.0008, +0.0033] | R1 all, **-0.0058 [-0.0087, -0.0027]** |
| win | R4 / R4 / R3, +0.0034 [+0.0001, +0.0068] worse | R4 all, -0.0036 [-0.0071, -0.0001] |
| podium | R4 / R4 / S0, +0.0039 [-0.0008, +0.0087] | R1 all, -0.0037 [-0.0081, +0.0007] not shown |
| points | R4 / R4 / R3, +0.0031 [-0.0032, +0.0094] | R4 all, **-0.0088 [-0.0137, -0.0038]** |
| retired | R2 / R2 / S0, +0.0004 [-0.0007, +0.0016] | S1 / S1 / R3, 0 |
| next stop, 15 laps | - | R3 all, **-0.0217 [-0.0339, -0.0105]**; against R1 **-0.0224 [-0.0394, -0.0102]** |

80 % range of the place holds 86 %. The leak had moved no number by more than 0.001 in these tables, and no decision: before the
start nothing beats the regression S1, so **S1 is built there for every target**; in the race place R1, points trees, next stop trees as before (R3 and R4 differ by
0.0001 there and are the same trees with and without the sizes of R4).

**One difference.** In the race the trees for *win* are now shown to be better than S1, by a hair. The rule of the build ("a model beyond S1
only where it is shown to be better") asks for them. Listed before its score: **R8**, win in the race from trees built like those of R7 (points), S1 before
the start. Same condition as for R7: kept only if the built one is better than S1 in the race with the whole interval below
zero; otherwise S1 stays. Nothing else is tried for the finish after this.

**The built model, before R8** (same questions, 2024-2025, paired, 95 %). Before the start every target equals S1 (largest mean difference 0.0001).
In the race: place -0.0057 [-0.0083, -0.0029], points **-0.0095 [-0.0145, -0.0044]** against S1, podium, win and retirement equal S1. Next stop over
15 laps **-0.0224 [-0.0345, -0.0115]** against S1, -0.0231 [-0.0400, -0.0113] against the simulation. The condition of R7 (points, next stop) holds on
the corrected questions. Podium from the simulation would have been +0.0036 better in the race, interval [-0.0008, +0.0080]: not shown, so not used.

**"First track (C6)" in the exam** is the setting of C6 (trees that also read the simulation, the sequence network and the tyre regression; step one only, no live places, pair network or pit
states) on the data and variables of today. It is not the file that was scored when C6 was chosen: clock, start list and history have been
repaired since, so its numbers are to be compared within one run only.

## 2027-01-01 Settings tried, complete list before the freeze

Replaces the open row of "Settings tried for who is ahead". A setting counts once, whatever happened to it. Not counted: shuffled and random
controls, seeds, the same setting on other data, and the 45 arms of the variable study, which choose nothing.

| question | listed | count | chosen |
|---|---|---|---|
| who is ahead, track 1 | T1-T4, C1-C8 (the candidates PROTOCOL allows) and L1, L2, M1, M2 tried before them | 16 | C6 |
| who is ahead, track 2 (extra exploration) | E1, E2, N1-N3, F1-F5, G1-G6, J1-J7 (G0 is C6) | 23 | J7; J6 by the strict rule |
| carry over, forget, start again | Y1-Y4 | 4 | none of them is used; compared in the exam |
| lap time, two targets | K0-K2, K5 | 4 | K2 same tyre; old rule whatever happens |
| gap | K0-K4 | 5 | K2 |
| finish and next stop | S0, S1, R1-R8 | 10 | S1 before the start; R1 place, R7 points, R3-type trees next stop, in the race; R8 win in the race |
| forecast steers the pit call | weights on the simulated worlds, V1 | 2 | both off |

All were scored on the same three seasons. The more settings, the more the best one owes to luck; intervals do not contain that. The 2026 run is the
only check that is free of it.
Corrected after the third review: an earlier version of this table and the text on J7 said 24 and 13; J7 had been numbered 24 because R7, a setting for
the finish, had taken number 23.

**R8 result: kept.** Win in the race, trees as built, against S1, 2024-2025, paired, 95 %: **-0.0040 [-0.0074, -0.0008]** (error 2023 0.0079, 2024 0.0227,
2025 0.0169). The whole interval is below zero, as the condition asks. Against the simulation R1 -0.0002 [-0.0027, +0.0023], against
R4 -0.0005 [-0.0014, +0.0006]: no difference shown. Before the start win is S1, unchanged. Place, podium, points, retirement and next stop moved by 0.0004 at most.
As listed, nothing else is tried for the finish.

## 2027-01-01 Is the built J7 the J7 of the experiment? Measured

All 169 races of 2018-2025 in order. On the experiment's own inputs the built pit states differ by at most 3.3e-16 and the built stacked trees by exactly 0.
As a chain, with the pit states learned inside the engine at its own rhythm and on the repaired variables, who is ahead on the same questions:

| | 2023 | 2024 | 2025 |
|---|---|---|---|
| built | 0.14359 | 0.14900 | 0.13770 |
| experiment | 0.14360 | 0.14887 | 0.13755 |

Built minus experiment, 2024-2025, 48 races, paired, 95 %: +0.00014 [-0.00006, +0.00034]. No difference shown; the built one is the number to quote (0.14335 over the
48 races), not the experiment's 0.14321. The single forecasts in this check are the saved ones of the experiment; the engine's own walk is scored next.

## 2027-01-01 Variable groups on the chosen trees: result

45 arms as listed, all finished. Whole table: `docs/VARIABLES.md`, Evidence. All against none (single models only): +0.00183 [+0.00034, +0.00345] worse without.
By the rule written before (interval excludes zero and gain above every random group): nothing among the 15 groups when taken out; tyres
-0.00055 [-0.00104, -0.00007] and laps done and left -0.00037 [-0.00068, -0.00006] when added alone. No interactions +0.00131 [+0.00032, +0.00241], only pairs
+0.00046 [+0.00009, +0.00084]: interactions of three variables are used. Other seeds move the error by at most 0.00007. **Decision: none**, as written before.

## 2027-01-01 Long runs that are cut off (outside note, after a job was stopped for memory)

The system stopped one of the studies for lack of memory; it had kept nothing, and about two and a half hours were lost. The exam would have fared the
same: it kept each race's forecasts, but began from the first race again. Now every long part goes on from the last finished race: the walk keeps the
race in hand with its forecasts and the models that made them, the mixture its state after each exam race, calls, finish, undercuts and settings what each worker
has finished. A file is written beside its place, flushed and renamed, so it is whole or the one before. What is kept is tied to the code, the
data and the choice. Test: `tests/test_resume.py` cuts an invented exam off again and again, with the thresholds lowered so that both networks, the pit
states and the trees are trained and answer after a cut; forecasts, frozen and season-only versions, calls, undercuts, settings and finish end bit for bit as
in one piece, and no race is asked twice. Known answers hold no season and are simply run again. The same with a real `kill -9` of the whole process.

**Found by that test: the sequence network depended on its neighbours.** Its dropout drew from the random stream of the whole process, so its forecasts
changed with whatever had been trained before it, another model or a restart. Every training now starts from its own seed. Its numbers are therefore
another draw than in all runs above; the rehearsal on 2025 with this code is what counts from here on.

**A mean of nothing.** A warning came from the mixture: a horizon no question of a race could answer. In 169 races that happened once (Hockenheim
2019, same-tyre lap time in 15 laps, a race that only teaches). The nan was turned into "no news" before it reached a weight: 10,816 weights checked, all
finite. The mean is now computed without the warning, same numbers, with a test.

## 2027-01-01 V1, forecast rival stops in the pit call: the first condition fails too

69 races with a dry call, 2,739 calls, judged in worlds where every rival makes its real next stop. Loss in seconds (places included), V1 minus V0:

| | 2023 | 2024 | 2025 | 2024-2025, paired 95 % |
|---|---|---|---|---|
| all calls | +0.041 | -0.043 | -0.034 | -0.038 [-0.084, +0.007] |
| first call of each car | +0.023 | -0.147 | -0.254 | -0.201 [-0.442, -0.001] |

Another order in 193 of 854, 260 of 924 and 257 of 961 calls; another answer to "pit now" in 18, 20 and 26. The rule asks for the interval of all calls below zero and
for a lower mean in 2023: both are missed. The first calls point the other way, but they were listed as a report and not as the rule.
**Decision: V1 stays off**, now by both conditions; its code is out of the engine. The forecasts of who is ahead and of the next stop do not steer calls.

## 2027-01-01 The engine's own walk, scored (walk made at commit 2b79fb3)

Every model of the engine learned and asked by the engine itself, 2018-2025, 169 races; who had stopped first was added afterwards from the finished races,
for learning only (the answer equals the built one on a test race). Same questions as the experiment.

| who is ahead, Brier | 2023 | 2024 | 2025 | 2024-2025 |
|---|---|---|---|---|
| engine's own walk | 0.14365 | 0.14933 | 0.13764 | **0.14348** |
| experiment J7 | 0.14360 | 0.14887 | 0.13755 | 0.14321 |

Engine minus experiment +0.00027 [+0.00000, +0.00054]: the engine is a shade worse, at the edge of what can be told apart. **Quoted from now on: 0.1435**, not the
experiment's number. An outside check on the same 48 races: old engine 0.151904, engine 0.143483; right 78.12 % and 79.48 % of the time.

**Review of the resumable exam** (fresh agent, commit 64bf536): an invented exam cut after each of 69 file renames ended the same every time, and no later race reached an
earlier forecast. Found and fixed: writing the state held a second copy of it in memory; the key of the kept walk left out the files that order it;
the script of the old engine did not keep its random stream (its network has the same dependence on its neighbours, and its code is not touched); parts of two
versions could have ended in one results folder, which is now refused. Left as it is: the run times in the calls file count the last session only.

**The old engine's script, tried for real:** first two races of 2023, 2024 and 2025 on the graphics card, once in a piece and once cut off after each of its first four
kept states: 10,961 rows, equal in every column. The trial also found that the script called a function the old code does not have; it would
have stopped at the last line, after hours. Fixed.

## 2027-01-01 Pit states: the matched run of G2, and where the error sits

G2 with the same conversion in training and test, rows matched by lap and both cars (18,826 questions, equal answers): **+0.00751 [+0.00471, +0.01026]** against C6, the first
run had said +0.00745. Choice by the written rule with it: G4 for 2024 and for 2025, as before; G4 against C6 -0.00057 [-0.00101, -0.00013]. **Decision unchanged.**

**Where the error sits, in the engine itself** (its own walk of 2018-2025, not G4; 48 races of 2024-2025, 14,834 answers, error 0.14348). Shares with races and horizons
equal; "mean error" and "wrong side" per answer. Shares and errors were measured by an outside check first and again here, same numbers.

| who stopped within the horizon | answers | share of all error | mean error | on the wrong side of 50 % |
|---|---|---|---|---|
| nobody | 8,601 | **39.4 %** | 0.098 | 1,080 (13 %) |
| only the front car | 1,947 | 25.6 % | **0.283** | 876 (45 %) |
| only the car behind | 1,618 | 6.6 % | 0.084 | 152 (9 %) |
| both, the front car not later | 1,707 | 17.4 % | 0.210 | 536 (31 %) |
| both, the one behind first | 961 | 11.0 % | 0.218 | 329 (34 %) |

Two different things: the **largest part** of the error comes from stretches in which nobody stops, because they are the most common; the **hardest single question** is the one in which
only the front car stops. The groups are known only afterwards, so this is a diagnosis. So is the trial in which the trees of this study were told the real
state (0.038 less error): no forecast can have that knowledge beforehand, and it is not a target.

## 2027-01-01 The old engine asked a race again after a cut (outside review)

**Found by the outside review, and right.** `scripts/old_engine.py` kept its state after a race was forecast and written, but without the forecasts. Cut off there, it
forecast that race again and wrote over the file. The earlier trial (10,961 equal rows) had shown equal values only, not that nothing was made twice.
Counted on real races: two cuts at Sakhir 2023, and Sakhir was asked three times and written three times. The new engine keeps the
forecasts with the models and did not have this fault.

**Now:** the forecasts are kept together with the models that made them, before anything is learned; after a cut they are read and the
learning goes on. Real races by the old code (first two of 2023, 2024, 2025, six cuts, measured again on the version with all of the below): each asked once, written once, 10,961 rows equal in every column.
Two races were learned from twice by the process, each time from the kept models of before, so their lesson counts once.

**A fresh agent's review of that change** found four more faults of medium weight; the middle two held for the new engine as well:

| finding | now |
|---|---|
| the old code writes a record straight to its place; a power cut can leave it empty or missing, and a missing one only moved the numbers | written beside, flushed, renamed, and so is the folder; the number of records must equal the number of races, in both engines |
| a cut run started again with another cache folder would have asked every race again | results are tied to what was kept by a random mark; without it the run is refused |
| two runs at once were possible | a lock on the cache folder, gone with the process |
| the test did not notice when the random stream was not restored | a test model draws from it in every step |

A change of code, data, libraries, year or choice between two starts is refused as well. The running rehearsal on 2025 uses the script as it was before: unless it is cut off inside
the old engine's part, no race is asked twice there.

Second round of the same reviewer: nothing of high or medium weight left. Of the low findings the missing tests (libraries, number of records), the count for the frozen season,
the write protection of the stamp and the ignored drafts were done afterwards. Left as they are: who deletes kept files by hand while the mark stays has those races asked
again; temporary folders can stay behind after a hard kill. Not tried: a real power cut, and a hard kill of this version of the script from outside (the trial
stops it from within).

## 2027-01-01 Own results folder, and what the engine gains over the old one

Found while joining the branches: the new code would have read two files of the old engine in `results/`, the drift alarms of 2025 for a pit call and, in an exam, the old choice
of mixture without the stacked forecast. New results now go to `results/stacked/`, a choice in the old form is refused, and the old files stay as they are.
`decide` with lap 0 or below is refused (a negative lap had counted from the end of the race); `page` and `report` without an exam say what to run.

Who is ahead, 48 races of 2024-2025, same questions and answers, engine's own walk (commit 2b79fb3, before the networks got their own seed): engine 0.1435, old engine
0.1519, difference -0.0084 [-0.0110, -0.0059], lower in 39 of 48 races; 2025 alone -0.0100 [-0.0136, -0.0064]. The old engine ran with
the settings it had chosen on 2025, which favours it there. The gain holds both more data (2018-2022) and other models.

Same 48 races, same questions, engine minus the other, paired by race, 10,000 draws, 95 % (the table in the README):

| other forecast | its error | engine minus it | engine lower in |
|---|---|---|---|
| simulation alone | 0.1577 | -0.0142 [-0.0180, -0.0106] | 44 of 48 |
| sequence network alone | 0.1557 | -0.0122 [-0.0151, -0.0094] | 45 |
| regression on tyres and gap | 0.1712 | -0.0277 [-0.0330, -0.0226] | 45 |
| the order stays | 0.2080 | -0.0645 [-0.0739, -0.0550] | 46 |

## 2027-01-01 Closed: what is done and what is not

The long runs were stopped and development ended. State:

| part | state |
|---|---|
| engine, pit call, page, register | work; a real call (Shanghai 2025, PIA, lap 12) was made on this branch twice with the same answer |
| who is ahead, 48 races of 2024-2025 | 0.1435, old engine 0.1519, -0.0084 [-0.0110, -0.0059]; seasons used for development |
| exam of 2025 | **stopped.** Forecasts of 2018-2025 learning on, and of 2025 without learning, were made; the steps after them had written nothing. No report |
| exam of 2026 | **not run**, no tag `exam-freeze`, no download of its results |
| three calls of 2026 read by hand, season comparison on 2026 | not done, they need that exam |
| reviews | the code up to 66c05b3 and the README: no high or medium finding open; the review before a freeze was not held |

**To go on:** the commands are in the README under "The exam". The stopped run was made with commit 274354b; its forecasts were deleted in the cleanup below. Newer code does not take them over and begins anew. Measured: the forecasts alone took 1 h 50 min; the whole exam of 2025 was guessed at another 6 to 9 hours.
Before 2026: freeze, have it reviewed, then run once.

`decide` on a machine that is busy: 20 min 30 s with all threads, 2 min 21 s with one thread for learning, 5.6 s when asked again. Same call, numbers equal to the 14th digit.

**Last check, on commit 7fe091f:** `pitwall verify` in a fresh clone with the processor-only install, no graphics card used: known answers 25, new season 12, small real exam and
legal calls 11, leakage 9, everything else 114, all 171 passed in 66 min 14 s (one thread for learning). The workflow in `.github` stops after 45 minutes; whether that
is enough on its machines was not tried. This entry and the line in the README came after the check.

## 2027-01-01 Cleanup after closing

Deleted: all working copies, experiment scripts, and the forecasts and caches of the experiments in `data/` (6.9 GB). The branches they came from are all contained in
this one; `fix/baseline-clock`, needed for the old engine in an exam, stays. So the numbers of the experiments above cannot be recomputed from saved forecasts any more, only by running
them again. Kept: `data/final/raw` (2018-2025; its files had been links into the experiment folders and are real copies now, 1,360 files checked one by one), `data/raw`,
the results of the old engine in `results/`, and `data/final/who-is-ahead-2024-2025.parquet`: every one of the 14,834 answers and six forecasts behind the first table of the README,
which gives its numbers again. `data/` is not part of the repository.
