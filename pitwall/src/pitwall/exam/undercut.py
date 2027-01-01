"""C2: given the laps on which two close cars really stopped, who is ahead afterwards?

This tests the simulation, not a forecast: the stop laps are known only afterwards. It is
never used to choose a model.
"""

import pickle
from collections import Counter
from collections.abc import Iterator
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np

from pitwall.data.race import GREEN, Race
from pitwall.data.store import Store, Weekend
from pitwall.exam.resume import once
from pitwall.exam.walk import worker_pool
from pitwall.forecast import ForecastError
from pitwall.sim.engine import Racing
from pitwall.sim.race import Order, simulate

GAP, LATEST, SETTLED = 3.0, 15, 3  # seconds; laps between the stops; laps after the second
WORLDS = 400


def pairs(race: Race, lost: Counter) -> list[tuple[int, int, int, int]]:
    """(first to stop, other car, its in-lap, in-lap of the other)."""
    full, found = race.full, []
    stops = {row: [int(n) for n in np.flatnonzero(full.inlap[row]) if full.changed[row, n + 1]]
             for row in range(len(full.done))}
    for a, laps in stops.items():
        for first in laps:
            if first < 5:
                continue
            for b in np.flatnonzero(np.isfinite(full.cross[:, first - 1])):
                if b == a or abs(full.cross[b, first - 1] - full.cross[a, first - 1]) > GAP:
                    continue
                second = next((n for n in stops[int(b)] if n >= first), None)
                reason = _unusable(full, stops, a, int(b), first, second)
                if reason:
                    lost[reason] += 1
                else:
                    found.append((a, int(b), first, second))
    return found


def _unusable(full, stops: dict, a: int, b: int, first: int, second: int | None) -> str | None:
    if second is None or second - first > LATEST:
        return "other car did not stop within 15 laps"
    if second == first:
        return "same lap"
    end = second + SETTLED
    if end > min(full.done[a], full.done[b]):
        return "race over or car retired"
    if any(first < n <= end for n in stops[a]) or any(second < n <= end for n in stops[b]):
        return "another stop in between"
    window = slice(first, end + 1)
    if (full.lap_status[[a, b], window] != GREEN).any():
        return "neutralised"
    return None


def ask(racing: Racing, weekend: Weekend, a: int, b: int, first: int, second: int) -> float:
    """Simulated chance that the car stopping first is ahead three laps after both stopped."""
    race = weekend.race
    asked = first - 1
    time = max(race.full.decision_time(row, asked) for row in (a, b))
    view = race.at(time)
    state = racing.effects.track(weekend, view)
    cars = np.flatnonzero(view.running)
    rng = np.random.default_rng([race.meta.session_key, first, a, b])
    plan = racing.plan(weekend, state, view)
    grid = racing.grid(weekend, view, cars, plan)
    world = racing.world(weekend, state, cars, WORLDS, rng)
    rows = np.searchsorted(cars, [a, b])
    free = np.full(WORLDS, -1)
    orders = tuple(Order(int(row), np.full(WORLDS, lap), free, only=True)
                   for row, lap in zip(rows, (first, second), strict=True))
    end = second + SETTLED
    cross = simulate(grid, world, plan, end, rng, orders)[:, :, end]
    if not np.isfinite(cross[:, rows]).all():  # `<` would quietly read as "behind"
        raise ForecastError(f"{weekend.key}: no simulated finish of an undercut on lap {first}")
    return float((cross[:, rows[0]] < cross[:, rows[1]]).mean())


def _job(job: Path, where: tuple) -> tuple[list[dict], Counter]:
    root, seasons, year, session = where
    racing: Racing = pickle.loads(job.read_bytes())
    weekend = Store(root, seasons).weekend(year, session)
    full, lost, rows = weekend.race.full, Counter(), []
    for a, b, first, second in pairs(weekend.race, lost):
        end = second + SETTLED
        rows.append({
            "race": weekend.key, "first": int(weekend.race.numbers[a]),
            "other": int(weekend.race.numbers[b]), "lap": first, "second": second,
            "undercut": bool(full.cross[a, first - 1] > full.cross[b, first - 1]),
            "ahead": bool(full.cross[a, end] < full.cross[b, end]),
            "chance": ask(racing, weekend, a, b, first, second)})
    return rows, lost


def run(store: Store, year: int, workers: int, history: list[int],
        done: Path | None = None) -> Iterator[tuple]:
    """Races found in the folder `done` are not simulated again."""
    racing = Racing()
    racing.fit([store.weekend(y, s) for y in history for s in store.races(y)])
    with worker_pool(workers) as pool, TemporaryDirectory() as folder:
        waiting = []
        for session in store.races(year):
            job = Path(folder) / f"{session['session_key']}.pickle"
            job.write_bytes(pickle.dumps(racing))
            waiting.append(pool.submit(once, done and done / job.name, _job, job,
                                       (store.root, store.folder, year, session)))
            racing.update(store.weekend(year, session))
        for done in waiting:
            yield done.result()
