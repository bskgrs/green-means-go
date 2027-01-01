"""A call for one moment of one race, trained on everything that finished before it."""

import json
import pickle
from pathlib import Path

import numpy as np

from pitwall.data.code import fingerprint
from pitwall.data.store import Store
from pitwall.decide.call import Call, Strategist
from pitwall.sim.engine import Racing


def trained(store: Store, year: int, circuit: str) -> Racing:
    """The engine as it was before this race. Kept on disk, since training takes a while."""
    past = [(y, s) for y in sorted(int(p.name) for p in (store.root / "raw").iterdir())
            if y < year for s in store.races(y)]
    season = store.races(year)
    names = [s["circuit_short_name"] for s in season]
    if circuit not in names:
        raise SystemExit(f"No race {circuit!r} in {year}. Known: {', '.join(names)}")
    order = names.index(circuit)
    version = fingerprint(store.root, store.folder)
    path = store.root / "engines" / f"{year}-{order + 1:02d}-{version}.pickle"
    if path.exists():
        return pickle.loads(path.read_bytes())
    racing = Racing()
    racing.fit([store.weekend(y, s) for y, s in past])
    for session in season[:order]:
        racing.update(store.weekend(year, session))
    path.parent.mkdir(exist_ok=True)
    path.write_bytes(pickle.dumps(racing))
    return racing


def call_for(store: Store, year: int, circuit: str, driver: str, lap: int,
             results: Path) -> Call:
    if lap < 1:
        raise SystemExit(f"Lap {lap}: a call needs at least one completed lap.")
    racing = trained(store, year, circuit)
    session = next(s for s in store.races(year) if s["circuit_short_name"] == circuit)
    weekend = store.weekend(year, session)
    race = weekend.race
    if driver not in race.names:
        raise SystemExit(f"No driver {driver!r}. Known: {', '.join(race.names)}")
    row = race.names.index(driver)
    if lap >= race.full.cross.shape[1] or not np.isfinite(race.full.cross[row, lap]):
        raise SystemExit(f"{driver} did not complete lap {lap}.")
    view = race.at(race.full.decision_time(row, lap))
    return Strategist(racing, alarms(results, year, circuit)).decide(weekend, view, row)


def alarms(results: Path, year: int, circuit: str) -> list[str]:
    """Drift alarms raised before this race, as saved by the season's exam."""
    path = results / str(year) / "weights.json"
    if not path.exists():
        return []
    return next((r["alarms"] for r in json.loads(path.read_text()) if r["circuit"] == circuit), [])
