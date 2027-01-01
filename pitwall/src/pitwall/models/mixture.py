"""Combines the other models. Weights move by themselves towards what worked recently."""

from dataclasses import dataclass, field

import numpy as np

from pitwall.forecast import (
    AHEAD,
    HORIZONS,
    KINDS,
    P10,
    P50,
    P90,
    WHO_STOPPED,
    Forecast,
    crps,
    require_finite,
)
from pitwall.models.stack import READER, Stack

WATCHED = 5  # races looked at by the drift alarm
SAFE = (0.70, 0.92)  # share of results inside P10-P90 that raises no alarm


@dataclass(frozen=True)
class Settings:
    """Chosen on past seasons, then frozen."""

    rate: float = 2.0  # how strongly a lower relative loss is rewarded
    memory: float = 0.85  # weight of a race against the race after it
    floor: float = 0.03  # no model is ever written off
    restart: float = 0.3  # share of what was learned that a new season keeps
    equal: bool = False  # ignore the losses: plain average, as a reference
    stacked: bool = False  # who is ahead comes from `Stack` instead of the average
    plain: dict[str, tuple[str, ...]] = field(default_factory=dict)  # target -> equal mean of these


@dataclass
class Mixture:
    """Not a registered model: it needs the forecasts of the others."""

    settings: Settings = field(default_factory=Settings)
    losses: dict[tuple[str, str], np.ndarray] = field(default_factory=dict)
    inside: dict[str, list[np.ndarray]] = field(default_factory=dict)
    widen: dict[str, np.ndarray] = field(default_factory=dict)
    stack: Stack = field(default_factory=Stack)

    def new_season(self) -> None:
        for key in self.losses:
            self.losses[key] = self.losses[key] * self.settings.restart

    def weights(self, target: str, names: list[str]) -> np.ndarray:
        """[model, horizon], summing to one over models."""
        if target in self.settings.plain:
            used = np.isin(names, self.settings.plain[target])
            if used.sum() != len(self.settings.plain[target]):
                raise ValueError(f"{target} needs {self.settings.plain[target]}, got {names}.")
            return np.repeat(used[:, None] / used.sum(), len(HORIZONS[target]), 1)
        zero = np.zeros(len(HORIZONS[target]))
        total = np.array([self.losses.get((target, name), zero) for name in names])
        if self.settings.equal:
            total = np.zeros_like(total)
        raw = np.exp(-self.settings.rate * (total - total.min(0)))
        share = raw / raw.sum(0)
        floor = self.settings.floor
        return floor + (1 - floor * len(names)) * share

    def combine(self, kind: str, forecasts: dict[str, Forecast],
                described: Forecast | None = None) -> Forecast:
        """`forecasts` holds this kind of forecast of each model that can answer it.

        `described` holds the variables of pair questions, needed when `stacked`.
        """
        names, result = sorted(set(forecasts) - {READER}), {}
        for target in KINDS[kind]:
            if target == AHEAD and self.settings.stacked:
                result[target] = self.stack.ahead(_needed(described), forecasts)
                continue
            weights = self.weights(target, names)
            stacked = np.stack([forecasts[name][target] for name in names])
            if target == AHEAD:
                result[target] = np.einsum("mh,mnh->nh", weights, stacked)
                continue
            mixed = np.einsum("mh,mnhq->nhq", weights, stacked)
            middle = mixed[..., P50:P50 + 1]
            stretch = self.widen.get(target, np.ones(mixed.shape[1]))[:, None]
            result[target] = middle + (mixed - middle) * stretch
        return result

    def learn(self, kind: str, answers: dict[str, np.ndarray], forecasts: dict[str, Forecast],
              mixed: Forecast, described: Forecast | None = None) -> None:
        """After a race: score what every model had said, relative to the field of models."""
        names = sorted(set(forecasts) - {READER})
        for name in names:
            require_finite(name, kind, forecasts[name])
        if self.settings.stacked and AHEAD in KINDS[kind]:
            self.stack.learn(_needed(described), forecasts, answers[AHEAD], answers[WHO_STOPPED])
        for target in KINDS[kind]:
            truth = answers[target]
            loss = np.array([_loss(target, forecasts[name][target], truth) for name in names])
            relative = loss / np.maximum(loss.mean(0), 1e-9) - 1
            relative = np.where(np.isfinite(relative), relative, 0.0)
            for name, value in zip(names, relative, strict=True):
                before = self.losses.get((target, name), np.zeros(truth.shape[1]))
                self.losses[target, name] = self.settings.memory * before + value
            if target != AHEAD:
                self._watch(target, truth, mixed[target])

    def _watch(self, target: str, truth: np.ndarray, quantiles: np.ndarray) -> None:
        """Drift alarm: when recent results leave the intervals too often, widen them."""
        known = np.isfinite(truth)
        hit = (truth >= quantiles[..., P10]) & (truth <= quantiles[..., P90])
        with np.errstate(invalid="ignore"):
            share = np.where(known.sum(0) >= 10, (hit & known).sum(0) / known.sum(0), np.nan)
        recent = self.inside.setdefault(target, [])
        recent.append(share)
        del recent[:-WATCHED]
        stretch = self.widen.get(target, np.ones(truth.shape[1])).copy()
        if len(recent) == WATCHED:
            for h, values in enumerate(np.array(recent).T):
                values = values[np.isfinite(values)]
                if len(values) >= 3:
                    middle = np.median(values)
                    if middle < SAFE[0]:
                        stretch[h] = min(stretch[h] * 1.15, 3.0)
                    else:
                        stretch[h] = max(1.0, stretch[h] / 1.08)
        self.widen[target] = stretch

    def alarms(self) -> list[str]:
        """Targets whose intervals are being widened right now."""
        return [f"{target} +{HORIZONS[target][h]}" for target, stretch in self.widen.items()
                for h in np.flatnonzero(stretch > 1.001)]


def _needed(described: Forecast | None) -> Forecast:
    if not described:
        raise ValueError("A stacked forecast needs the variables of every question.")
    return described


def _loss(target: str, forecast: np.ndarray, truth: np.ndarray) -> np.ndarray:
    """[horizon] Mean over the questions with an answer; nan where a race has none."""
    with np.errstate(invalid="ignore"):
        loss = (forecast - truth) ** 2 if target == AHEAD else crps(forecast, truth)
    known = np.isfinite(loss)
    count = known.sum(0)
    return np.divide(np.where(known, loss, 0).sum(0), count, out=np.full(count.shape, np.nan),
                     where=count > 0)
