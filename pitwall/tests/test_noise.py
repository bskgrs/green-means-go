"""The tracker's noise levels, and forecasts that are not numbers.

Found on the races of 2018-2022, three faults together: the fit wrote the wet step into the spell
and the other levels fell to zero; for a car laps down the variance of its next lap shrank below
that of the present one, then below zero; and a wrong clock after red flags made cars look laps
down that were not (see test_history.py). The questions without a number were left out of the
scores of that model only.
"""

from dataclasses import replace
from datetime import timedelta
from pathlib import Path

import numpy as np
import polars as pl
import pytest

from invent import Invented, write_season
from pitwall.data.race import FEED_LAG, RED, Race
from pitwall.data.store import Store, Weekend
from pitwall.exam.questions import car_sheet
from pitwall.exam.record import Record
from pitwall.exam.select import losses
from pitwall.exam.walk import Walk
from pitwall.forecast import KINDS, MODELS, PACE, PACE_ANY, ForecastError, require_finite
from pitwall.models.effects import FITTED, fit_noise
from pitwall.models.mixture import Mixture
from pitwall.models.pace import Hierarchical
from pitwall.models.tracker import Noise, measure

ROOT = Path(__file__).parent


@pytest.fixture(scope="module")
def races():
    store = Store(ROOT / "fixtures", ROOT.parent / "seasons")
    return store, [store.weekend(2024, s) for s in store.races(2024)]


def test_the_fit_changes_only_the_levels_it_fits(races):
    start = Noise(spell=0.21, wet_step=1.7, fade=0.77)
    found = fit_noise([w.race.full for w in races[1]], start)
    assert replace(found, **{name: getattr(start, name) for name in FITTED}) == start
    assert 0.1 < found.lap < 1.0  # seconds: cars do not repeat a lap more exactly than this
    again = fit_noise([w.race.full for w in races[1]], found)
    assert 0.1 < again.lap < 1.0  # the next season starts from the last fit


def test_a_lap_the_leader_has_already_run_is_no_more_certain(races):
    view = races[1][1].race.at(races[1][1].race.full.decision_time(0, 20))
    state = measure(view, Noise())
    now = state.lap_time(0, 1, 10.0, 0)[1]
    for laps in (1, 2, 3):
        back, ahead = (state.lap_time(0, 1, 10.0, sign * laps)[1] for sign in (-1, 1))
        assert back > now and ahead > now


def test_cars_laps_down_get_a_number_with_almost_no_noise(races):
    """The state that failed at Monza 2020: levels near zero, a leader seemingly two laps on."""
    small = Noise(lap=1e-9, track_step=1e-9, car_step=1e-9, shared_lap=1e-9, spell=1.0)
    view = races[1][1].race.at(races[1][1].race.full.decision_time(0, 20))
    state = measure(view, small)
    found = [state.lap_time(0, 1, 10.0, ahead) for ahead in (-3, -2, -1, 1, 2)]
    assert np.isfinite(found).all()


def stopped_race(store: Store, weekend: Weekend, after: int) -> Weekend:
    """The race with a red flag of 25 minutes after lap `after`, and a standing restart."""
    session = store.races(2024)[1]
    tables = store.tables(2024, session["meeting_key"])
    begin, key = session["date_start"], session["session_key"]
    flag = float(np.nanmin(weekend.race.full.cross[:, after])) + 40.0
    pause = 1500.0

    def later(table: pl.DataFrame, column: str) -> pl.DataFrame:
        late = pl.col(column) > begin + timedelta(seconds=flag)
        return table.with_columns(pl.when(late & (pl.col("session_key") == key)).then(
            pl.col(column) + timedelta(seconds=pause)).otherwise(pl.col(column)).alias(column))

    moved = tables | {name: later(tables[name], column) for name, column in (
        ("laps", "date_start"), ("pit", "date"), ("race_control", "date"), ("weather", "date"))}
    # The lap in which the race was stopped lasts until the restart.
    own = pl.col("session_key") == key
    ends = pl.col("date_start") + pl.duration(milliseconds=pl.col("lap_duration") * 1000)
    running = own & (pl.col("date_start") <= begin + timedelta(seconds=flag)) \
        & (ends > begin + timedelta(seconds=flag))
    moved["laps"] = moved["laps"].with_columns(pl.when(running).then(
        pl.col("lap_duration") + pause).otherwise(pl.col("lap_duration")).alias("lap_duration"))
    schema = tables["race_control"].schema
    said = pl.DataFrame([{name: row.get(name) for name in schema} for row in (
        {"session_key": key, "date": begin + timedelta(seconds=flag), "flag": "RED",
         "scope": "Track", "message": "RED FLAG"},
        {"session_key": key, "date": begin + timedelta(seconds=flag + pause),
         "message": "STANDING START"})], schema=schema)
    moved["race_control"] = pl.concat([moved["race_control"], said])
    return Weekend(Race(weekend.race.meta, moved), weekend.rules, weekend.season,
                   weekend.practice)


def test_every_question_after_a_red_flag_gets_a_number(races):
    store, weekends = races
    model = Hierarchical()
    model.effects.noise = fit_noise([w.race.full for w in weekends], Noise())
    model.effects.update(weekends[0])
    after = 20
    weekend = stopped_race(store, weekends[1], after)
    assert weekend.race.full.lap_status.max() == RED
    sheet = car_sheet(weekend.race)
    asked = [m for m in sheet.moments if after < m.lap < after + 9]
    assert len(asked) > 50 and any(m.view.time > FEED_LAG for m in asked)
    forecast = model.predict(weekend, "car", asked)
    for target in (PACE, PACE_ANY):
        assert np.isfinite(forecast[target]).all()
        assert (np.diff(forecast[target], axis=-1) > 0).all()  # and a real spread


class Broken:
    """Answers all questions but one."""

    name, kinds = "broken", ("car",)

    def fit(self, weekends):
        pass

    def update(self, weekend, papers):
        raise AssertionError("learned from an invalid forecast")

    def predict(self, weekend, kind, moments):
        flat = np.full((len(moments), 4, 19), 90.0)
        flat[0, 1, 3] = np.nan
        return {PACE: flat, PACE_ANY: flat}


def test_an_invalid_forecast_stops_the_walk(tmp_path, monkeypatch):
    write_season(tmp_path, Invented(year=2040, circuits=("Alpha",), laps=20))
    monkeypatch.setitem(MODELS, "broken", Broken)
    monkeypatch.setattr(Broken, "batched", True, raising=False)  # stay in this process
    walk = Walk(Store(tmp_path / "data", tmp_path / "seasons"), ["broken"], 1)
    with pytest.raises(ForecastError, match="broken gave no finite pace for 1 of .* 2040-Alpha"):
        list(walk.run([2040]))


def test_no_questions_are_no_invalid_forecast():
    require_finite("any", "car", {PACE: np.empty((0, 4, 19)), PACE_ANY: np.empty((0, 4, 19))})


def test_an_invalid_forecast_is_not_left_out_of_a_comparison():
    said = np.full((5, 4, 19), 90.0)
    bad = said.copy()
    bad[2] = np.nan
    truth = {PACE: np.full((5, 4), 90.5), PACE_ANY: np.full((5, 4), 90.5)}
    good, broken = ({t: v for t in KINDS["car"]} for v in (said, bad))
    with pytest.raises(ForecastError, match="for 1 of 5"):
        Mixture().learn("car", truth, {"good": good, "broken": broken}, good)
    record = Record(2040, "Alpha", 1, {}, {"car": truth, "pair": {}}, np.zeros(0), {},
                    {"car": {"broken": broken}, "pair": {}})
    with pytest.raises(ForecastError, match="2040 Alpha"):
        losses([record], "broken")


def test_a_horizon_without_any_answer_moves_no_weight_and_stays_silent():
    """As the last horizon of Hockenheim 2019. Warnings are errors here."""
    truth = {t: np.full((6, 4), 90.0) for t in (PACE, PACE_ANY)}
    truth[PACE][:, 3] = np.nan
    near, far = ({t: np.full((6, 4, 19), 90.0 + off) + np.linspace(-1, 1, 19)
                  for t in (PACE, PACE_ANY)} for off in (0.1, 2.0))
    mixture = Mixture()
    mixture.learn("car", truth, {"near": near, "far": far}, near)
    weights = mixture.weights(PACE, ["far", "near"])
    assert np.isfinite(weights).all()
    assert (weights[1, :3] > weights[0, :3]).all() and weights[0, 3] == weights[1, 3]
