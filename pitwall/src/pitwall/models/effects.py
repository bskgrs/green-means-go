"""Season-adaptive prior for the lap-time tracker: hierarchy over races plus practice runs."""

from collections.abc import Callable
from dataclasses import replace

import numpy as np
import polars as pl
from scipy.optimize import minimize

from pitwall.data.race import DRY, View
from pitwall.data.store import Weekend
from pitwall.models.carryover import Carryover
from pitwall.models.tracker import (
    EFFECTS,
    NAMES,
    WEAR,
    WIDE_MEAN,
    WIDE_SD,
    Noise,
    Tracked,
    measure,
    track,
)

LONG_RUN = 6  # laps in a practice run before it says something about wear
MIN_RUNS = 3
FITTED = ("lap", "track_step", "car_step", "shared_lap")  # noise levels learned from races


def practice_wear(weekend: Weekend) -> np.ndarray:
    """Lap-time growth per lap in practice long runs, per slick (nan when not shown).

    Contains fuel burn and driver management, so it is only used through its learned
    relation to race wear.
    """
    slopes: list[list[float]] = [[] for _ in range(DRY)]
    names = weekend.season.dry
    for session in weekend.practice:
        stints = session["stints"].drop_nulls(["lap_start", "lap_end"])
        laps = session["laps"].drop_nulls("lap_duration")
        for driver, first, last, compound in stints.select(
                "driver_number", "lap_start", "lap_end", "compound").iter_rows():
            if compound not in names or last - first + 1 < LONG_RUN:
                continue
            run = laps.filter((pl.col("driver_number") == driver)
                              & pl.col("lap_number").is_between(first, last)
                              & ~pl.col("is_pit_out_lap").fill_null(False))
            times, numbers = run["lap_duration"].to_numpy(), run["lap_number"].to_numpy()
            if len(times) < LONG_RUN:
                continue
            steady = times < 1.02 * np.median(times)
            if steady.sum() >= LONG_RUN and times[steady].std() < 1.0:
                slopes[names.index(compound)].append(
                    np.polyfit(numbers[steady], times[steady], 1)[0])
    return np.array([np.median(s) if len(s) >= MIN_RUNS else np.nan for s in slopes])


class TeamPace:
    """How fast each team is expected to be, seconds per lap against the median car.

    A filter over races. The spreads were measured on 2023-2024: a team's level hardly drifts
    within a season, moves a lot between seasons, and each race and driver adds its own part.
    """

    TEAMS, SEASON, DRIFT, RACE, DRIVER = 0.70, 0.55, 0.05, 0.30, 0.29
    MIN_LAPS = 15

    def __init__(self) -> None:
        self.known: dict[str, tuple[int, float, float]] = {}  # season, mean, variance

    def _now(self, team: str, season: int) -> tuple[float, float]:
        if team not in self.known:
            return 0.0, self.TEAMS ** 2
        year, mean, variance = self.known[team]
        if season < year:
            raise ValueError(f"{team}: learned from {year}, asked about {season}")
        moved = self.SEASON ** 2 * (season - year)
        return mean, min(variance + self.DRIFT ** 2 + moved, self.TEAMS ** 2)

    def add(self, weekend: Weekend, state: Tracked) -> None:
        race, season = weekend.race, weekend.season.year
        enough = race.full.clean.sum(1) >= self.MIN_LAPS
        if enough.sum() < 5:
            return
        level = state.levels() - np.median(state.levels()[enough])
        for team in set(race.teams):
            cars = [i for i, name in enumerate(race.teams) if name == team and enough[i]]
            if cars:
                mean, variance = self._now(team, season)
                noise = self.RACE ** 2 + self.DRIVER ** 2 / len(cars)
                gain = variance / (variance + noise)
                self.known[team] = (season, mean + gain * (level[cars].mean() - mean),
                                    (1 - gain) * variance)

    def prior(self, weekend: Weekend) -> tuple[np.ndarray, np.ndarray]:
        """Expected level of every car and its variance."""
        found = np.array([self._now(t, weekend.season.year) for t in weekend.race.teams])
        return found[:, 0], found[:, 1] + self.RACE ** 2 + self.DRIVER ** 2


class RaceEffects:
    """Learns the tracker's race-wide effects from race to race."""

    def __init__(self) -> None:
        self.noise = Noise()
        self.reset()

    def reset(self) -> None:
        self.effects = [Carryover(m, s) for m, s in zip(WIDE_MEAN, WIDE_SD, strict=True)]
        self.practice: list[tuple[float, float]] = []  # (practice growth, race wear + trend)
        self.priors: dict[str, tuple[np.ndarray, np.ndarray]] = {}
        self.teams = TeamPace()

    def fit(self, weekends: list[Weekend],
            before: Callable[[Weekend], None] = lambda weekend: None,
            after: Callable[[Weekend], None] = lambda weekend: None) -> None:
        """Learn past races in order: `before` runs with only the earlier races learned, `after`
        with this one too. Noise levels are measured once, on all of them."""
        self.reset()
        if len(weekends) >= 6:
            self.noise = fit_noise([w.race.full for w in weekends[-24:]], self.noise)
        season = None
        for weekend in weekends:
            if season not in (None, weekend.season.year):
                self.refit()
            season = weekend.season.year
            before(weekend)
            self.update(weekend)
            after(weekend)
        self.refit()

    def refit(self) -> None:
        """Re-estimate how far effects carry over; done between seasons."""
        for effect in self.effects:
            effect.refit()
        self.priors.clear()

    def update(self, weekend: Weekend) -> None:
        self.priors.clear()
        state = measure(weekend.race.full, self.noise)
        mean, cov = state.mean[EFFECTS], state.cov[EFFECTS, EFFECTS]
        meta = weekend.race.meta
        for i, effect in enumerate(self.effects):
            effect.add(mean[i], cov[i, i], meta.year, meta.circuit)
        self.teams.add(weekend, state)
        for tyre, growth in enumerate(practice_wear(weekend)):
            wear = WEAR.start - 1 + tyre
            if np.isfinite(growth) and cov[wear, wear] < 0.03 ** 2:
                self.practice.append((growth, mean[wear] + mean[0]))

    def prior(self, weekend: Weekend) -> tuple[np.ndarray, np.ndarray]:
        meta = weekend.race.meta
        found = [effect.predict(meta.year, meta.circuit) for effect in self.effects]
        mean = np.array([m for m, _ in found])
        variance = np.array([v for _, v in found])
        if len(self.practice) >= 15:
            x, y = np.array(self.practice).T
            slope, base = np.polyfit(x, y, 1)
            error = np.var(y - base - slope * x) * len(x) / (len(x) - 2)
            for tyre, growth in enumerate(practice_wear(weekend)):
                if np.isfinite(growth):
                    i = WEAR.start - 1 + tyre
                    gain = variance[i] / (variance[i] + error)
                    mean[i] += gain * (base + slope * growth - mean[0] - mean[i])
                    variance[i] *= 1 - gain
        return mean, np.diag(variance)

    def track(self, weekend: Weekend, view: View) -> Tracked:
        if weekend.key not in self.priors:
            self.priors[weekend.key] = self.prior(weekend)
        return track(view, *self.priors[weekend.key], self.noise, self.teams.prior(weekend))

    def summary(self) -> dict[str, np.ndarray | None]:
        return {name: e.spreads for name, e in zip(NAMES, self.effects, strict=True)}


def fit_noise(views: list[View], start: Noise) -> Noise:
    """`start` with the FITTED levels that best predict each lap from the laps before it."""
    dry = [v for v in views if not (v.compound[:, 1:] >= DRY).any()][-10:]
    if not dry:
        return start
    prior = WIDE_MEAN, np.diag(WIDE_SD ** 2)

    def fitted(log: np.ndarray) -> Noise:
        return replace(start, **dict(zip(FITTED, np.exp(log).tolist(), strict=True)))

    def loss(log: np.ndarray) -> float:
        noise = fitted(log)
        return sum(-track(v, *prior, noise).evidence for v in dry)

    found = minimize(loss, np.log([getattr(start, name) for name in FITTED]), method="Nelder-Mead",
                     options={"maxiter": 90, "xatol": 0.05, "fatol": 1.0})
    return fitted(found.x)


