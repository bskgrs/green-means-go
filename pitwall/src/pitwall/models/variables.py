"""Writes down every variable of a question. Forecasts nothing: `Stack` learns from the rows."""

import numpy as np

from pitwall.data.store import Weekend
from pitwall.features import Describer, pair_names, pair_row
from pitwall.forecast import PASSED, ROWS, Forecast, Moment, Paper, register
from pitwall.models.form import Form
from pitwall.sim.engine import Racing


@register
class Variables:
    name = "variables"
    kinds = ("pair",)

    def __init__(self) -> None:
        self.racing, self.form = Racing(), Form()

    def fit(self, weekends: list[Weekend]) -> None:
        self.racing.fit(weekends)

    def update(self, weekend: Weekend, papers: dict[str, Paper]) -> None:
        self.racing.update(weekend)
        self.form.update(weekend)

    def predict(self, weekend: Weekend, kind: str, moments: list[Moment]) -> Forecast:
        describer = Describer(weekend, self.racing, self.form)
        rows, passed = np.empty((len(moments), len(pair_names()))), np.empty(len(moments))
        for i, moment in enumerate(moments):
            view = moment.view
            rows[i] = pair_row(describer.at(view), view, moment.row, moment.behind, moment.lap)
            front, behind = view.place[moment.row], view.place[moment.behind]
            passed[i] = front > behind if np.isfinite(front + behind) else np.nan
        return {ROWS: rows, PASSED: passed}
