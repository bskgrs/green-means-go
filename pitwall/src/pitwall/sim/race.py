"""Simulate the rest of a race many times at once, with traffic, neutral laps and rival stops."""

from collections.abc import Callable
from dataclasses import dataclass

import numpy as np
from scipy.special import expit

from pitwall.data.race import DRY, GREEN, SC, VSC
from pitwall.models.tracker import DIRTY_GAP
from pitwall.sim.parts import CLOSE, pressure, stop_features
from pitwall.sim.plan import FORBIDDEN, Plan

FURTHER_STOPS = 4


@dataclass(frozen=True)
class Grid:
    """Cars at the moment of the decision. Arrays are [car]; unknown tyres guessed."""

    done: np.ndarray  # laps completed
    cross: np.ndarray  # time of the last line crossing
    before: np.ndarray  # lap on which the car last stopped, -99 if never
    compound: np.ndarray
    age: np.ndarray  # laps on the tyre after the last completed lap
    used: np.ndarray  # bit mask of slicks used
    stops: np.ndarray
    status: int
    lost: np.ndarray | None = None  # seconds in `cross` from a stop on the last lap


@dataclass(frozen=True)
class World:
    """Sampled truths. Arrays start with [world]; times in seconds."""

    base: np.ndarray  # [world] green lap of the average car now
    trend: np.ndarray  # [world]
    level: np.ndarray  # [world, car]
    spell: np.ndarray  # [world, car] passing pace change, fading by `fade` a lap
    offset: np.ndarray  # [world, compound]
    wear: np.ndarray  # [world, compound]
    dirty: np.ndarray  # [world]
    pit_loss: np.ndarray  # [world, status]
    fade: float
    noise: float
    chain: np.ndarray
    multipliers: tuple[float, float, float]  # VSC, SC queue, SC catching up
    passing: np.ndarray  # [world, 3] logistic weights: intercept, gap, pace difference
    hold: float  # gap at which a car sits behind another
    stop_weights: np.ndarray
    temperature: float  # seconds; how loosely teams follow the best tyre
    laps: int
    pit_scatter: Callable | None = None
    before_line: float = 1.0  # share of a stop's loss already felt when the in-lap ends
    traffic: bool = True  # False: cars on green laps neither hold up nor block each other


@dataclass(frozen=True)
class Order:
    """Pit orders for one car: stop at the end of `lap` for `compound`, one row per world.

    Later stops, and an early one when the race is neutralised, follow the tyre plan,
    unless `only`: then this is the car's one stop.
    """

    car: int
    lap: np.ndarray  # 0 = no planned stop
    compound: np.ndarray  # -1 = the plan's choice
    only: bool = False


def simulate(grid: Grid, world: World, plan: Plan, last: int, rng: np.random.Generator,
             orders: tuple[Order, ...] = (), copies: int = 1) -> np.ndarray:
    """Crossing times [world, car, lap] up to lap `last`; laps before the start are nan.

    With `copies`, worlds come in blocks that share the same random numbers, so different
    orders are compared under identical luck.
    """
    race = _Running(grid, world, plan, rng, orders, copies)
    first = int(grid.done.min()) + 1
    history = np.full((len(world.base), len(grid.done), last + 1), np.nan)
    for lap in range(first, last + 1):
        race.run_lap(lap)
        history[:, :, lap] = np.where(race.done >= lap, race.shown, np.nan)
    return history


NO_STOP = 99


def to_the_flag(grid: Grid, world: World, plan: Plan, rng: np.random.Generator,
                ) -> tuple[np.ndarray, np.ndarray]:
    """Time at the flag and lap of the next stop (NO_STOP if none), both [world, car]."""
    race = _Running(grid, world, plan, rng, (), 1)
    stop = np.full(race.shape, NO_STOP)
    for lap in range(int(grid.done.min()) + 1, world.laps + 1):
        race.run_lap(lap)
        stop = np.where((race.made > 0) & (stop == NO_STOP), lap, stop)
    return race.shown, stop


class _Running:
    def __init__(self, grid: Grid, world: World, plan: Plan, rng: np.random.Generator,
                 orders: tuple[Order, ...], copies: int) -> None:
        self.w, self.plan, self.rng, self.copies = world, plan, rng, copies
        self.orders = orders
        worlds, cars = len(world.base), len(grid.done)
        self.rows = np.arange(worlds)[:, None]
        self.shape = (worlds, cars)
        self.start = int(grid.done.max())
        self.done = grid.done.copy()
        # Order on the road counts a stop's whole loss at the end of the in-lap; `shown` is
        # the crossing as timed, when part of the loss is still to come.
        self.cross = np.tile(grid.cross.astype(float), (worlds, 1))
        self.shown = self.cross
        self.compound = np.tile(np.maximum(grid.compound, 0), (worlds, 1))
        self.slick = self.compound < DRY
        self.compound = np.minimum(self.compound, DRY - 1)
        self.age = np.tile(np.nan_to_num(grid.age), (worlds, 1))
        self.used = np.tile(grid.used, (worlds, 1))
        self.stops = np.tile(grid.stops, (worlds, 1))
        self.stopped = np.tile(grid.before, (worlds, 1))
        self.status = np.full(worlds, grid.status)
        self.first_status = grid.status
        self.lost = np.tile(np.zeros(cars) if grid.lost is None else grid.lost, (worlds, 1))
        self.made = np.zeros(self.shape, dtype=int)  # stops since the start of the simulation
        self.stop_luck = None
        if world.pit_scatter is not None:
            drawn = world.pit_scatter(rng, (worlds // copies, cars, FURTHER_STOPS))
            self.stop_luck = np.tile(drawn, (copies, 1, 1))

    def draw(self, kind: str, *shape: int) -> np.ndarray:
        """Random numbers repeated for every copy."""
        block = (self.shape[0] // self.copies, *shape)
        return np.tile(getattr(self.rng, kind)(size=block), (self.copies, *[1] * len(shape)))

    def run_lap(self, lap: int) -> None:
        w = self.w
        ahead = lap - self.start  # laps after the newest known one
        luck = self.draw("random")
        if ahead > 1:
            steps = np.cumsum(w.chain[self.status], axis=1)
            self.status = (luck[:, None] > steps).sum(1).clip(0, 2)
        noise = self.draw("standard_normal", self.shape[1]) * w.noise
        overtake = self.draw("random", self.shape[1])
        stopping, compound = self._stops(lap)
        moving = self.done < lap
        sequence = np.argsort(np.where(np.isfinite(self.cross), self.cross, np.inf), axis=1)

        def ordered(values: np.ndarray) -> np.ndarray:
            return np.take_along_axis(values, sequence, 1)

        begin = ordered(self.cross)
        gap = np.full(self.shape, 99.0)
        gap[:, 1:] = np.diff(begin, axis=1)
        tyre = np.where(self.slick, w.offset[self.rows, self.compound]
                        + w.wear[self.rows, self.compound] * (self.age + 1), 0.0)
        pace = w.level + tyre
        steps = max(ahead, 1)
        green = (w.base[:, None] + w.trend[:, None] * steps + pace
                 + w.spell * w.fade ** steps + noise)
        lap_time = ordered(green) + w.dirty[:, None] * (gap < DIRTY_GAP)
        vsc, queue, chase = w.multipliers
        base = w.base[:, None]
        status = self.status[:, None]
        neutral = np.full(self.shape, 1.0) * chase * base
        neutral[:, 0] = queue * w.base
        lap_time = np.where(status == SC, neutral, np.where(status == VSC, vsc * base, lap_time))
        finish = begin + lap_time
        away = ~ordered(np.broadcast_to(moving, self.shape))
        together = self._traffic(begin, finish, ordered(pace), ordered(overtake), away)
        # Without traffic cars pass freely, but nobody leaves the safety car queue.
        finish = np.where(w.traffic | (status == SC), together, finish)
        cross = np.empty(self.shape)
        np.put_along_axis(cross, sequence, finish, 1)
        loss = w.pit_loss[self.rows, status]
        if self.stop_luck is not None:  # the n-th further stop has the same luck in every copy
            turn = np.minimum(self.made, FURTHER_STOPS - 1)
            loss = loss + np.take_along_axis(self.stop_luck, turn[..., None], 2)[..., 0]
        self.made += stopping
        self.lost = np.where(moving, stopping * loss, self.lost)
        shown = cross + stopping * loss * w.before_line
        self.shown = np.where(moving, shown, self.shown)
        cross = cross + stopping * loss
        self.cross = np.where(moving, cross, self.cross)
        self.done = np.maximum(self.done, np.where(moving, lap, 0))
        self.age = np.where(moving, np.where(stopping, 0.0, self.age + 1), self.age)
        self.compound = np.where(stopping, compound, self.compound)
        self.slick |= stopping
        self.used = np.where(stopping, self.used | (1 << compound), self.used)
        self.stops = self.stops + stopping
        self.stopped = np.where(stopping, lap, self.stopped)

    def _traffic(self, begin: np.ndarray, wish: np.ndarray, pace: np.ndarray,
                 luck: np.ndarray, away: np.ndarray) -> np.ndarray:
        """Resolve cars running into each other, front to back.

        A car deals with the one car in front that would finish last: it gets past or sits
        `hold` seconds behind. Cars that stop this lap are on the road until its end. `away`
        cars are not simulated on this lap and block nobody.
        """
        w, hold = self.w, self.w.hold
        green = self.status == GREEN
        finish = wish.copy()
        nobody = np.full(len(wish), -np.inf)
        blocker, second = nobody, nobody  # latest and second-latest finish in front
        started, rival = nobody, np.zeros(len(wish))  # of the blocker: start and pace
        for i in range(self.shape[1]):
            slot = wish[:, i]
            someone = np.isfinite(blocker)
            gap = np.where(someone, begin[:, i] - np.where(someone, started, 0.0), np.inf)
            score = w.passing[:, 0] + w.passing[:, 1] * np.minimum(gap, CLOSE) \
                + w.passing[:, 2] * (pace[:, i] - rival)
            # From far back only a car that is quicker over the whole distance gets past.
            passes = someone & green & (luck[:, i] < expit(score)) \
                & ((gap < CLOSE) | (slot < blocker))
            held = np.maximum(slot, blocker + hold)
            room = np.minimum(second + hold / 2, (second + blocker) / 2)  # between the two
            past = np.maximum(np.minimum(slot, blocker - hold / 2), room)
            mine = np.where(away[:, i], slot, np.where(passes, past, held))
            finish[:, i] = mine
            free = ~away[:, i]
            leads = free & (mine > blocker)
            second = np.where(leads, blocker, np.where(free, np.maximum(second, mine), second))
            started = np.where(leads, begin[:, i], started)
            rival = np.where(leads, pace[:, i], rival)
            blocker = np.where(leads, mine, blocker)
        return finish

    def _stops(self, lap: int) -> tuple[np.ndarray, np.ndarray]:
        """Which cars stop at the end of this lap, and for which tyre.

        A car with no legal way left to finish keeps running: its penalty is not modelled.
        """
        status = np.broadcast_to(self.status[:, None], self.shape)
        where = self.plan.state(lap, status, self.used, self.stops, self.compound, self.age)
        stay, pit = self.plan.stay[where], self.plan.pit[where]
        gain = stay - pit.min(-1)
        mood = -np.log(-np.log(self.draw("random", self.shape[1], DRY) * 0.999998 + 1e-6))
        compound = np.argmin(pit - self.w.temperature * mood, axis=-1)
        chance = expit(self._pressure(gain, lap, status) @ self.w.stop_weights)
        stopping = self.draw("random", self.shape[1]) < chance
        stopping &= self.stopped < lap - 1
        stopping |= (stay >= FORBIDDEN / 2) & (pit.min(-1) < FORBIDDEN / 2)  # last legal chance
        stopping &= pit.min(-1) < FORBIDDEN / 2
        for asked in self.orders:
            car = asked.car
            already = (self.made[:, car] > 0) & (not asked.only)  # then the order is used up
            due = (asked.lap == lap) & ~already
            follow = already | ((asked.lap > 0) & (asked.lap < lap))
            turned = (self.status != GREEN) & (self.status != self.first_status)
            best = np.argmin(pit[:, car], axis=-1)
            free = (follow | turned) & (gain[:, car] > 0) & (not asked.only)
            stopping[:, car] = due | free
            compound[:, car] = np.where(due & (asked.compound >= 0), asked.compound, best)
        return stopping & (self.done < lap) & (lap < self.w.laps), compound

    def _pressure(self, gain: np.ndarray, lap: int, status: np.ndarray) -> np.ndarray:
        pressed, answered = pressure(self.cross, self.stopped == lap - 1, self.lost)
        legal = self.used & (self.used - 1) != 0
        return stop_features(gain, self.age + 1, np.full(self.shape, self.w.laps - lap), status,
                             legal, pressed, answered)
