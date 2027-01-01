"""Forecasts on disk: written once per race, read by the mixture and the report."""

from collections.abc import Iterator
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

from pitwall.exam.resume import write_whole
from pitwall.exam.walk import Result
from pitwall.forecast import KINDS, PASSED, ROWS, WHO_STOPPED, Forecast
from pitwall.models.mixture import Mixture, Settings


@dataclass
class Record:
    """One race: who was asked what, the truth, and what every model said."""

    year: int
    circuit: str
    order: int  # race number within the season
    asked: dict[str, np.ndarray]  # kind -> [question, (lap, driver, driver behind)]
    answers: dict[str, dict[str, np.ndarray]]
    safety_car: np.ndarray
    lost: dict[str, dict[str, int]]
    forecasts: dict[str, dict[str, Forecast]] = field(default_factory=dict)  # kind, model
    described: Forecast = field(default_factory=dict)  # ROWS and PASSED of the pair questions


def from_result(result: Result, order: int) -> Record:
    race = result.weekend.race
    asked, answers, lost = {}, {}, {}
    for kind, sheet in result.sheets.items():
        asked[kind] = np.array([
            (m.lap, race.numbers[m.row], -1 if m.behind is None else race.numbers[m.behind])
            for m in sheet.moments], dtype=np.int32).reshape(-1, 3)
        answers[kind], lost[kind] = sheet.answers, dict(sheet.lost)
    forecasts: dict[str, dict[str, Forecast]] = {kind: {} for kind in KINDS}
    for name, kinds in result.forecasts.items():
        for kind, forecast in kinds.items():
            if ROWS not in forecast:
                forecasts[kind][name] = {target: forecast[target] for target in KINDS[kind]}
    return Record(race.meta.year, race.meta.circuit, order, asked, answers,
                  result.sheets["pair"].safety_car, lost, forecasts,
                  result.forecasts.get("variables", {}).get("pair", {}))


def save(record: Record, folder: Path) -> None:
    arrays = {"safety_car": record.safety_car, "order": np.array(record.order),
              "circuit": np.array(record.circuit), "year": np.array(record.year)}
    arrays |= record.described  # in full: rounding would move a few tree splits
    for kind in KINDS:
        arrays[f"asked/{kind}"] = record.asked[kind]
        arrays[f"lost/{kind}"] = np.array(sorted(record.lost[kind].items()), dtype=str)
        for target in KINDS[kind]:
            arrays[f"answer/{target}"] = record.answers[kind][target].astype(np.float32)
        if WHO_STOPPED in record.answers[kind]:
            arrays[f"answer/{WHO_STOPPED}"] = record.answers[kind][WHO_STOPPED].astype(np.int8)
        for name, forecast in record.forecasts[kind].items():
            for target, values in forecast.items():
                arrays[f"model/{name}/{target}"] = values.astype(np.float32)
    write_whole(folder / f"{record.year}-{record.order:02d}.npz",
                lambda file: np.savez_compressed(file, **arrays))


def load(path: Path) -> Record:
    with np.load(path) as data:
        kind_of = {target: kind for kind, targets in KINDS.items() for target in targets}
        kind_of[WHO_STOPPED] = "pair"
        forecasts: dict[str, dict[str, Forecast]] = {kind: {} for kind in KINDS}
        answers: dict[str, dict[str, np.ndarray]] = {kind: {} for kind in KINDS}
        for key in data.files:
            part = key.split("/")
            if part[0] == "answer":
                answers[kind_of[part[1]]][part[1]] = data[key].astype(float)
            elif part[0] == "model":
                forecasts[kind_of[part[2]]].setdefault(part[1], {})[part[2]] = data[key]
        lost = {kind: {name: int(n) for name, n in data[f"lost/{kind}"].reshape(-1, 2)}
                for kind in KINDS}
        return Record(int(data["year"]), str(data["circuit"]), int(data["order"]),
                      {kind: data[f"asked/{kind}"] for kind in KINDS}, answers,
                      data["safety_car"], lost, forecasts,
                      {name: data[name] for name in (ROWS, PASSED) if name in data.files})


def load_all(folder: Path, years: list[int]) -> list[Record]:
    return [load(p) for year in years for p in sorted(folder.glob(f"{year}-??.npz"))]


def mix(records: list[Record], settings: Settings, name: str, members: list[str] | None = None,
        mixture: Mixture | None = None, learn: bool = True) -> Iterator[Record]:
    """Add the mixture's forecast to each record, letting it learn only from earlier races."""
    mixture = mixture or Mixture(settings)
    year = None
    for record in records:
        if year is not None and record.year != year and learn:
            mixture.new_season()
        year = record.year
        for kind, models in record.forecasts.items():
            chosen = {m: f for m, f in models.items()
                      if not m.startswith("mix") and (members is None or m in members)}
            if not chosen:
                continue
            combined = mixture.combine(kind, chosen, record.described)
            if learn:
                mixture.learn(kind, record.answers[kind], chosen, combined, record.described)
            models[name] = combined
        yield record


