"""Race ingredients learned from finished races: pit loss, neutral laps, passing, stops."""

from dataclasses import dataclass

import numpy as np
from scipy.special import expit

from pitwall.data.pits import CHANGE, POSSIBLE, visits
from pitwall.data.race import GREEN, SC, VSC, View
from pitwall.data.store import Weekend
from pitwall.models.carryover import Carryover
from pitwall.models.simple import fit_logistic
from pitwall.models.tracker import OFFSET, WEAR, Tracked

SLOW_STOP = 8.0  # seconds above the race median: damage or a botched stop
NOT_A_STOP = 45.0  # seconds above it: repairs or a car being retired, not a tyre stop
CLOSE = 2.0  # seconds: close enough to pass within a lap
PRESSED = 2.5  # seconds: close enough for an undercut


def stop_losses(view: View) -> list[tuple[int, float, float, int]]:
    """(status, seconds lost, seconds of it before the line, car) for every tyre change.

    Losses are against cars that stayed out on both the in-lap and the lap after it.
    """
    found = []
    pace = _relative_pace(view)
    for visit in visits(view):
        row, lap = visit.row, visit.lap
        if lap < 2 or visit.kind not in (CHANGE, POSSIBLE) or visit.penalty or visit.red_flag:
            continue
        around = slice(lap, lap + 2)
        others = ~(view.inlap[:, around] | view.outlap[:, around]).any(1)
        spent = view.cross[:, lap + 1] - view.cross[:, lap - 1]
        others &= np.isfinite(spent) & np.isfinite(pace)
        status = view.lap_status[row, around].max()
        if others.sum() < 3 or status > SC or not np.isfinite(pace[row]):
            continue
        first = view.cross[:, lap] - view.cross[:, lap - 1]
        lost = [float(taken[row] - laps * pace[row]
                      - np.median(taken[others] - laps * pace[others]))
                for taken, laps in ((spent, 2), (first, 1))]
        if np.isfinite(lost).all():
            found.append((lane_status(view, row, lap), *lost, row))
    return found


def lane_status(view: View, row: int, lap: int) -> int:
    """Track status that decides what a stop at the end of `lap` costs."""
    return min(view.status_at(view.cross[row, lap]), SC)


def _relative_pace(view: View) -> np.ndarray:
    """Each car's usual lap time against the field median of the same lap."""
    with np.errstate(all="ignore"):
        times = np.where(view.clean, view.lap_time, np.nan)
        enough = np.isfinite(times).sum(0) >= 5
        times[:, ~enough] = np.nan
        field = np.array([np.median(c[np.isfinite(c)]) if np.isfinite(c).any() else np.nan
                          for c in times.T])
        gap = times - field
        return np.array([np.median(r[np.isfinite(r)]) if np.isfinite(r).sum() > 4 else np.nan
                         for r in gap])


class PitLoss:
    """Time lost by stopping: per circuit under green, and what neutral laps make of it."""

    def __init__(self) -> None:
        self.green = Carryover(22.0, 4.0)
        self.early = Carryover(0.2, 0.2)  # share lost before the line, a matter of the layout
        self.share = {VSC: [0.65], SC: [0.55]}  # of the green loss; replaced by data
        self.errors = [np.array([-0.8, -0.3, 0.0, 0.4, 1.2])]

    def add(self, weekend: Weekend) -> None:
        meta, losses = weekend.race.meta, stop_losses(weekend.race.full)
        green = np.array([loss for status, loss, *_ in losses if status == GREEN])
        if len(green) >= 4:
            middle = np.median(green)
            fine = green[green < middle + SLOW_STOP]
            self.green.add(middle, max(fine.var(), 0.25) / len(fine) * 1.6, meta.year,
                           meta.circuit)
            self.errors.append(green[green < middle + NOT_A_STOP] - middle)
            early = np.median([part for status, _, part, _ in losses if status == GREEN]) / middle
            self.early.add(float(np.clip(early, 0, 1)), 0.05 ** 2, meta.year, meta.circuit)
        usual = self.green.predict(meta.year, meta.circuit)[0]
        for kind in (VSC, SC):
            cheap = [loss / usual for status, loss, *_ in losses if status == kind]
            if len(cheap) >= 3:
                self.share[kind].append(float(np.clip(np.median(cheap), 0.1, 1.2)))

    def refit(self) -> None:
        self.green.refit()
        self.early.refit()

    def before_line(self, weekend: Weekend) -> float:
        """Share of a stop's loss that is already felt when the in-lap ends."""
        meta = weekend.race.meta
        return float(np.clip(self.early.predict(meta.year, meta.circuit)[0], 0, 1))

    def predict(self, weekend: Weekend) -> tuple[np.ndarray, float]:
        """Expected loss per status, and the standard deviation of the green one."""
        meta = weekend.race.meta
        mean, variance = self.green.predict(meta.year, meta.circuit)
        share = [1.0, *(np.median(self.share[kind]) for kind in (VSC, SC))]
        return mean * np.array(share), float(np.sqrt(variance))

    def scatter(self, rng: np.random.Generator, size: tuple[int, ...]) -> np.ndarray:
        """Stop-to-stop variation, including slow stops, drawn from recent races."""
        return rng.choice(np.concatenate(self.errors[-24:]), size)


class Neutral:
    """How often laps are neutralised and for how long."""

    PRIOR_LAPS = 150.0  # weight of the overall rate against one circuit's own record

    def __init__(self) -> None:
        self.starts: dict[int, dict[str, float]] = {VSC: {}, SC: {}}
        self.green: dict[str, float] = {}
        self.stays = {VSC: [1.0, 2.0], SC: [3.0, 4.0]}  # laps continued, laps in total
        self.pace = {VSC: [1.35], SC: [1.45]}
        self.catching = [1.25]

    def add(self, weekend: Weekend) -> None:
        view, circuit = weekend.race.full, weekend.race.meta.circuit
        leader = _leader_status(view)
        for kind in (VSC, SC):
            begun = sum(b == kind and a != kind for a, b in zip(leader[2:], leader[3:],
                                                               strict=False))
            self.starts[kind][circuit] = self.starts[kind].get(circuit, 0) + begun
            self.stays[kind][0] += sum(a == b == kind for a, b in zip(leader, leader[1:],
                                                                    strict=False))
            self.stays[kind][1] += sum(a == kind for a in leader[:-1])
        self.green[circuit] = self.green.get(circuit, 0) + sum(s == GREEN for s in leader)
        self._pace(view)

    def _pace(self, view: View) -> None:
        usual = np.nanmedian(np.where(view.clean, view.lap_time, np.nan)) \
            if view.clean.any() else np.nan
        usable = np.isfinite(view.lap_time) & ~view.inlap & ~view.outlap
        gap = view.gap_ahead
        before = np.roll(view.lap_status, 1, axis=1)
        whole = usable & (view.lap_status == before)
        for kind in (VSC, SC):
            laps = view.lap_time[whole & (view.lap_status == kind) & (gap < 3)]
            if len(laps) >= 10:
                self.pace[kind].append(float(np.median(laps) / usual))
        chase = view.lap_time[whole & (view.lap_status == SC) & (gap > 8)]
        if len(chase) >= 5:
            self.catching.append(float(np.median(chase) / usual))

    def chain(self, weekend: Weekend) -> np.ndarray:
        circuit = weekend.race.meta.circuit
        total = sum(self.green.values()) + 200.0
        result = np.zeros((3, 3))
        for kind, guess in ((VSC, 2.0), (SC, 3.0)):
            overall = (sum(self.starts[kind].values()) + guess) / total
            here = self.starts[kind].get(circuit, 0) + overall * self.PRIOR_LAPS
            result[GREEN, kind] = here / (self.green.get(circuit, 0) + self.PRIOR_LAPS)
            stay = self.stays[kind][0] / self.stays[kind][1]
            result[kind, kind], result[kind, GREEN] = stay, 1 - stay
        result[GREEN, GREEN] = 1 - result[GREEN].sum()
        return result

    def multipliers(self) -> tuple[float, float, float]:
        """Lap time relative to green: VSC, SC in the queue, SC while catching the queue."""
        queue = float(np.median(self.pace[SC]))
        return (float(np.median(self.pace[VSC])), queue,
                min(float(np.median(self.catching)), queue - 0.02))


def _leader_status(view: View) -> list[int]:
    leader = np.nanargmin(np.where(view.done == view.done.max(),
                                   view.cross[:, view.done.max()], np.nan))
    return view.lap_status[leader, 1:view.done.max() + 1].tolist()


def tyre_pace(state: Tracked, view: View, laps: np.ndarray) -> np.ndarray:
    """Expected relative lap time of every car on its tyre for the given lap of each car."""
    rows = np.arange(len(view.done))
    compound, age = view.compound[rows, laps], np.nan_to_num(view.age[rows, laps])
    known = np.maximum(compound, 0)
    tyre = state.mean[OFFSET][known] + state.mean[WEAR][known] * age
    return state.levels() + np.where(compound >= 0, tyre, 0.0)


class Passing:
    """Chance that a car close behind gets past within the lap."""

    def __init__(self) -> None:
        self.weights = np.array([-1.0, -0.8, -1.0])  # intercept, gap, pace difference
        self.circuit = Carryover(0.0, 1.0)
        self.x: list[np.ndarray] = []
        self.y: list[np.ndarray] = []
        self.groups: list[tuple[int, str]] = []
        self.systems: dict[str, int] = {}
        self.holds = [0.6]  # gap at which followers settle, per race

    def add(self, weekend: Weekend, state: Tracked) -> None:
        view = weekend.race.full
        x, y, after = [], [], []
        for lap in range(3, view.done.max()):
            begin = view.cross[:, lap - 1]
            rows = np.flatnonzero(np.isfinite(view.cross[:, lap]) & np.isfinite(begin))
            order = rows[np.argsort(begin[rows])]
            pace = tyre_pace(state, view, np.full(len(view.done), lap))
            racing = view.clean[:, lap]
            for front, behind in zip(order, order[1:], strict=False):
                gap = begin[behind] - begin[front]
                if gap < CLOSE and racing[front] and racing[behind]:
                    x.append([1.0, gap, pace[behind] - pace[front]])
                    after.append(view.cross[behind, lap] - view.cross[front, lap])
                    y.append(after[-1] < 0)
        if len(y) >= 20:
            self.holds.append(float(np.quantile([a for a in after if a > 0], 0.15)))
            self.x.append(np.array(x))
            self.y.append(np.array(y, dtype=float))
            system = self.systems.setdefault(weekend.season.passing_system, len(self.systems))
            self.groups.append((system, weekend.race.meta.circuit))

    def refit(self) -> None:
        if not self.x:
            return
        self.weights = fit_logistic(np.concatenate(self.x), np.concatenate(self.y), self.weights)
        self.circuit = Carryover(0.0, 1.0)
        for x, y, group in zip(self.x, self.y, self.groups, strict=True):
            chance = expit(x @ self.weights)
            rate = (y.sum() + 1) / (chance.sum() + 1)
            shift = float(np.log(rate))
            self.circuit.add(shift, 1 / (y.sum() + 1), *group)
        self.circuit.refit()

    def expected(self, weekend: Weekend) -> tuple[float, float]:
        """How much easier passing is here than usual (log odds), and how unsure that is."""
        system = self.systems.get(weekend.season.passing_system, -1)
        shift, variance = self.circuit.predict(system, weekend.race.meta.circuit)
        return shift, float(np.sqrt(variance))

    def sample(self, weekend: Weekend, worlds: int, rng: np.random.Generator) -> np.ndarray:
        """Weights [world, 3] for this race. An unseen passing system stays fully uncertain."""
        shift, spread = self.expected(weekend)
        drawn = np.tile(self.weights, (worlds, 1))
        drawn[:, 0] += shift + rng.standard_normal(worlds) * spread
        return drawn


@dataclass
class StopChoice:
    """How teams actually stop, given what the traffic-free plan says a stop is worth."""

    weights: np.ndarray
    temperature: float = 2.0


def stop_features(gain: np.ndarray, age: np.ndarray, left: np.ndarray, status: np.ndarray,
                  legal: np.ndarray, pressed: np.ndarray, answered: np.ndarray) -> np.ndarray:
    """Inputs of the stop model; every argument has the same shape."""
    gain = np.clip(gain, -20.0, 20.0)
    return np.stack([
        np.ones_like(gain),
        np.minimum(gain, 0.0) / 5,
        np.maximum(gain, 0.0) / 5,
        age / 10,
        (age / 10) ** 2 / 5,
        left / 30,
        (left < 8).astype(float),
        (status == VSC).astype(float),
        (status == SC).astype(float),
        (status == SC) * np.clip(gain, -5.0, 5.0) / 5,
        legal.astype(float),
        pressed.astype(float),
        answered.astype(float),
    ], axis=-1)


def pressure(cross: np.ndarray, just_stopped: np.ndarray,
             lost: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Two reasons to stop now, for arrays [case, car].

    `cross` counts the whole loss of a stop on the last lap, `lost` is that loss.
    pressed: a car within PRESSED seconds behind could undercut. answered: a car that was
    within PRESSED seconds has just stopped.
    """
    order = np.argsort(cross, axis=1)
    begin = np.take_along_axis(cross, order, 1)
    recent = np.take_along_axis(just_stopped, order, 1)
    pressed = np.zeros(cross.shape, dtype=bool)
    answered = np.zeros(cross.shape, dtype=bool)
    with np.errstate(invalid="ignore"):
        np.put_along_axis(pressed, order[:, :-1],
                          (np.diff(begin, axis=1) < PRESSED) & ~recent[:, :-1], 1)
        # Where the car would be otherwise.
        before = begin - np.where(recent, np.take_along_axis(lost, order, 1), 0.0)
        hit = np.zeros(cross.shape, dtype=bool)
        for step in range(1, cross.shape[1] if recent.any() else 1):
            near = np.abs(before[:, step:] - begin[:, :-step]) < PRESSED
            hit[:, :-step] |= near & recent[:, step:]
    np.put_along_axis(answered, order, hit, 1)
    return pressed, answered


STOP_START = np.array([-4.0, 1.0, 1.0, 0.4, 0.0, 0.0, -1.0, 0.5, 1.0, 0.5, -0.5, 0.2, 0.2])


class Stops:
    """Chance that a car stops at the end of its current lap."""

    def __init__(self) -> None:
        self.choice = StopChoice(STOP_START.copy())
        self.x: list[np.ndarray] = []
        self.y: list[np.ndarray] = []

    def add(self, x: np.ndarray, y: np.ndarray) -> None:
        if len(y):
            self.x.append(x)
            self.y.append(y)

    def refit(self) -> None:
        if self.x:
            recent = [0.5 ** (i / 24) for i in range(len(self.x))][::-1]
            weights = np.concatenate([np.full(len(y), w)
                                      for y, w in zip(self.y, recent, strict=True)])
            self.choice.weights = fit_logistic(np.concatenate(self.x), np.concatenate(self.y),
                                               self.choice.weights, weights=weights)

    def chance(self, x: np.ndarray) -> np.ndarray:
        return expit(x @ self.choice.weights)


