"""Exam results on disk. Written once by the exam, only read by the report."""

import json
from functools import partial
from pathlib import Path

import numpy as np
import polars as pl

from pitwall.exam.record import Record
from pitwall.exam.resume import write_whole
from pitwall.forecast import AHEAD, HORIZONS, KINDS, P10, P50, P90, crps

MILLISECONDS = 3  # digits kept of seconds: the resolution of the timing system


def flatten(record: Record, models: dict[str, list[str]]) -> pl.DataFrame:
    """One row per measurable question and horizon, with what every model answered.

    `models` names the models to keep per kind. The order probability is stored as `p50`.
    """
    parts = []
    for kind, targets in KINDS.items():
        asked = record.asked[kind]
        neutral = record.safety_car if kind == "pair" else np.zeros(len(asked), dtype=bool)
        for target in targets:
            truth = record.answers[kind][target]
            for h, ahead in enumerate(HORIZONS[target]):
                known = np.isfinite(truth[:, h])
                size = int(known.sum())
                columns = {
                    "order": np.full(size, record.order, dtype=np.int8),
                    "circuit": [record.circuit] * size, "target": [target] * size,
                    "ahead": np.full(size, ahead, dtype=np.int8),
                    "lap": asked[known, 0].astype(np.int8), "driver": asked[known, 1],
                    "behind": asked[known, 2], "safety_car": neutral[known],
                    "truth": _short(truth[known, h])}
                for name in models[kind]:
                    values = record.forecasts[kind][name][target][known, h]
                    if target == AHEAD:
                        columns[f"{name}/p50"] = _short(values, 6)
                        continue
                    for label, level in (("p10", P10), ("p50", P50), ("p90", P90)):
                        columns[f"{name}/{label}"] = _short(values[:, level])
                    columns[f"{name}/crps"] = _short(crps(values, truth[known, h]), 4)
                parts.append(pl.DataFrame(columns))
    return pl.concat(parts, how="diagonal")


def _short(values: np.ndarray, digits: int = MILLISECONDS) -> np.ndarray:
    return np.round(values, digits).astype(np.float32)


class Results:
    """Folder of one exam: `<name>.parquet` and `<name>.json`. A finished part is never
    overwritten. Tables come without the races at the circuits in `hidden`."""

    def __init__(self, folder: Path, hidden: tuple[str, ...] = ()) -> None:
        self.folder, self.hidden = folder, hidden

    def write(self, part: str, value: object, beside: dict[str, object] | None = None) -> None:
        """Save one finished part, with files that belong to it. `part` goes last: when it is
        there everything is. What a broken run left beside a missing part is replaced."""
        if self.has(part):
            raise FileExistsError(f"{self.folder / part} exists. An exam is written once; "
                                  "use another folder and report both.")
        self.folder.mkdir(parents=True, exist_ok=True)
        for name, content in {**(beside or {}), part: value}.items():
            is_table = isinstance(content, pl.DataFrame)
            path = self.folder / f"{name}{'.parquet' if is_table else '.json'}"
            write_whole(path, partial(content.write_parquet, compression="zstd",
                                      compression_level=15) if is_table else
                        json.dumps(content, separators=(",", ":"), default=float).encode())
            path.chmod(0o444)

    def table(self, name: str) -> pl.DataFrame:
        return pl.read_parquet(self.folder / f"{name}.parquet").filter(
            ~pl.col("circuit").is_in(self.hidden))

    def json(self, name: str) -> object:
        return json.loads((self.folder / f"{name}.json").read_text())

    def has(self, name: str) -> bool:
        return any((self.folder / f"{name}{end}").exists() for end in (".parquet", ".json"))
