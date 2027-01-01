"""Who is ahead by other settings of the stacked forecast, in the same run as the chosen one.

Simpler settings show what the last ingredients add. The others forget, in the trees that give the
answer and nowhere else: old races count less, or only this season counts. The pit-state trees,
the single models and the variables go on remembering everything.
"""

from dataclasses import dataclass, field
from functools import partial
from pathlib import Path

import numpy as np
import polars as pl

from pitwall.exam.record import Record, load_all
from pitwall.exam.resume import once
from pitwall.exam.walk import worker_pool
from pitwall.forecast import AHEAD, PAIR_HORIZONS, ROWS, WHO_STOPPED
from pitwall.models.stack import MEMBERS, READER, Stack

CHOSEN = "chosen setting"
FIRST_TRACK = "first track (C6)"  # the winner within the planned number of settings
STRICT = "without pit states"  # what the stricter rule of docs/PROTOCOL.md would have chosen
FEWEST = 5  # races of this season before trees that know nothing else may answer


class WithoutLivePlaces(Stack):
    """The answer of step one, whatever the live places have shown since."""

    def ahead(self, described, said) -> np.ndarray:
        return self._first(self._inputs(described[ROWS], said), said)


@dataclass
class Forgetting(Stack):
    """Races count by age: `half` is the number of races after which one counts half, `old` what
    a race of an earlier season counts."""

    half: float = np.inf
    old: float = 1.0
    season: int = 0
    seasons: list[int] = field(default_factory=list)  # of every race learned from

    def learn(self, described, said, truth, who_stopped) -> None:
        super().learn(described, said, truth, who_stopped)
        if len(truth):
            self.seasons.append(self.season)

    def _say(self) -> np.ndarray:
        age = len(self.seasons) - np.arange(len(self.seasons))
        now = np.array(self.seasons) == self.season
        return 0.5 ** (age / self.half) * np.where(now, 1.0, self.old)

    def _first(self, x: np.ndarray, said: dict) -> np.ndarray:
        if not self.old and self.seasons.count(self.season) < FEWEST:
            return np.mean([said[name][AHEAD] for name in MEMBERS], axis=0)
        return super()._first(x, said)


VARIANTS = {
    CHOSEN: Stack,
    STRICT: partial(Stack, states=None),
    "without pit states and pair network": partial(Stack, states=None, reader=False),
    FIRST_TRACK: partial(WithoutLivePlaces, states=None, reader=False),
    "a race counts half after 24": partial(Forgetting, half=24),
    "a race counts half after 48": partial(Forgetting, half=48),
    "earlier seasons count half": partial(Forgetting, old=0.5),
    "last trees of this season only": partial(Forgetting, old=0.0)}


def said_by(name: str, records: list[Record], year: int) -> list[np.ndarray]:
    """Chances [question, horizon] for every race of `year`, each from earlier races only."""
    stack, found = VARIANTS[name](), []
    for record in records:
        if isinstance(stack, Forgetting) and record.year != stack.season:
            stack.season, stack.trees = record.year, None
        said = {m: record.forecasts["pair"][m] for m in (READER, *MEMBERS)}
        if record.year == year:
            found.append(stack.ahead(record.described, said))
        stack.learn(record.described, said, *(record.answers["pair"][a]
                                              for a in (AHEAD, WHO_STOPPED)))
    return found


def _pairs(folders: list[Path], years: list[int]) -> list[Record]:
    """Records without the lap-time forecasts, which fill the memory and are not needed."""
    found = []
    for year in years:
        for record in (r for folder in folders for r in load_all(folder, [year])):
            record.forecasts["car"] = {}
            found.append(record)
    return found


def _job(folders: list[Path], years: list[int], name: str) -> list[np.ndarray]:
    return said_by(name, _pairs(folders, years), years[-1])


def run(folders: list[Path], years: list[int], workers: int,
        done: Path | None = None) -> pl.DataFrame:
    """Long table over the last of `years`: one line per question and horizon. Settings found in
    the folder `done` are not computed again."""
    asked = _pairs(folders, years[-1:])
    with worker_pool(min(workers, len(VARIANTS))) as pool:
        jobs = {name: pool.submit(once, done and done / f"{n}.pickle", _job, folders, years, name)
                for n, name in enumerate(VARIANTS)}
        said = {name: job.result() for name, job in jobs.items()}
    parts = []
    for n, record in enumerate(asked):
        for h, ahead in enumerate(PAIR_HORIZONS):
            truth = record.answers["pair"][AHEAD][:, h]
            known = np.isfinite(truth)
            size = int(known.sum())
            parts.append(pl.DataFrame({
                "order": np.full(size, record.order, dtype=np.int8),
                "circuit": [record.circuit] * size, "target": [AHEAD] * size,
                "ahead": np.full(size, ahead, dtype=np.int8),
                "lap": record.asked["pair"][known, 0].astype(np.int16),
                "driver": record.asked["pair"][known, 1],
                "behind": record.asked["pair"][known, 2],
                "safety_car": record.safety_car[known], "truth": truth[known].astype(np.float32),
                **{f"{name}/p50": said[name][n][known, h].astype(np.float32)
                   for name in VARIANTS}}))
    return pl.concat(parts)
