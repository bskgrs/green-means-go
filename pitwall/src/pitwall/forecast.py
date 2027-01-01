"""What models are asked and how they answer."""

from dataclasses import dataclass, field
from functools import cached_property
from typing import Protocol

import numpy as np

from pitwall.data.race import Race, View
from pitwall.data.store import Weekend

LEVELS = np.round(np.arange(0.05, 0.96, 0.05), 2)
P10, P50, P90 = 1, 9, 17  # positions of the 10 %, 50 % and 90 % levels
PACE_HORIZONS = (1, 5, 10, 15)
PAIR_HORIZONS = (5, 10, 15)

# Targets: lap time if the car stays on this tyre under green, lap time whatever happens,
# whether the car in front is still in front, and the gap to the car behind (seconds).
PACE, PACE_ANY, AHEAD, GAP = "pace", "pace_any", "ahead", "gap"
# Not targets: the variables of each question [question, variable], and whether the car behind has
# got past since the line, by the live places [question]; nan without a live feed.
ROWS, PASSED = "rows", "passed"
# An answer nobody is asked for: which of the two stopped first within each horizon.
WHO_STOPPED = "who_stopped"
KINDS = {"car": (PACE, PACE_ANY), "pair": (AHEAD, GAP)}
HORIZONS = {PACE: PACE_HORIZONS, PACE_ANY: PACE_HORIZONS, AHEAD: PAIR_HORIZONS,
            GAP: PAIR_HORIZONS}


@dataclass(frozen=True)
class Moment:
    """A question asked at the end of `lap`: about one car, or two cars with `row` in front."""

    race: Race = field(repr=False)
    time: float
    lap: int
    row: int
    behind: int | None = None
    hide_stints: bool = False

    @cached_property
    def view(self) -> View:
        return self.race.at(self.time, self.hide_stints)


# Forecasts per target: probabilities [moment, horizon] for AHEAD,
# quantiles at LEVELS [moment, horizon, level] for the others.
# "<target>:center" and "<target>:scale" keep what a calibrated model learns from later.
Forecast = dict[str, np.ndarray]


@dataclass
class Paper:
    """One kind of question about a finished race, with answers and one model's forecast."""

    moments: list[Moment]
    answers: dict[str, np.ndarray]
    forecast: Forecast


class Model(Protocol):
    name: str
    kinds: tuple[str, ...]

    def fit(self, weekends: list[Weekend]) -> None:
        """Before a season: re-learn structural parameters from all finished races."""

    def update(self, weekend: Weekend, papers: dict[str, Paper]) -> None:
        """After a race: learn from it, given what this model had forecast for it."""

    def predict(self, weekend: Weekend, kind: str, moments: list[Moment]) -> Forecast:
        """Answer from `moment.view` only; `weekend` supplies rules and practice."""


class ForecastError(ValueError):
    """A model answered with something that is not a number."""


def require_finite(name: str, kind: str, forecast: Forecast, where: str = "") -> None:
    """Every question gets an answer: one that is not finite is an error, never a gap.

    A gap would drop the question for this model only, and make it look better than the others.
    """
    for target in KINDS[kind]:
        if target in forecast:
            said = np.isfinite(forecast[target])
            bad = ~said.all(axis=tuple(range(1, said.ndim)))
            if bad.any():
                raise ForecastError(f"{name} gave no finite {target} for {bad.sum()} of "
                                    f"{len(bad)} questions {where}".rstrip())


MODELS: dict[str, type] = {}


def register(cls: type) -> type:
    """Class decorator: makes a model available to the engine and the exam."""
    MODELS[cls.name] = cls
    return cls


def quantiles_of(values: np.ndarray, weights: np.ndarray | None = None) -> np.ndarray:
    """Weighted empirical quantiles at LEVELS."""
    order = np.argsort(values)
    weights = np.ones(len(values)) if weights is None else weights
    mass = np.cumsum(weights[order])
    return np.interp(LEVELS, (mass - 0.5 * weights[order]) / mass[-1], values[order])


def crps(quantiles: np.ndarray, truth: np.ndarray) -> np.ndarray:
    """Continuous ranked probability score from quantiles (twice the mean pinball loss)."""
    gap = truth[..., None] - quantiles
    return 2 * np.mean(np.maximum(LEVELS * gap, (LEVELS - 1) * gap), axis=-1)


class Residuals:
    """Turns point forecasts into quantiles using the model's own errors in past races."""

    def __init__(self, half_life: float = 12.0) -> None:
        self.half_life = half_life  # races
        self.races: dict[tuple[str, int], list[np.ndarray]] = {}

    def learn(self, target: str, paper: Paper) -> None:
        center, scale = paper.forecast[f"{target}:center"], paper.forecast[f"{target}:scale"]
        for h in range(center.shape[1]):
            error = (paper.answers[target][:, h] - center[:, h]) / scale[:, h]
            error = error[np.isfinite(error)]
            if len(error) >= 10:
                kept = quantiles_of(error)
                self.races.setdefault((target, h), []).append(kept)

    def quantiles(self, target: str, center: np.ndarray, scale: np.ndarray) -> Forecast:
        spread = np.empty((center.shape[1], len(LEVELS)))
        for h in range(center.shape[1]):
            past = self.races.get((target, h))
            if past:
                weights = 0.5 ** (np.arange(len(past))[::-1] / self.half_life)
                spread[h] = np.average(past, axis=0, weights=weights)
            else:
                spread[h] = np.interp(LEVELS, [0.05, 0.5, 0.95], [-1.64, 0, 1.64])
        return {target: center[..., None] + scale[..., None] * spread,
                f"{target}:center": center, f"{target}:scale": scale}
