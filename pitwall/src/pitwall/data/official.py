"""Official results: who finished where. Answers only, so no `Weekend` ever holds them."""

from pathlib import Path

import polars as pl

SCHEMA = {"session_key": pl.Int64, "driver_number": pl.Int64, "place": pl.Int64,
          "started": pl.Boolean}


def write(folder: Path, meeting: int, rows: list[dict]) -> None:
    """`rows` in finishing order, cars that retired or were disqualified behind the others."""
    part = folder / f"{meeting}_result.part"
    pl.DataFrame(rows, schema=SCHEMA).write_parquet(part)
    part.rename(folder / f"{meeting}_result.parquet")


def from_openf1(reply: list[dict]) -> list[dict]:
    """The rows come in finishing order; `position` is empty behind the last classified car."""
    return [{"session_key": row["session_key"], "driver_number": row["driver_number"],
             "place": place, "started": not row["dns"]} for place, row in enumerate(reply, 1)]


def result(root: Path, year: int, session: dict, disqualified: tuple[int, ...] = ()) -> dict:
    """Car number -> (place, started). Cars disqualified after the flag go behind everybody."""
    path = root / "raw" / str(year) / f"{session['meeting_key']}_result.parquet"
    if not path.exists():
        raise FileNotFoundError(f"{path}: no official result. Run `pitwall download {year}`.")
    table = pl.read_parquet(path).filter(pl.col("session_key") == session["session_key"])
    rows = sorted(table.iter_rows(named=True),
                  key=lambda row: (row["driver_number"] in disqualified, row["place"]))
    return {row["driver_number"]: (place, row["started"]) for place, row in enumerate(rows, 1)}
