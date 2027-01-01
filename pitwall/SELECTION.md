# How 2025 is used to choose

Written and committed before the engine was run on 2025, and changed once since, still before
that run (see the end). 2025 has one use: choosing the forecast
and stopping. Its numbers are optimistic because the choice is made on it, and the season was
already looked at in an earlier review of another code base (same-order share on 24 races).

**Fixed already (from 2023-2024):** the structure and settings of every single model, the
simulation, the decision rule (two rounds of 48 and 256 worlds, cost = time + places valued at
the usual gap between finishers), the mixture's memory 0.85 and floor 0.03. None of these is
changed after 2025 has been seen, except to repair a bug, which is then reported.

**Candidates:** the 16 in `src/pitwall/exam/select.py`, simplest first: structure only, network
only, equal mixture without and with the network, and 12 adaptive mixtures (with or without the
network; learning rate 1, 2, 4; share of the evidence kept at a new season 1 or 0.3).

**Number of tries:** one walk through 2023-2025. The 16 candidates are scored on it once.

**Criterion:** for each target (lap time conditional, lap time all, who is ahead, gap) the mean
over races of the race's mean loss (CRPS; Brier for who is ahead) at each horizon, divided by
the best simple rival at that horizon, averaged over horizons, then over the four targets.
Lowest wins.

**Tie rule:** candidates within 0.005 of the best are equal; the first in the list wins.

**Falling back:** if the winner's mean loss on a target is not below that of the best simple
rival, the engine uses that rival for the target.

**Rehearsal on 2024 (development data):** the rule picks "adaptive all, rate 2, keep 1", 0.871
of the best rival's loss, also the best score.

**Ablation on 2025, after the choice, changes nothing:** mixture without the network, without
the structural models, without the simple rivals; simulation without rival stops, without
future safety cars, without traffic; calls that ignore the other cars.

**The last lap as driven** is shown in the report but is neither a member of a mixture nor a
rival in the criterion: it is always worse than the last clean lap.

**2026:** the chosen forecast is trained on 2023-2025 and run once after the tag `exam-freeze`.

## Changes before the run

- Forecasts and calls are made 30 seconds after the car crosses the line, not at the line: stops
  of cars nearby reach the feed only then. Some are still missing at 30 seconds (2023: 14.6 % of
  stops, 2024: 10.2 %, 2025: 5.5 %).
- A pit visit counts as a tyre change only when no penalty was owed, the safety car did not lead
  the field through the pit lane, and the tyre's age did not simply run on.
- Team pace was added to the structural models, on 2023-2024 evidence.
- These came out of three independent code reviews. To find the errors, single races of 2025
  (Miami, Spa, Monaco, Melbourne, Las Vegas, Montreal, Mexico City, Shanghai and others) were
  opened. No forecast was scored on them.
