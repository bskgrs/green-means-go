"""Compare pit orders for one car by simulating the rest of the race under the same luck."""

from collections.abc import Callable, Sequence
from dataclasses import dataclass

import numpy as np

from pitwall.data.race import DRY, GREEN
from pitwall.decide.believe import Belief, world_weights
from pitwall.sim.plan import FORBIDDEN, Plan, TyreWorld
from pitwall.sim.race import Grid, Order, World, simulate

SHORTLIST = 22  # orders simulated in the first round
FINALISTS = 6  # orders simulated in the second round
NO_STOP = 0
FIRST_WORLDS, FINAL_WORLDS = 48, 256


@dataclass(frozen=True)
class Option:
    """Stop at the end of `lap` for `compound`; lap 0 means run to the flag."""

    lap: int
    compound: int


@dataclass
class Comparison:
    """Cost of every finalist in every world: race time plus places valued in seconds."""

    options: list[Option]
    cost: np.ndarray  # [option, world]
    place: np.ndarray  # [option, world] finishing position among the simulated cars
    seconds: np.ndarray  # [option, world] race time
    weight: np.ndarray  # [world] with mean 1: how well a world agrees with the forecast

    def mean(self, values: np.ndarray) -> np.ndarray:
        """Over worlds, the last axis."""
        return (values * self.weight).mean(-1)

    @property
    def best(self) -> int:
        return int(self.mean(self.cost).argmin())


def shortlist(tyres: TyreWorld, plan: Plan, grid: Grid, car: int, now_open: bool,
              size: int = SHORTLIST) -> list[Option]:
    """Legal orders worth simulating, judged without traffic."""
    first = int(grid.done[car]) + 1
    compound, age = int(grid.compound[car]), float(np.nan_to_num(grid.age[car]))
    used, stops, status = int(grid.used[car]), int(grid.stops[car]), grid.status
    scored: list[tuple[float, Option]] = []
    spent = 0.0
    for lap in range(first, tyres.laps + 1):
        older = age + lap - first + 1
        if tyres.rules.max_stint is not None and older > tyres.rules.max_stint:
            break
        state = plan.state(lap, status if lap == first else GREEN, used, stops, compound,
                           older - 1)
        if lap < tyres.laps and (now_open or lap > first):
            scored += [(spent + plan.pit[state][new], Option(lap, new)) for new in range(DRY)]
        spent += tyres.offset[compound] + tyres.wear[compound] * older
    else:
        legal = bin(used).count("1") >= tyres.rules.min_dry_compounds
        if legal and stops >= tyres.rules.min_stops:
            scored.append((spent, Option(NO_STOP, compound)))
    scored = [(cost, option) for cost, option in scored if cost < FORBIDDEN / 2]
    if not scored:
        return []
    scored.sort(key=lambda item: item[0])
    best: dict[int, list[Option]] = {}  # options per lap, best tyre first, best lap first
    for _, option in scored:
        best.setdefault(option.lap, []).append(option)
    chosen = [options[0] for options in best.values()][:size - 6]
    chosen += [options[1] for options in list(best.values())[:3] if len(options) > 1]
    chosen += best.get(first, [])[:2] + best.get(NO_STOP, [])
    # A spread of nearby laps, so traffic can favour one that looks poor on an empty track.
    chosen += [best[lap][0] for lap in (first + 1, first + 2, first + 4, first + 8) if lap in best]
    return list(dict.fromkeys(chosen))


def compare(options: list[Option], grid: Grid, world: World, plan: Plan, car: int,
            place_value: float, seed: int, beliefs: Sequence[Belief] = ()) -> Comparison:
    """Simulate every option in every world to the flag."""
    copies, worlds = len(options), len(world.base)
    stacked = _repeat(world, copies)
    order = Order(car, np.repeat([o.lap for o in options], worlds),
                  np.repeat([o.compound for o in options], worlds))
    cross = simulate(grid, stacked, plan, world.laps, np.random.default_rng(seed), (order,),
                     copies)[:, :, world.laps]
    mine = cross[:, car]
    place = 1 + (cross < mine[:, None]).sum(1)
    shape = (copies, worlds)
    seconds = mine.reshape(shape)
    place = place.reshape(shape).astype(float)
    return Comparison(options, seconds + place_value * place, place, seconds,
                      world_weights(list(beliefs), grid, world, plan, seed))


def finalists(first: Comparison, now: int) -> list[Option]:
    """Best orders of the first round, always with something else to do on the current lap."""
    ranked = [first.options[i] for i in np.argsort(first.mean(first.cost))]
    chosen = ranked[:FINALISTS]
    chosen += [o for o in ranked if o.lap == now][:2] + [o for o in ranked if o.lap != now][:1]
    return list(dict.fromkeys(chosen))


def choose(tyres: TyreWorld, plan: Plan, grid: Grid, car: int, sample: Callable[[int], World],
           place_value: float, now_open: bool, seed: int,
           beliefs: Sequence[Belief] = ()) -> tuple[Comparison, Comparison] | None:
    """Two rounds: many orders in few worlds, then the best ones in many. None if no legal plan.

    `sample(n)` draws n possible truths.
    """
    options = shortlist(tyres, plan, grid, car, now_open)
    if not options:
        return None
    first = compare(options, grid, sample(FIRST_WORLDS), plan, car, place_value, seed,
                    beliefs)
    chosen = finalists(first, int(grid.done[car]) + 1)
    return first, compare(chosen, grid, sample(FINAL_WORLDS), plan, car, place_value, seed + 1,
                          beliefs)


def _repeat(world: World, copies: int) -> World:
    size = len(world.base)
    fields = {}
    for name, value in vars(world).items():
        per_world = isinstance(value, np.ndarray) and name in (
            "base", "trend", "level", "spell", "offset", "wear", "dirty", "pit_loss",
            "passing")
        fields[name] = np.tile(value, (copies, *[1] * (value.ndim - 1))) if per_world else value
    assert len(fields["base"]) == size * copies
    return World(**fields)
