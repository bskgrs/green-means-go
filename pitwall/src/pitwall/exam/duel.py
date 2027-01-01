"""D with rivals that stop, and answer: small races in which every legal plan can be driven.

The rules of racing are those of `known.Arena`. The engine knows pace and tyres, not what its rivals
plan; how they tend to stop it has learned from other races of this kind.
"""

import math
from dataclasses import dataclass, replace
from functools import partial

import numpy as np

from pitwall.data.race import DRY, GREEN
from pitwall.data.store import Rules
from pitwall.decide.orders import choose
from pitwall.exam import known
from pitwall.exam.score import interval
from pitwall.exam.walk import worker_pool
from pitwall.sim.parts import Stops
from pitwall.sim.plan import solve
from pitwall.sim.race import Grid, _Running

ANSWER_GAP = 2.5  # seconds: a car this close that stops is answered
FIXED, ANSWERS = "fixed", "answers"
REACTION = slice(-2, None)  # "pressed" and "answered" in the inputs of the stop model
NONE = -99


@dataclass(frozen=True)
class Duel:
    case: known.Case
    kind: str
    lap: tuple[int, ...]  # planned stop of every car; of car 0 it is not used
    compound: tuple[int, ...]


@dataclass(frozen=True)
class State:
    """Everybody at the start of a lap."""

    time: tuple[float, ...]
    tyre: tuple[int, ...]
    age: tuple[int, ...]
    used: tuple[int, ...]
    stops: tuple[int, ...]
    last: tuple[int, ...]  # lap at whose end the car last stopped


class Track(known.Arena):
    """`known.Arena` in which rivals stop too."""

    def __init__(self, duel: Duel) -> None:
        self.duel, self.case = duel, duel.case
        self.events = [GREEN] * duel.case.laps

    def begin(self) -> State:
        case, cars = self.case, len(self.case.gaps)
        return State(case.gaps, case.tyre, case.age, case.used, (0,) * cars, (NONE,) * cars)

    def rival_stops(self, state: State, car: int, lap: int) -> bool:
        if state.stops[car]:
            return False
        if lap == self.duel.lap[car]:
            return True
        if self.duel.kind != ANSWERS or state.last[0] != lap - 1:
            return False
        before = state.time[0] - self.case.loss[GREEN]  # where car 0 would be without its stop
        return lap < self.case.laps and abs(state.time[car] - before) < ANSWER_GAP

    def step(self, state: State, lap: int, box: int | None) -> State | None:
        """One lap for everybody; car 0 stops at its end for tyre `box`. None if illegal."""
        if box is not None and lap == self.case.laps:
            return None
        boxes = [box] + [self.duel.compound[car] if self.rival_stops(state, car, lap) else None
                         for car in range(1, len(state.time))]
        time = self._drive(state, GREEN)
        new = [list(part) for part in (state.tyre, state.age, state.used, state.stops, state.last)]
        tyre, age, used, stops, last = new
        for car, fresh in enumerate(boxes):
            age[car] += 1
            if fresh is not None:
                time[car] += self.case.loss[GREEN]
                tyre[car], age[car], last[car] = fresh, 0, lap
                used[car] |= 1 << fresh
                stops[car] += 1
        return State(tuple(time), *(tuple(part) for part in new))

    def total(self, state: State) -> float:
        if state.used[0].bit_count() < self.case.rules.min_dry_compounds:
            return math.inf
        return state.time[0] + known.PLACE * (1 + sum(t < state.time[0] for t in state.time[1:]))

    def best(self) -> float:
        """Cost of the best of all legal plans of car 0, however many stops."""
        found, waiting = math.inf, [(self.begin(), 1)]
        while waiting:
            state, lap = waiting.pop()
            if lap > self.case.laps:
                found = min(found, self.total(state))
                continue
            after = (self.step(state, lap, box) for box in (None, *range(DRY)))
            waiting += [(s, lap + 1) for s in after if s is not None]
        return found


def draw(seed: int, kind: str) -> Duel:
    rng = np.random.default_rng([seed, 23])
    cars, laps = int(rng.integers(2, 5)), int(rng.integers(6, 9))
    case = known.random_case(rng)
    gaps = np.concatenate([[0.0], rng.uniform(-6, 6, cars - 1)])
    tyre = rng.integers(0, DRY, cars)
    case = replace(
        case, name=kind, laps=laps, chance=0.0, rules=Rules(2), gaps=tuple(
            float(g) for g in gaps - gaps.min()),
        level=(0.0, *map(float, rng.uniform(-0.5, 1.0, cars - 1))), tyre=tuple(map(int, tyre)),
        age=tuple(map(int, rng.integers(2, 12, cars))), used=tuple(1 << int(t) for t in tyre))
    return Duel(case, kind, tuple(map(int, rng.integers(1, laps, cars))),
                tuple(int(t) for t in (tyre + rng.integers(1, DRY, cars)) % DRY))


def seen(track: Track, state: State, lap: int) -> tuple[known.Case, Grid]:
    """What the engine is told at the start of `lap`; its own lap count starts at 1."""
    base, case = min(state.time), track.case
    now = replace(case, laps=case.laps - lap + 1, gaps=tuple(t - base for t in state.time),
                  tyre=state.tyre, age=state.age, used=state.used)
    just = np.array(state.last) == lap - 1
    _, grid, _ = known.setup(now)
    last = np.array(state.last)
    return now, replace(grid, stops=np.array(state.stops),
                        before=np.where(last == NONE, NONE, last - lap + 1),
                        lost=np.where(just, case.loss[GREEN], 0.0))


def examples(seed: int) -> tuple[np.ndarray, np.ndarray]:
    """What rivals faced on every lap of one race and whether they stopped; car 0 stops anywhere."""
    rng = np.random.default_rng([seed, 29])
    track = Track(draw(seed, (FIXED, ANSWERS)[seed % 2]))
    mine, fresh = int(rng.integers(1, track.case.laps)), int(rng.integers(0, DRY))
    state, xs, ys = track.begin(), [], []
    for lap in range(1, track.case.laps):
        now, grid = seen(track, state, lap)
        tyres, _, sample = known.setup(now)
        plan = solve(tyres, 1, max(now.age))
        race = _Running(grid, sample(1), plan, rng, (), 1)
        where = plan.state(1, GREEN, race.used, race.stops, race.compound, race.age)
        gain = plan.stay[where] - plan.pit[where].min(-1)
        x = race._pressure(gain, 1, np.full(race.shape, GREEN))[0]
        for car in range(1, len(state.time)):
            if not state.stops[car]:
                xs.append(x[car])
                ys.append(track.rival_stops(state, car, lap))
        state = track.step(state, lap, fresh if lap == mine else None)
    return np.array(xs), np.array(ys, dtype=float)


def habits(races: list[tuple[np.ndarray, np.ndarray]], reaction: bool) -> np.ndarray:
    """Weights of the engine's own stop model, learned from all those races alike.

    As one big race: the model lets old races fade, and these have few laps each.
    """
    x, y = (np.concatenate(part) for part in zip(*races, strict=True))
    if not reaction:
        x[:, REACTION] = 0.0
    stops = Stops()
    stops.add(x, y)
    stops.refit()
    weights = stops.choice.weights.copy()
    if not reaction:
        weights[REACTION] = 0.0
    return weights


def _ask(track: Track, state: State, lap: int, weights: np.ndarray, seed: int) -> int | None:
    """The engine's call at the start of `lap`: the tyre to stop for at its end, or None."""
    now, grid = seen(track, state, lap)
    tyres, _, sample = known.setup(now)
    found = choose(tyres, solve(tyres, 1, max(now.age)), grid, 0,
                   lambda n: replace(sample(n), stop_weights=weights), known.PLACE, True,
                   seed + lap)
    option = found[1].options[found[1].best]
    return option.compound if option.lap == 1 else None


def race(engines: dict[str, np.ndarray], job: tuple[int, str]) -> dict:
    """One race driven by every engine: cost above the best plan, and where the calls part."""
    seed, kind = job
    track = Track(draw(seed, kind))
    best, row, calls = track.best(), {"seed": seed, "kind": kind}, {}
    for name, weights in engines.items():
        state, calls[name] = track.begin(), []
        for lap in range(1, track.case.laps + 1):
            box = _ask(track, state, lap, weights, seed) if lap < track.case.laps else None
            calls[name].append(box)
            state = track.step(state, lap, box)
        row[name] = min(track.total(state) - best, known.ILLEGAL)
        full = next(iter(calls.values()))
        row[f"{name}: parts on lap"] = next(
            (n for n, (a, b) in enumerate(zip(calls[name], full, strict=True), 1) if a != b), None)
    return row


def run(races: int, workers: int, lessons: int = 400, first: int = 0) -> dict:
    """Races of both kinds from seed `first` on; the lessons use none of these seeds."""
    with worker_pool(workers) as pool:
        taught = list(pool.map(examples, range(10 ** 6, 10 ** 6 + lessons), chunksize=8))
        engines = {"full": habits(taught, True), "reaction off": habits(taught, False),
                   "rivals' stops off": known.NEVER}
        jobs = [(seed, kind) for kind in (FIXED, ANSWERS)
                for seed in range(first, first + races)]
        rows = list(pool.map(partial(race, engines), jobs, chunksize=4))
    table = []
    for kind in (FIXED, ANSWERS):
        mine = [r for r in rows if r["kind"] == kind]
        full = np.array([r["full"] for r in mine])
        for name in engines:
            worse = np.array([r[name] for r in mine]) - full
            parts = [r[f"{name}: parts on lap"] for r in mine]
            table.append({"rivals": kind, "engine": name, "loss": float(full.mean() + worse.mean()),
                          "worse_by": interval(worse), "races_parting": sum(p is not None
                                                                            for p in parts),
                          "parting_on_first_lap": parts.count(1),
                          "worse": int((worse > 1e-9).sum()), "better": int((worse < -1e-9).sum())})
    return {"races": races, "table": table, "rows": rows,
            "habits": {name: w.tolist() for name, w in engines.items()}}
