"""Run models race by race: predict, record, then let them learn from the finished race."""

import multiprocessing
import os
import pickle
from collections.abc import Callable, Iterator
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass, field
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np

from pitwall.data.store import Store, Weekend
from pitwall.exam.questions import Sheet, car_sheet, pair_sheet
from pitwall.exam.resume import keep, kept
from pitwall.forecast import MODELS, Forecast, Model, Moment, Paper, require_finite
from pitwall.models import load_all

SHEETS: dict[str, Callable] = {"car": car_sheet, "pair": pair_sheet}
CHUNK = 60  # moments per work item


@dataclass
class Result:
    """Everything the exam keeps about one race."""

    weekend: Weekend
    sheets: dict[str, Sheet]
    forecasts: dict[str, dict[str, Forecast]] = field(default_factory=dict)  # model, kind


def worker_pool(workers: int) -> ProcessPoolExecutor:
    # spawn: Polars threads do not survive a fork. One thread each: workers fill the cores.
    for name in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "POLARS_MAX_THREADS"):
        os.environ.setdefault(name, "1")
    return ProcessPoolExecutor(workers, multiprocessing.get_context("spawn"))


_opened: dict[str, tuple] = {}


def _predict(job: Path, kind: str, asked: list[tuple]) -> dict[str, Forecast]:
    """Runs in a worker. The job file holds the models once instead of with every chunk."""
    if str(job) not in _opened:
        _opened.clear()
        (root, seasons, year, session), models = pickle.loads(job.read_bytes())
        _opened[str(job)] = Store(root, seasons).weekend(year, session), models
    weekend, models = _opened[str(job)]
    moments = [Moment(weekend.race, *spec) for spec in asked]
    return {name: model.predict(weekend, kind, moments)
            for name, model in models.items() if kind in model.kinds}


class Walk:
    """Walks through seasons in order. `hide_stints` withholds the undated tyre records."""

    def __init__(self, store: Store, names: list[str], workers: int = 1,
                 hide_stints: bool = False) -> None:
        load_all()
        self.store, self.hide = store, hide_stints
        self.models: dict[str, Model] = {name: MODELS[name]() for name in names}
        self.finished: list[Weekend] = []
        self.workers = workers

    def fit(self) -> None:
        """Start of a season: every model re-learns from all finished races."""
        for model in self.models.values():
            model.fit(self.finished)

    def run(self, years: list[int], learn: bool = True, fit: bool = True,
            state: Path | None = None) -> Iterator[Result]:
        """Yield every race of `years` with forecasts made before the race was learned from.

        With `fit` False the caller has already called `fit` for the (only) season. `state` is a
        file that holds the race in hand, its forecasts and the models that made them. With it a
        run that was cut off yields that race again, from the file, and goes on from there.
        """
        races = [(year, session) for year in years for session in self.store.races(year)]
        first, said = 0, None
        if state and state.exists():
            first, self.models, said = kept(state)
            if learn:
                self.finished += [self.store.weekend(*race) for race in races[:first]]
        with worker_pool(self.workers) as pool, TemporaryDirectory() as folder:
            for i, (year, session) in enumerate(races[first:], first):
                if fit and said is None and (i == 0 or races[i - 1][0] != year):
                    self.fit()
                weekend = self.store.weekend(year, session)
                result = Result(weekend, {kind: make(weekend.race, self.hide)
                                          for kind, make in SHEETS.items()})
                if said is None:
                    job = Path(folder) / f"{session['session_key']}.pickle"
                    where = (self.store.root, self.store.folder, year, session)
                    self._ask(pool, job, where, result)
                    if state:
                        keep(state, (i, self.models, result.forecasts))
                else:
                    result.forecasts, said = said, None
                yield result
                if learn:
                    self._learn(result)
                    self.finished.append(weekend)

    def _ask(self, pool: ProcessPoolExecutor, job: Path, where: tuple, result: Result) -> None:
        batched = {n for n, m in self.models.items() if getattr(m, "batched", False)}
        single = {n: m for n, m in self.models.items() if n not in batched}
        job.write_bytes(pickle.dumps((where, single)))
        waiting = {}
        for kind, sheet in result.sheets.items():
            specs = [(m.time, m.lap, m.row, m.behind, m.hide_stints) for m in sheet.moments]
            if any(kind in m.kinds for m in single.values()):
                waiting[kind] = [pool.submit(_predict, job, kind, specs[i:i + CHUNK])
                                 for i in range(0, len(specs), CHUNK)]
        for kind, sheet in result.sheets.items():
            for name in batched:  # large batches stay in this process
                if kind in self.models[name].kinds:
                    result.forecasts.setdefault(name, {})[kind] = self.models[name].predict(
                        result.weekend, kind, sheet.moments)
        for kind, jobs in waiting.items():
            done = [part.result() for part in jobs]
            for name in done[0]:
                result.forecasts.setdefault(name, {})[kind] = {
                    key: np.concatenate([part[name][key] for part in done])
                    for key in done[0][name]}
        job.unlink()
        self._check(result)

    def _check(self, result: Result) -> None:
        for name, kinds in result.forecasts.items():
            if getattr(self.models[name], "silent", False):
                continue  # not trained yet: it says so with nan for the whole race
            for kind, forecast in kinds.items():
                require_finite(name, kind, forecast, f"at {result.weekend.key}")

    def _learn(self, result: Result) -> None:
        for name, model in self.models.items():
            model.update(result.weekend, {
                kind: Paper(result.sheets[kind].moments, result.sheets[kind].answers, forecast)
                for kind, forecast in result.forecasts[name].items()})
