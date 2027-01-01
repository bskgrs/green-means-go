"""Scores with every race weighing the same, and intervals from resampling whole races."""

from dataclasses import dataclass

import numpy as np
import polars as pl

from pitwall.forecast import AHEAD

REPEATS = 10_000
SMALL = 10  # races: below this only numbers are shown, no verdict
MISS = 2 / 0.2  # Winkler penalty of an 80 % interval


def expressions(target: str, model: str) -> dict[str, pl.Expr]:
    """Every measure of one model as a per-row expression. Lower is better except shares."""
    y, middle = pl.col("truth"), pl.col(f"{model}/p50")
    if target == AHEAD:
        return {"brier": (middle - y) ** 2, "right": ((middle > 0.5) == (y > 0.5)).cast(float)}
    low, high = pl.col(f"{model}/p10"), pl.col(f"{model}/p90")
    return {
        "error": (middle - y).abs(), "crps": pl.col(f"{model}/crps"),
        "inside": ((y >= low) & (y <= high)).cast(float), "width": high - low,
        "winkler": high - low + MISS * (low - y).clip(0) + MISS * (y - high).clip(0)}


def by_race(table: pl.DataFrame, target: str, ahead: int, model: str) -> pl.DataFrame:
    """Mean of every measure per race."""
    rows = table.filter((pl.col("target") == target) & (pl.col("ahead") == ahead))
    return rows.group_by("order").agg(
        pl.len().alias("samples"),
        *[e.mean().alias(name) for name, e in expressions(target, model).items()]).sort("order")


@dataclass
class Difference:
    """Model minus rival; negative is better for errors."""

    model: float
    rival: float
    value: float
    low: float
    high: float
    races: int
    samples: int

    @property
    def verdict(self) -> str:
        if self.races < SMALL:
            return "-"
        if self.high < 0:
            return "better"
        return "worse" if self.low > 0 else "no clear difference"


def compare(table: pl.DataFrame, target: str, ahead: int, model: str, rival: str,
            measure: str) -> Difference:
    mine, other = (by_race(table, target, ahead, name) for name in (model, rival))
    a, b = mine[measure].to_numpy(), other[measure].to_numpy()
    low, high = interval(a - b)
    return Difference(a.mean() if len(a) else np.nan, b.mean() if len(b) else np.nan,
                      (a - b).mean() if len(a) else np.nan, low, high, len(a),
                      int(mine["samples"].sum()))


def interval(values: np.ndarray, seed: int = 0) -> tuple[float, float]:
    """95 % interval of the mean from resampling races as whole units."""
    if len(values) < 2:
        return np.nan, np.nan
    picks = np.random.default_rng(seed).integers(0, len(values), (REPEATS, len(values)))
    low, high = np.quantile(values[picks].mean(1), [0.025, 0.975])
    return float(low), float(high)
