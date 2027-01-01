"""Invented seasons in the raw OpenF1 layout, so tests run the same path as real data."""

from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from pathlib import Path

import numpy as np
import polars as pl

from pitwall.data import official
from pitwall.data.openf1 import SCHEMAS
from pitwall.data.store import Store

SOURCE = "https://example.org/rules"


@dataclass
class Invented:
    """Truth of one season. Defaults are close to a usual season."""

    year: int = 2041
    dry: tuple[str, str, str] = ("SOFT", "MEDIUM", "HARD")
    wet: tuple[str, str] = ("INTERMEDIATE", "WET")
    system: str = "drs"
    circuits: tuple[str, ...] = ("Alpha", "Beta", "Gamma", "Delta", "Epsilon", "Zeta")
    laps: int = 40
    rules: tuple[tuple[str, int], ...] = (("min_dry_compounds", 2),)
    offset: tuple[float, float, float] = (-0.7, 0.0, 0.5)
    wear: tuple[float, float, float] = (0.14, 0.09, 0.05)
    trend: float = -0.05
    loss: float = 21.0
    base: float = 90.0
    cars: int = 10
    team: str = "Team"
    first_number: int = 1
    stops: int = 1  # dry stops per car
    seed: int = 1
    neutral: tuple[int, int] | None = None  # laps of a safety car in every race
    extra: dict = field(default_factory=dict)


def write_season(root: Path, truth: Invented) -> None:
    """Create `root/data/raw/<year>` and `root/seasons/<year>.toml`."""
    raw = root / "data" / "raw" / str(truth.year)
    raw.mkdir(parents=True)
    (root / "seasons").mkdir(exist_ok=True)
    rng, sessions = np.random.default_rng(truth.seed), []
    for i, circuit in enumerate(truth.circuits):
        start = datetime(truth.year, 3, 1, 13, tzinfo=UTC) + timedelta(days=14 * i)
        meeting, key = truth.year * 100 + i, truth.year * 1000 + i
        sessions.append({"session_key": key, "meeting_key": meeting, "session_name": "Race",
                         "session_type": "Race", "circuit_short_name": circuit,
                         "country_name": "Nowhere", "location": circuit, "date_start": start,
                         "date_end": start + timedelta(hours=2), "year": truth.year,
                         "is_cancelled": False})
        for name, table in _race(truth, key, start, rng).items():
            schema = SCHEMAS[name]
            pl.DataFrame(table, schema=schema, orient="row").write_parquet(
                raw / f"{meeting}_{name}.parquet")
    pl.DataFrame(sessions).write_parquet(raw / "sessions.parquet")
    lines = [f"year = {truth.year}", "[compounds]", f"dry = {list(truth.dry)}",
             f"wet = {list(truth.wet)}", f'source = "{SOURCE}"', "[passing]",
             f'system = "{truth.system}"', f'source = "{SOURCE}"']
    for kind, value in truth.rules:
        lines += ["[[rules]]", f'type = "{kind}"', f"value = {value}", f'source = "{SOURCE}"']
    for circuit in truth.circuits:
        lines += ["[[circuits]]", f'name = "{circuit}"', f"laps = {truth.laps}",
                  f'source = "{SOURCE}"']
    (root / "seasons" / f"{truth.year}.toml").write_text("\n".join(lines).replace("'", '"'))


def _race(truth: Invented, key: int, start: datetime, rng: np.random.Generator) -> dict:
    rows: dict[str, list] = {name: [] for name in SCHEMAS}
    numbers = [truth.first_number + 3 * i for i in range(truth.cars)]
    limit = dict(truth.rules).get("max_stint_laps")
    for i, number in enumerate(numbers):
        rows["drivers"].append({"session_key": key, "driver_number": number,
                                "name_acronym": f"{truth.team[0]}{number:02d}",
                                "team_name": f"{truth.team} {i // 2}"})
        rows["position"].append({"session_key": key, "driver_number": number,
                                 "date": start - timedelta(minutes=5), "position": i + 1})
        parts = truth.stops + 1
        marks = [round(truth.laps * (n + 1) / parts + rng.integers(-3, 4))
                 for n in range(truth.stops)]
        order = [int(t) for t in rng.permutation([0, 1, 2])]
        tyres = [order[n % 3] for n in range(parts)]
        firsts = [1, *(m + 1 for m in marks)]
        lasts = [*marks, truth.laps]
        if limit:
            assert all(b - a + 1 <= limit for a, b in zip(firsts, lasts, strict=True))
        for n, (first, last, tyre) in enumerate(zip(firsts, lasts, tyres, strict=True)):
            rows["stints"].append({"session_key": key, "driver_number": number,
                                   "stint_number": n + 1, "lap_start": first, "lap_end": last,
                                   "compound": truth.dry[tyre], "tyre_age_at_start": 0})
        clock = 1.0 * i
        level = 0.08 * i
        for lap in range(1, truth.laps + 1):
            stint = sum(lap > m for m in marks)
            age = lap - firsts[stint] + 1
            neutral = truth.neutral and truth.neutral[0] <= lap <= truth.neutral[1]
            time = truth.base * (1.4 if neutral else 1.0) + level + truth.trend * lap \
                + truth.offset[tyres[stint]] + truth.wear[tyres[stint]] * age \
                + rng.normal(0, 0.15) + (4.0 if lap == 1 else 0.0)
            time += truth.loss * (0.2 * (lap in marks) + 0.8 * (lap - 1 in marks))
            rows["laps"].append({"session_key": key, "driver_number": number, "lap_number": lap,
                                 "date_start": start + timedelta(seconds=clock),
                                 "lap_duration": round(time, 3),
                                 "is_pit_out_lap": lap - 1 in marks})
            if lap in marks:
                rows["pit"].append({"session_key": key, "driver_number": number,
                                    "lap_number": lap, "lane_duration": truth.loss,
                                    "stop_duration": 2.5,
                                    "date": start + timedelta(seconds=clock + time + 15)})
            clock += time
    if truth.neutral:
        first, last = (truth.base * n + 30 for n in truth.neutral)
        rows["race_control"] += [
            {"session_key": key, "date": start + timedelta(seconds=first), "category": "SafetyCar",
             "message": "SAFETY CAR DEPLOYED"},
            {"session_key": key, "date": start + timedelta(seconds=last + 150), "category": "Flag",
             "flag": "GREEN", "scope": "Track", "message": "GREEN"}]
    rows["weather"].append({"session_key": key, "date": start, "rainfall": 0.0,
                            "track_temperature": 35.0, "air_temperature": 25.0})
    return {name: [{c: row.get(c) for c in SCHEMAS[name]} for row in table]
            for name, table in rows.items()}


def write_results(store: Store, gone: dict[str, int] | None = None) -> None:
    """Official results in the order of the last lap. `gone`: race -> car that never started."""
    for year in store.years():
        for session in store.races(year):
            race = store.weekend(year, session).race
            out = (gone or {}).get(f"{year}-{race.meta.circuit}")
            order = np.lexsort((race.full.cross[:, race.meta.laps], race.numbers == out))
            official.write(store.root / "raw" / str(year), session["meeting_key"], [
                {"session_key": session["session_key"], "driver_number": int(race.numbers[i]),
                 "place": n, "started": race.numbers[i] != out} for n, i in enumerate(order, 1)])
