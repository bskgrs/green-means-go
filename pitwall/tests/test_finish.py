"""The finish: what is asked on the grid, what it is measured by, and that no result leaks in."""

import pickle
import shutil
from dataclasses import fields, replace
from datetime import timedelta

import numpy as np
import polars as pl
import pytest

from invent import Invented, write_results, write_season
from pitwall.data import official
from pitwall.data.store import Store
from pitwall.exam import outcome
from pitwall.exam.foresee import foresee, grade
from pitwall.exam.register import Register, RegisterError
from pitwall.models import finish
from pitwall.models.finish import NEXT_STOP, PLACE, RETIRED, Finish

FIRST = Invented(year=2050, circuits=("Alpha", "Beta", "Gamma"), laps=24)
GONE = 7  # car number: on the grid of the last race, and then it does not start


def without(tables: dict[str, pl.DataFrame], car: int) -> dict[str, pl.DataFrame]:
    """The car stays in the entry list and on the published grid, and never drives."""
    return {name: table if name in ("drivers", "position") or "driver_number" not in table.columns
            else table.filter(pl.col("driver_number") != car) for name, table in tables.items()}


@pytest.fixture(scope="module")
def store(tmp_path_factory):
    root = tmp_path_factory.mktemp("finish")
    write_season(root, FIRST)
    write_season(root, replace(FIRST, year=2051, seed=2))
    store = Store(root / "data", root / "seasons")
    session = store.races(2051)[1]
    folder = root / "data" / "raw" / "2051"
    for name, table in without(store.tables(2051, session["meeting_key"]), GONE).items():
        table.write_parquet(folder / f"{session['meeting_key']}_{name}.parquet")
    write_results(store, {"2051-Beta": GONE})
    return store


@pytest.fixture(scope="module")
def walked(store):
    return list(outcome.Walker(store, 1).walk(outcome.races_of(store, [2050, 2051])))


def test_a_car_that_will_not_start_is_asked_about_and_not_scored(walked):
    _, circuit, sheet, truth = walked[4]
    mine = sheet.asked[:, 2] == GONE
    assert circuit == "Beta" and (sheet.asked[mine, 0] == 0).all() and mine.sum() == 1
    assert np.isnan(truth.place[mine]).all() and np.isnan(truth.retired[mine]).all()
    assert (sheet.asked[:, 0] == 0).sum() == FIRST.cars
    started = (sheet.asked[:, 0] == 0) & ~mine
    assert sorted(truth.place[started]) == list(range(1, FIRST.cars))
    model = taught(walked[:4])
    table = outcome.rows(model.ahead(sheet), sheet, truth, 2, circuit, "updated")
    missed = pl.col("target") == "did not start"
    assert table.filter(missed)["car"].to_list() == [GONE]
    scored = table.filter(~missed)
    assert GONE not in scored["car"].to_list() and scored["loss"].is_finite().all()


def taught(races) -> Finish:
    model = Finish()
    for _, _, sheet, truth in races:
        model.learn(sheet, truth)
    return model


def test_the_official_result_of_a_race_changes_nothing_before_it(store, walked):
    """Deleted, or with other cars not starting: questions and forecasts stay bit for bit."""
    session = store.races(2051)[1]
    path = store.root / "raw" / "2051" / f"{session['meeting_key']}_result.parquet"
    kept, table, model = path.read_bytes(), pl.read_parquet(path), taught(walked[:4])
    racing, form = finish.Racing(), finish.Form()
    past = [store.weekend(y, s) for y in (2050, 2051) for s in store.races(y)][:4]
    racing.fit(past)
    for weekend in past:
        form.update(weekend)
    state = pickle.dumps((racing, form))

    def asked():
        sheet = finish.describe(store.weekend(2051, session), *pickle.loads(state),
                                finish.laps_asked(FIRST.laps, FIRST.laps))
        return sheet, model.ahead(sheet)

    sheet, said = asked()
    assert GONE in sheet.asked[sheet.asked[:, 0] == 0, 2]
    try:
        for change in (None, {3: False, GONE: True}, dict.fromkeys(range(1, 31), False)):
            path.unlink(missing_ok=True)
            if change is not None:
                table.with_columns(started=pl.col("driver_number").replace_strict(
                    change, default=True)).write_parquet(path)
            again, forecasts = asked()
            for one in fields(sheet):
                np.testing.assert_array_equal(getattr(again, one.name), getattr(sheet, one.name))
            for name, forecast in forecasts.items():
                for target, values in forecast.items():
                    np.testing.assert_array_equal(values, said[name][target])
    finally:
        path.unlink(missing_ok=True)
        path.write_bytes(kept)


def test_chances_are_ordered_and_whole(walked):
    model = taught(walked[:4])
    for _, _, sheet, _ in walked[4:]:
        for forecast in model.ahead(sheet).values():
            assert (np.diff(forecast[PLACE], axis=1) >= -1e-9).all()
            assert (np.diff(forecast[NEXT_STOP], axis=1) >= -1e-9).all()
            for values in forecast.values():
                assert ((values >= 0) & (values <= 1)).all()
            assert forecast[RETIRED].shape == (len(sheet.asked),)


def test_season_only_and_frozen_versions(store):
    table = outcome.run(store, [2050], 2051, 1)
    assert set(table["version"]) == {"updated", "frozen", "season only"}
    size = table.group_by("version", "target", "model").len()
    assert size.group_by("target").agg(pl.col("len").n_unique())["len"].max() == 1
    first = table.filter((pl.col("order") == 1) & (pl.col("model") == "engine")
                         & (pl.col("lap") == 0) & (pl.col("target") == "win"))
    a, b = (first.filter(pl.col("version") == v)["chance"].to_numpy()
            for v in ("updated", "frozen"))
    np.testing.assert_array_equal(a, b)


def test_finished_races_are_not_simulated_again(store, tmp_path):
    """Two of its files are taken away, as if the run had been cut off there."""
    whole = outcome.run(store, [2050], 2051, 1)
    first = outcome.run(store, [2050], 2051, 1, tmp_path)
    files = sorted(tmp_path.rglob("*.pickle"))
    assert len(files) == 12  # 6 races updated, 3 frozen, 3 of this season only
    written = {path: path.stat().st_mtime_ns for path in files}
    for path in files[-2:]:
        path.unlink()
    again = outcome.run(store, [2050], 2051, 1, tmp_path)
    assert whole.equals(first, null_equal=True) and whole.equals(again, null_equal=True)
    changed = [path for path in files if path.stat().st_mtime_ns != written[path]]
    assert changed == files[-2:]


def test_a_forecast_is_written_before_the_race_and_graded_after_it(store, tmp_path):
    """The last race has a grid and nothing else yet; the clock says ten minutes to go."""
    session = store.races(2051)[2]
    copy = tmp_path / "data"
    shutil.copytree(store.root / "raw", copy / "raw")
    early = Store(copy, store.folder)
    folder, key = copy / "raw" / "2051", session["meeting_key"]
    start = session["date_start"]
    for name, table in store.tables(2051, key).items():
        if name != "drivers":
            dated = "date" if "date" in table.columns else "date_start"
            table = table.filter(pl.col(dated) < start) if dated in table.columns else table.clear()
        table.write_parquet(folder / f"{key}_{name}.parquet")
    (folder / f"{key}_result.parquet").unlink()
    register = Register(tmp_path / "register.jsonl", lambda: start - timedelta(minutes=10))
    entry = foresee(early, 2051, "Gamma", register)
    assert grade(early, register) == []
    assert set(entry["forecast"]) == {"engine", "regression", "simulation"}
    assert len(entry["forecast"]["engine"]) == FIRST.cars
    with pytest.raises(RegisterError, match="already written"):
        foresee(early, 2051, "Gamma", register)
    with pytest.raises(RegisterError, match="too late"):
        foresee(early, 2051, "Gamma", Register(tmp_path / "late.jsonl", lambda: start))
    # After the race the same forecast comes from the complete files: nothing of it was used.
    again = foresee(store, 2051, "Gamma", Register(tmp_path / "again.jsonl",
                                                   lambda: start - timedelta(minutes=5)))
    assert again["forecast"] == entry["forecast"]
    graded = grade(store, register)
    assert len(graded) == 3 and all(0 <= row["win"] <= 1 for row in graded)


def test_disqualified_cars_are_last(tmp_path):
    session = {"meeting_key": 5, "session_key": 50}
    official.write(tmp_path_folder(tmp_path), 5, official.from_openf1([
        {"session_key": 50, "driver_number": n, "dns": n == 9} for n in (1, 44, 3, 9)]))
    found = official.result(tmp_path, 2050, session, (44,))
    assert found == {1: (1, True), 3: (2, True), 9: (3, False), 44: (4, True)}


def tmp_path_folder(root):
    folder = root / "raw" / "2050"
    folder.mkdir(parents=True)
    return folder


def test_the_grid_forecast_does_not_depend_on_later_questions(walked):
    """The sheet of a whole race holds later laps, with fewer cars; `foresee` has the grid only."""
    for model in (Finish(), taught(walked[:4])):
        sheet = walked[5][2]
        grid = sheet.asked[:, 0] == 0
        alone = type(sheet)(*(getattr(sheet, f.name)[grid] for f in fields(sheet)))
        for name, forecast in model.ahead(sheet).items():
            for target, values in model.ahead(alone)[name].items():
                np.testing.assert_allclose(values, forecast[target][grid], rtol=1e-12)


def test_more_cars_than_ever_learned_from(walked):
    """Taught with fields of ten, asked about twelve: no place is certain but the last."""
    model, sheet = taught(walked[:4]), walked[5][2]
    more = replace(sheet, cars=sheet.cars + 2)
    grid = np.flatnonzero(sheet.asked[:, 0] == 0)
    place = model.ahead(more)["engine"][PLACE][grid]
    assert (place[:, FIRST.cars + 1:] == 1).all()
    assert (place[:, FIRST.cars] < 1).all() and place[:, FIRST.cars].min() < 0.99


def test_fixed_limits_stay_and_the_others_give_way():
    rng = np.random.default_rng(5)
    place = np.sort(rng.random((200, finish.PLACES)), 1)
    win, podium, points = np.sort(rng.random((3, 200)), 0)
    found = finish._around(place, {1: win, 3: podium, 10: points})
    assert (np.diff(found, axis=1) >= 0).all()
    for limit, chance in ((1, win), (3, podium), (10, points)):
        np.testing.assert_array_equal(found[:, limit - 1], chance)
    np.testing.assert_array_equal(finish._around(place, {3: place[:, 2]}), place)
    found = finish._around(place, {1: np.full(200, 0.6), 3: np.full(200, 0.5)})
    assert (found[:, :3] == 0.6).all() and (np.diff(found, axis=1) >= 0).all()
