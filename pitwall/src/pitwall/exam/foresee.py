"""Forecasts for a race that has not been run, written down before it and graded after it."""

import pickle
from datetime import datetime

import numpy as np

from pitwall.data.code import fingerprint
from pitwall.data.store import Store
from pitwall.exam.outcome import CHANCES, taught
from pitwall.exam.register import Register, RegisterError
from pitwall.models.finish import PLACE, RETIRED, describe

START = "start"  # asked when the grid is published and nothing has been driven


def _session(store: Store, year: int, circuit: str) -> dict:
    found = {s["circuit_short_name"]: s for s in store.races(year)}
    if circuit not in found:
        raise SystemExit(f"No race {circuit!r} in {year}. Known: {', '.join(found)}")
    return found[circuit]


def foresee(store: Store, year: int, circuit: str, register: Register, workers: int = 1) -> dict:
    """Write the forecast on the grid into the register; refused once the race has started."""
    session = _session(store, year, circuit)
    register.still_open(f"{year}-{circuit}", session["date_start"])  # before the long work
    version = fingerprint(store.root, store.folder, "outcome", "foresee")
    path = store.root / "engines" / f"finish-{session['session_key']}-{version}.pickle"
    if path.exists():
        racing, form, model = pickle.loads(path.read_bytes())
    else:
        walker, model = taught(store, session["session_key"], workers)
        racing, form = walker.racing, walker.form
        path.parent.mkdir(exist_ok=True)
        path.write_bytes(pickle.dumps((racing, form, model)))
    weekend = store.weekend(year, session)
    if not np.isfinite(weekend.race.grid).any():
        raise SystemExit(f"{year} {circuit}: the grid has not been published yet.")
    sheet = describe(weekend, racing, form, {0: True})
    said = model.ahead(sheet)
    forecast = {name: {str(car): _of(one, i) for i, car in enumerate(sheet.asked[:, 2])}
                for name, one in said.items()}
    return register.write(f"{year}-{circuit}", START, session["date_start"], forecast, version)


def _of(said: dict[str, np.ndarray], i: int) -> dict[str, float]:
    chances = {name: said[PLACE][i, limit - 1] for name, limit in CHANCES.items()}
    return {name: round(float(x), 4) for name, x in (chances | {RETIRED: said[RETIRED][i]}).items()}


def grade(store: Store, register: Register) -> list[dict]:
    """Brier error per registered race, target and model; races without a result are left out."""
    table = []
    for entry in register.entries():
        year, circuit = entry["race"].split("-", 1)
        session = _session(store, int(year), circuit)
        closes = session["date_start"]
        if datetime.fromisoformat(entry["made"]) >= closes \
                or datetime.fromisoformat(entry["closes"]) != closes:
            raise RegisterError(f"{entry['race']}: not written before the start, {closes}.")
        try:
            result = store.result(int(year), session)
        except FileNotFoundError:
            continue
        race = store.weekend(int(year), session).race
        out = dict(zip(race.numbers.tolist(), race.full.retired, strict=True))
        started = sorted((place, car) for car, (place, began) in result.items() if began)
        places = {car: n for n, (_, car) in enumerate(started, 1)}
        for model, cars in entry["forecast"].items():
            row = {"race": entry["race"], "made": entry["made"], "model": model}
            for name, limit in CHANCES.items():
                row[name] = float(np.mean([(said[name] - (places[int(car)] <= limit)) ** 2
                                           for car, said in cars.items() if int(car) in places]))
            row[RETIRED] = float(np.mean([(said[RETIRED] - out[int(car)]) ** 2
                                          for car, said in cars.items() if int(car) in places]))
            table.append(row)
    return table

