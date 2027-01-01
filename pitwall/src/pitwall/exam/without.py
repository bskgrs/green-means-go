"""What is each part of the forecast worth to the pit call? One part off, same invented races.

The engine is told a noisy version of the truth and knows how noisy; the second simulator of
`known.py` knows the truth, drives the race and searches all plans.
"""

from collections.abc import Callable
from dataclasses import dataclass, replace
from functools import partial

import numpy as np

from pitwall.decide.orders import choose
from pitwall.exam import known
from pitwall.exam.score import interval
from pitwall.exam.walk import worker_pool
from pitwall.sim.plan import solve
from pitwall.sim.race import World

# What the tracker itself reports half way through a race, in seconds (wear: per lap of age).
LEVEL_ERROR, WEAR_ERROR, OFFSET_ERROR, EASE_ERROR = 0.35, 0.03, 0.3, 0.4
# Means over `known.random_case`.
USUAL_WEAR, USUAL_OFFSET = (0.305, 0.21, 0.115), (-0.6, 0.0, 0.45)


@dataclass(frozen=True)
class Belief:
    """Errors of the engine in one race: added to the truth wherever it looks."""

    level: np.ndarray
    wear: np.ndarray
    offset: np.ndarray
    ease: float
    sure: bool = False  # take the middle for the truth

    @classmethod
    def draw(cls, cars: int, rng: np.random.Generator) -> "Belief":
        rival = np.array([0.0] + [1.0] * (cars - 1))
        return cls(LEVEL_ERROR * rival * rng.standard_normal(cars),
                   WEAR_ERROR * rng.standard_normal(3),
                   OFFSET_ERROR * np.array([1.0, 0, 1]) * rng.standard_normal(3),
                   EASE_ERROR * rng.standard_normal())

    def seen(self, case: known.Case) -> known.Case:
        """The race as the engine takes it to be."""
        cars = len(case.gaps)
        return replace(case, level=tuple(np.array(case.level) + self.level[:cars]),
                       wear=tuple(np.maximum(np.array(case.wear) + self.wear, 0.0)),
                       offset=tuple(np.array(case.offset) + self.offset),
                       ease=max(case.ease + self.ease, 0.05))

    def worlds(self, case: known.Case, count: int, rng: np.random.Generator) -> World:
        """Possible truths around `case`, which is already as seen."""
        world = known.setup(case)[2](count)
        if self.sure:
            return world
        rival = np.arange(len(case.gaps)) > 0
        normal = rng.standard_normal
        passing = world.passing.copy()
        passing[:, 0] = passing[:, 2] * np.maximum(case.ease + EASE_ERROR * normal(count), 0.05)
        return replace(
            world, passing=passing,
            level=world.level + LEVEL_ERROR * rival * normal(world.level.shape),
            wear=np.maximum(world.wear + WEAR_ERROR * normal(world.wear.shape), 0.0),
            offset=world.offset + OFFSET_ERROR * np.array([1.0, 0, 1]) * normal((count, 3)))


def _same_pace(case: known.Case, belief: Belief) -> tuple[known.Case, Belief]:
    return replace(case, level=(0.0,) * len(case.level)), belief


def _usual_tyres(case: known.Case, belief: Belief) -> tuple[known.Case, Belief]:
    return replace(case, wear=USUAL_WEAR, offset=USUAL_OFFSET), belief


PARTS: dict[str, Callable[[known.Case, Belief], tuple[known.Case, Belief]]] = {
    "rivals' pace": _same_pace,
    "tyres of this race": _usual_tyres,
    "coming safety cars": lambda case, belief: (replace(case, chance=0.0), belief),
    "traffic": lambda case, belief: (known.alone(case), belief),
    "uncertainty": lambda case, belief: (case, replace(belief, sure=True))}


def race(seed: int) -> dict:
    """One race driven by the full engine and without each part: cost above the best race."""
    rng = np.random.default_rng([seed, 17])
    case = known.random_case(rng)
    while len(case.gaps) == 1:
        case = known.random_case(rng)
    belief, events = Belief.draw(len(case.gaps), rng), known.draw_events(case, rng)
    best = known.Arena(case, events).search()[0]
    calls: dict[str, list] = {}

    def policy(name: str, now: known.Case, lap: int) -> int | None:
        seen, mine = belief.seen(now), belief
        if name in PARTS:
            seen, mine = PARTS[name](seen, mine)
        tyres, grid, _ = known.setup(seen)
        luck = np.random.default_rng([seed, lap, 3])
        found = choose(tyres, solve(tyres, 1, max(seen.age)), grid, 0,
                       lambda n: mine.worlds(seen, n, luck), known.PLACE, seen.pit_open, lap)
        option = found[1].options[found[1].best] if found else None
        stop = option is not None and option.lap == 1
        calls.setdefault(name, []).append(option.compound if stop else None)
        return calls[name][-1]

    row = {"seed": seed}
    for name in ("full", *PARTS):
        row[name] = min(known.drive(case, events, partial(policy, name)) - best, known.ILLEGAL)
        row[f"{name}: parts on lap"] = next(
            (n for n, (a, b) in enumerate(zip(calls[name], calls["full"], strict=True), 1)
             if a != b), None)
    return row


def run(races: int, workers: int) -> dict:
    with worker_pool(workers) as pool:
        rows = list(pool.map(race, range(races), chunksize=4))
    full = np.array([r["full"] for r in rows])
    table = []
    for name in PARTS:
        worse = np.array([r[name] for r in rows]) - full
        parts = [r[f"{name}: parts on lap"] for r in rows]
        table.append({"off": name, "loss": float(full.mean() + worse.mean()),
                      "worse_by": interval(worse), "better": int((worse < -1e-9).sum()),
                      "worse": int((worse > 1e-9).sum()),
                      "races_parting": sum(p is not None for p in parts),
                      "parting_on_first_lap": parts.count(1)})
    return {"races": races, "full": float(full.mean()), "parts": table, "rows": rows}
