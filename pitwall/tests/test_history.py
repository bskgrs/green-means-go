"""Races of 2018-2022 in the layout of the TracingInsights files."""

import json

import numpy as np
import pytest

from pitwall.data.history import FILES, _session, convert
from pitwall.data.race import RED
from pitwall.data.store import Store
from pitwall.exam.questions import pair_sheet
from pitwall.forecast import ForecastError
from pitwall.models.simulator import Simulator

LAPS, STOPPED, WAIT, LAP = 20, 4, 3000.0, 90.0
SEASON = """year = 2022
[compounds]
dry = ["SOFT", "MEDIUM", "HARD"]
wet = ["INTERMEDIATE", "WET"]
[passing]
system = "drs"
[[rules]]
type = "min_dry_compounds"
value = 2
source = "https://example.org/rules"
[[circuits]]
name = "Alpha"
laps = 20
"""


def files() -> dict[str, dict]:
    """Four cars, one second apart. Lap 4 is stopped: it starts anew, its time counts the wait."""
    names = ("time", "lap", "compound", "stint", "s1", "s2", "s3", "life", "dNum", "drv", "team",
             "pin", "pout", "vi1", "vi2", "vst", "lST", "sesT", "lSD")
    laps: dict[str, list] = {name: [] for name in names}
    for car in range(4):
        clock = 100.0 + car
        for lap in range(1, LAPS + 1):
            begin, time = clock, LAP
            if lap == STOPPED:
                begin, time = clock + WAIT, LAP + WAIT
            clock = begin + LAP
            row = {"time": time, "lap": lap, "compound": "MEDIUM", "stint": 1, "life": lap,
                   "dNum": str(car + 1), "drv": f"D{car}", "team": f"T{car // 2}",
                   "lST": begin, "sesT": clock,
                   "lSD": f"2022-07-03T14:{int(begin) // 60 % 60:02d}:00.000000000"}
            for name in names:
                laps[name].append(row.get(name, "None"))
    laps["lSD"] = ["None"] * len(laps["lSD"])
    laps["lSD"][0] = "2022-07-03T14:01:40.000000000"  # 100 s on the session clock
    red = 100.0 + LAP * (STOPPED - 1) + 20
    info = {"total_laps": LAPS, "track_status": {"Time": [0.0, red], "Status": ["1", "5"]},
            "session_status": {"Time": [100.0, red, red + WAIT - 30],
                               "Status": ["Started", "Aborted", "Started"]},
            "session_info": {"Key": 1, "StartDate": "2022-07-03T15:01:40", "GmtOffset": "01:00:00",
                             "Meeting": {"Key": 2, "Circuit": {"Key": 3, "ShortName": "Alpha"}}}}
    weather = {name: [] for name in ("wT", "wTT", "wAT", "wH", "wWS", "wP", "wR")}
    said = ("SAFETY CAR THROUGH THE PIT LANE", "SAFETY CAR DEPLOYED",
            "5 SECOND TIME PENALTY FOR CAR 2 (D1) - SAFETY CAR INFRINGEMENT")
    control = {"time": ["2022-07-03T14:20:00"] * 3, "cat": ["SafetyCar", "SafetyCar", "Other"],
               "flag": ["None"] * 3, "scope": ["None"] * 3, "msg": list(said),
               "dNum": ["None", "None", "2"]}
    return dict(zip(FILES, (laps, weather, control, info), strict=True))


def qualifying() -> dict[str, dict]:
    """The day before: car 3 is quickest, car 4 sets no time."""
    found = files()
    laps, about = found["session_laptimes"], found["session_info"]["session_info"]
    laps["time"] = [80.0 + abs(int(car) - 3) if car != "4" and lap == 2 else "None"
                    for car, lap in zip(laps["dNum"], laps["lap"], strict=True)]
    laps["sesT"] = ["None"] * len(laps["time"])
    laps["lSD"][0] = "2022-07-02T14:01:40.000000000"
    about |= {"Key": 9, "StartDate": "2022-07-02T15:01:40"}
    found["weather"] = {name: [value] for name, value in {
        "wT": 100.0, "wTT": 40.0, "wAT": 20.0, "wH": 50.0, "wWS": 1.0, "wP": 1000.0,
        "wR": False}.items()}
    return found


@pytest.fixture(scope="module")
def weekend(tmp_path_factory):
    root = tmp_path_factory.mktemp("history")
    event = root / "source" / "2022" / "Alpha Grand Prix"
    event.mkdir(parents=True)
    for name, content in files().items():
        (event / f"{name}.json").write_text(json.dumps(content))
    (event / "Qualifying").mkdir()
    for name, content in qualifying().items():
        (event / "Qualifying" / f"{name}.json").write_text(json.dumps(content))
    convert(root / "source", 2022, {}, root)
    (root / "seasons").mkdir()
    (root / "seasons" / "2022.toml").write_text(SEASON)
    store = Store(root, root / "seasons")
    return store.weekend(2022, store.races(2022)[0])


def test_a_stopped_lap_does_not_move_the_clock(weekend):
    full = weekend.race.full
    assert full.lap_status[0, STOPPED] == RED and np.isnan(full.lap_time[:, STOPPED]).all()
    # Every crossing against the session clock of the source, also the one before the red flag.
    laps = np.arange(1, LAPS + 1)
    truth = np.arange(4)[:, None] + LAP * laps + WAIT * (laps >= STOPPED)
    found = full.cross[:, 1:LAPS + 1] - full.cross[:, :1] + np.arange(4)[:, None]
    np.testing.assert_allclose(found, truth, atol=1.0)
    for moment in pair_sheet(weekend.race).moments:  # asked when the lap ends, not laps later
        assert moment.view.done.max() <= moment.lap + 1


def test_a_gap_the_simulation_cannot_give_is_an_error(weekend, monkeypatch):
    moment = pair_sheet(weekend.race).moments[0]
    model = Simulator()
    assert np.isfinite(model.gaps(weekend, moment)).all()

    def unknown(grid, world, plan, last, rng):
        return np.full((len(world.base), len(grid.done), last + 1), np.nan)

    monkeypatch.setattr("pitwall.models.simulator.simulate", unknown)
    with pytest.raises(ForecastError, match="2022-Alpha: no simulated gap"):
        model.predict(weekend, "pair", [moment])


def test_messages_about_cars_are_kept_and_status_messages_replaced(weekend):
    texts = [text for _, _, _, text in weekend.race.control]
    assert "SAFETY CAR THROUGH THE PIT LANE" in texts
    assert any(text.startswith("5 SECOND TIME PENALTY FOR CAR 2") for text in texts)
    assert "SAFETY CAR DEPLOYED" not in texts  # the timed track status shows none


def test_a_session_without_dates_starts_when_announced():
    raw = qualifying()
    raw["session_laptimes"]["lSD"] = ["None"] * len(raw["session_laptimes"]["lSD"])
    raw["session_info"]["session_start_time"] = 900.0
    session, at = _session(raw, 2022, "Practice 1")
    assert at(900.0) == session["date_start"]
    with pytest.raises(ValueError, match="no date"):
        _session(raw, 2022, "Race")


def test_qualifying_of_the_same_weekend_is_read(weekend):
    assert len(weekend.race.numbers) == 4 and not weekend.practice
    np.testing.assert_allclose(weekend.before["quali"], [2.5, 1.25, 0.0, np.nan])
    assert weekend.lap_length == 80.0
    assert weekend.race.practice_track_temperature == 40.0
    assert weekend.race.full.done.tolist() == [LAPS] * 4  # nothing of it is in the race
