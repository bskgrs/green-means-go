# How forecasts and calls are compared

Written before any new model was scored. Changes are added at the end with a date and a reason;
nothing above is rewritten. It replaces `SELECTION.md` for the predictor rebuild.

## Data split

- **History before 2023**: training only, never scored for a choice.
- **2023-2025**: development. All three seasons have been seen, so their scores are optimistic.
- **2026**: final exam, run once after the tag `exam-freeze`. It is *partly seen* (see README).
  Results are given for all races and again without the races that were opened before.
- Everything runs in race order. A forecast for a race uses only earlier races and what was
  published before the moment of the question. Scalers, encoders, imputation, calibration and
  mixture weights are learned on earlier races only.
- **Inner and outer validation.** To score season Y, settings and variables are chosen on
  forecasts for the seasons before Y (inner), then used unchanged on Y (outer). Outer seasons:
  2024 and 2025, 48 races. The setup for 2026 is chosen by the same rule on 2024-2025.

## Moment of the question

30 seconds after the asked car (the car behind, for a pair) crosses the line. Both cars of a pair
are described at that one moment. A value counts as known only after its publication delay;
values that the archive corrects later are used as labels, not as inputs.

## Main measure

Pairs of neighbours 0-3 s apart, every 5 laps, who is ahead after 5, 10 and 15 laps: Brier
score. Mean over questions within race and horizon, then over horizons, then over races.

## Other targets

| target | asked when | measure |
|---|---|---|
| gap of the pair | as above | CRPS |
| lap time, conditional and any | every lap, 1/5/10/15 ahead | CRPS |
| next stop: lap, and within 5/10 laps | every 5 laps, every running car | RPS over laps, Brier |
| retirement before the flag | before the start and at 25/50/75 % | Brier |
| finishing position | before the start and at 25/50/75 % | RPS |
| win, podium, points | same | Brier |

Rivals: baseline-v1 where it answers the question, and for every target at least one strong
simple method (current order or grid with historical rates; logistic regression; historical
stint lengths). Same questions, same moment for all. Reported with every score: calibration,
coverage of 80 % intervals, number of questions left out and why.

## Choosing

1. A variable group or model is judged by the difference per race against the present best on the
   same questions, with a 95 % interval from 10,000 resamples of whole races.
2. baseline-v1 stays for a target unless a candidate's interval over the 48 outer races lies
   wholly on the better side. An interval that contains zero is no win.
3. Among candidates that pass, the lowest mean is taken; if the interval between two of them
   contains zero, the simpler one (fewer models, then fewer variable groups).
   *Deviation, 2027-01-01:* the rounds G, J and the finish used another rule, written in LOG.md before
   each score: lowest mean on earlier seasons, within 0.0001 the simpler. It is looser than this
   point. Where both rules differ (who is ahead: J7 by that one, J6 by this one) both are scored in
   the exam and the difference between them is not called a gain.
4. Variable groups: added one at a time, then removed one at a time from the full set, on the
   inner seasons. A group must beat groups of random numbers of the same size and structure
   (constant within a race, a team or a car where the real one is). At least three seeds.
5. Median error alone decides nothing: the proper score of the target does.
6. Missing values: never a reason to drop a question that baseline-v1 answers. Trees get them as
   missing; networks and linear models get the training median and a flag.
7. Stopping: at most three rounds of ideas per target. A round that does not improve the inner
   score with an interval below zero ends the work on that target.
8. Pit calls: a component enters the engine only if closing it makes calls worse in the
   independent test (full search, and a second simulator with other assumptions).

Many comparisons on 48 races find some false gains. The number of comparisons made is reported.

---

## Addendum, 2027-01-01: stopping rule, and the baseline without hindsight

Raised by an outside review of this file. **Seen when this was written:** the median-error
variable study, and the first lines of the who-is-ahead variable study (correction without new
variables, and the groups situation, weather, speed, pace, driver, team). No new model family had
been scored. The reasons below do not rest on those numbers.

**Rule 7 is withdrawn.** It carried over the limit of an earlier plan and would have closed a
target after one round without a gain, before the other model families had been tried. One
family failing says nothing about another. It is replaced by two separate parts.

**Part A: required comparisons.** All are run and reported whatever the results so far. None is
skipped because an earlier one failed, only when it cannot answer the target at all, with the
reason in the log.

1. Model families, for each target they can answer: trees, hierarchical, simulation, sequence
   network on the GPU, and mixtures of them; next to baseline-v1 and the simple methods.
2. Variable groups added and removed, interactions, random groups of the same structure, and at
   least three seeds for everything that uses random numbers.
3. The same data as baseline-v1 against the larger data, so model and data gains are separate.
4. Season change: carry over, forget in part, start from nothing, from the first race on.
5. The pit engine with each forecast component closed.

Each family gets the same allowance: at most 8 settings per target, listed in the log before
the first of them is scored, chosen on the inner seasons.

**Part B: optional tuning.** Starts for a target only when its part A is complete. At most 12
further settings per target in total, also listed before scoring and judged on the inner seasons.
It ends when they are used up, or earlier if the remaining ones are dropped unscored. The reason
for a fixed number: every extra comparison on the same few races raises the chance of a false
gain, however the earlier ones came out. The allowance is not raised after a result.

An open part A means the work on that target is not finished, and is reported as such.

**baseline-v1 has hindsight.** Its mixture settings were chosen on 2025, so its scores on 2023,
2024 and 2025 are all retrospective. Every table that covers these seasons also shows
**baseline-past**: the same models under the same written selection rule, with the settings for
season Y chosen on season Y-1 only. For 2023 there is nothing to choose on: the equal mixture.

- Outer validation compares like with like: a candidate whose settings come from the past
  against baseline-past.
- To replace the old engine (rule 2) the interval must lie on the better side against **both**.
- What baseline-past cannot undo: the structure of the single models was settled while looking at
  2023-2024, and errors were repaired after opening single races of 2025. The old engine keeps
  that advantage. The same holds for new models: the study of variable groups shows results for
  2024 and 2025, so the outer seasons are not untouched for the person choosing the ideas.

---

## Addendum, 2027-01-01: a departure from the data split, taken back before it had results

Raised by an outside review. **Seen when this was written:** no score of any combination C1-C8, of
the added practice and qualifying data, or of E1-E2 and N1-N3, for any season.

**The departure.** "Data split" keeps the seasons before 2023 for training. Three plans in LOG.md
(C1-C8, the added data, E and N models; commits 3fc7e0a, 5b74ea2, 36acf3d) let scores of 2019-2022
take part in choices. Those seasons hold final values, corrected after the race. LOG.md excused
this with the claim that the corrections help every model alike. **That claim was never tested and
is withdrawn.** Models lean on laps, gaps and tyres to different degrees, so corrected
values can favour one over another.

**Main analysis, as the data split says.** For outer season Y every choice uses races of 2023 to
Y-1 only: 2023 for 2024, 2023-2024 for 2025. The same holds for weights that combine models
(C4, C5, C8): they start equal at the first race of 2023 and learn from races after it. Seasons
before 2023 train single models, C6 among them, and nothing else. The setup for 2026 is
chosen on 2024-2025 as written above.

**Sensitivity analysis, kept apart.** The same with 2019 as the first season for choices and
weights. It is reported under that name, next to the main result. It decides nothing, and if the
two disagree the main one stands and the disagreement is reported.

The lists of settings, the ties and the outer seasons do not change.

### Addendum 2027-01-01: two tracks, one primary model for 2026

Written before the results of G, J, K, N and of the outcome targets are known.

- **Track 1, within the limits.** Who is ahead: C6, chosen among T1-T4 and C1-C8 (4 trees, 8
  mixtures). Its result stays in every report, whatever comes later.
- **Track 2, extra exploration.** Everything listed after that (E, N, F, G, J, and K beyond eight). Shown
  apart, with the number of settings tried and the difference to track 1.
- **One primary model and one primary measure for 2026**, written down with the tag `exam-freeze`, before any
  2026 forecast is made. Measure: Brier error of who is ahead, races and horizons equal, races of
  2026 not seen before. Model: the choice of track 2 by the written rule on 2023-2025, if its
  difference to C6 on 2024-2025 has a paired 95 % interval wholly below zero; otherwise C6. The same
  rule holds per target for the other targets, which are secondary.
- C6 alone, the old engine, each single model and the simple methods are forecast **in the same
  single run** and reported beside it. Whichever of them turns out best on 2026 does not become the
  result, and nothing is changed afterwards.
