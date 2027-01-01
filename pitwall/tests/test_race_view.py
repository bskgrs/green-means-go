"""Reading a race: track status, pit visits, stints and the exam's own questions."""

from dataclasses import replace
from datetime import timedelta
from pathlib import Path

import numpy as np
import polars as pl
import pytest

from invent import Invented, write_season
from pitwall.data.pits import CHANGE, POSSIBLE, THROUGH, UNCLEAR, penalty_open, visits
from pitwall.data.race import FEED_LAG, GREEN, RED, SC, VSC, Race, _Track
from pitwall.data.store import Store
from pitwall.exam.questions import pair_sheet

HOUR = 14 * 3600.0


def follow(*messages):
    track = _Track(HOUR)
    for time, flag, scope, text in messages:
        track.hear(time, flag, scope, text)
    track.wait(1e5)
    return track.changes[1:]


def test_green_light_at_the_pit_exit_does_not_end_a_safety_car():
    """The order of messages at a race that started behind the safety car."""
    assert follow((0, "RED", "Track", "RED FLAG"),
                  (3000, "CLEAR", "Track", "TRACK CLEAR"),
                  (3600, "", "", "RACE WILL RESUME AT 16:20"),
                  (4500, "", "", "RACE WILL START BEHIND THE SAFETY CAR"),
                  (4801, "GREEN", "Track", "GREEN LIGHT - PIT EXIT OPEN"),
                  (5375, "", "", "ROLLING START")) == [(0, RED), (4800, SC), (5375, GREEN)]


def test_red_flag_ends_at_the_announced_minute():
    assert follow((1000, "", "", "SAFETY CAR DEPLOYED"), (1100, "RED", "Track", "RED FLAG"),
                  (1500, "CLEAR", "Track", "TRACK CLEAR"),
                  (1600, "", "", "RACE WILL RESUME AT 15:40 - STANDING START PROCEDURE"),
                  ) == [(1000, SC), (1100, RED), (2400, SC), (2580, GREEN)]


def test_virtual_safety_car_in_both_spellings():
    for text in ("VIRTUAL SAFETY CAR DEPLOYED", "VSC DEPLOYED"):
        assert follow((10, "", "", text), (90, "CLEAR", "Track", "TRACK CLEAR")) == [
            (10, VSC), (90, GREEN)]


@pytest.fixture(scope="module")
def weekend(tmp_path_factory):
    root = tmp_path_factory.mktemp("view")
    write_season(root, Invented(circuits=("Alpha",), laps=30))
    store = Store(root / "data", root / "seasons")
    return store, store.races(2041)[0], root


def test_a_stop_becomes_known_step_by_step(weekend):
    store, session, _ = weekend
    race = store.weekend(2041, session).race
    lap = int(np.flatnonzero(race.full.inlap[0])[0])
    known = next(time for time, row, n, _ in race.pits if row == 0 and n == lap) + FEED_LAG
    before, after = race.at(known - 0.1), race.at(known + 0.1)
    assert not before.inlap[0, lap] and after.inlap[0, lap]
    assert [v.kind for v in visits(after) if v.row == 0] == [UNCLEAR]
    assert after.compound[0, lap + 1] == -1 and after.age[0, lap + 1] == 1
    later = race.at(race.full.cross[0, lap + 1] + 30)
    assert later.compound[0, lap + 1] >= 0
    assert [v.kind for v in visits(later) if v.row == 0] == [CHANGE]
    hidden = race.at(race.full.cross[0, lap + 1] + 30, hide_stints=True)
    assert [v.kind for v in visits(hidden) if v.row == 0] == [POSSIBLE]


def test_stops_are_found_without_pit_records(weekend):
    """The archive has no pit records for the first races of 2023."""
    store, session, _ = weekend
    tables = store.tables(2041, session["meeting_key"])
    meta = store.weekend(2041, session).race.meta
    bare = Race(replace(meta, pit_records=False), tables | {"pit": tables["pit"].clear()}).full
    full = Race(meta, tables).full
    np.testing.assert_array_equal(bare.inlap, full.inlap)
    np.testing.assert_array_equal(bare.compound, full.compound)


def test_an_unknown_moment_is_an_error(weekend):
    store, session, _ = weekend
    with pytest.raises(ValueError, match="not known"):
        store.weekend(2041, session).race.at(np.nan)


def test_open_penalty(weekend):
    store, session, _ = weekend
    tables = store.tables(2041, session["meeting_key"])
    meta = store.weekend(2041, session).race.meta
    message = pl.DataFrame({
        "session_key": [meta.session_key], "driver_number": [None],
        "date": [session["date_start"].replace(minute=5)], "category": ["Other"], "flag": [None],
        "scope": [None], "message": ["FIA STEWARDS: 5 SECOND TIME PENALTY FOR CAR 1 (T01) - X"],
    }, schema=tables["race_control"].schema)
    race = Race(meta, tables | {"race_control": pl.concat([tables["race_control"], message])})
    stop = race.full.cross[0, np.flatnonzero(race.full.inlap[0])[0]]
    assert penalty_open(race.at(stop - 60), 0) and not penalty_open(race.at(stop - 60), 1)
    assert not penalty_open(race.at(stop + 200), 0)


def test_pairs_are_neighbours_within_reach():
    root = Path(__file__).parent
    store = Store(root / "fixtures", root.parent / "seasons")
    race = store.weekend(2024, store.races(2024)[1]).race
    sheet = pair_sheet(race)
    assert len(sheet.moments) > 50
    for moment in sheet.moments:
        ends = moment.view.cross[:, moment.lap]
        gap = ends[moment.behind] - ends[moment.row]
        assert 0 < gap <= 3.0
        assert not ((ends > ends[moment.row]) & (ends < ends[moment.behind])).any()


@pytest.mark.parametrize("before_the_question", [True, False])
def test_both_cars_of_a_pair_are_seen_at_one_moment(weekend, before_the_question):
    """An event between the two cars' own moments is known for both, a later one for neither."""
    store, session, _ = weekend
    race = store.weekend(2041, session).race
    first = max(pair_sheet(race).moments,
                key=lambda m: m.view.cross[m.behind, m.lap] - m.view.cross[m.row, m.lap])
    own = race.full.decision_time(first.row, first.lap)
    asked = race.full.decision_time(first.behind, first.lap)
    assert asked - own > 0.2
    published = (own + asked) / 2 if before_the_question else asked + 0.1
    tables = store.tables(2041, session["meeting_key"])
    message = {"session_key": race.meta.session_key, "message": "SAFETY CAR DEPLOYED",
               "date": session["date_start"] + timedelta(seconds=published - FEED_LAG)}
    schema = tables["race_control"].schema
    race = Race(race.meta, tables | {"race_control": pl.DataFrame(
        [{c: message.get(c) for c in schema}], schema=schema)})
    moment = next(m for m in pair_sheet(race).moments
                  if (m.lap, m.row, m.behind) == (first.lap, first.row, first.behind))
    assert moment.time == asked and moment.view.time == asked
    assert race.at(own).status == GREEN  # the front car's own moment would have missed it
    assert moment.view.status == (SC if before_the_question else GREEN)


def changed(weekend, pits, stints, messages=(), number=1):
    """The first car's race with other pit visits, tyre sets and messages."""
    store, session, _ = weekend
    tables = store.tables(2041, session["meeting_key"])
    race = store.weekend(2041, session).race
    others = {name: tables[name].filter(pl.col("driver_number") != number)
              for name in ("pit", "stints")}
    key, start = race.meta.session_key, session["date_start"]

    def rows(name, values):
        return pl.DataFrame([{c: v.get(c) for c in tables[name].schema} for v in values],
                            schema=tables[name].schema)

    def when(lap, late):
        return start + timedelta(seconds=float(race.full.cross[0, lap]) + late)

    return Race(race.meta, tables | {
        "pit": pl.concat([others["pit"], rows("pit", [
            {"session_key": key, "driver_number": number, "lap_number": n, "date": when(n, 15),
             "lane_duration": 21.0} for n in pits])]),
        "stints": pl.concat([others["stints"], rows("stints", [
            {"session_key": key, "driver_number": number, "stint_number": i + 1, "lap_start": n,
             "compound": name, "tyre_age_at_start": age}
            for i, (n, name, age) in enumerate(stints)])]),
        "race_control": rows("race_control", [
            {"session_key": key, "date": when(n, 0), "message": text} for n, text in messages])})


def test_one_stop_takes_one_set(weekend):
    """Two sets recorded around one stop: the second must not reach back to it."""
    sets = [(1, "MEDIUM", 0), (18, "HARD", 0), (19, "SOFT", 9)]
    race = changed(weekend, [17], sets)
    view = race.at(race.full.cross[0, 18] + 30)
    assert view.compound[0, 18] == 2 and view.age[0, 18] == 1
    assert race.full.compound[0, 25] == 2


def test_a_set_recorded_many_laps_late_belongs_to_the_last_stop(weekend):
    race = changed(weekend, [12], [(1, "MEDIUM", 0), (19, "HARD", 0)])
    assert race.full.inlap[0].sum() == 1 and race.full.compound[0, 13] == 2
    before = race.at(race.full.cross[0, 15] + 30)
    assert before.compound[0, 13] == -1 and before.age[0, 15] == 3


def test_a_set_without_a_stop_is_ignored(weekend):
    race = changed(weekend, [12], [(1, "MEDIUM", 0), (2, "HARD", 0), (13, "SOFT", 0)])
    assert race.full.compound[0, 5] == 1 and race.full.compound[0, 13] == 0
    assert race.full.inlap[0].sum() == 1


DRIVE = "FIA STEWARDS: DRIVE THROUGH PENALTY FOR CAR 1 (T01) - SPEEDING"


def test_drive_through_keeps_the_tyres(weekend):
    """The first visit after the penalty serves it, even if the archive names a set there."""
    messages = [(10, DRIVE), (13, DRIVE.replace("DRIVE", "PENALTY SERVED - DRIVE", 1))]
    race = changed(weekend, [12, 20], [(1, "MEDIUM", 0), (12, "SOFT", 0), (21, "HARD", 0)],
                   messages)
    for time in (race.full.cross[0, 12] + 30, race.full.cross[0, 14] + 30):
        view = race.at(time)
        assert view.inlap[0, 12] and not view.changed[0, 13] and view.age[0, 13] == 13
    assert [v.kind for v in visits(race.full) if v.row == 0] == [THROUGH, CHANGE]
    assert not penalty_open(race.at(race.full.cross[0, 15] + 30), 0)
    assert not penalty_open(race.at(race.full.cross[0, 25] + 30), 0)


def test_a_set_whose_age_runs_on_is_no_stop(weekend):
    race = changed(weekend, [12, 20], [(1, "MEDIUM", 2), (13, "MEDIUM", 14), (21, "MEDIUM", 3)])
    assert [v.kind for v in visits(race.full) if v.row == 0] == [THROUGH, CHANGE]
    assert race.full.age[0, 15] == 17 and race.full.age[0, 21] == 4


def test_safety_car_through_the_pit_lane_is_no_stop_until_a_set_is_named(weekend):
    messages = [(9, "SAFETY CAR DEPLOYED"), (10, "SAFETY CAR THROUGH THE PIT LANE")]
    race = changed(weekend, [11, 12], [(1, "MEDIUM", 0), (13, "HARD", 0)], messages)
    view = race.at(race.full.cross[0, 12] + 30)
    assert not view.changed[0, 2:].any() and view.age[0, 13] == 13
    assert [v.kind for v in visits(race.full) if v.row == 0] == [THROUGH, CHANGE]


def test_one_wrong_lap_start_moves_no_crossing(weekend):
    """The start of lap 12 is a minute late, as for Russell at Sakhir 2025, lap 38."""
    store, session, _ = weekend
    tables = store.tables(2041, session["meeting_key"])
    race = store.weekend(2041, session).race
    wrong = (pl.col("driver_number") == 1) & (pl.col("lap_number") == 12)
    laps = tables["laps"].with_columns(
        pl.when(wrong).then(pl.col("date_start") + timedelta(seconds=60))
        .otherwise(pl.col("date_start")).alias("date_start"))
    found = Race(race.meta, tables | {"laps": laps}).full.cross
    np.testing.assert_allclose(found, race.full.cross, atol=0.5)


def test_live_places_appear_after_their_delay_and_not_for_a_grid_alone(weekend):
    store, session, _ = weekend
    tables = store.tables(2041, session["meeting_key"])
    race = store.weekend(2041, session).race
    first, second = (int(n) for n in race.numbers[:2])
    early = tables["position"].filter(pl.col("date") <= session["date_start"])
    assert np.isnan(Race(race.meta, tables | {"position": early}).at(3000.0).place).all()
    moved = pl.DataFrame([
        {"session_key": race.meta.session_key, "driver_number": number, "position": place,
         "date": session["date_start"] + timedelta(seconds=seconds)}
        for seconds, number, place in ((-60, first, 1), (-60, second, 2), (1000, first, 2),
                                       (1000, second, 1))], schema=tables["position"].schema)
    fed = Race(race.meta, tables | {"position": moved})
    assert np.isnan(fed.at(1000 + FEED_LAG - 0.1).place).all()
    assert fed.at(1000 + FEED_LAG).place[:2].tolist() == [2, 1]
    assert np.isnan(fed.at(2000.0).place[2:]).all()  # never published
