"""The script of the old engine asks every race once, wherever it is cut off.

It runs here on this package's walk, which has the same parts as the old one's."""

import importlib.util
from collections import Counter
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import polars as pl
import pytest

from invent import Invented, write_season
from pitwall.data.store import Store
from pitwall.exam import walk
from pitwall.forecast import AHEAD, LEVELS
from pitwall.forecast import MODELS as REGISTERED

torch = pytest.importorskip("torch")
SCRIPT = Path(__file__).parents[1] / "scripts/old_engine.py"
FIRST = Invented(year=2040, circuits=("Alpha", "Beta", "Gamma"), laps=22)


class Killed(BaseException):
    """No code may catch it, as with a real kill."""


class Dice:
    """Draws from the random stream of the process when it answers and when it learns. A draw too
    many, a lesson left out or taken twice: every later answer is another one."""

    kinds, batched = ("pair",), True  # stays in this process, as the old network does

    def __init__(self) -> None:
        self.level = 0.0

    def fit(self, races) -> None:
        self.level = self.level / 2 + len(races) + float(torch.rand(1))

    def predict(self, weekend, kind, moments) -> dict:
        said = self.level + torch.rand(len(moments), 3).numpy()
        return {AHEAD: said, "gap": np.repeat(said[:, :, None], len(LEVELS), axis=2)}

    def update(self, weekend, papers) -> None:
        self.level += float(torch.rand(1))


@pytest.fixture
def script(monkeypatch):
    spec = importlib.util.spec_from_file_location("old_engine", SCRIPT)
    script = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(script)
    monkeypatch.setattr(script, "WORKERS", 1)
    monkeypatch.setitem(REGISTERED, "dice", Dice)
    monkeypatch.setattr(script, "available", lambda: ["last_lap", "hierarchical", "dice"])
    torch.manual_seed(1)
    return script


@pytest.fixture
def store(tmp_path):
    for season in (FIRST, replace(FIRST, year=2041, seed=2)):
        write_season(tmp_path, season)
    return lambda: Store(tmp_path / "data", tmp_path / "seasons")


def test_no_race_is_asked_or_written_twice(script, store, tmp_path, monkeypatch):
    done, cut_at = Counter(), set()

    def note(place, name, key):
        real = getattr(place, name)

        def noted(*given, **how):
            found = real(*given, **how)
            done[what := (name, key(*given))] += 1
            if what in cut_at:
                cut_at.remove(what)
                raise Killed
            return found

        monkeypatch.setattr(place, name, noted)

    note(walk.Walk, "_ask", lambda self, pool, job, where, result: result.weekend.key)
    note(walk.Walk, "_learn", lambda self, result: result.weekend.key)
    note(walk.Walk, "fit", lambda self: len(self.finished))
    note(script.resume, "keep", lambda path, value: value[0])
    note(script, "write", lambda record, cache: (record.year, record.order))
    note(script.resume, "write_whole", lambda path, content: path.name)

    script.walk_on(store(), [2040, 2041], tmp_path / "whole")
    whole = dict(done)
    done.clear()
    torch.manual_seed(1)
    # After the forecasts are kept, after they are written and after they are learned from: in the
    # middle of a season, at its last race and at the first and last race of the next one.
    cut_at.update(("keep", learned) for learned in (0, 2, 3, 5))
    cut_at.update(("write", race) for race in ((2040, 1), (2040, 3), (2041, 1), (2041, 3)))
    cut_at.update(("_learn", race) for race in (
        "2040-Beta", "2040-Gamma", "2041-Alpha", "2041-Gamma"))
    cuts = 0
    while True:
        try:
            script.walk_on(store(), [2040, 2041], tmp_path / "cut")
            break
        except Killed:
            cuts += 1
            torch.manual_seed(cuts + 1)  # a new process has another stream
    assert cuts == 12 and not cut_at
    for made in (whole, done):  # learned anew at the start of each season and at no other time
        assert {key: n for key, n in made.items() if key[0] == "fit"} == {
            ("fit", 0): 1, ("fit", 3): 1}
    for name in ("_ask", "keep", "write_whole"):
        ours = {key: n for key, n in done.items() if key[0] == name and key[1] != "state.pickle"}
        assert ours == {key: n for key, n in whole.items() if key in ours}
        assert len(ours) == 6 and set(ours.values()) == {1}, name
    files = sorted((tmp_path / "whole/main").glob("*.npz"))
    assert len(files) == 6
    for file in files:
        with np.load(file) as one, np.load(tmp_path / "cut/main" / file.name) as other:
            assert one.files == other.files
            for part in one.files:
                np.testing.assert_array_equal(one[part], other[part], err_msg=f"{file} {part}")


def test_results_are_begun_and_written_once(script, store, tmp_path, monkeypatch):
    """What is refused: a second run, other code, and a start without what was kept."""
    asked, real = Counter(), walk.Walk._ask

    def noted(self, pool, job, where, result):
        asked[result.weekend.key] += 1
        real(self, pool, job, where, result)

    monkeypatch.setattr(walk.Walk, "_ask", noted)
    code, made = tmp_path, tmp_path / "results"
    (code / "src").mkdir()
    (code / "src/engine.py").write_text("1")
    monkeypatch.setattr(script, "old_code", lambda: code)
    monkeypatch.setattr(script, "FIRST_YEAR", 2040)
    monkeypatch.setattr(script, "select", lambda past, year: (
        SimpleNamespace(candidate=SimpleNamespace(name="any")), None))
    monkeypatch.setattr(script, "engine", lambda found, _: found)
    monkeypatch.setattr(script, "flatten", lambda record, _: pl.DataFrame({"n": [record.order]}))

    def run(cache="kept", year=2041):
        script.main(tmp_path / "data", year, made, tmp_path / cache)

    def dies(*_):
        raise Killed

    with monkeypatch.context() as patch:
        patch.setattr(script, "answer", dies)
        with pytest.raises(Killed):
            run()
    for other in ({"cache": "elsewhere"}, {"year": 2040}):
        with pytest.raises(RuntimeError, match="was begun with"):
            run(**other)
    (code / "src/engine.py").write_text("2")
    with pytest.raises(RuntimeError, match="was begun with"):
        run()
    (code / "src/engine.py").write_text("1")
    with script.resume.alone(tmp_path / "kept"), pytest.raises(RuntimeError, match="at work"):
        run()
    assert not asked
    run()
    assert len(asked) == 6 and set(asked.values()) == {1}
    assert pl.read_parquet(made / "old_engine.parquet")["n"].to_list() == [1, 2, 3]
    with pytest.raises(SystemExit, match="written once"):
        run()
    # One race of the past is gone: the table would come out with other numbers and say nothing.
    (made / "old_engine.parquet").unlink()
    next((tmp_path / "kept").glob("*/main/2040-02.npz")).unlink()
    with pytest.raises(SystemExit, match="5 of 6"):
        run()
    assert set(asked.values()) == {1}
    assert str(tmp_path) not in (made / "old_engine_made_by.json").read_text()
