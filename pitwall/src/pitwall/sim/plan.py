"""Best tyre plan for one car without traffic, by backward induction.

The track status is a Markov chain, so the value of staying out already contains the option
to react later, for example to a cheap stop under a safety car.
"""

from dataclasses import dataclass

import numpy as np

from pitwall.data.race import DRY
from pitwall.data.store import Rules

STATES = 3  # GREEN, VSC, SC
FORBIDDEN = 1e4  # seconds; larger than any plan costs


@dataclass(frozen=True)
class TyreWorld:
    """What a traffic-free plan depends on. Times are seconds relative to a common lap."""

    offset: np.ndarray  # [compound]
    wear: np.ndarray  # [compound] seconds per lap of age
    pit_loss: np.ndarray  # [status]
    chain: np.ndarray  # [status now, status next lap]
    laps: int
    rules: Rules


@dataclass
class Plan:
    """Cost to the flag for every state at the start of a lap.

    Index order: lap about to be run, status, compounds used (bit mask), stops made
    (capped at what the rules require), current compound, tyre age.
    """

    stay: np.ndarray
    pit: np.ndarray  # one more axis: the new compound
    first: int

    def state(self, lap: int, status, used, stops, compound, age) -> tuple:
        """Array index for (possibly arrays of) states."""
        top = self.stay.shape
        return (np.clip(lap - self.first, 0, top[0] - 1), status, used,
                np.minimum(stops, top[3] - 1), compound,
                np.clip(np.asarray(age, dtype=int), 0, top[5] - 1))


def solve(world: TyreWorld, first: int, oldest: int = 0) -> Plan:
    """Plans for laps `first`..end. `oldest` is the highest tyre age on track now."""
    laps, required = world.laps, world.rules.min_stops
    ages = max(oldest, 0) + laps - first + 3
    shape = (STATES, 2 ** DRY, required + 1, DRY, ages)
    age = np.arange(ages)
    masks = np.arange(2 ** DRY)
    counts = np.array([bin(m).count("1") for m in masks])
    legal = counts[:, None] >= world.rules.min_dry_compounds
    legal = legal & (np.arange(required + 1) >= required)
    value = np.broadcast_to(np.where(legal, 0.0, FORBIDDEN)[None, :, :, None, None], shape)
    stay = np.empty((laps - first + 1, *shape))
    pit = np.empty((laps - first + 1, *shape, DRY))
    lap_cost = np.zeros((STATES, DRY, ages))
    lap_cost[0] = world.offset[:, None] + world.wear[:, None] * (age + 1)
    if world.rules.max_stint is not None:
        lap_cost[:, :, age + 1 > world.rules.max_stint] = FORBIDDEN
    cost = lap_cost[:, None, None]
    next_stop = np.minimum(np.arange(required + 1) + 1, required)
    for i in range(laps - first, -1, -1):
        ahead = np.tensordot(world.chain, value, axes=(1, 0))
        older = np.concatenate([ahead[..., 1:], ahead[..., -1:]], axis=-1)
        stay[i] = cost + older
        for new in range(DRY):
            fresh = ahead[:, masks | (1 << new)][:, :, next_stop, new, 0]
            pit[i, ..., new] = (cost + fresh[..., None, None]
                                + world.pit_loss[:, None, None, None, None])
        if i == laps - first:
            pit[i] = 2 * FORBIDDEN  # no stop on the last lap
        value = np.minimum(stay[i], pit[i].min(-1))
    return Plan(stay, pit, first)
