"""Do calls get better when simulated worlds are weighted by a forecast? Invented races.

The engine is unsure how quick its rivals are and how hard passing is; the second simulator of
`known.py` knows, drives the race and searches all plans. A forecast comes from one more noisy
look at the rivals. The same races are driven with and without it, under the same luck.
"""

from dataclasses import dataclass, replace
from functools import partial

import numpy as np

from pitwall.data.race import GREEN
from pitwall.decide.believe import Belief
from pitwall.decide.orders import NO_STOP, choose
from pitwall.exam import known
from pitwall.exam.score import interval
from pitwall.exam.walk import worker_pool
from pitwall.forecast import PAIR_HORIZONS
from pitwall.sim.plan import solve
from pitwall.sim.race import World, simulate

PACE_ERROR, EASE_ERROR = 0.5, 0.4  # seconds: what the engine does not know
WRONG = 1.0  # seconds a lap by which the misleading look is off
NEAR = 3.0  # seconds: neighbours the forecast speaks about
WORLDS = 1000  # behind each forecast
WANTED = 0.07  # part of the Brier score the forecast takes off the simulator's, as on real races
LOOKS = (3.0, 2.0, 1.4, 1.0, 0.7, 0.5, 0.35, 0.25, 0.15, 0.08)  # noise tried for the extra look
KINDS = ("honest", "same", "wrong")


@dataclass(frozen=True)
class Known:
    """What the engine believes about one race: means and spreads, car 0 first."""

    level: np.ndarray
    spread: np.ndarray
    ease: float

    def look(self, seen: np.ndarray, noise: float) -> "Known":
        """After one more look at the rivals' pace."""
        trust = self.spread ** 2 / (self.spread ** 2 + noise ** 2)
        return replace(self, level=self.level + trust * (seen - self.level),
                       spread=self.spread * np.sqrt(1 - trust))

    def worlds(self, case: known.Case, count: int, rng: np.random.Generator) -> World:
        world = known.setup(case)[2](count)
        ease = np.maximum(self.ease + EASE_ERROR * rng.standard_normal(count), 0.05)
        passing = world.passing.copy()
        passing[:, 0] = passing[:, 2] * ease
        level = self.level + self.spread * rng.standard_normal((count, len(self.level)))
        return replace(world, level=level, passing=passing)


def draw(seed: int) -> tuple[known.Case, list[int], Known, np.ndarray]:
    """A race with at least one rival, what the engine believes, and the luck of the looks."""
    rng = np.random.default_rng([seed, 11])
    case = known.random_case(rng)
    while len(case.gaps) == 1:
        case = known.random_case(rng)
    rivals = np.array([0.0] + [1.0] * (len(case.gaps) - 1))
    level = np.array(case.level) + rivals * PACE_ERROR * rng.standard_normal(len(rivals))
    ease = case.ease + EASE_ERROR * rng.standard_normal()
    events = known.draw_events(case, rng)
    belief = Known(level, rivals * PACE_ERROR, ease)
    return case, events, belief, rng.standard_normal((2, len(level)))


def neighbours(case: known.Case) -> list[tuple[int, int]]:
    """(front, behind) for the cars right before and after car 0, if they are close."""
    gap = np.array(case.gaps) - case.gaps[0]
    found = []
    ahead, after = np.flatnonzero(gap < 0), np.flatnonzero(gap > 0)
    if len(ahead) and -gap[ahead].max() <= NEAR:
        found.append((int(ahead[gap[ahead].argmax()]), 0))
    if len(after) and gap[after].min() <= NEAR:
        found.append((0, int(after[gap[after].argmin()])))
    return found


def shares(case: known.Case, belief: Known, rng: np.random.Generator,
           count: int = WORLDS) -> list[Belief]:
    """What this knowledge says about the neighbours when nobody gets an order."""
    pairs = neighbours(case)
    if not pairs or case.laps < PAIR_HORIZONS[0]:
        return []
    tyres, grid, _ = known.setup(case)
    plan = solve(tyres, 1, max(case.age))
    cross = simulate(grid, belief.worlds(case, count, rng), plan, case.laps, rng)
    found = []
    for front, behind in pairs:
        chance = [(cross[:, front, h] < cross[:, behind, h]).mean() if h <= case.laps else np.nan
                  for h in PAIR_HORIZONS]
        found.append(Belief(front, behind, 0, np.array(chance)))
    return found


def skill(noise: float, races: int, first: int) -> tuple[float, float]:
    """Brier score of the simulator's share and of the honest forecast, same questions."""
    own, honest = [], []
    for seed in range(first, first + races):
        case, _, belief, luck = draw(seed)
        truth = Known(np.array(case.level), np.zeros(len(case.level)), case.ease)
        better = belief.look(np.array(case.level) + noise * luck[0], noise)
        said = [shares(case, b, np.random.default_rng([seed, n])) for n, b in
                enumerate((belief, better))]
        world = truth.worlds(case, 1, np.random.default_rng([seed, 2]))
        world.passing[:, 0] = world.passing[:, 2] * case.ease
        tyres, grid, _ = known.setup(case)
        cross = simulate(grid, world, solve(tyres, 1, max(case.age)), case.laps,
                         np.random.default_rng([seed, 3]))[0]
        for a, b in zip(*said, strict=True):
            for n, h in enumerate(PAIR_HORIZONS):
                if h <= case.laps:
                    happened = cross[a.front, h] < cross[a.behind, h]
                    own.append((a.chance[n] - happened) ** 2)
                    honest.append((b.chance[n] - happened) ** 2)
    return float(np.mean(own)), float(np.mean(honest))


def noise_for(wanted: float = WANTED, races: int = 600, first: int = 10 ** 6) -> float:
    """Noise of the extra look that makes the forecast as much better as on real races."""
    gains = []
    for noise in LOOKS:
        own, honest = skill(noise, races, first)
        gains.append(1 - honest / own)
        print(f"extra look with an error of {noise} s: Brier {own:.4f} to {honest:.4f}", flush=True)
    steady = np.maximum.accumulate(gains)
    if not steady[0] <= wanted <= steady[-1]:
        raise ValueError(f"No noise gives a gain of {wanted}: {steady[0]:.3f} to {steady[-1]:.3f}")
    return float(np.interp(wanted, steady, LOOKS))


def race(seed: int, noise: float) -> dict:
    """One race driven without a forecast and with each kind of it."""
    case, events, belief, luck = draw(seed)
    best = known.Arena(case, events).search()[0]
    truth = np.array(case.level)
    side = np.where(luck[1] > 0, WRONG, -WRONG)
    looks = {"honest": belief.look(truth + noise * luck[0], noise), "same": belief,
             "wrong": belief.look(truth + side + noise * luck[0], noise)}
    calls: dict[str, dict[int, tuple]] = {}

    def policy(name: str):
        def ask(now: known.Case, lap: int) -> int | None:
            tyres, grid, _ = known.setup(now)
            plan = solve(tyres, 1, max(now.age))
            rng = np.random.default_rng([seed, lap, 5])
            beliefs = [] if name == "off" else shares(now, looks[name],
                                                      np.random.default_rng([seed, lap, 6]))
            found = choose(tyres, plan, grid, 0, lambda n: belief.worlds(now, n, rng),
                           known.PLACE, now.pit_open, lap, beliefs)
            option = None if found is None else found[1].options[found[1].best]
            stop = option is not None and option.lap == 1 and option.lap != NO_STOP
            calls.setdefault(name, {})[lap] = option.compound if stop else None
            return calls[name][lap]
        return ask

    row = {"seed": seed, "laps": case.laps, "neutral": any(e != GREEN for e in events)}
    for name in ("off", *KINDS):
        cost = known.drive(case, events, policy(name))
        row[name] = min(cost - best, known.ILLEGAL)
        # Calls are compared only while the two races are still the same one.
        if name != "off":
            laps = sorted(calls[name])
            changed = next((lap for lap in laps if calls[name][lap] != calls["off"].get(lap)), None)
            row[f"{name}_first_change"] = changed
            row[f"{name}_asked"] = len(laps)
            row[f"{name}_changed"] = sum(calls[name][lap] != calls["off"].get(lap) for lap in laps)
    return row


def summary(rows: list[dict]) -> dict:
    found = {"races": len(rows), "off": float(np.mean([r["off"] for r in rows]))}
    for name in KINDS:
        gain = np.array([r[name] - r["off"] for r in rows])
        low, high = interval(gain)
        found[name] = {
            "loss": float(np.mean([r[name] for r in rows])), "difference": float(gain.mean()),
            "interval": [low, high], "better": int((gain < -1e-9).sum()),
            "worse": int((gain > 1e-9).sum()),
            "races_with_another_call": sum(r[f"{name}_first_change"] is not None for r in rows),
            "calls": sum(r[f"{name}_asked"] for r in rows),
            "calls_changed": sum(r[f"{name}_changed"] for r in rows)}
    return found


def run(workers: int, races: int = 600, first: int = 2 * 10 ** 6) -> dict:
    """The whole test. The noise is found on other races, from forecasts alone."""
    noise = noise_for()
    print(f"extra look with an error of {noise:.3f} s", flush=True)
    with worker_pool(workers) as pool:
        rows = list(pool.map(partial(race, noise=noise), range(first, first + races), chunksize=5))
    return {"noise": noise, **summary(rows), "rows": rows}
