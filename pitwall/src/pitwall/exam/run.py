"""The exam of one season: every part is written once, in a fixed order."""

import hashlib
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
from pitwall.exam import behaviour, known, outcome, undercut, variants
from pitwall.exam.record import Record, from_result, load_all, save
from pitwall.exam.results import Results, flatten
from pitwall.exam.resume import alone, begin, keep, kept, write_whole
from pitwall.exam.select import MODELS, RAW, RIVALS, VARIABLES, Chosen, engine
from pitwall.exam.walk import Walk
from pitwall.forecast import KINDS
from pitwall.forecast import MODELS as REGISTERED
from pitwall.models import load_all as load_models
from pitwall.models.mixture import Mixture
from pitwall.models.stack import READER

FIRST_YEAR = 2018  # seasons before 2023 only teach
KEPT = {"car": ["engine", *RIVALS["car"], RAW, "hierarchical", "sequence"],
        "pair": ["engine", *RIVALS["pair"], "simulator", "sequence", READER]}
ENGINE = {"car": ["engine"], "pair": ["engine"]}


def available() -> list[str]:
    """The exam's models; the network is missing where torch is not installed."""
    load_models()
    return [name for name in (*MODELS, READER, RAW, VARIABLES) if name in REGISTERED]


def records(walk: Walk, years: list[int], **how) -> Iterator[Record]:
    """`how`: see `Walk.run`, which may also begin in the middle."""
    for result in walk.run(years, **how):
        meta = result.weekend.race.meta
        number = [s["session_key"] for s in walk.store.races(meta.year)].index(meta.session_key)
        print(f"{result.weekend.key}: forecasts made", flush=True)
        yield from_result(result, number + 1)


def walked(walk: Walk, years: list[int], folder: Path, **how: bool) -> list[Record]:
    """All records of `years`, kept in `folder` race by race; a run that was cut off goes on."""
    if not (folder / "done").exists():
        for record in records(walk, years, state=folder / "state.pickle", **how):
            save(record, folder)
        write_whole(folder / "done", b"")
    (folder / "state.pickle").unlink(missing_ok=True)
    return whole(walk.store, folder, years)


def whole(store: Store, folder: Path, years: list[int]) -> list[Record]:
    """The records of every race of `years`. One that is missing would only move the numbers."""
    found = load_all(folder, years)
    if len(found) != (races := sum(len(store.races(year)) for year in years)):
        raise FileNotFoundError(f"{folder} holds {len(found)} of {races} races.")
    return found


class Exam:
    def __init__(self, store: Store, year: int, folder: Path, cache: Path,
                 workers: int | None = None) -> None:
        self.store, self.year, self.cache = store, year, cache
        self.results = Results(folder)
        if missing := {*MODELS, READER} - set(available()):
            raise RuntimeError(f"The exam needs every model; missing: {', '.join(missing)}. "
                               "Install the `cpu` or `rocm` extra.")
        self.history = list(range(FIRST_YEAR, year))
        if missing := set(self.history) - set(store.years()):
            raise FileNotFoundError(f"No data of {sorted(missing)}: run `pitwall history` for the "
                                    "seasons before 2023 and `pitwall download` for the others.")
        for season in (*self.history, year):  # the finish needs them, hours from now
            for session in store.races(season):
                store.result(season, session)
        circuits = [s["circuit_short_name"] for s in store.races(year)]
        seen = store.season(year).looked_at
        if unknown := set(seen) - set(circuits):
            raise ValueError(f"{year}.toml, looked_at: no race at {', '.join(sorted(unknown))}.")
        print(f"{year}: {len(circuits)} races, {sum(c in seen for c in circuits)} looked at "
              "before", flush=True)
        self.workers = workers or max(1, (os.cpu_count() or 2) // 2)

    @cached_property
    def folder(self) -> Path:
        return self.cache / f"{self.year}-{fingerprint(self.store.root, self.store.folder)}"

    def walk(self) -> list[Record]:
        """Forecasts of all models for the history and the exam year, kept in full."""
        folder, walk = self.folder, Walk(self.store, available(), self.workers)
        past, models = folder / "history", folder / "models.pickle"
        if not models.exists():
            state = folder / "state.pickle"
            for record in records(walk, self.history, state=state):
                save(record, past)
            walk.fit()
            keep(models, walk.models)  # as they are when the season starts
        (folder / "state.pickle").unlink(missing_ok=True)
        for name, learn in (("season", True), ("frozen", False)):
            if not (folder / name / "done").exists():
                walk.models = kept(models)
                walked(walk, [self.year], folder / name, learn=learn, fit=False)
            (folder / name / "state.pickle").unlink(missing_ok=True)
        return [*whole(self.store, past, self.history),
                *whole(self.store, folder / "season", [self.year])]

    def run(self, chosen: Chosen) -> None:
        """Everything the report needs. Parts that exist are kept, never rewritten, and all come
        from the same code, data and choice."""
        parts = {"forecasts": self._main, "forecasts_season_only": self._season_only,
                 "forecasts_no_stints": self._no_stints, "calls": self._calls,
                 "undercut": self._undercut, "known": self._known,
                 "variants": self._variants, "finish": self._finish}
        begun = time.time()
        # Unfinished parts keep what they have under the code, data and choice that made it.
        version = fingerprint(self.store.root, self.store.folder, whole=True)
        made_by = hashlib.sha256(f"{self.year} {version} {chosen}".encode()).hexdigest()[:16]
        self.parts = self.cache / f"{self.year}-parts-{made_by}"
        if not self.results.has("made_by") and any(self.results.has(name) for name in parts):
            raise RuntimeError(f"{self.results.folder} does not say what made it. Use another "
                               "folder and report both.")
        with alone(self.cache):
            begin(self.results.folder / "made_by.json", made_by, self.folder, self.parts)
            for name, part in parts.items():
                if not self.results.has(name):
                    part(name, chosen)
                    print(f"{name}: written after {time.time() - begun:.0f} s", flush=True)

    def _table(self, made: list[Record], kept: dict[str, list[str]]) -> pl.DataFrame:
        return pl.concat([flatten(r, kept) for r in made if r.year == self.year], how="diagonal")

    def _main(self, name: str, chosen: Chosen) -> None:
        made, state = self.walk(), self.parts / "mixture.pickle"
        still, mixture, now, log = None, Mixture(chosen.candidate.settings), [], []
        done = 0  # races learned from
        if state.exists():
            done, still, mixture, now, log = kept(state)
        for i, record in enumerate(made[done:], done):
            if i and made[i - 1].year != record.year:
                mixture.new_season()
            if record.year == self.year:
                still = still or pickle.loads(pickle.dumps(mixture))
                log.append({"circuit": record.circuit, "alarms": mixture.alarms(), "weights": {
                    f"{target}": {m: [round(float(x), 3) for x in row] for m, row in zip(
                        names, mixture.weights(target, names), strict=True)}
                    for kind, targets in _targets(record) for target in targets
                    for names in [sorted(m for m in record.forecasts[kind]
                                         if m in chosen.candidate.members)]}})
            said = list(engine(iter([record]), chosen, mixture=mixture))
            if record.year == self.year:
                now += said
            if record.year == self.year or made[i + 1].year != record.year:
                keep(state, (i + 1, still, mixture, now, log))
        unmoved = whole(self.store, self.folder / "frozen", [self.year])
        frozen = self._table(list(engine(iter(unmoved), chosen, mixture=still, learn=False)),
                             ENGINE)
        lost = {k: dict(sum((Counter(r.lost[k]) for r in now), Counter())) for k in KINDS}
        self.results.write(name, self._table(now, KEPT), {
            "forecasts_frozen": frozen, "weights": log, "lost": lost,
            "looked_at": self.store.season(self.year).looked_at,
            "circuits_before": sorted({r.circuit for r in made if r.year < self.year})})

    def _variants(self, name: str, chosen: Chosen) -> None:
        self.walk()
        self.results.write(name, variants.run(
            [self.folder / "history", self.folder / "season"], [*self.history, self.year],
            self.workers, self.parts / name))

    def _finish(self, name: str, chosen: Chosen) -> None:
        self.results.write(name, outcome.run(
            self.store, self.history, self.year, self.workers, self.parts / name))

    def _season_only(self, name: str, chosen: Chosen) -> None:
        made = walked(Walk(self.store, available(), self.workers), [self.year],
                      self.parts / name)
        self.results.write(name, self._table(list(engine(iter(made), chosen)), ENGINE))

    def _no_stints(self, name: str, chosen: Chosen) -> None:
        walk = Walk(self.store, available(), self.workers, hide_stints=True)
        made = list(engine(iter(walked(walk, [*self.history, self.year], self.parts / name)),
                           chosen))
        self.results.write(name, self._table(made, {
            kind: ["engine", *RIVALS[kind], *([RAW] if kind == "car" else [])]
            for kind in ENGINE}))

    def _calls(self, name: str, chosen: Chosen) -> None:
        begun, cars = time.time(), []
        for race in behaviour.run(self.store, self.year, self.workers, self.history,
                                  done=self.parts / name):
            cars += race
            print(f"{race[0]['circuit']}: calls made", flush=True)
        shares = behaviour.first_stop_shares(self.store, self.history)
        everything = [s for values in shares.values() for _, s in values]
        usual = float(np.median(everything))
        rivals = {"fixed share of distance": behaviour.fixed_share(cars, usual),
                  "circuit median": behaviour.circuit_median(cars, shares, usual)}
        self.results.write(name, {
            "cars": cars, "rivals": rivals, "seconds": time.time() - begun,
            "peak_worker_mb": resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss / 1024})

    def _undercut(self, name: str, chosen: Chosen) -> None:
        rows, lost = [], Counter()
        for some, missing in undercut.run(self.store, self.year, self.workers,
                                          self.history, self.parts / name):
            rows += some
            lost += missing
        self.results.write(name, {"pairs": rows, "lost": lost})

    def _known(self, name: str, chosen: Chosen) -> None:
        self.results.write(name, {
            "cases": [known.grade(case) for case in known.CASES],
            "random": known.regret(np.random.default_rng(self.year), 200)})


def _targets(record: Record) -> Iterator[tuple[str, list[str]]]:
    for kind in record.forecasts:
        yield kind, list(KINDS[kind])
