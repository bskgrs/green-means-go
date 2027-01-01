"""Pair forecasts from simulated races, recalibrated on past races."""

import numpy as np
from scipy.special import expit, logit

from pitwall.data.store import Weekend
from pitwall.forecast import (
    AHEAD,
    GAP,
    LEVELS,
    P10,
    P50,
    P90,
    PAIR_HORIZONS,
    Forecast,
    ForecastError,
    Moment,
    Paper,
    Residuals,
    register,
)
from pitwall.models.simple import fit_logistic
from pitwall.sim.engine import Racing
from pitwall.sim.race import simulate

WORLDS = 300
NEARBY = 60.0  # seconds: cars further away cannot influence the pair within 15 laps


@register
class Simulator:
    name = "simulator"
    kinds = ("pair",)

    def __init__(self) -> None:
        self.racing = Racing()
        self.residuals = Residuals()
        self.trust = np.tile([0.0, 1.0], (len(PAIR_HORIZONS), 1))
        self.said: list[np.ndarray] = []
        self.true: list[np.ndarray] = []

    def fit(self, weekends: list[Weekend]) -> None:
        self.racing.fit(weekends)

    def update(self, weekend: Weekend, papers: dict[str, Paper]) -> None:
        self.racing.update(weekend)
        paper = papers["pair"]
        self.residuals.learn(GAP, paper)
        self.said.append(paper.forecast["raw_ahead"])
        self.true.append(paper.answers[AHEAD])
        said, true = np.concatenate(self.said[-40:]), np.concatenate(self.true[-40:])
        for h in range(len(PAIR_HORIZONS)):
            ok = np.isfinite(true[:, h])
            x = np.column_stack([np.ones(ok.sum()), logit(said[ok, h])])
            self.trust[h] = fit_logistic(x, true[ok, h], self.trust[h])

    def predict(self, weekend: Weekend, kind: str, moments: list[Moment]) -> Forecast:
        ahead = np.empty((len(moments), len(PAIR_HORIZONS)))
        center, scale = np.empty_like(ahead), np.empty_like(ahead)
        for i, moment in enumerate(moments):
            gaps = self.gaps(weekend, moment)
            ahead[i] = (gaps > 0).mean(0) * 0.98 + 0.01
            found = np.quantile(gaps, LEVELS[[P10, P50, P90]], axis=0)
            center[i], scale[i] = found[1], (found[2] - found[0]) / 2.56 + 0.3
        chance = expit(self.trust[:, 0] + self.trust[:, 1] * logit(ahead))
        return {AHEAD: chance, "raw_ahead": ahead} | self.residuals.quantiles(GAP, center, scale)

    def gaps(self, weekend: Weekend, moment: Moment) -> np.ndarray:
        """Simulated gap between the pair [world, horizon]."""
        view = moment.view
        rng = np.random.default_rng([weekend.race.meta.session_key, moment.lap, moment.row])
        state = self.racing.effects.track(weekend, view)
        last = view.cross[np.arange(len(view.done)), view.done]
        near = np.abs(last - view.cross[moment.row, moment.lap]) < NEARBY
        near &= view.running & (view.done >= moment.lap - 1)
        near[[moment.row, moment.behind]] = True
        cars = np.flatnonzero(near)
        plan = self.racing.plan(weekend, state, view)
        world = self.racing.world(weekend, state, cars, WORLDS, rng)
        final = moment.lap + PAIR_HORIZONS[-1]
        cross = simulate(self.racing.grid(weekend, view, cars, plan), world, plan, final, rng)
        front, behind = np.searchsorted(cars, [moment.row, moment.behind])
        laps = moment.lap + np.array(PAIR_HORIZONS)
        gaps = cross[:, behind][:, laps] - cross[:, front][:, laps]
        if not np.isfinite(gaps).all():  # `gaps > 0` would quietly read as "surely passed"
            raise ForecastError(f"{weekend.key}: no simulated gap between cars {moment.row} and "
                                f"{moment.behind} after lap {moment.lap}")
        return gaps
