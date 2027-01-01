"""Where every car finishes, whether it finishes at all, and when it stops next.

A model is used only where it beat the simple one on past races (docs/LOG.md):

- before the start, and for podium and retirement: a regression on the order, the gap to the
  leader and the pace, one per place limit and quarter of the race;
- place in the race: the simulation of the rest of the race;
- win and a place in the points in the race, and the next stop: gradient-boosted trees over all
  variables and what the simulation says.

Everything is learned again from all earlier races when it is first asked after a race.
"""

from dataclasses import dataclass, field

import numpy as np
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.linear_model import LogisticRegression
from threadpoolctl import threadpool_limits

from pitwall.data.race import DECISION_DELAY, RED, View
from pitwall.data.store import Weekend
from pitwall.features import CAR, Describer, car_names, race_names
from pitwall.forecast import Forecast
from pitwall.models.form import Form
from pitwall.sim.engine import Racing
from pitwall.sim.race import NO_STOP, to_the_flag

PLACE, RETIRED, NEXT_STOP = "place", "retired", "next_stop"
PLACES, STOP_LAPS = 24, 15  # limits of the place, laps looked ahead for a stop
WIN, PODIUM, POINTS = 1, 3, 10
BY_TREES = (WIN, POINTS)  # in the race
EVERY = 5  # laps between questions about the next stop
QUARTERS = (0.25, 0.5, 0.75)  # of the race: moments at which the finish is asked about
WORLDS = 300
UNKNOWN_AT_THE_START = ("tyre", "gaps", "plan", "penalty", "speed")
SEEDS, THREADS = (0, 1, 2), 4
SAMPLED = 0.12  # share of (question, laps ahead) pairs the stop trees are shown
TREES = {"max_depth": 3, "learning_rate": 0.04, "l2_regularization": 20, "max_features": 0.3,
         "early_stopping": False}
FEWEST_RACES = 2

_AT = {name: i for i, name in enumerate([*car_names(), *race_names()])}


@dataclass
class Sheet:
    """Questions about one race as they could be asked: nothing in here knows an answer.

    On the grid every car of the published grid is asked about, also one that will not start.
    """

    asked: np.ndarray  # [question, (lap, row, car number)]; lap 0 is the grid
    done: np.ndarray  # [question] laps the car has done
    main: np.ndarray  # [question] asked about the finish too, not only about the next stop
    rows: np.ndarray  # [question, variable]
    now: np.ndarray  # [question] order of the running cars, 1 leads
    cars: np.ndarray  # [question] cars entered in the race
    quarter: np.ndarray  # [question] 0 before the start, then the nearest quarter of the race
    sim_place: np.ndarray  # [question, limit] share of worlds within it; nan before the start
    sim_stop: np.ndarray  # [question, laps] share of worlds that have stopped


@dataclass
class Answers:
    """nan where there is none: a car that never started."""

    place: np.ndarray
    retired: np.ndarray
    next_stop: np.ndarray  # laps until the next tyre change, NO_STOP if there is none


def laps_asked(laps: int, upto: int) -> dict[int, bool]:
    """Lap -> whether the finish is asked about. `upto` is the last lap anybody has done."""
    main = {0, *(round(laps * q) for q in QUARTERS)}
    return {lap: lap in main for lap in sorted(main | set(range(EVERY, laps - 1, EVERY)))
            if lap == 0 or lap < upto}


def describe(weekend: Weekend, racing: Racing, form: Form, laps: dict[int, bool]) -> Sheet:
    """Everything about the given laps. A lap is asked 30 s after its leader, if it is known."""
    race = weekend.race
    describer, rng = Describer(weekend, racing, form), np.random.default_rng(
        [race.meta.session_key, 1])
    parts = []
    for lap, main in laps.items():
        if lap and not np.isfinite(race.full.cross[:, lap]).any():
            continue  # the archive has no record of this lap
        time = np.nanmin(race.full.cross[:, lap]) + DECISION_DELAY if lap else 0.0
        parts.append(_moment(describer, race.at(time), lap, main, rng))
    return Sheet(*(np.concatenate(part) for part in zip(*parts, strict=True)))


def at_moment(describer: Describer, view: View, rng: np.random.Generator) -> Sheet:
    """All running cars at any moment of the race."""
    return Sheet(*_moment(describer, view, int(view.done.max()), False, rng))


def _moment(describer: Describer, view: View, lap: int, main: bool,
            rng: np.random.Generator) -> tuple[np.ndarray, ...]:
    weekend, race, racing = describer.weekend, describer.race, describer.racing
    known = describer.at(view)
    cars = np.flatnonzero(view.running if lap else np.isfinite(race.grid))
    rows = np.column_stack([known.cars[cars], np.tile(known.race, (len(cars), 1))])
    place, stop = (np.full((len(cars), size), np.nan) for size in (PLACES, STOP_LAPS))
    if lap:
        world = racing.world(weekend, known.state, cars, WORLDS, rng)
        grid = racing.grid(weekend, view, cars, known.plan)
        finish, next_stop = to_the_flag(grid, world, known.plan, rng)
        order = finish.argsort(1).argsort(1) + 1
        place = np.stack([(order <= n).mean(0) for n in range(1, PLACES + 1)], 1)
        ahead = next_stop - view.done[cars]
        stop = np.stack([(ahead <= n).mean(0) for n in range(1, STOP_LAPS + 1)], 1)
    else:
        rows[:, [_AT[name] for group in UNKNOWN_AT_THE_START for name in CAR[group]]] = np.nan
    now = rows[:, _AT["position" if lap else "grid"]].argsort(kind="stable").argsort() + 1
    size = len(cars)
    quarter = np.clip(round(4 * lap / race.meta.laps), 1, 3) if lap else 0
    return (np.column_stack([np.full(size, lap), cars, race.numbers[cars]]), view.done[cars],
            np.full(size, main), rows, now, np.full(size, len(race.numbers)),
            np.full(size, quarter), place, stop)


def answers(weekend: Weekend, sheet: Sheet, result: dict[int, tuple[int, bool]]) -> Answers:
    """`result` is the official one: car number -> (place, whether it started)."""
    full = weekend.race.full
    started = {number for number, (_, began) in result.items() if began}
    order = {number: n for n, number in enumerate(
        sorted(started, key=lambda number: result[number][0]), 1)}
    _, row, number = sheet.asked.T
    place = np.array([order.get(int(n), np.nan) for n in number], dtype=float)
    out = (full.retired | (full.done == 0))[row].astype(float)
    return Answers(place, np.where(np.isfinite(place), out, np.nan),
                   np.array([_next_stop(full, r, done) for r, done in
                             zip(row, sheet.done, strict=True)]))


def _next_stop(full, row: int, done: int) -> int:
    """Changes under a red flag are free and are no stop. `changed` marks the first lap after."""
    laps = np.flatnonzero(full.changed[row])
    laps = laps[laps > done + 1] - 1
    laps = laps[full.lap_status[row, laps] != RED]
    return int(laps[0]) - done if len(laps) else NO_STOP


@dataclass
class Finish:
    past: list[tuple[Sheet, Answers]] = field(default_factory=list)
    fitted: dict | None = None

    def learn(self, sheet: Sheet, truth: Answers) -> None:
        self.past.append((sheet, truth))
        self.fitted = None

    def ahead(self, sheet: Sheet) -> dict[str, Forecast]:
        """What the engine says, and the simple forecasts it is measured against.

        PLACE is the chance to finish within each place, [question, limit], RETIRED [question],
        NEXT_STOP the chance to have stopped within each number of laps, [question, laps].
        """
        racing = sheet.quarter > 0
        simulated = {PLACE: np.where(racing[:, None], sheet.sim_place, _by_order(sheet)),
                     RETIRED: np.full(len(racing), 0.1),
                     NEXT_STOP: np.nan_to_num(sheet.sim_stop)}
        if len(self.past) < FEWEST_RACES:
            return dict.fromkeys(("engine", "regression", "simulation"), simulated)
        if self.fitted is None:
            self.fitted = self._fit()
        simple = self._simple(sheet)
        place = np.where(racing[:, None], sheet.sim_place, simple[PLACE])
        fixed = {limit: simple[PLACE][:, limit - 1].copy() for limit in (WIN, PODIUM, POINTS)}
        stop = simulated[NEXT_STOP].copy()
        if racing.any():
            with threadpool_limits(THREADS, "openmp"):
                x = _all_inputs(sheet)[racing]
                for limit in BY_TREES:
                    fixed[limit][racing] = _chance(self.fitted["within"][limit], x)
                stop[racing] = self._stops(x)
        return {"engine": {PLACE: _around(place, fixed), RETIRED: simple[RETIRED], NEXT_STOP: stop},
                "regression": simple, "simulation": simulated}

    def _stops(self, x: np.ndarray) -> np.ndarray:
        laps = np.arange(1, STOP_LAPS + 1)
        pairs = np.column_stack([np.repeat(x, STOP_LAPS, 0), np.tile(laps, len(x))])
        return _chance(self.fitted["stop"], pairs).reshape(-1, STOP_LAPS)

    def _simple(self, sheet: Sheet) -> Forecast:
        x = _simple_inputs(sheet)
        place = _by_order(sheet)
        learned = self.fitted["place"]  # a larger field than ever before keeps the rest
        place[:, :len(learned)] = np.column_stack([said(x) for said in learned])
        known = sheet.rows[:, [_AT[f"stop_{n}"] for n in (1, 3, 5, 10, 15)]]
        known = np.column_stack([np.zeros(len(x)), np.nan_to_num(known)])
        stop = np.array([np.interp(np.arange(1, STOP_LAPS + 1), [0, 1, 3, 5, 10, 15], row)
                         for row in np.maximum.accumulate(known, 1)])
        place = np.where(_certain(sheet), 1.0, np.maximum.accumulate(place, 1))
        return {PLACE: place, RETIRED: self.fitted["retired"](x),
                NEXT_STOP: stop}

    def _fit(self) -> dict:
        main = [s.main & np.isfinite(a.place) for s, a in self.past]
        weight = _race_weights(main)
        place, retired = (_picked([getattr(a, name) for _, a in self.past], main)
                          for name in ("place", "retired"))
        x = _picked([_simple_inputs(s) for s, _ in self.past], main)
        fitted = {"place": [_regression(x, place <= n, weight)
                            for n in range(1, max(s.cars.max() for s, _ in self.past))],
                  "retired": _regression(x, retired > 0, weight)}
        x = [_all_inputs(s) for s, _ in self.past]
        late = [m & (s.quarter > 0) for m, (s, _) in zip(main, self.past, strict=True)]
        every = [s.quarter > 0 for s, _ in self.past]
        with threadpool_limits(THREADS, "openmp"):
            fitted["within"] = {limit: _trees(
                _picked(x, late), _picked([a.place for _, a in self.past], late) <= limit,
                _race_weights(late), max_iter=200, min_samples_leaf=60) for limit in BY_TREES}
            rows, stop = _picked(x, every), _picked([a.next_stop for _, a in self.past], every)
            laps = np.arange(1, STOP_LAPS + 1)
            shown = np.random.default_rng(len(self.past)).random((len(rows), STOP_LAPS)) < SAMPLED
            row, lap = np.nonzero(shown)
            rising = [0] * rows.shape[1] + [1]
            fitted["stop"] = _trees(
                np.column_stack([rows[row], laps[lap]]), stop[row] <= laps[lap],
                _race_weights(every)[row], max_iter=300, min_samples_leaf=400,
                monotonic_cst=rising)
        return fitted


def _by_order(sheet: Sheet) -> np.ndarray:
    """Before anything is learned: the order stays, with some doubt."""
    limits = np.arange(1, PLACES + 1) + 0.5
    chance = 1 / (1 + np.exp(-(limits - sheet.now[:, None]) / (sheet.cars[:, None] / 8)))
    return np.where(_certain(sheet), 1.0, chance)


def _certain(sheet: Sheet) -> np.ndarray:
    """[question, limit] No car can finish behind the last place."""
    return np.arange(1, PLACES + 1) >= sheet.cars[:, None]


def _simple_inputs(sheet: Sheet) -> np.ndarray:
    """Few numbers, with coefficients of their own in every quarter of the race."""
    gap, level, must, tyre = (np.nan_to_num(sheet.rows[:, _AT[name]]) for name in
                              ("gap_leader", "level", "must_stop", "tyre_now"))
    base = np.column_stack([sheet.now / 10, np.log1p(np.maximum(gap, 0)), level, must, tyre,
                            sheet.now <= 1, sheet.now <= 3]).astype(float)
    here = [sheet.quarter == q for q in range(4)]
    return np.column_stack([base * h[:, None] for h in here] + here[1:])


def _all_inputs(sheet: Sheet) -> np.ndarray:
    share = sheet.sim_place
    return np.column_stack([sheet.rows, share[:, [WIN - 1, PODIUM - 1, POINTS - 1]],
                            PLACES - share.sum(1), sheet.sim_stop[:, [0, 2, 4, 9, 14]]])


def _picked(parts: list[np.ndarray], keep: list[np.ndarray]) -> np.ndarray:
    return np.concatenate([part[k] for part, k in zip(parts, keep, strict=True)])


def _race_weights(keep: list[np.ndarray]) -> np.ndarray:
    """Every race has the same say; mean one."""
    weight = np.concatenate([np.full(k.sum(), 1 / max(k.sum(), 1)) for k in keep])
    return weight / weight.mean()


def _regression(x: np.ndarray, y: np.ndarray, weight: np.ndarray):
    if y.all() or not y.any():
        return _Always(float(np.clip(y[0], 0.002, 0.998)))
    centre, spread = x.mean(0), x.std(0) + 1e-6
    model = LogisticRegression(alpha=1 / 0.3, max_iter=3000).fit((x - centre) / spread, y,
                                                         sample_weight=weight)
    return _Scaled(model, centre, spread)


@dataclass
class _Always:
    chance: float

    def __call__(self, x: np.ndarray) -> np.ndarray:
        return np.full(len(x), self.chance)


@dataclass
class _Scaled:
    model: LogisticRegression
    centre: np.ndarray
    spread: np.ndarray

    def __call__(self, x: np.ndarray) -> np.ndarray:
        return self.model.predict_proba((x - self.centre) / self.spread)[:, 1]


def _trees(x: np.ndarray, y: np.ndarray, weight: np.ndarray, **size) -> list:
    if y.all() or not y.any():
        return [_Always(float(np.clip(y[0], 0.002, 0.998)))]
    return [HistGradientBoostingClassifier(random_state=seed, **TREES, **size).fit(
        x, y, sample_weight=weight) for seed in SEEDS]


def _chance(models: list, x: np.ndarray) -> np.ndarray:
    return np.mean([m(x) if isinstance(m, _Always) else m.predict_proba(x)[:, 1]
                    for m in models], axis=0)


def _around(place: np.ndarray, fixed: dict[int, np.ndarray]) -> np.ndarray:
    """Chances by limit that never fall. Those of the `fixed` limits stay; the others give way.
    Where two fixed ones contradict each other the larger limit is raised to the smaller one's."""
    found, low = place.copy(), np.zeros(len(place))
    edges = sorted(fixed)
    for begin, end in zip([0, *edges], [*edges, PLACES + 1], strict=True):
        high = np.maximum(fixed[end], low) if end in fixed else np.ones(len(place))
        found[:, begin:end - 1] = np.clip(found[:, begin:end - 1], low[:, None], high[:, None])
        if end in fixed:
            found[:, end - 1] = low = high
    return np.maximum.accumulate(found, 1)
