"""Simple rivals. Every learned model has to beat these on the same questions."""

from collections.abc import Iterable

import numpy as np
from scipy.optimize import minimize
from scipy.special import expit

from pitwall.data.race import DRY
from pitwall.data.store import Weekend
from pitwall.forecast import (
    AHEAD,
    GAP,
    LEVELS,
    PACE,
    PACE_ANY,
    PACE_HORIZONS,
    PAIR_HORIZONS,
    Forecast,
    Moment,
    Paper,
    Residuals,
    register,
)


def recent_clean(moment: Moment, count: int) -> np.ndarray:
    """The car's latest clean lap times, newest last."""
    view = moment.view
    laps = np.flatnonzero(view.clean[moment.row])
    if not len(laps):
        laps = np.flatnonzero(np.isfinite(view.lap_time[moment.row]))
    return view.lap_time[moment.row, laps[-count:]]


class _Pace:
    kinds = ("car",)

    def __init__(self) -> None:
        self.residuals = Residuals()

    def point(self, moment: Moment) -> float:
        raise NotImplementedError

    def fit(self, weekends: list[Weekend]) -> None:
        """Nothing structural to learn."""

    def update(self, weekend: Weekend, papers: dict[str, Paper]) -> None:
        for target in (PACE, PACE_ANY):
            self.residuals.learn(target, papers["car"])

    def predict(self, weekend: Weekend, kind: str, moments: list[Moment]) -> Forecast:
        point = np.array([self.point(m) for m in moments])
        center = np.repeat(point[:, None], len(PACE_HORIZONS), axis=1)
        one = np.ones_like(center)
        return (self.residuals.quantiles(PACE, center, one)
                | self.residuals.quantiles(PACE_ANY, center, one))


@register
class LastLap(_Pace):
    """The last clean lap, corrected by the median error this made in past races."""

    name = "last_lap"

    def point(self, moment: Moment) -> float:
        return recent_clean(moment, 1)[0]


@register
class LastLapDriven(_Pace):
    """The last lap exactly as driven, with traffic, stops and safety cars; no correction."""

    name = "last_lap_driven"

    def predict(self, weekend: Weekend, kind: str, moments: list[Moment]) -> Forecast:
        last = np.array([m.view.lap_time[m.row, m.lap] for m in moments])
        last = np.where(np.isfinite(last), last, [recent_clean(m, 1)[0] for m in moments])
        flat = np.tile(last[:, None, None], (1, len(PACE_HORIZONS), len(LEVELS)))
        return {PACE: flat, PACE_ANY: flat}

    def update(self, weekend: Weekend, papers: dict[str, Paper]) -> None:
        """Nothing to learn."""


@register
class MeanOfFive(_Pace):
    name = "mean_of_5"

    def point(self, moment: Moment) -> float:
        return recent_clean(moment, 5).mean()


@register
class Smoothed(_Pace):
    """Exponential smoothing; the smoothing factor is refitted every season."""

    name = "smoothed"

    def __init__(self) -> None:
        super().__init__()
        self.alpha = 0.5

    def fit(self, weekends: list[Weekend]) -> None:
        series = [view.lap_time[row, np.flatnonzero(view.clean[row])]
                  for view in (w.race.full for w in weekends) for row in range(len(view.done))]
        series = [s for s in series if len(s) > 10]
        if series:
            grid = np.arange(0.1, 1.01, 0.1)
            self.alpha = float(min(grid, key=lambda a: _smoothing_error(series, a)))

    def point(self, moment: Moment) -> float:
        value = 0.0
        times = recent_clean(moment, 25)
        for i, lap in enumerate(times):
            value = lap if i == 0 else value + self.alpha * (lap - value)
        return value


def _smoothing_error(series: Iterable[np.ndarray], alpha: float) -> float:
    total, count = 0.0, 0
    for times in series:
        value = times[0]
        for i in range(1, len(times) - 5):
            value += alpha * (times[i] - value)
            total += abs(times[i + 5] - value)
            count += 1
    return total / max(count, 1)


class _Pair:
    kinds = ("pair",)

    def __init__(self) -> None:
        self.residuals = Residuals()

    def update(self, weekend: Weekend, papers: dict[str, Paper]) -> None:
        self.residuals.learn(GAP, papers["pair"])
        self.learn(papers["pair"])

    def fit(self, weekends: list[Weekend]) -> None:
        """Everything is learned race by race."""

    def gap(self, moments: list[Moment]) -> np.ndarray:
        gaps = np.array([m.view.cross[m.behind, m.lap] - m.view.cross[m.row, m.lap]
                         for m in moments])
        return np.repeat(gaps[:, None], len(PAIR_HORIZONS), axis=1)


@register
class SameOrder(_Pair):
    """The order stays; the probability is how often it stayed in past races."""

    name = "same_order"

    def __init__(self) -> None:
        super().__init__()
        self.kept = np.full((len(PAIR_HORIZONS), 2), [[3.0, 1.0]])

    def learn(self, paper: Paper) -> None:
        for h in range(len(PAIR_HORIZONS)):
            ahead = paper.answers[AHEAD][:, h]
            ahead = ahead[np.isfinite(ahead)]
            self.kept[h] += [ahead.sum(), (1 - ahead).sum()]

    def predict(self, weekend: Weekend, kind: str, moments: list[Moment]) -> Forecast:
        center = self.gap(moments)
        share = self.kept[:, 0] / self.kept.sum(1)
        return {AHEAD: np.tile(share, (len(moments), 1))} | self.residuals.quantiles(
            GAP, center, np.ones_like(center))


def tyre_features(moments: list[Moment]) -> np.ndarray:
    """Gap, tyre age difference and compounds of both cars on their next lap."""
    rows = []
    for m in moments:
        view, lap = m.view, m.lap + 1
        gap = view.cross[m.behind, m.lap] - view.cross[m.row, m.lap]
        ages = np.nan_to_num([view.age[m.row, lap], view.age[m.behind, lap]])
        kinds = np.zeros((2, DRY))
        for i, row in enumerate((m.row, m.behind)):
            if 0 <= view.compound[row, lap] < DRY:
                kinds[i, view.compound[row, lap]] = 1
        rows.append([1.0, gap, (ages[0] - ages[1]) / 10, *(kinds[0] - kinds[1])])
    return np.array(rows)


@register
class TyreLogistic(_Pair):
    """Logistic regression on gap, tyre age difference and compounds."""

    name = "tyre_logistic"

    def __init__(self) -> None:
        super().__init__()
        self.x: list[np.ndarray] = []
        self.y: list[np.ndarray] = []
        self.gaps: list[np.ndarray] = []
        width = 6
        self.weights = np.zeros((len(PAIR_HORIZONS), width))
        self.weights[:, 0] = 1.0
        self.slopes = np.zeros((len(PAIR_HORIZONS), width))
        self.slopes[:, 1] = 1.0

    def learn(self, paper: Paper) -> None:
        self.x.append(tyre_features(paper.moments))
        self.y.append(paper.answers[AHEAD])
        self.gaps.append(paper.answers[GAP])
        x, y, gaps = (np.concatenate(v) for v in (self.x, self.y, self.gaps))
        for h in range(len(PAIR_HORIZONS)):
            ok = np.isfinite(y[:, h])
            self.weights[h] = fit_logistic(x[ok], y[ok, h], self.weights[h])
            near = ok & (np.abs(gaps[:, h]) < 40)
            ridge = x[near].T @ x[near] + np.eye(x.shape[1])
            self.slopes[h] = np.linalg.solve(ridge, x[near].T @ gaps[near, h])

    def predict(self, weekend: Weekend, kind: str, moments: list[Moment]) -> Forecast:
        x = tyre_features(moments)
        center = x @ self.slopes.T
        return {AHEAD: expit(x @ self.weights.T)} | self.residuals.quantiles(
            GAP, center, np.ones_like(center))


def fit_logistic(x: np.ndarray, y: np.ndarray, start: np.ndarray, ridge: float = 1.0,
                 weights: np.ndarray | None = None) -> np.ndarray:
    """Ridge logistic regression; the first column is an unpenalised intercept."""
    penalty = np.full(x.shape[1], ridge)
    penalty[0] = 1e-6
    w = np.ones(len(y)) if weights is None else weights

    def loss(beta: np.ndarray) -> tuple[float, np.ndarray]:
        z = x @ beta
        value = w @ (np.logaddexp(0, z) - y * z) + 0.5 * penalty @ beta ** 2
        return value, x.T @ (w * (expit(z) - y)) + penalty * beta

    return minimize(loss, start, jac=True, method="L-BFGS-B").x
