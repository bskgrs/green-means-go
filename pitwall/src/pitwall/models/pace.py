"""Hierarchical lap-time model: the tracker with a prior that adapts to season and circuit."""

import numpy as np

from pitwall.data.store import Weekend
from pitwall.forecast import (
    PACE,
    PACE_ANY,
    PACE_HORIZONS,
    Forecast,
    Moment,
    Paper,
    Residuals,
    register,
)
from pitwall.models.effects import RaceEffects
from pitwall.models.tracker import dirty_air


@register
class Hierarchical:
    name = "hierarchical"
    kinds = ("car",)

    def __init__(self) -> None:
        self.effects = RaceEffects()
        self.residuals = Residuals()

    def fit(self, weekends: list[Weekend]) -> None:
        self.effects.fit(weekends)

    def update(self, weekend: Weekend, papers: dict[str, Paper]) -> None:
        self.effects.update(weekend)
        for target in (PACE, PACE_ANY):
            self.residuals.learn(target, papers["car"])

    def predict(self, weekend: Weekend, kind: str, moments: list[Moment]) -> Forecast:
        center = np.empty((len(moments), len(PACE_HORIZONS)))
        scale = np.empty_like(center)
        for i, m in enumerate(moments):
            state = self.effects.track(weekend, m.view)
            late = m.lap - state.lap  # laps the leader is ahead of this car
            following = dirty_air(m.view)[m.row, max(1, m.lap - 2):m.lap + 1].mean()
            for j, h in enumerate(PACE_HORIZONS):
                age, tyre = m.view.age[m.row, m.lap + 1], m.view.compound[m.row, m.lap + 1]
                center[i, j], scale[i, j] = state.lap_time(m.row, tyre, age + h - 1, h + late,
                                                           following)
        return (self.residuals.quantiles(PACE, center, scale)
                | self.residuals.quantiles(PACE_ANY, center, scale))


