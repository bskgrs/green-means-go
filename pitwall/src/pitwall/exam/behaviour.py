"""E: what the engine calls in real races, lap by lap, next to what teams did.

A team's choice is not the right answer; these numbers describe behaviour, not quality.
"""

import json
import pickle
from collections.abc import Iterator
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np

from pitwall.data.race import GREEN, Race
from pitwall.data.store import Store, Weekend
from pitwall.decide.call import NO_CALL, PIT_NOW, Strategist
from pitwall.exam.resume import once
from pitwall.exam.walk import worker_pool
from pitwall.sim.engine import Racing

GRID_SLOTS = (1, 5, 10, 15)  # cars followed: fixed grid positions, known before the race
FIRST_LAP = 4


def followed(race: Race) -> list[int]:
    """Cars on the chosen grid slots; the next car back when a slot is unknown or empty."""
    order = np.argsort(np.where(np.isfinite(race.grid), race.grid, 99), kind="stable")
    return [int(order[min(slot, len(order)) - 1]) for slot in GRID_SLOTS]


def calls(strategist: Strategist, weekend: Weekend, row: int) -> Iterator[dict]:
    """A call after every lap the car completed, except the last of the race."""
    full = weekend.race.full
    for lap in range(FIRST_LAP, min(int(full.done[row]), weekend.race.meta.laps - 1) + 1):
        if not np.isfinite(full.cross[row, lap]):
            continue  # no crossing time in the archive, so no moment to decide at
        view = weekend.race.at(full.decision_time(row, lap))
        call = strategist.decide(weekend, view, row).as_dict()
        yield call | _situation(view, row, lap)


def _situation(view, row: int, lap: int) -> dict:
    order = np.sort(view.cross[np.isfinite(view.cross[:, lap]), lap])
    mine = view.cross[row, lap]
    place = int(np.searchsorted(order, mine)) + 1
    tyre = int(view.compound[row, lap + 1])
    names = view.meta.compounds
    return {"position": place, "status": int(view.status),
            "tyre": names[tyre] if tyre >= 0 else None,
            "age": int(np.nan_to_num(view.age[row, lap + 1])) - 1,
            "gap_ahead": float(mine - order[place - 2]) if place > 1 else None,
            "gap_behind": float(order[place] - mine) if place < len(order) else None}


def follow(strategist: Strategist, weekend: Weekend, row: int) -> dict:
    race, full = weekend.race, weekend.race.full
    finish = np.nanmin(full.cross[:, full.done.max()])  # some archives lack the last lap
    stops = [int(n) for n in np.flatnonzero(full.inlap[row]) if full.changed[row, n + 1]]
    return {
        "year": race.meta.year, "circuit": race.meta.circuit, "laps": race.meta.laps,
        "driver": race.names[row], "team": race.teams[row], "number": int(race.numbers[row]),
        "finished": int(full.done[row]),  # last lap completed; lapped cars have fewer too
        "retired": bool(full.cross[row, full.done[row]] < finish),
        "started_on": race.meta.compounds[full.compound[row, 1]]
        if full.compound[row, 1] >= 0 else None,
        "stops": [{"lap": n, "tyre": race.meta.compounds[full.compound[row, n + 1]]
                   if full.compound[row, n + 1] >= 0 else None,
                   "green": bool(full.lap_status[row, n] == GREEN)} for n in stops],
        "calls": list(calls(strategist, weekend, row)),
        "no_moment": sum(not np.isfinite(full.cross[row, lap]) for lap in range(
            FIRST_LAP, min(int(full.done[row]), race.meta.laps - 1) + 1)),
    }


def fixed_share(races: list[dict], share: float) -> dict[str, float]:
    return {_key(r): share * r["laps"] for r in races}


def circuit_median(races: list[dict], history: dict[str, list[tuple[int, float]]],
                   default: float) -> dict[str, float]:
    """Median first-stop share at this circuit in earlier seasons, else `default`."""
    found = {}
    for race in races:
        past = [share for year, share in history.get(race["circuit"], []) if year < race["year"]]
        found[_key(race)] = (np.median(past) if past else default) * race["laps"]
    return found


def _key(race: dict) -> str:
    return f"{race['year']}-{race['circuit']}"


def summary(cars: list[dict], rivals: dict[str, dict[str, float]]) -> list[dict]:
    """Behaviour per car-race; averages over races are taken by the report."""
    rows = []
    for car in cars:
        made = [c for c in car["calls"] if c["action"] != NO_CALL]
        by_lap = {c["lap"]: c for c in made}
        stops = [s["lap"] for s in car["stops"]]
        ready = [by_lap[n] for n in stops if n in by_lap]
        near = [any(by_lap.get(n + d, {}).get("action") == PIT_NOW for d in (-2, -1, 0, 1, 2))
                for n in stops if n in by_lap]
        away, later, plans = [], [], []
        rival_away = {name: [] for name in rivals}
        for call in made:
            following = next((n for n in stops if n >= call["lap"]), None)
            if following is None:
                continue
            planned = call["planned_lap"] or car["laps"]
            if following != stops[0]:
                later.append(abs(planned - following))
                continue  # the rules name a first stop only
            away.append(abs(planned - following))
            for name, laps in rivals.items():
                rival_away[name].append(abs(max(laps[_key(car)], call["lap"]) - following))
        for a, b in zip(made, made[1:], strict=False):
            stopped = a["lap"] in stops
            if b["lap"] == a["lap"] + 1 and not stopped and a["action"] != PIT_NOW:
                plans.append(abs((a["planned_lap"] or car["laps"]) - (b["planned_lap"]
                                                                      or car["laps"])))
        rows.append({
            "race": _key(car), "driver": car["driver"], "calls": len(made),
            "no_call": len(car["calls"]) - len(made), "no_moment": car["no_moment"],
            "team_stops": len(ready), "pit_now_at_team_stop": sum(
                c["action"] == PIT_NOW for c in ready),
            "pit_now_within_2": sum(near),
            "pit_now": sum(c["action"] == PIT_NOW for c in made),
            "away": away, "away_later": later, "rival_away": rival_away, "plan_moves": plans,
            "late_stop": sum((c["planned_lap"] or 0) > car["laps"] - 3 for c in made),
        })
    return rows


def _follow_job(job: Path, where: tuple, row: int) -> dict:
    root, seasons, year, session = where
    strategist = Strategist(pickle.loads(job.read_bytes()))
    return follow(strategist, Store(root, seasons).weekend(year, session), row)


def run(store: Store, year: int, workers: int, history: list[int],
        learn: bool = True, done: Path | None = None) -> Iterator[list[dict]]:
    """Follow the chosen cars through a season; the engine learns after every race. Cars whose
    calls are in the folder `done` are not followed again."""
    racing = Racing()
    racing.fit([store.weekend(y, s) for y in history for s in store.races(y)])
    with worker_pool(workers) as pool, TemporaryDirectory() as folder:
        waiting = []
        for session in store.races(year):
            weekend = store.weekend(year, session)
            job = Path(folder) / f"{session['session_key']}.pickle"
            job.write_bytes(pickle.dumps(racing))
            where = (store.root, store.folder, year, session)
            path = f"{session['session_key']}-{{}}.pickle"
            waiting.append([pool.submit(once, done and done / path.format(row),
                                        _follow_job, job, where, row)
                            for row in followed(weekend.race)])
            if learn:
                racing.update(weekend)
        for jobs in waiting:
            yield [job.result() for job in jobs]


def first_stop_shares(store: Store, years: list[int]) -> dict[str, list[tuple[int, float]]]:
    """(year, share of the distance) of every first green-flag stop, per circuit."""
    found: dict[str, list[tuple[int, float]]] = {}
    for year in years:
        for session in store.races(year):
            race = store.weekend(year, session).race
            full = race.full
            for row in range(len(full.done)):
                stops = [n for n in np.flatnonzero(full.inlap[row]) if full.changed[row, n + 1]]
                if stops and full.lap_status[row, stops[0]] == GREEN and stops[0] > 3:
                    found.setdefault(race.meta.circuit, []).append(
                        (year, stops[0] / race.meta.laps))
    return found


def write(cars: list[dict], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(cars, separators=(",", ":"), default=float))
