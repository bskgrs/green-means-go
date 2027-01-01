"""Form of drivers, teams, power units and circuits: what earlier races say about the next.

Every number is a shrunk average with a half-life, so a name that is new, or old but not seen
for long, starts at the average of the field. Values are relative to the field of their own
race. Between seasons the evidence is thinned: how much is kept differs by kind and is one of
the things the experiments measure.
"""

from dataclasses import dataclass, field

import numpy as np

from pitwall.data.pits import CHANGE, visits
from pitwall.data.race import DRY, GREEN, RED, View
from pitwall.data.store import Weekend
from pitwall.models.tracker import WEAR, Noise, Tracked, measure
from pitwall.sim.parts import NOT_A_STOP, stop_losses

MIN_LAPS = 10


@dataclass
class Average:
    """Shrunk, fading mean of a noisy number for many names."""

    prior: float  # value of an unknown name
    strength: float  # how many observations the prior is worth
    half_life: float  # races of the same name
    kept: float = 1.0  # share of the evidence that survives a change of season
    total: dict[str, float] = field(default_factory=dict)
    weight: dict[str, float] = field(default_factory=dict)
    season: dict[str, int] = field(default_factory=dict)

    def add(self, name: str, value: float, season: int) -> None:
        if not np.isfinite(value):
            return
        fade = 0.5 ** (1 / self.half_life) * self._aged(name, season)
        self.total[name] = self.total.get(name, 0.0) * fade + value
        self.weight[name] = self.weight.get(name, 0.0) * fade + 1.0
        self.season[name] = season

    def _aged(self, name: str, season: int) -> float:
        return self.kept ** max(season - self.season.get(name, season), 0)

    def get(self, name: str, season: int) -> float:
        aged = self._aged(name, season)
        have = self.weight.get(name, 0.0) * aged
        return (self.total.get(name, 0.0) * aged + self.prior * self.strength) \
            / (have + self.strength)

    def seen(self, name: str, season: int) -> float:
        return self.weight.get(name, 0.0) * self._aged(name, season)


class Form:
    """Memory over races. `kept` scales how much evidence survives a change of season."""

    def __init__(self, kept: float = 1.0) -> None:
        self.driver = {"pace": Average(0.0, 2.0, 12, 0.5 * kept),
                       "vs_mate": Average(0.0, 4.0, 30, 0.8 * kept),
                       "wear": Average(0.0, 6.0, 30, 0.7 * kept),
                       "start": Average(0.0, 6.0, 30, 0.8 * kept),
                       "retires": Average(0.10, 10.0, 40, 0.8 * kept)}
        self.team = {"pace": Average(0.0, 1.5, 10, 0.3 * kept),
                     "retires": Average(0.10, 12.0, 24, 0.5 * kept),
                     "stop_loss": Average(0.0, 3.0, 12, 0.5 * kept),
                     "stop_spread": Average(1.5, 5.0, 24, 0.7 * kept),
                     "stop_lap": Average(0.0, 5.0, 20, 0.5 * kept)}
        self.unit = {"pace": Average(0.0, 3.0, 12, 0.2 * kept),
                     "trap": Average(0.0, 2.0, 12, 0.2 * kept),
                     "retires": Average(0.10, 20.0, 24, 0.5 * kept)}
        self.place = {"stops": Average(1.5, 1.0, 3, 0.8),
                      "first_stop": Average(0.38, 1.0, 3, 0.8),
                      "retires": Average(0.10, 3.0, 6, 0.9)}
        self.races: dict[str, int] = {}
        self.noise = Noise()

    def update(self, weekend: Weekend) -> None:
        race, full, year = weekend.race, weekend.race.full, weekend.season.year
        state = measure(full, self.noise)
        teams, units = weekend.team_ids, weekend.power_units
        enough = full.clean.sum(1) >= MIN_LAPS
        level = np.where(enough, state.levels(), np.nan)
        level -= np.nanmedian(level) if enough.any() else 0.0
        wear = _own_wear(full, state)
        start = race.grid - _position(full, 1)
        retired = full.retired
        for car, name in enumerate(race.names):
            self.races[name] = self.races.get(name, 0) + 1
            mates = [i for i, t in enumerate(teams) if t == teams[car] and i != car]
            self.driver["pace"].add(name, level[car], year)
            if mates and np.isfinite(level[mates]).any():
                self.driver["vs_mate"].add(name, level[car] - np.nanmean(level[mates]), year)
            self.driver["wear"].add(name, wear[car], year)
            self.driver["start"].add(name, start[car], year)
            self.driver["retires"].add(name, float(retired[car]), year)
            self.team["retires"].add(teams[car], float(retired[car]), year)
            self.unit["retires"].add(units[car], float(retired[car]), year)
        for names, table in ((teams, self.team), (units, self.unit)):
            for name in sorted(set(names)):
                cars = [i for i, n in enumerate(names) if n == name]
                if np.isfinite(level[cars]).any():
                    table["pace"].add(name, float(np.nanmean(level[cars])), year)
        self._traps(weekend, units, year)
        self._stops(full, teams, year)
        self._place(weekend, full, retired, year)

    def _traps(self, weekend: Weekend, units: list[str], year: int) -> None:
        trap = weekend.before["quali_trap"]
        for name in sorted(set(units)):
            cars = [i for i, n in enumerate(units) if n == name]
            if np.isfinite(trap[cars]).any():
                self.unit["trap"].add(name, float(np.nanmean(trap[cars])), year)

    def _stops(self, full: View, teams: list[str], year: int) -> None:
        losses = [(row, loss) for status, loss, _, row in stop_losses(full) if status == GREEN]
        if len(losses) >= 6:
            middle = np.median([loss for _, loss in losses])
            for row, loss in losses:
                if loss - middle < NOT_A_STOP:
                    own = float(np.clip(loss - middle, -4, 8))
                    self.team["stop_loss"].add(teams[row], own, year)
                    self.team["stop_spread"].add(teams[row], abs(own), year)
        firsts = {}
        for visit in visits(full):
            if visit.kind == CHANGE and visit.lap > 2 and full.lap_status[visit.row, visit.lap] \
                    == GREEN:
                firsts.setdefault(visit.row, visit.lap)
        if len(firsts) >= 6:
            middle = np.median(list(firsts.values()))
            for row, lap in firsts.items():
                self.team["stop_lap"].add(teams[row], (lap - middle) / full.meta.laps, year)

    def _place(self, weekend: Weekend, full: View, retired: np.ndarray, year: int) -> None:
        circuit, laps = weekend.race.meta.circuit, weekend.race.meta.laps
        slick = ~(full.compound[:, 1:] >= DRY).any()
        finished = full.done >= full.done.max() - 3
        if slick and finished.any() and not (full.lap_status == RED).any():
            self.place["stops"].add(circuit, float(full.changed[finished].sum(1).mean()), year)
            first = [np.flatnonzero(row).min() for row in full.changed[finished] if row.any()]
            if first:
                self.place["first_stop"].add(circuit, float(np.median(first)) / laps, year)
        self.place["retires"].add(circuit, float(retired.mean()), year)

    def cars(self, weekend: Weekend) -> dict[str, np.ndarray]:
        """Known before the start, per car."""
        race, year = weekend.race, weekend.season.year
        teams, units = weekend.team_ids, weekend.power_units
        out = {f"driver_{k}": np.array([a.get(n, year) for n in race.names])
               for k, a in self.driver.items()}
        out |= {f"team_{k}": np.array([a.get(n, year) for n in teams])
                for k, a in self.team.items()}
        out |= {f"unit_{k}": np.array([a.get(n, year) for n in units])
                for k, a in self.unit.items()}
        out["driver_races"] = np.array([min(self.races.get(n, 0), 60) for n in race.names])
        out["team_sd"] = 1 / np.sqrt(1 + np.array([self.team["pace"].seen(n, year)
                                                   for n in teams]))
        return out | weekend.before

    def circuit(self, weekend: Weekend) -> dict[str, float]:
        circuit, year = weekend.race.meta.circuit, weekend.season.year
        return {f"circuit_{k}": a.get(circuit, year) for k, a in self.place.items()} \
            | {"lap_length": weekend.lap_length}


def _position(view: View, lap: int) -> np.ndarray:
    cross = view.cross[:, lap]
    order = np.argsort(np.argsort(np.where(np.isfinite(cross), cross, np.inf))) + 1.0
    return np.where(np.isfinite(cross), order, np.nan)


def _own_wear(view: View, state: Tracked) -> np.ndarray:
    """How much faster than the field each car's laps got slower with tyre age, s per lap."""
    out = np.full(len(view.done), np.nan)
    laps = np.arange(view.cross.shape[1])
    times = np.where(view.clean, view.lap_time, np.nan)
    for car in range(len(out)):
        slopes, weights = [], []
        starts = [1, *np.flatnonzero(view.changed[car])]
        for begin, end in zip(starts, [*starts[1:], view.done[car] + 1], strict=True):
            ok = np.flatnonzero(np.isfinite(times[car]) & (laps >= begin) & (laps < end)
                                & (view.compound[car] >= 0) & (view.compound[car] < DRY))
            if len(ok) < 8:
                continue
            tyre = view.compound[car, ok]
            expected = state.mean[0] + state.mean[1] * (ok - state.lap) \
                + state.mean[WEAR][tyre] * view.age[car, ok]
            slopes.append(np.polyfit(ok, times[car, ok] - expected, 1)[0])
            weights.append(len(ok))
        if slopes:
            out[car] = np.average(slopes, weights=weights)
    return out
