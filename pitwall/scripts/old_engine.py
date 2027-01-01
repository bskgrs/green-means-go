"""The old engine on the same races, run by its own code, for the report's comparison.

Its code is commit 637d22c1b0: the first version and nothing but the repaired clock.
Without that repair its crossing times, and so its questions, would differ. Run from here with

    git worktree add --detach .cache/old-clock 637d22c1b0
    PYTHONPATH=.cache/old-clock/pitwall/src python scripts/old_engine.py DATA YEAR RESULTS CACHE

Its mixture settings are chosen by its own rule on YEAR - 1. The report refuses the table if one
question or answer differs from the new engine's. Every race is asked once: a run that was cut off
goes on from the forecasts it has, and results begun with other code or data are refused.
"""

import hashlib
import importlib.util
import sys
from functools import partial
from pathlib import Path
from tempfile import TemporaryDirectory

import polars as pl
import torch

import pitwall
from pitwall.data.code import fingerprint
from pitwall.data.store import Store
from pitwall.exam.record import Record, load_all, save
from pitwall.exam.results import flatten
from pitwall.exam.run import ENGINE, FIRST_YEAR, available, records
from pitwall.exam.select import MODELS, engine, select
from pitwall.exam.walk import Walk

WORKERS = 4
# `pitwall` is the old package here; this one file is the new one's and needs nothing else of it.
RESUME = Path(__file__).parents[1] / "src/pitwall/exam/resume.py"
_spec = importlib.util.spec_from_file_location("resume", RESUME)
resume = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(resume)


def old_code() -> Path:
    code = Path(pitwall.__file__).parents[2]
    if (code / "src/pitwall/models/stack.py").exists():
        sys.exit(f"{code} is not the old engine.")
    if missing := set(MODELS) - set(available()):
        sys.exit(f"The old engine lacks {', '.join(missing)}.")
    return code


def main(data: Path, year: int, results: Path, cache: Path) -> None:
    code, table = old_code(), results / "old_engine.parquet"
    version = made_by(data, code, year)
    with resume.alone(cache):
        if table.exists():
            sys.exit(f"{table} exists. An exam is written once.")
        cache = cache / f"{year}-{version}"
        resume.begin(results / "old_engine_made_by.json", version, cache)
        answer(Store(data, code / "seasons"), year, table, cache)


def answer(store: Store, year: int, table: Path, cache: Path) -> None:
    history = list(range(FIRST_YEAR, year))
    races = sum(len(store.races(y)) for y in (*history, year))
    if not (cache / "done").exists():
        walk_on(store, [*history, year], cache)
        resume.write_whole(cache / "done", b"")
    if (found := len(list((cache / "main").glob("????-??.npz")))) != races:
        sys.exit(f"{cache} holds {found} of {races} races.")
    past = load_all(cache / "main", history)
    chosen, _ = select(past, year - 1)
    made = list(engine(iter([*past, *load_all(cache / "main", [year])]), chosen))
    answers = pl.concat([flatten(r, ENGINE) for r in made if r.year == year], how="diagonal")
    resume.write_whole(table, partial(answers.write_parquet, compression="zstd",
                                      compression_level=15))
    table.chmod(0o444)
    print(f"old engine, {chosen.candidate.name}: {table} written")


def made_by(data: Path, code: Path, year: int) -> str:
    """Changes with the year, any file of the old code, this script, any season file and any raw
    table."""
    files = [*sorted((code / "src").rglob("*.py")), Path(__file__), RESUME]
    parts = [f"{year} {fingerprint(data, code / 'seasons')}".encode(),
             *(f.read_bytes() for f in files)]
    return hashlib.sha256(b"".join(parts)).hexdigest()[:16]


class Kept(Walk):
    """The old walk, which keeps the race in hand: the models, and what they said before they
    learned from it. Found again, the answers are read, not made, and the learning goes on."""

    def __init__(self, store: Store, state: Path) -> None:
        super().__init__(store, available(), WORKERS)
        self.state, self.said, self.learned = state, None, 0
        if state.exists():
            self.learned, self.models, self.said, (here, cards) = resume.kept(state)
            torch.set_rng_state(here)
            if cards:
                torch.cuda.set_rng_state_all(cards)

    def _ask(self, pool, job, where, result) -> None:
        if self.said is not None:
            print("the next race was asked before: its forecasts are read", flush=True)
            result.forecasts, self.said = self.said, None
            return
        super()._ask(pool, job, where, result)
        # Its network draws from the random stream of the process, so that is kept as well.
        random = torch.get_rng_state(), torch.cuda.get_rng_state_all()
        resume.keep(self.state, (len(self.finished), self.models, result.forecasts, random))


def walk_on(store: Store, years: list[int], cache: Path) -> None:
    """Every race of `years`, each season begun with the old engine's own refit. The old code
    cannot begin inside a season, so after a cut it is shown only the races that are left."""
    races = [(year, session) for year in years for session in store.races(year)]
    walk = Kept(store, cache / "state.pickle")
    first = walk.learned
    walk.finished = [store.weekend(*race) for race in races[:first]]
    for year in sorted({year for year, _ in races[first:]}):
        left = [session for y, session in races[first:] if y == year]
        before = sum(y == year for y, _ in races[:first])
        store.races = lambda _, left=left: left
        # Models that have asked a race have begun its season already.
        for record in records(walk, [year], fit=walk.said is None):
            record.order += before
            write(record, cache)
    del store.races


def write(record: Record, cache: Path) -> None:
    """The old code writes straight to the place, which a power cut can leave empty."""
    place = cache / "main" / f"{record.year}-{record.order:02d}.npz"
    if not place.exists():
        with TemporaryDirectory(dir=cache) as folder:
            save(record, Path(folder))
            resume.write_whole(place, (Path(folder) / place.name).read_bytes())


if __name__ == "__main__":
    main(Path(sys.argv[1]), int(sys.argv[2]), Path(sys.argv[3]), Path(sys.argv[4]))
