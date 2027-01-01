"""Races of 2018-2022 for training, in the same tables as OpenF1. Never part of an exam.

Laps, tyres, stops, flags and weather: github.com/TracingInsights/<year> at a fixed commit.
Grid and results: the Jolpica-F1 dump. Both hold final values, corrected after the race, so this
history teaches; it decides no setting and no reported result. Treat as non-commercial data.
Not used: Australia 2018 (no flags or race control), Bahrain 2018 (session clock without a date),
Austria 2020 (lap times and track status five minutes apart) and Belgium 2021 (three laps behind
the safety car).
"""

import json
import re
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from io import BytesIO
from pathlib import Path
from urllib.parse import quote
from zipfile import ZipFile

import httpx
import polars as pl

from pitwall.data import official
from pitwall.data.openf1 import SCHEMAS, SESSION_COLUMNS
from pitwall.data.race import CLOCK_ERROR

COMMITS = {
    2018: "a7400353877fc0385c02f35625af9623492e3de1",
    2019: "71871ce0e4c1d24489a328a568f11ce3b8d386bb",
    2020: "3b0db1211fbd7dbadc87a8c680a2ac070a02224a",
    2021: "fb89e895a3cf322c3b1a6a5a3855355dc90e1b7f",
    2022: "635a4c8fb113dc24865c6a06c26857a1e5cea91c",
}
RAW = "https://raw.githubusercontent.com/TracingInsights"
LIST = "https://api.github.com/repos/TracingInsights"
FILES = ("session_laptimes", "weather", "rcm", "session_info")
BEFORE = ("Practice 1", "Practice 2", "Practice 3", "Qualifying")  # not all at every weekend
SKIPPED = {(2018, "Australian Grand Prix"), (2018, "Bahrain Grand Prix"),
           (2020, "Austrian Grand Prix"), (2021, "Belgian Grand Prix")}
CIRCUITS = {"Losail": "Lusail"}  # spelled as in OpenF1
SOFTNESS = ("HYPERSOFT", "ULTRASOFT", "SUPERSOFT", "SOFT", "MEDIUM", "HARD", "SUPERHARD")
ROLES = ("SOFT", "MEDIUM", "HARD")
CLEAR = "TRACK CLEAR"
NEUTRAL = re.compile("SAFETY CAR|VSC|RED FLAG|RESUME|STANDING START|ROLLING START|TRACK CLEAR")
KEPT = re.compile("TIME PENALTY|SAFETY CAR THROUGH THE PIT LANE")
WET = ("INTERMEDIATE", "WET")
# Public copy, some weeks old. Terms: CC BY-NC-SA 4.0, https://github.com/jolpica/jolpica-f1
DUMP = "https://api.jolpi.ca/data/dumps/download/delayed/?dump_type=csv"
WITHDREW = 30  # status in the Jolpica dump; without a lap the car never started


def prepare(root: Path) -> None:
    """Download and convert all these seasons. About 1,800 small files the first time."""
    folder = root / "sources"
    dump = folder / "jolpica"
    if not dump.exists():
        reply = httpx.get(DUMP, timeout=300, follow_redirects=True)
        reply.raise_for_status()
        with ZipFile(BytesIO(reply.content)) as archive:
            inside = [n for n in archive.namelist() if Path(n).name == n and n.endswith(".csv")]
            draft = folder / "jolpica.draft"
            draft.mkdir(parents=True, exist_ok=True)
            for name in inside:
                (draft / name).write_bytes(archive.read(name))
            draft.rename(dump)
    places, finish = grids(dump), results(dump)
    for year in COMMITS:
        fetch(folder / "laps", year)
        print(f"{year}: {len(convert(folder / 'laps', year, places, root, finish))} races",
              flush=True)


def fetch(folder: Path, year: int) -> None:
    """Download one season's races, practice and qualifying; files that exist are kept."""
    with httpx.Client(timeout=60, follow_redirects=True) as client:
        commit = COMMITS[year]
        listing = client.get(f"{LIST}/{year}/contents", params={"ref": commit})
        listing.raise_for_status()
        for entry in listing.json():
            event = entry["name"]
            if entry["type"] != "dir" or "Grand Prix" not in event or (year, event) in SKIPPED:
                continue
            for session in ("Race", *BEFORE):
                place = folder / str(year) / event / ("" if session == "Race" else session)
                for name in FILES:
                    target = place / f"{name}.json"
                    if target.exists():
                        continue
                    reply = client.get(f"{RAW}/{year}/{commit}/{quote(event)}/{quote(session)}/"
                                       f"{name}.json")
                    if reply.status_code == 404 and session != "Race":
                        break  # a sprint or a cancelled session
                    reply.raise_for_status()
                    place.mkdir(parents=True, exist_ok=True)
                    target.write_bytes(reply.content)


def convert(folder: Path, year: int, places: dict[tuple[int, str], dict[int, int]],
            root: Path, finish: dict[tuple[int, str], list[dict]] | None = None,
            ) -> dict[str, int]:
    """Write `root/raw/<year>`; returns the scheduled laps per meeting, in order of date."""
    out = root / "raw" / str(year)
    out.mkdir(parents=True, exist_ok=True)
    sessions = []
    for event in sorted(p for p in (folder / str(year)).iterdir() if p.is_dir()):
        if (year, event.name) in SKIPPED:
            continue
        raw = _read(event)
        session, tables = _race(year, event.name, raw, places)
        sessions.append(session)
        role = _roles(raw["session_laptimes"]["compound"])
        for name in BEFORE:
            if all((event / name / f"{file}.json").exists() for file in FILES):
                earlier, rows = _before(_read(event / name), name, role, session)
                sessions.append(earlier)
                for table, found in rows.items():
                    tables[table] += found
        if finish is not None:
            official.write(out, session["meeting_key"], [
                row | {"session_key": session["session_key"]} for row in finish[year, event.name]])
        for name, rows in tables.items():
            _table(rows, SCHEMAS[name]).write_parquet(
                out / f"{session['meeting_key']}_{name}.parquet")
    sessions.sort(key=lambda s: s["date_start"])
    _table(sessions, SESSION_COLUMNS).write_parquet(out / "sessions.parquet")
    return {f"{s['circuit_short_name']}|{s['meeting_key']}": s["laps"] for s in sessions
            if s["session_name"] == "Race"}


def _read(folder: Path) -> dict:
    return {name: json.loads((folder / f"{name}.json").read_text()) for name in FILES}


def _entries(dump: Path) -> pl.DataFrame:
    """Every car of every race of these seasons in the Jolpica dump."""
    def read(name: str, *columns: str) -> pl.DataFrame:
        return pl.read_csv(dump / f"formula_one_{name}.csv", columns=list(columns),
                           infer_schema_length=None)

    seasons = read("season", "id", "year").rename({"id": "season_id"})
    rounds = read("round", "id", "name", "season_id").rename({"id": "round_id"})
    races = read("session", "id", "round_id", "type").filter(pl.col("type") == "R")
    cars = read("roundentry", "id", "car_number").rename({"id": "round_entry_id"})
    return (read("sessionentry", "grid", "position", "laps_completed", "status",
                 "round_entry_id", "session_id")
             .join(races.rename({"id": "session_id"}), on="session_id")
             .join(rounds, on="round_id").join(seasons, on="season_id")
             .join(cars, on="round_entry_id").filter(pl.col("year").is_in(list(COMMITS))))


def grids(dump: Path) -> dict[tuple[int, str], dict[int, int]]:
    """(year, name of the Grand Prix) -> car number -> grid place."""
    found: dict[tuple[int, str], dict[int, int]] = {}
    for year, name, car, grid in _entries(dump).select(
            "year", "name", "car_number", "grid").iter_rows():
        if grid:  # 0 or nothing: started from the pit lane
            found.setdefault((year, name), {})[int(car)] = int(grid)
    return found


def results(dump: Path) -> dict[tuple[int, str], list[dict]]:
    """(year, name of the Grand Prix) -> cars in finishing order, for `official.write`."""
    found: dict[tuple[int, str], list[dict]] = {}
    table = _entries(dump).sort("year", "name", "position", nulls_last=True)
    for row in table.iter_rows(named=True):
        rows = found.setdefault((row["year"], row["name"]), [])
        began = row["status"] != WITHDREW or (row["laps_completed"] or 0) > 0
        rows.append({"driver_number": int(row["car_number"]), "place": len(rows) + 1,
                     "started": began})
    return found


def _table(rows: list[dict], schema: dict) -> pl.DataFrame:
    return pl.DataFrame({name: pl.Series(name, [row.get(name) for row in rows], dtype=kind,
                                         strict=False) for name, kind in schema.items()})


def _known(value):
    return None if value in ("None", "", "nan") else value


def _moment(text: str) -> datetime:
    return datetime.fromisoformat(text[:26]).replace(tzinfo=UTC)


def _race(year: int, event: str, raw: dict, places: dict) -> tuple[dict, dict[str, list[dict]]]:
    info, laps = raw["session_info"], raw["session_laptimes"]
    session, at = _session(raw, year, "Race")
    session["laps"] = int(info["total_laps"])
    key, begin = session["session_key"], session["date_start"]
    rows: dict[str, list[dict]] = {name: [] for name in SCHEMAS}
    role = _roles(laps["compound"])
    cars: dict[int, list[int]] = {}
    for i, (number, lap) in enumerate(zip(laps["dNum"], laps["lap"], strict=True)):
        if lap <= session["laps"]:
            cars.setdefault(int(number), []).append(i)
    for number, own in cars.items():
        own.sort(key=lambda i: laps["lap"][i])
        base = {"session_key": key, "driver_number": number}
        rows["drivers"].append(base | {"name_acronym": laps["drv"][own[0]],
                                       "team_name": laps["team"][own[0]]})
        if place := places.get((year, event), {}).get(number):
            rows["position"].append(base | {"date": begin - timedelta(minutes=5),
                                            "position": place})
        _laps(rows, laps, own, base, role, at)
    messages = raw["rcm"]
    for i, time in enumerate(messages["time"]):
        said = {name: _known(messages[name][i]) for name in ("cat", "flag", "scope", "msg", "dNum")}
        about_track = said["scope"] == "Track" and said["flag"] != "CHEQUERED" \
            or NEUTRAL.search(said["msg"] or "")
        if about_track and not KEPT.search(said["msg"] or ""):
            continue  # restarts are announced unevenly: the status below is complete
        rows["race_control"].append({
            "session_key": key, "date": _moment(time), "category": said["cat"],
            "flag": said["flag"], "scope": said["scope"], "message": said["msg"],
            "driver_number": None if said["dNum"] is None else int(float(said["dNum"]))})
    rows["race_control"] += [{"session_key": key, "date": at(time), "message": text}
                             | ({"flag": "CLEAR", "scope": "Track"} if text == CLEAR else {})
                             for time, text in _status(info)]
    rows["weather"] = _weather(raw["weather"], key, at)
    return session, rows


def _session(raw: dict, year: int, name: str) -> tuple[dict, Callable]:
    """The row of a session, and its clock: session seconds to a date."""
    about, laps = raw["session_info"]["session_info"], raw["session_laptimes"]
    hours, minutes, _ = (int(part) for part in about["GmtOffset"].lstrip("-").split(":"))
    offset = timedelta(hours=hours, minutes=minutes)
    offset = -offset if about["GmtOffset"].startswith("-") else offset
    begin = datetime.fromisoformat(about["StartDate"]).replace(tzinfo=UTC) - offset
    # Time zero of the session clock.
    clocks = [(day, clock) for day, clock in zip(laps["lSD"], laps["lST"], strict=True)
              if _known(day) and _known(clock) is not None]
    if clocks:
        zero = _moment(clocks[0][0]) - timedelta(seconds=float(clocks[0][1]))
    elif name == "Race":
        raise ValueError(f"race {about['Key']} of {year}: the session clock has no date")
    else:  # good to a minute, enough for a session of which only the order and weather count
        zero = begin - timedelta(seconds=float(raw["session_info"]["session_start_time"]))

    def at(session_time) -> datetime | None:
        seconds = _known(session_time)
        return None if seconds is None else zero + timedelta(seconds=float(seconds))

    place = about["Meeting"]["Circuit"]
    return {"session_key": about["Key"], "meeting_key": about["Meeting"]["Key"],
            "session_name": name, "session_type": name.split()[0],
            "circuit_key": place["Key"],
            "circuit_short_name": CIRCUITS.get(place["ShortName"], place["ShortName"]),
            "date_start": begin, "year": year, "is_cancelled": False}, at


def _before(raw: dict, name: str, role: dict[str, str], race: dict,
            ) -> tuple[dict, dict[str, list[dict]]]:
    """Laps, tyre sets and weather of a session before the race."""
    laps = raw["session_laptimes"]
    session, at = _session(raw, race["year"], name)
    if session["meeting_key"] != race["meeting_key"] or session["date_start"] >= race["date_start"]:
        raise ValueError(f"{name} does not belong before {race}")
    rows: dict[str, list[dict]] = {name: [] for name in ("laps", "pit", "stints", "weather")}
    cars: dict[int, list[int]] = {}
    for i, number in enumerate(laps["dNum"]):
        cars.setdefault(int(number), []).append(i)
    for number, own in cars.items():
        own.sort(key=lambda i: laps["lap"][i])
        _laps(rows, laps, own, {"session_key": session["session_key"], "driver_number": number},
              role, at)
    rows["weather"] = _weather(raw["weather"], session["session_key"], at)
    return session, rows


def _weather(weather: dict, key: int, at: Callable) -> list[dict]:
    names = {"wTT": "track_temperature", "wAT": "air_temperature", "wH": "humidity",
             "wWS": "wind_speed", "wP": "pressure"}
    return [{"session_key": key, "date": at(time), "rainfall": float(weather["wR"][i] is True)}
            | {new: _known(weather[old][i]) for old, new in names.items()}
            for i, time in enumerate(weather["wT"])]


def _status(info: dict) -> list[tuple[float, str]]:
    """The timed track status as the messages race control would send."""
    track, session = info["track_status"], info["session_status"]
    said = {"1": CLEAR, "4": "SAFETY CAR DEPLOYED", "5": "RED FLAG", "6": "VSC DEPLOYED"}
    found = [(time, said[code]) for time, code in zip(track["Time"], track["Status"], strict=True)
             if code in said]
    starts = [time for time, state in zip(session["Time"], session["Status"], strict=True)
              if state == "Started"]
    for restart in starts[1:]:  # a red flag ends with the restart, into whatever is shown then
        shown = [text for time, text in found if time <= restart and text != "RED FLAG"]
        found.append((restart, "ROLLING START"))
        if shown and shown[-1] != CLEAR and any(time <= restart and text == "RED FLAG"
                                                for time, text in found):
            last = max(time for time, text in found if time <= restart and text == shown[-1])
            red = max(time for time, text in found if time <= restart and text == "RED FLAG")
            if last > red:
                found.append((restart + 0.01, shown[-1]))
    return sorted(found)


def _laps(rows: dict[str, list[dict]], laps: dict, own: list[int], base: dict,
          role: dict[str, str], at) -> None:
    """Laps, pit visits and tyre sets of one car."""
    before, sets = None, 0
    for place, i in enumerate(own):
        begin, duration = _timing(laps, own, place)
        lap, stint = laps["lap"][i], _known(laps["stint"][i])
        following = own[place + 1] if place + 1 < len(own) else None
        rows["laps"].append(base | {
            "lap_number": lap, "date_start": at(begin),
            "lap_duration": duration,
            "is_pit_out_lap": lap > 1 and _known(laps["pout"][i]) is not None,
            "duration_sector_1": _known(laps["s1"][i]), "duration_sector_2": _known(laps["s2"][i]),
            "duration_sector_3": _known(laps["s3"][i]), "i1_speed": _known(laps["vi1"][i]),
            "i2_speed": _known(laps["vi2"][i]), "st_speed": _known(laps["vst"][i])})
        entered = _known(laps["pin"][i])
        if entered is not None:
            left = None if following is None else _known(laps["pout"][following])
            rows["pit"].append(base | {
                "lap_number": lap, "date": at(entered if left is None else left),
                "lane_duration": None if left is None else float(left) - float(entered)})
        if not sets or (stint is not None and stint != before):  # a missing number: same set
            sets += 1
            life = _known(laps["life"][i])
            rows["stints"].append(base | {
                "stint_number": sets, "lap_start": lap,
                "compound": role.get(laps["compound"][i]),
                "tyre_age_at_start": None if life is None else max(int(float(life)) - 1, 0)})
            before = stint
        rows["stints"][-1]["lap_end"] = lap


def _timing(laps: dict, own: list[int], place: int) -> tuple[float | None, float | None]:
    """Start and length of a lap; the length only if the session clock agrees with it.

    A lap stopped by a red flag has the restart as its start and the whole wait in its official
    time. It began when the lap before it ended.
    """
    i = own[place]
    time, begin, end = (_known(laps[name][i]) for name in ("time", "lST", "sesT"))
    if None in (time, begin, end) \
            or abs(float(end) - float(begin) - float(time)) <= CLOCK_ERROR:
        return begin, time
    if place and laps["lap"][own[place - 1]] == laps["lap"][i] - 1:
        begin = _known(laps["sesT"][own[place - 1]]) or begin
    return begin, None


def _roles(compounds: list[str]) -> dict[str, str]:
    """Softest, middle and hardest slick of this race; the names of 2018 were absolute."""
    seen = [c for c in SOFTNESS if c in set(compounds)]
    if set(seen) <= set(ROLES):
        found = {c: c for c in seen}
    else:  # with two slicks used the harder pair of roles is the usual race choice
        found = dict(zip(seen, ROLES if len(seen) != 2 else ROLES[1:], strict=False))
    return found | {c: c for c in WET}
