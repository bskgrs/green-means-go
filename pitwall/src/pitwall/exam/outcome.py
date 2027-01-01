"""Exam of the finish: place, win, podium, points, retirement and the next stop.

Asked on the grid and after a quarter, half and three quarters of the race; the next stop every
five laps. The place is the official one; retirement and stops are read from the laps. Every race
weighs the same, and so does every moment of a race.
"""

import pickle
from collections.abc import Iterator
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
import polars as pl

from pitwall.data.store import Store, Weekend
from pitwall.exam.resume import once
from pitwall.exam.walk import worker_pool
from pitwall.models.finish import (
    EVERY,
    NEXT_STOP,
    PLACE,
    PODIUM,
    POINTS,
    RETIRED,
    WIN,
    Answers,
    Finish,
    Sheet,
    answers,
    describe,
    laps_asked,
)
from pitwall.models.form import Form
from pitwall.sim.engine import Racing

MODELS = ("engine", "regression", "simulation")
CHANCES = {"win": WIN, "podium": PODIUM, "points": POINTS}
WITHIN = (5, 10, 15)  # laps, for the next stop


def _describe(store: tuple[Path, Path], year: int, session: dict, state: Path,
              ) -> tuple[Sheet, Answers]:
    opened = Store(*store)
    weekend = opened.weekend(year, session)
    racing, form = pickle.loads(state.read_bytes())
    race = weekend.race
    sheet = describe(weekend, racing, form, laps_asked(race.meta.laps, int(race.full.done.max())))
    return sheet, answers(weekend, sheet, opened.result(year, session))


class Walker:
    """Describes races in order of date, each with what was known before it."""

    def __init__(self, store: Store, workers: int, done: Path | None = None) -> None:
        """Races found in the folder `done` are not simulated again."""
        self.store, self.workers, self.done = store, workers, done
        self.racing, self.form, self.season = Racing(), Form(), None
        self.finished: list[Weekend] = []

    def walk(self, races: list[tuple[int, dict]], learn: bool = True,
             ) -> Iterator[tuple[int, str, Sheet, Answers]]:
        """(season, circuit, questions, answers). Without `learn` the races stay unknown."""
        waiting = []
        with worker_pool(self.workers) as pool, TemporaryDirectory() as folder:
            for season, session in races:
                self.open(season)
                state = Path(folder) / f"{session['session_key']}.pickle"
                state.write_bytes(pickle.dumps((self.racing, self.form)))
                waiting.append((season, session["circuit_short_name"], state, pool.submit(
                    once, self.done and self.done / state.name, _describe,
                    (self.store.root, self.store.folder), season, session, state)))
                if learn:
                    weekend = self.store.weekend(season, session)
                    self.racing.update(weekend)
                    self.form.update(weekend)
                    self.finished.append(weekend)
                while len(waiting) > 2 * self.workers:
                    yield _done(*waiting.pop(0))
            while waiting:
                yield _done(*waiting.pop(0))

    def open(self, season: int) -> None:
        """At the start of a season everything is learned again from all finished races."""
        if season != self.season:
            self.racing.fit(self.finished)
            self.season = season


def _done(season: int, circuit: str, state: Path, job) -> tuple[int, str, Sheet, Answers]:
    sheet, truth = job.result()
    state.unlink()
    return season, circuit, sheet, truth


def races_of(store: Store, years: list[int]) -> list[tuple[int, dict]]:
    return [(year, session) for year in years for session in store.races(year)]


def taught(store: Store, before: int, workers: int) -> tuple[Walker, Finish]:
    """Everything as it was before the race with this session key."""
    races = races_of(store, store.years())
    place = next(i for i, (_, session) in enumerate(races) if session["session_key"] == before)
    walker, model = Walker(store, workers), Finish()
    for _, _, sheet, truth in walker.walk(races[:place]):
        model.learn(sheet, truth)
    walker.open(races[place][0])
    return walker, model


def run(store: Store, past: list[int], year: int, workers: int,
        done: Path | None = None) -> pl.DataFrame:
    """Scores per question of three versions: updated, frozen before the season, season only."""
    walker, model = Walker(store, workers, done and done / "updated"), Finish()
    for _, _, sheet, truth in walker.walk(races_of(store, past)):
        model.learn(sheet, truth)
    before = pickle.dumps((walker, model))
    frozen, still = pickle.loads(before)
    frozen.done = done and done / "frozen"
    versions = {"updated": (walker, model, True), "frozen": (frozen, still, False),
                "season only": (Walker(store, workers, done and done / "alone"), Finish(), True)}
    parts = []
    for version, (walker, model, learn) in versions.items():
        made = walker.walk(races_of(store, [year]), learn)
        for order, (_, circuit, sheet, truth) in enumerate(made, 1):
            parts.append(rows(model.ahead(sheet), sheet, truth, order, circuit, version))
            if learn:
                model.learn(sheet, truth)
    return pl.concat(parts)


def rows(said: dict, sheet: Sheet, truth: Answers, order: int, circuit: str,
         version: str) -> pl.DataFrame:
    """Long table: one line per question, target and model, with the loss."""
    known, parts = np.isfinite(truth.place), []
    limits = np.arange(1, said["engine"][PLACE].shape[1] + 1)

    def names(value: str, size: int) -> pl.Series:
        return pl.Series([value] * size, dtype=pl.String)  # a type also when there are none

    def add(target: str, model: str, chosen: np.ndarray, chance: np.ndarray, happened: np.ndarray,
            loss: np.ndarray, inside: np.ndarray | None = None) -> None:
        size = int(chosen.sum())
        parts.append(pl.DataFrame({
            "order": np.full(size, order, dtype=np.int8), "circuit": names(circuit, size),
            "version": names(version, size), "target": names(target, size),
            "model": names(model, size),
            "lap": sheet.asked[chosen, 0].astype(np.int16),
            "quarter": sheet.quarter[chosen].astype(np.int8), "car": sheet.asked[chosen, 2],
            "chance": chance.astype(np.float32), "happened": happened.astype(np.float32),
            "loss": loss.astype(np.float32),
            "inside": np.full(size, np.nan, dtype=np.float32) if inside is None
            else inside.astype(np.float32)}))

    main = sheet.main & known
    gone = sheet.main & ~known  # asked about like all others, but there is no answer
    nothing = np.full(gone.sum(), np.nan)
    add("did not start", "engine", gone, nothing, nothing, nothing)
    stops = (sheet.quarter > 0) & (sheet.asked[:, 0] % EVERY == 0)
    for name in MODELS:
        place, reached = said[name][PLACE][main], truth.place[main][:, None] <= limits
        low, high = ((place >= q - 1e-9).argmax(1) + 1 for q in (0.1, 0.9))
        add("place", name, main, np.full(main.sum(), np.nan), truth.place[main],
            ((place - reached) ** 2)[:, :-1].mean(1),
            (truth.place[main] >= low) & (truth.place[main] <= high))
        for target, limit in CHANCES.items():
            chance, happened = place[:, limit - 1], reached[:, limit - 1]
            add(target, name, main, chance, happened, (chance - happened) ** 2)
        chance, happened = said[name][RETIRED][main], truth.retired[main]
        add("retired", name, main, chance, happened, (chance - happened) ** 2)
        for ahead in WITHIN:
            chance = said[name][NEXT_STOP][stops, ahead - 1]
            happened = truth.next_stop[stops] <= ahead
            add(f"stop within {ahead}", name, stops, chance, happened, (chance - happened) ** 2)
    return pl.concat(parts)
