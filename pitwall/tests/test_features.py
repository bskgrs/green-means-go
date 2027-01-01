"""The variables of the models: one moment for both cars, and nothing from later."""

from datetime import timedelta
from pathlib import Path

import numpy as np
import polars as pl
import pytest

from pitwall.data.openf1 import SCHEMAS
from pitwall.data.pits import penalties_open
from pitwall.data.race import FEED_LAG, Race
from pitwall.data.store import Store, Weekend
from pitwall.exam.leakage import FIELDS, cut
from pitwall.exam.questions import car_sheet, pair_sheet
from pitwall.features import Describer, car_names, pair_names, pair_row, race_names
from pitwall.models.form import Form
from pitwall.sim.engine import Racing

ROOT = Path(__file__).parent


@pytest.fixture(scope="module")
def known():
    """A real race of 2024 after one race has been learned from."""
    store = Store(ROOT / "fixtures", ROOT.parent / "seasons")
    first, second = (store.weekend(2024, s) for s in store.races(2024)[:2])
    racing, form = Racing(), Form()
    racing.update(first)
    form.update(first)
    session = store.races(2024)[1]
    tables = store.tables(2024, session["meeting_key"])
    rng = np.random.default_rng(0)
    for name in ("laps", "weather"):  # the fixtures were saved before these columns were used
        missing = [c for c in SCHEMAS[name] if c not in tables[name].columns]
        tables[name] = tables[name].with_columns(
            pl.Series(c, 30 + rng.random(tables[name].height)) for c in missing)
    return with_race(second, tables), racing, form, tables, session


def with_race(weekend: Weekend, tables: dict) -> Weekend:
    return Weekend(Race(weekend.race.meta, tables), weekend.rules, weekend.season,
                   weekend.practice, weekend.qualifying)


def asked_apart(race: Race):
    """A question whose cars crossed the line well apart, and the front car's own moment."""
    moment = max((m for m in pair_sheet(race).moments if m.view.status == 0),
                 key=lambda m: m.view.cross[m.behind, m.lap] - m.view.cross[m.row, m.lap])
    return moment, race.full.decision_time(moment.row, moment.lap)


def test_an_event_between_the_two_cars_is_in_both_rows(known):
    weekend, racing, form, tables, session = known
    moment, own = asked_apart(weekend.race)
    schema = tables["race_control"].schema
    message = {"session_key": weekend.race.meta.session_key, "message": "SAFETY CAR DEPLOYED",
               "date": session["date_start"] + timedelta(
                   seconds=(own + moment.time) / 2 - FEED_LAG)}
    extra = pl.DataFrame([{c: message.get(c) for c in schema}], schema=schema)
    race = with_race(weekend, tables | {
        "race_control": pl.concat([tables["race_control"], extra])})
    describer = Describer(race, racing, form)
    view, early = race.race.at(moment.time), race.race.at(own)
    now, before = describer.at(view), describer.at(early)
    pair = dict(zip(pair_names(), pair_row(now, view, moment.row, moment.behind, moment.lap),
                    strict=True))
    status = race_names().index("status_sc")
    assert pair["status_sc"] == 1 and before.race[status] == 0
    # The stop forecast of the front car itself has to know about the safety car.
    stop = car_names().index("pit_gain")
    assert pair["front_pit_gain"] == now.cars[moment.row, stop]
    assert now.cars[moment.row, stop] != before.cars[moment.row, stop]
    assert pair["behind_minus_front_pit_gain"] == \
        now.cars[moment.behind, stop] - now.cars[moment.row, stop]


def test_a_follower_still_on_the_lap_counts_as_close(known):
    """Followers cross the line after the question is asked: far behind only if they are."""
    weekend, racing, form, *_ = known
    race, checked = weekend.race, 0
    for moment in car_sheet(race).moments:
        view, row = moment.view, moment.row
        later = race.full.cross[:, moment.lap] - race.full.cross[row, moment.lap]
        later[~view.running | ~(later > 0)] = np.inf
        if view.done[row] != moment.lap or not 5 < later.min() < 55 \
                or np.isfinite(view.cross[later.argmin(), moment.lap]):
            continue
        said = Describer(weekend, racing, form).at(view).cars[row, car_names().index("gap_behind")]
        assert abs(said - later.min()) < 15, moment.lap
        checked += 1
    assert checked >= 5


DRIVE = "DRIVE THROUGH PENALTY FOR CAR {} (AAA) - SPEEDING"
SAID = "5 SECOND TIME PENALTY FOR CAR {} (AAA) - SPEEDING IN THE PIT LANE"


@pytest.mark.parametrize("garble", [False, True])
def test_later_rows_change_nothing(known, garble):
    """Rows not yet published at the moment, removed or garbled, as in the leakage exam."""
    weekend, racing, form, tables, session = known
    key, rng = weekend.race.meta.session_key, np.random.default_rng(1)
    questions = [m for m in pair_sheet(weekend.race).moments
                 if m.lap <= weekend.race.meta.laps // 2]
    schema = tables["race_control"].schema
    for moment in questions[::4]:
        now = session["date_start"] + timedelta(seconds=moment.time)
        # Happened just before and just after the last moment that is published in time.
        number = int(weekend.race.numbers[moment.row])
        rows = [{"session_key": key, "date": now - timedelta(seconds=FEED_LAG + early),
                 "message": text.format(number)} for text, early in (
                     (SAID, 1.0), (SAID, -1.0), (DRIVE, 2.0), ("PENALTY SERVED - " + DRIVE, -1.0),
                     ("SAFETY CAR THROUGH THE PIT LANE", -1.0))]
        stop = {"session_key": key, "driver_number": number, "lap_number": moment.lap,
                "date": now - timedelta(seconds=FEED_LAG - 1), "lane_duration": 20.0}
        wet = {"session_key": key, "date": now - timedelta(seconds=FEED_LAG - 1), "rainfall": 1.0,
               "track_temperature": 5.0, "air_temperature": 5.0}
        full = tables | {
            "race_control": pl.concat([tables["race_control"], pl.DataFrame(
                [{c: row.get(c) for c in schema} for row in rows], schema=schema)]),
            "pit": pl.concat([tables["pit"], pl.DataFrame(
                [{c: stop.get(c) for c in tables["pit"].schema}], schema=tables["pit"].schema)]),
            "weather": pl.concat([tables["weather"], pl.DataFrame(
                [{c: wet.get(c) for c in tables["weather"].schema}],
                schema=tables["weather"].schema)]).sort("date")}
        found, seen = [], {}
        for these in (full, cut(full, key, now, rng if garble else None)):
            race = with_race(weekend, these)
            view = race.race.at(moment.time)
            assert penalties_open(view)[0][moment.row] >= 5
            for name in FIELDS:
                said = getattr(view, name)
                np.testing.assert_array_equal(said, seen.setdefault(name, said), name)
            found.append(Describer(race, racing, form).at(view))
        assert np.isfinite(found[0].cars).mean() > 0.7
        np.testing.assert_array_equal(found[0].cars, found[1].cars)
        np.testing.assert_array_equal(found[0].race, found[1].race)
