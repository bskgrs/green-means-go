"""Work that is cut off anywhere goes on, ends with the same numbers and repeats nothing."""

from collections import Counter
from concurrent.futures import Future
from dataclasses import replace
from functools import partial
from pathlib import Path

import numpy as np
import polars as pl
import pytest

from invent import Invented, write_results, write_season
from pitwall.data.store import Store
from pitwall.exam import behaviour, outcome, resume, undercut, variants, walk
from pitwall.exam import run as exam_run
from pitwall.exam.record import Record, save
from pitwall.exam.resume import alone, keep, kept, once
from pitwall.exam.run import Exam
from pitwall.exam.select import MODELS, Candidate, Chosen, recipe
from pitwall.forecast import AHEAD, KINDS
from pitwall.forecast import MODELS as REGISTERED
from pitwall.models import pair_network, pit_states, stack
from pitwall.models.mixture import Settings
from pitwall.models.stack import READER

FIRST = Invented(year=2040, circuits=("Alpha", "Beta"), laps=22)
CHOSEN = recipe(Chosen(Candidate("all", tuple(MODELS), Settings()), {}))


class Killed(BaseException):
    """No code may catch it, as with a real kill."""


@pytest.fixture(scope="module")
def store(tmp_path_factory):
    root = tmp_path_factory.mktemp("resume")
    write_season(root, FIRST)
    write_season(root, replace(FIRST, year=2041, seed=2))
    store = Store(root / "data", root / "seasons")
    write_results(store)
    return store


class Here:
    """A pool that works in this process: small settings reach it, and it can be killed inside."""

    def __init__(self, _: int) -> None: ...

    def __enter__(self) -> "Here":
        return self

    def __exit__(self, *_) -> None: ...

    def submit(self, work, *given) -> Future:
        done = Future()
        done.set_result(work(*given))
        return done


@pytest.fixture
def small(monkeypatch):
    """Everything that learns does so from the second race on, briefly."""
    for module in (walk, behaviour, undercut, outcome, variants):
        monkeypatch.setattr(module, "worker_pool", Here)
    monkeypatch.setattr(exam_run, "FIRST_YEAR", 2040)
    train = REGISTERED["sequence"]._train
    monkeypatch.setattr(REGISTERED["sequence"], "_train",
                        lambda self, steps, *rest: train(self, min(steps, 5), *rest))
    for module, values in ((pair_network, {"STEPS": 5, "FIRST_RACES": 2, "EVERY": 1}),
                           (pit_states, {"FIRST_RACES": 2, "EVERY": 1}),
                           (stack, {"FIRST_RACES": 2, "FIRST_LIVE_RACES": 1})):
        for name, value in values.items():
            monkeypatch.setattr(module, name, value)
    for name, value in (("min_samples_leaf", 8), ("max_iter", 15)):
        monkeypatch.setitem(stack.TREES, name, value)


@pytest.fixture
def counted(monkeypatch):
    """How often each piece of work was done."""
    made: Counter = Counter()

    def count(place, name, key) -> None:
        real = getattr(place, name)

        def noted(*given):
            made[name, place.__name__, str(key(*given))] += 1
            return real(*given)

        monkeypatch.setattr(place, name, noted)

    count(walk.Walk, "_ask", lambda self, _, job, where, result: (
        where[2:], self.hide, len(self.finished)))
    count(behaviour, "_follow_job", lambda job, where, row: (where[2:], row))
    count(undercut, "_job", lambda job, where: where[2:])
    count(outcome, "_describe", lambda store, year, session, state: (year, session))
    count(variants, "_job", lambda folders, years, name: name)
    return made


def exam(store: Store, place: Path) -> Exam:
    made = Exam(store, 2041, place / "results", place / "kept", 1)
    made._known = lambda part, _: made.results.write(part, {})  # no season in it, no memory
    return made


def test_an_exam_cut_off_again_and_again_equals_one_in_a_piece(
        store, tmp_path, monkeypatch, small, counted):
    exam(store, tmp_path / "whole").run(CHOSEN)
    done_whole, whole = dict(counted), exam(store, tmp_path / "whole").results
    assert {name for name, *_ in done_whole} == {"_ask", "_follow_job", "_job", "_describe"}
    counted.clear()
    rename, files, cuts = Path.replace, Counter(), 0

    def cut(self, target):
        found = rename(self, target)
        files["made"] += 1
        if files["made"] == 3 + cuts % 5:  # a table is written with up to five files beside it
            raise Killed
        return found

    monkeypatch.setattr(Path, "replace", cut)
    while True:
        files.clear()
        try:
            exam(store, tmp_path / "cut").run(CHOSEN)
            break
        except Killed:
            cuts += 1
            assert cuts < 100, "no progress between two cuts"
    monkeypatch.setattr(Path, "replace", rename)
    parts = exam(store, tmp_path / "cut").results
    assert cuts > 10
    # Not once more than in a piece. Only what is asked before and after the frozen season counts
    # apart, and the number of races known by then is part of the key.
    assert {k: n for k, n in counted.items() if k[0] != "_ask"} == {
        k: n for k, n in done_whole.items() if k[0] != "_ask"}
    assert sum(n for k, n in counted.items() if k[0] == "_ask") == sum(
        n for k, n in done_whole.items() if k[0] == "_ask")
    for name in ("forecasts", "forecasts_frozen", "forecasts_season_only", "forecasts_no_stints",
                 "variants", "finish"):
        ours, theirs = parts.table(name), whole.table(name)
        other = [c for c in theirs.columns if not ours[c].equals(theirs[c], null_equal=True)]
        assert ours.columns == theirs.columns and not other, f"{name}: {' '.join(other)}"
    for name in ("weights", "lost", "circuits_before", "undercut"):
        assert parts.json(name) == whole.json(name), name
    for part in ("cars", "rivals"):
        assert parts.json("calls")[part] == whole.json("calls")[part]
    # The learners did answer, after cuts as well: the networks spoke and the trees moved it.
    table = parts.table("forecasts").filter(pl.col("target") == AHEAD)
    assert table[f"{READER}/p50"].is_finite().all() and table[f"{READER}/p50"].null_count() == 0
    plain = np.mean([table[f"{name}/p50"].to_numpy() for name in stack.MEMBERS], axis=0)
    assert (np.abs(table["engine/p50"].to_numpy() - plain) > 1e-3).mean() > 0.9
    settings = parts.table("variants")
    assert (settings["chosen setting/p50"] != settings["without pit states/p50"]).any()


def test_parts_of_two_choices_are_never_mixed(store, tmp_path, small, monkeypatch):
    for name in ("_main", "_season_only", "_no_stints", "_calls", "_undercut", "_variants",
                 "_finish"):
        monkeypatch.setattr(Exam, name, lambda self, part, _: self.results.write(part, {}))
    exam(store, tmp_path).run(CHOSEN)
    exam(store, tmp_path).run(CHOSEN)
    with pytest.raises(RuntimeError, match="another choice"):
        exam(store, tmp_path).run(replace(CHOSEN, fallback={"gap": "last_lap"}))
    with alone(tmp_path / "kept"), pytest.raises(RuntimeError, match="at work"):
        exam(store, tmp_path).run(CHOSEN)
    with monkeypatch.context() as patch:
        patch.setattr(resume, "version", lambda name: f"another {name}")
        with pytest.raises(RuntimeError, match="libraries"):
            exam(store, tmp_path).run(CHOSEN)
    # Without what was kept the races would be asked again.
    (tmp_path / "kept").rename(tmp_path / "moved")
    with pytest.raises(RuntimeError, match="had kept is gone"):
        exam(store, tmp_path).run(CHOSEN)
    (tmp_path / "results" / "made_by.json").unlink()
    with pytest.raises(RuntimeError, match="does not say what made it"):
        exam(store, tmp_path).run(CHOSEN)


def test_a_race_that_is_missing_is_said(store, tmp_path):
    for order in (1, 2):
        save(Record(2040, "Any", order, {"car": np.zeros((0, 3)), "pair": np.zeros((0, 3))},
                    {kind: {target: np.zeros((0, 3)) for target in KINDS[kind]} for kind in KINDS},
                    np.zeros(0), {kind: {} for kind in KINDS},
                    forecasts={kind: {} for kind in KINDS}), tmp_path)
    assert len(exam_run.whole(store, tmp_path, [2040])) == 2
    (tmp_path / "2040-01.npz").unlink()
    with pytest.raises(FileNotFoundError, match="1 of 2 races"):
        exam_run.whole(store, tmp_path, [2040])


def test_a_file_is_whole_or_the_one_before(tmp_path):
    path = tmp_path / "state.pickle"
    keep(path, "before")

    class Breaks:
        def __reduce__(self):
            raise Killed

    with pytest.raises(Killed):
        keep(path, [np.zeros(100_000), Breaks()])
    assert kept(path) == "before"


def test_finished_work_is_read_and_not_made_again(tmp_path):
    made = []
    make = partial(lambda x: made.append(x) or x, 3)
    assert [once(tmp_path / "a", make) for _ in range(3)] == [3, 3, 3] and made == [3]
    assert once(None, make) == 3 and len(made) == 2
