"""The exam of one season: every part is written once, in a fixed order."""

import os
import pickle
import resource
import time
from collections import Counter
from collections.abc import Iterator
from functools import cached_property
from pathlib import Path

import numpy as np
import polars as pl

from pitwall.data.code import fingerprint
from pitwall.data.store import Store
from pitwall.exam import behaviour, known, undercut
from pitwall.exam.record import Record, from_result, load_all, save
from pitwall.exam.results import Results, flatten
from pitwall.exam.select import MODELS, RAW, RIVALS, Chosen, engine
from pitwall.exam.walk import Walk
from pitwall.forecast import MODELS as REGISTERED
from pitwall.models import load_all as load_models
from pitwall.models.mixture import Mixture

FIRST_YEAR = 2023
KEPT = {"car": ["engine", *RIVALS["car"], RAW, "hierarchical", "sequence"],
        "pair": ["engine", *RIVALS["pair"], "simulator", "sequence"]}
ENGINE = {"car": ["engine"], "pair": ["engine"]}


def available() -> list[str]:
    """The exam's models; the network is missing where torch is not installed."""
    load_models()
    return [name for name in (*MODELS, RAW) if name in REGISTERED]


def records(walk: Walk, years: list[int], **how: bool) -> Iterator[Record]:
    count: Counter = Counter()
    for result in walk.run(years, **how):
        year = result.weekend.season.year
        count[year] += 1
        print(f"{result.weekend.key}: forecasts made", flush=True)
        yield from_result(result, count[year])


class Exam:
    def __init__(self, store: Store, year: int, folder: Path, cache: Path,
                 workers: int | None = None) -> None:
        self.store, self.year, self.cache = store, year, cache
        self.results = Results(folder)
        if missing := set(MODELS) - set(available()):
            raise RuntimeError(f"The exam needs every model; missing: {', '.join(missing)}. "
                               "Install the `cpu` or `rocm` extra.")
        self.history = list(range(FIRST_YEAR, year))
        self.workers = workers or max(1, (os.cpu_count() or 2) // 2)

    @cached_property
    def folder(self) -> Path:
        return self.cache / f"{self.year}-{fingerprint(self.store.root, self.store.folder)}"

    def walk(self) -> list[Record]:
        """Forecasts of all models for the history and the exam year, kept in full."""
        folder = self.folder
        if not (folder / "done").exists():
            walk = Walk(self.store, available(), self.workers)
            for record in records(walk, self.history):
                save(record, folder / "main")
            walk.fit()
            models = pickle.dumps(walk.models)
            (folder / "models.pickle").write_bytes(models)
            for record in records(walk, [self.year], fit=False):
                save(record, folder / "main")
            walk.models = pickle.loads(models)
            for record in records(walk, [self.year], learn=False, fit=False):
                save(record, folder / "frozen")
            (folder / "done").touch()
        return load_all(folder / "main", [*self.history, self.year])

    def run(self, chosen: Chosen) -> None:
        """Everything the report needs. Parts that exist are kept, never rewritten."""
        parts = {"forecasts": self._main, "forecasts_season_only": self._season_only,
                 "forecasts_no_stints": self._no_stints, "calls": self._calls,
                 "undercut": self._undercut, "known": self._known}
        begun = time.time()
        for name, part in parts.items():
            if not self.results.has(name):
                part(name, chosen)
                print(f"{name}: written after {time.time() - begun:.0f} s", flush=True)

    def _table(self, made: list[Record], kept: dict[str, list[str]]) -> pl.DataFrame:
        return pl.concat([flatten(r, kept) for r in made if r.year == self.year], how="diagonal")

    def _main(self, name: str, chosen: Chosen) -> None:
        made, mixture = self.walk(), Mixture(chosen.candidate.settings)
        past = [r for r in made if r.year < self.year]
        list(engine(iter(past), chosen, mixture=mixture))
        mixture.new_season()
        still = pickle.loads(pickle.dumps(mixture))
        frozen = load_all(self.folder / "frozen", [self.year])
        self.results.write_table("forecasts_frozen", self._table(list(
            engine(iter(frozen), chosen, mixture=still, learn=False)), ENGINE))
        now, log = [], []
        for record in made[len(past):]:
            log.append({"circuit": record.circuit, "alarms": mixture.alarms(), "weights": {
                f"{target}": {m: [round(float(x), 3) for x in row] for m, row in zip(
                    names, mixture.weights(target, names), strict=True)}
                for kind, targets in _targets(record) for target in targets
                for names in [sorted(m for m in record.forecasts[kind]
                                     if m in chosen.candidate.members)]}})
            now += engine(iter([record]), chosen, mixture=mixture)
        self.results.write_json("weights", log)
        self.results.write_json("circuits_before", sorted(
            {r.circuit for r in past}))
        self.results.write_json("lost", {k: dict(sum((Counter(r.lost[k]) for r in now),
                                                     Counter())) for k in ("car", "pair")})
        self.results.write_table(name, self._table(now, KEPT))

    def _season_only(self, name: str, chosen: Chosen) -> None:
        made = list(records(Walk(self.store, available(), self.workers), [self.year]))
        self.results.write_table(name, self._table(list(engine(iter(made), chosen)), ENGINE))

    def _no_stints(self, name: str, chosen: Chosen) -> None:
        walk = Walk(self.store, available(), self.workers, hide_stints=True)
        made = list(engine(records(walk, [*self.history, self.year]), chosen))
        self.results.write_table(name, self._table(made, {
            kind: ["engine", *RIVALS[kind], *([RAW] if kind == "car" else [])]
            for kind in ENGINE}))

    def _calls(self, name: str, chosen: Chosen) -> None:
        begun, cars = time.time(), []
        for race in behaviour.run(self.store, self.year, self.workers, self.history):
            cars += race
            print(f"{race[0]['circuit']}: calls made", flush=True)
        shares = behaviour.first_stop_shares(self.store, self.history)
        everything = [s for values in shares.values() for _, s in values]
        usual = float(np.median(everything))
        rivals = {"fixed share of distance": behaviour.fixed_share(cars, usual),
                  "circuit median": behaviour.circuit_median(cars, shares, usual)}
        self.results.write_json(name, {
            "cars": cars, "rivals": rivals, "seconds": time.time() - begun,
            "peak_worker_mb": resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss / 1024})

    def _undercut(self, name: str, chosen: Chosen) -> None:
        rows, lost = [], Counter()
        for some, missing in undercut.run(self.store, self.year, self.workers, self.history):
            rows += some
            lost += missing
        self.results.write_json(name, {"pairs": rows, "lost": lost})

    def _known(self, name: str, chosen: Chosen) -> None:
        self.results.write_json(name, {
            "cases": [known.grade(case) for case in known.CASES],
            "random": known.regret(np.random.default_rng(self.year), 200)})


def _targets(record: Record) -> Iterator[tuple[str, list[str]]]:
    for kind in record.forecasts:
        yield kind, list(record.answers[kind])
