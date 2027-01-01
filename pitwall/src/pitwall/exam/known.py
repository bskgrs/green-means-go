"""D: small invented races whose right answer is known from an independent full search.

`Arena` is a second, deliberately plain implementation of the race rules (one race, one car
at a time, no arrays). It shares no code with `pitwall.sim`, so an error in either shows up
as a disagreement; an error in the idea of racing that both share does not.
"""

import math
from collections.abc import Callable
from dataclasses import dataclass, field, replace
from functools import cache

import numpy as np

from pitwall.data.race import GREEN, SC
from pitwall.data.store import Rules
from pitwall.decide.orders import NO_STOP, choose
from pitwall.sim.plan import TyreWorld, solve
from pitwall.sim.race import Grid, World

HOLD = 0.6
PLACE = 3.0
MOST_STOPS = 3  # further stops tried when there are rivals; a car alone is searched fully
ILLEGAL = 60.0  # seconds charged to a policy that breaks a rule
NEVER = np.array([-1e6] + [0.0] * 12)  # stop-model weights of rivals that do not stop


@dataclass(frozen=True)
class Case:
    """Car 0 decides. Gaps are seconds behind the leader at the start of lap 1."""

    name: str
    expect: str  # "now", "later" or "either": what the case is built to require
    laps: int = 12
    gaps: tuple[float, ...] = (0.0,)
    level: tuple[float, ...] = (0.0,)
    tyre: tuple[int, ...] = (1,)
    age: tuple[int, ...] = (0,)
    used: tuple[int, ...] = (0b010,)
    offset: tuple[float, float, float] = (-0.6, 0.0, 0.5)
    wear: tuple[float, float, float] = (0.25, 0.15, 0.08)
    loss: tuple[float, float, float] = (8.0, 6.0, 4.0)
    status: int = GREEN
    neutral_laps: int = 0  # laps the current safety car still lasts
    chance: float = 0.0  # chance per green lap of a safety car
    ease: float = 0.6  # pace advantage in seconds needed to pass
    dirty: float = 0.0
    pit_open: bool = True
    stops: int = 0  # already made by car 0
    rules: Rules = field(default_factory=lambda: Rules(min_dry_compounds=2))


CASES = (
    Case("fresh tyres, waiting is right", "later", age=(0,)),
    Case("worn out, stop now", "now", age=(14,), laps=16),
    Case("undercut: passing needs fresh tyres", "now", gaps=(0.8, 0.0), level=(0.0, 1.6),
         tyre=(1, 2), age=(3, 2), used=(0b010, 0b110), ease=2.0, laps=14, loss=(5.0, 4.0, 2.0)),
    Case("traffic: stopping now drops into a slow pair", "later", gaps=(0.0, 8.6, 9.3),
         level=(0.0, 1.5, 1.5), tyre=(1, 2, 2), age=(5, 3, 3), used=(0b010, 0b110, 0b110),
         ease=4.0, laps=14),
    Case("safety car makes the stop cheap", "now", age=(4,), status=SC, neutral_laps=1, laps=14,
         loss=(14.0, 9.0, 3.0)),
    Case("pit lane closed", "later", age=(14,), laps=16, pit_open=False),
    Case("last legal lap for the second compound", "now", laps=2, age=(3,), wear=(0, 0, 0)),
    Case("tyre set at its lap limit", "now", age=(9,), wear=(0.0, 0.0, 0.0), laps=12,
         rules=Rules(2, 0, 10)),
    Case("two stops required", "either", laps=12, rules=Rules(2, 2, None)),
    Case("nothing to gain, rule already met", "later", used=(0b110,), age=(1,),
         wear=(0.02, 0.02, 0.02), laps=10),
)


class Arena:
    """Runs one race lap by lap. `events` lists the track status of every lap from lap 1.

    Rivals never stop here, so they must have done all the rules ask of them.
    """

    BASE = 90.0
    QUEUE, CHASE = 1.5, 1.3

    def __init__(self, case: Case, events: list[int]) -> None:
        self.case, self.events = case, events
        limit = case.rules.max_stint
        for used, age in zip(case.used[1:], case.age[1:], strict=True):
            if used.bit_count() < case.rules.min_dry_compounds or (
                    limit and age + case.laps > limit):
                raise ValueError(f"{case.name}: a rival still has to stop")

    def cost(self, stops: dict[int, int]) -> float:
        """Race time plus places of car 0 that stops at the given laps; inf if illegal."""
        state = self.start()
        for lap in range(1, self.case.laps + 1):
            state = self.lap(state, lap, stops.get(lap))
            if state is None:
                return math.inf
        return self.finish(state)

    def start(self) -> "State":
        case = self.case
        return State(tuple(case.gaps), tuple(case.tyre), tuple(case.age), case.used[0], case.stops)

    def lap(self, state: "State", lap: int, box: int | None) -> "State | None":
        """One lap for everybody; car 0 stops at its end for tyre `box`. None if illegal."""
        case, status = self.case, self.events[lap - 1]
        limit = case.rules.max_stint
        if limit is not None and state.age[0] + 1 > limit:
            return None
        if box is not None and (lap == case.laps or (lap == 1 and not case.pit_open)):
            return None
        time = self._drive(state, status)
        tyre, age, used, count = state.tyre, [a + 1 for a in state.age], state.used, state.stops
        if box is not None:
            time[0] += case.loss[status]
            tyre, age[0] = (box, *tyre[1:]), 0
            used, count = used | 1 << box, count + 1
        return State(tuple(time), tyre, tuple(age), used, count)

    def finish(self, state: "State") -> float:
        rules = self.case.rules
        if bin(state.used).count("1") < rules.min_dry_compounds or state.stops < rules.min_stops:
            return math.inf
        return state.time[0] + PLACE * (1 + sum(t < state.time[0] for t in state.time[1:]))

    def _drive(self, state: "State", status: int) -> list[float]:
        """Crossing times before pit losses. Cars deal with the one ahead that ends up last."""
        case, begin, result = self.case, state.time, list(state.time)
        ahead: list[tuple[float, int]] = []  # (crossing, car) of the cars started in front
        running = sorted(range(len(begin)), key=lambda c: begin[c])
        for place, car in enumerate(running):
            pace = self._pace(state, car)
            if status == GREEN:
                close = place and begin[car] - begin[running[place - 1]] < 1.5
                wish = begin[car] + self.BASE + pace + (case.dirty if close else 0.0)
            else:
                wish = begin[car] + self.BASE * (self.CHASE if place else self.QUEUE)
            if ahead:
                ahead.sort(reverse=True)
                line, blocker = ahead[0]
                quicker = self._pace(state, blocker) - pace > case.ease
                near = begin[car] - begin[blocker] < 2.0 or wish < line
                if status == GREEN and quicker and near:
                    wish = min(wish, line - HOLD / 2)
                    if len(ahead) > 1:
                        third = ahead[1][0]
                        wish = max(wish, min(third + HOLD / 2, (third + line) / 2))
                else:
                    wish = max(wish, line + HOLD)
            result[car] = wish
            ahead.append((wish, car))
        return result

    def _pace(self, state: "State", car: int) -> float:
        case, tyre = self.case, state.tyre[car]
        return case.level[car] + case.offset[tyre] + case.wear[tyre] * (state.age[car] + 1)

    def search(self, most: int = MOST_STOPS,
               first: bool | None = None) -> tuple[float, dict[int, int]]:
        """Best stops among all plans; with rivals only plans with at most `most` more stops.

        `first` True or False keeps only plans that do or do not stop on lap 1.
        """
        if len(self.case.gaps) == 1:
            return self._search_alone(first)
        best: tuple[float, dict[int, int]] = (math.inf, {})
        waiting = [(self.start(), 1, {})]
        while waiting:
            state, lap, stops = waiting.pop()
            if lap > self.case.laps:
                cost = self.finish(state)
                if cost < best[0]:
                    best = (cost, stops)
                continue
            for box in (None, 0, 1, 2):
                if (box is not None and len(stops) == most) or (
                        lap == 1 and first is not None and (box is not None) != first):
                    continue
                after = self.lap(state, lap, box)
                if after is not None:
                    waiting.append((after, lap + 1, stops if box is None else {**stops, lap: box}))
        return best

    def _search_alone(self, first: bool | None) -> tuple[float, dict[int, int]]:
        """Exact for one car: what is left of its race depends on its tyres, not on the clock."""
        enough = self.case.rules.min_stops

        @cache
        def rest(lap: int, tyre: int, age: int, used: int, stops: int) -> tuple[float, tuple]:
            state = State((0.0,), (tyre,), (age,), used, stops)
            if lap > self.case.laps:
                return self.finish(state), ()
            found = (math.inf, ())
            for box in (None, 0, 1, 2):
                if lap == 1 and first is not None and (box is not None) != first:
                    continue
                after = self.lap(state, lap, box)
                if after is None:
                    continue
                cost, plan = rest(lap + 1, after.tyre[0], after.age[0], after.used,
                                  min(after.stops, enough))
                if after.time[0] + cost < found[0]:
                    found = after.time[0] + cost, plan if box is None else ((lap, box), *plan)
            return found

        state = self.start()
        cost, plan = rest(1, state.tyre[0], state.age[0], state.used, min(state.stops, enough))
        return state.time[0] + cost, dict(plan)


@dataclass(frozen=True)
class State:
    """Everybody at the start of a lap; `used` and `stops` are car 0's."""

    time: tuple[float, ...]
    tyre: tuple[int, ...]
    age: tuple[int, ...]
    used: int
    stops: int


def setup(case: Case) -> tuple[TyreWorld, Grid, Callable[[int], World]]:
    """The case in the engine's own terms."""
    chain = np.eye(3)
    if case.chance:
        chain[GREEN] = [1 - case.chance, 0.0, case.chance]
    chain[SC] = [0.5, 0.0, 0.5] if case.chance else [1.0, 0.0, 0.0]
    tyres = TyreWorld(np.array(case.offset), np.array(case.wear), np.array(case.loss), chain,
                      case.laps, case.rules)
    cars = len(case.gaps)
    grid = Grid(np.zeros(cars, dtype=int), np.array(case.gaps), np.full(cars, -99),
                np.array(case.tyre), np.array(case.age, dtype=float), np.array(case.used),
                np.array([case.stops] + [case.rules.min_stops] * (cars - 1)), case.status)

    def sample(count: int) -> World:
        steep = 1e4
        return World(np.full(count, Arena.BASE), np.zeros(count),
                     np.tile(np.array(case.level, dtype=float), (count, 1)),
                     np.zeros((count, cars)), np.tile(tyres.offset, (count, 1)),
                     np.tile(tyres.wear, (count, 1)), np.full(count, case.dirty),
                     np.tile(tyres.pit_loss, (count, 1)), 0.0, 0.0, chain,
                     (1.35, Arena.QUEUE, Arena.CHASE),
                     np.tile([-steep * case.ease, 0.0, -steep], (count, 1)), HOLD, NEVER, 0.0,
                     case.laps)

    return tyres, grid, sample


def engine_choice(case: Case, seed: int = 1) -> tuple[int, int] | None:
    """(lap, compound) the engine orders for car 0; lap 0 is no further stop."""
    tyres, grid, sample = setup(case)
    plan = solve(tyres, 1, max(case.age))
    found = choose(tyres, plan, grid, 0, sample, PLACE, case.pit_open, seed)
    if found is None:
        return None
    option = found[1].options[found[1].best]
    return option.lap, option.compound


def grade(case: Case) -> dict:
    """Compare the engine with the full search in a race whose events are all known.

    `right`/`engine` is what to do on the first lap. `loss` is what the engine's whole race
    costs above the best one when it is asked again before every lap, and `plan_legal` says
    whether the very first order (lap and tyre) can be completed to a legal race.
    """
    events = [case.status if lap < case.neutral_laps else GREEN for lap in range(case.laps)]
    arena = Arena(case, events)
    cost, stops = arena.search()
    choice = engine_choice(case)
    now = bool(choice and choice[0] == 1)
    built = {"now": True, "later": False}.get(case.expect, 1 in stops)
    margin = abs(arena.search(first=True)[0] - arena.search(first=False)[0])
    return {"case": case.name, "margin": margin, "right": "now" if 1 in stops else "later",
            "engine": "now" if now else "later", "loss": drive(case, events, engine_policy) - cost,
            "plan_legal": choice is not None and can_finish(case, events, *choice),
            "as_built": (1 in stops) == built}


def can_finish(case: Case, events: list[int], lap: int, compound: int) -> bool:
    """Whether a legal race exists that starts with exactly this order (lap 0: no stop)."""
    case = alone(case)  # rivals have no say in what is legal
    arena = Arena(case, events)
    state = arena.start()
    for now in range(1, (lap or case.laps) + 1):
        state = arena.lap(state, now, compound if now == lap else None)
        if state is None:
            return False
    if not lap:
        return math.isfinite(arena.finish(state))
    rest = replace(case, laps=case.laps - lap, tyre=state.tyre, age=state.age,
                   used=(state.used,), stops=state.stops, pit_open=True)
    return math.isfinite(Arena(rest, events[lap:]).search()[0])


def alone(case: Case) -> Case:
    """The same race without the other cars."""
    return replace(case, gaps=case.gaps[:1], level=case.level[:1], tyre=case.tyre[:1],
                   age=case.age[:1], used=case.used[:1])


RANDOM_RULES = (Rules(2), Rules(2), Rules(2, 2), Rules(2, 0, 16))


def random_case(rng: np.random.Generator) -> Case:
    """A random small race with safety cars and up to three rivals."""
    cars, laps = int(rng.integers(1, 5)), int(rng.integers(8, 15))
    gaps = np.concatenate([[0.0], rng.uniform(-6, 12, cars - 1)])
    first = int(rng.integers(0, 3))
    rules = RANDOM_RULES[int(rng.integers(0, 4))]
    age = rng.integers(0, 9, cars)
    if rules.max_stint is not None:
        age[1:] = np.minimum(age[1:], rules.max_stint - laps)  # rivals need no further stop
    return Case(
        "random", "either", laps=laps, rules=rules,
        gaps=tuple(float(g) for g in gaps - gaps.min()),
        level=(0.0, *map(float, rng.uniform(-0.5, 1.5, cars - 1))),
        tyre=(first, *map(int, rng.integers(0, 3, cars - 1))),
        age=tuple(map(int, age)),
        used=tuple([1 << first] + [0b111] * (cars - 1)),
        offset=(-float(rng.uniform(0.2, 1.0)), 0.0, float(rng.uniform(0.1, 0.8))),
        wear=tuple(sorted(map(float, rng.uniform(0.02, 0.4, 3)), reverse=True)),
        loss=(float(rng.uniform(5, 14)), 6.0, float(rng.uniform(2, 5))),
        chance=float(rng.uniform(0.0, 0.12)), ease=float(rng.uniform(0.4, 2.0)),
        dirty=float(rng.uniform(0, 0.4)))


def drive(case: Case, events: list[int], policy) -> float:
    """Run a race in which `policy(case_now)` is asked before every lap. Returns the cost."""
    stops: dict[int, int] = {}
    for lap in range(1, case.laps):
        now = _advance(case, events, stops, lap)
        if now.laps == 0:
            return math.inf
        choice = policy(now, lap)
        if choice is not None:
            stops[lap] = choice
    return Arena(case, events).cost(stops)


def _advance(case: Case, events: list[int], stops: dict[int, int], lap: int) -> Case:
    """The same race as seen at the start of `lap`."""
    arena = Arena(case, events)
    state = arena.start()
    for past in range(1, lap):
        state = arena.lap(state, past, stops.get(past))
        if state is None:
            return replace(case, laps=0)
    base = min(state.time)
    return replace(case, laps=case.laps - lap + 1, gaps=tuple(t - base for t in state.time),
                   tyre=state.tyre, age=state.age, used=(state.used, *case.used[1:]),
                   stops=state.stops, status=events[lap - 1],
                   pit_open=case.pit_open or lap > 1)


def engine_policy(case: Case, lap: int) -> int | None:
    choice = engine_choice(case, seed=lap)
    return choice[1] if choice and choice[0] == 1 and choice[0] != NO_STOP else None


def fixed_policy(share: float, race: Case):
    """Stop at a fixed share of the race; required further stops split what is left evenly."""
    first = max(1, round(share * race.laps))
    count = max(1, race.rules.min_stops)
    laps = [first + round(i * (race.laps - first) / count) for i in range(count)]

    def policy(case: Case, lap: int) -> int | None:
        if lap not in laps:
            return None
        return 2 if case.tyre[0] != 2 else 1

    return policy


def regret(rng: np.random.Generator, races: int) -> dict[str, float]:
    """Mean cost above the best plan, chosen knowing every safety car.

    With rivals on the track the best plan is searched among those with up to three stops, so a
    fourth stop could beat it; for a car alone the search is complete.

    The engine is asked again before every lap. Fixed policies may break a rule; those races
    cost them ILLEGAL seconds, and are counted.
    """
    shares = (0.3, 0.4, 0.5, 0.6)
    totals = {"engine": [], **{f"fixed {s:.0%}": [] for s in shares}}
    illegal = 0
    for _ in range(races):
        case = random_case(rng)
        events = draw_events(case, rng)
        best = Arena(case, events).search()[0]
        cost = drive(case, events, engine_policy)
        illegal += not math.isfinite(cost)
        totals["engine"].append(cost - best)
        for share in shares:
            other = drive(case, events, fixed_policy(share, case))
            totals[f"fixed {share:.0%}"].append(min(other - best, ILLEGAL))
    return {name: float(np.mean(values)) for name, values in totals.items()} | {
        "races": races, "illegal": illegal, "most_stops": MOST_STOPS}


def draw_events(case: Case, rng: np.random.Generator) -> list[int]:
    events, status = [], GREEN
    for _ in range(case.laps):
        events.append(status)
        chance = 0.5 if status == SC else case.chance
        status = SC if rng.random() < chance else GREEN
    return events
