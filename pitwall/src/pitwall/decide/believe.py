"""Weights for simulated worlds, so that together they say what the forecast says."""

from dataclasses import dataclass

import numpy as np
from scipy.optimize import minimize
from scipy.special import logsumexp

from pitwall.forecast import PAIR_HORIZONS
from pitwall.sim.plan import Plan
from pitwall.sim.race import Grid, World, simulate

DOUBT = 0.02  # variance allowed between forecast and weighted share; larger trusts it less


@dataclass(frozen=True)
class Belief:
    """Forecast for two simulated cars after `lap`: how likely `front` stays ahead."""

    front: int
    behind: int
    lap: int
    chance: np.ndarray  # [horizon]


def world_weights(beliefs: list[Belief], grid: Grid, world: World, plan: Plan,
                  seed: int) -> np.ndarray:
    """Weights [world] from running the same worlds, with the same luck, without any order."""
    asked = [(b, b.lap + horizon, chance) for b in beliefs
             for horizon, chance in zip(PAIR_HORIZONS, b.chance, strict=True)
             if b.lap + horizon <= world.laps]
    if not asked:
        return np.ones(len(world.base))
    last = max(lap for _, lap, _ in asked)
    cross = simulate(grid, world, plan, last, np.random.default_rng(seed))
    events = [cross[:, b.front, lap] < cross[:, b.behind, lap] for b, lap, _ in asked]
    chances = [chance for _, _, chance in asked]
    return weigh(np.column_stack(events), np.array(chances))


def weigh(ahead: np.ndarray, chance: np.ndarray, doubt: float = DOUBT) -> np.ndarray:
    """Weights [world] with mean 1, as equal as possible, that pull shares towards `chance`.

    `ahead` [world, event] says whether an event happened in a world, `chance` [event] how likely
    it is. An event that happens in all worlds or in none cannot be moved and is left alone.
    """
    happened = ahead.astype(float)
    share = happened.mean(0)
    useful = (share > 0) & (share < 1) & np.isfinite(chance)
    if not useful.any():
        return np.ones(len(ahead))
    x, wanted = happened[:, useful], chance[useful]

    def dual(pull: np.ndarray) -> tuple[float, np.ndarray]:
        score = x @ pull
        total = logsumexp(score)
        weight = np.exp(score - total)
        return (total - wanted @ pull + doubt / 2 * pull @ pull,
                weight @ x - wanted + doubt * pull)

    pull = minimize(dual, np.zeros(x.shape[1]), jac=True, method="L-BFGS-B").x
    score = x @ pull
    return np.exp(score - logsumexp(score)) * len(ahead)
