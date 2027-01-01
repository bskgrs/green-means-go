"""Download OpenF1 weekends into a local Parquet cache. Safe to interrupt and run again."""

import time
from pathlib import Path

import httpx
import polars as pl

API = "https://api.openf1.org/v1/"
SECONDS_PER_REQUEST = 2.05  # OpenF1 free tier: 30 requests per minute
TIME = pl.Datetime("us", "UTC")

# Only the columns the engine uses, so a missing column in a new season is noticed here.
SCHEMAS = {
    "laps": {
        "session_key": pl.Int64,
        "driver_number": pl.Int64,
        "lap_number": pl.Int64,
        "date_start": TIME,
        "lap_duration": pl.Float64,
        "is_pit_out_lap": pl.Boolean,
    },
    "stints": {
        "session_key": pl.Int64,
        "driver_number": pl.Int64,
        "stint_number": pl.Int64,
        "lap_start": pl.Int64,
        "lap_end": pl.Int64,
        "compound": pl.String,
        "tyre_age_at_start": pl.Int64,
    },
    "pit": {
        "session_key": pl.Int64,
        "driver_number": pl.Int64,
        "lap_number": pl.Int64,
        "date": TIME,
        "lane_duration": pl.Float64,
        "stop_duration": pl.Float64,
    },
    "race_control": {
        "session_key": pl.Int64,
        "driver_number": pl.Int64,
        "date": TIME,
        "category": pl.String,
        "flag": pl.String,
        "scope": pl.String,
        "message": pl.String,
    },
    "weather": {
        "session_key": pl.Int64,
        "date": TIME,
        "rainfall": pl.Float64,
        "track_temperature": pl.Float64,
        "air_temperature": pl.Float64,
    },
    "drivers": {
        "session_key": pl.Int64,
        "driver_number": pl.Int64,
        "name_acronym": pl.String,
        "team_name": pl.String,
    },
    "position": {
        "session_key": pl.Int64,
        "driver_number": pl.Int64,
        "date": TIME,
        "position": pl.Int64,
    },
}

SESSION_COLUMNS = {
    "session_key": pl.Int64,
    "meeting_key": pl.Int64,
    "session_name": pl.String,
    "session_type": pl.String,
    "circuit_key": pl.Int64,
    "circuit_short_name": pl.String,
    "date_start": TIME,
    "year": pl.Int64,
    "is_cancelled": pl.Boolean,
}


def _frame(rows: list[dict], schema: dict) -> pl.DataFrame:
    raw = {name: [row.get(name) for row in rows] for name in schema}
    columns = []
    for name, dtype in schema.items():
        if dtype == TIME:
            text = pl.Series(name, raw[name], dtype=pl.String)
            columns.append(text.str.to_datetime(time_unit="us", time_zone="UTC", strict=False))
        else:
            columns.append(pl.Series(name, raw[name], dtype=dtype, strict=False))
    return pl.DataFrame(columns)


class Client:
    def __init__(self) -> None:
        self.http = httpx.Client(base_url=API, timeout=90)
        self.last = 0.0

    def get(self, endpoint: str, **params: int) -> list[dict]:
        for attempt in range(8):
            time.sleep(max(0.0, self.last + SECONDS_PER_REQUEST - time.monotonic()))
            self.last = time.monotonic()
            try:
                reply = self.http.get(endpoint, params=params)
            except httpx.TransportError:
                time.sleep(5 * (attempt + 1))
                continue
            if reply.status_code == 200:
                return reply.json()
            if reply.status_code == 404:  # OpenF1 answers 404 for "no results"
                return []
            time.sleep(5 * (attempt + 1))
        raise RuntimeError(f"OpenF1 did not answer {endpoint} {params}")


def download(root: Path, years: list[int]) -> None:
    """Fetch every weekend with a race that was not cancelled."""
    client = Client()
    for year in years:
        sessions = _frame(client.get("sessions", year=year), SESSION_COLUMNS)
        folder = root / "raw" / str(year)
        folder.mkdir(parents=True, exist_ok=True)
        races = sessions.filter(
            (pl.col("session_name") == "Race") & ~pl.col("is_cancelled").fill_null(False)
        ).sort("date_start")
        kept = sessions.filter(pl.col("meeting_key").is_in(races["meeting_key"].to_list()))
        kept.write_parquet(folder / "sessions.parquet")
        for index, race in enumerate(races.iter_rows(named=True), 1):
            fetched = 0
            for endpoint, schema in SCHEMAS.items():
                target = folder / f"{race['meeting_key']}_{endpoint}.parquet"
                if target.exists():
                    continue
                rows = client.get(endpoint, meeting_key=race["meeting_key"])
                part = target.with_suffix(".part")
                _frame(rows, schema).write_parquet(part)
                part.rename(target)
                fetched += 1
            name = race["circuit_short_name"]
            print(f"{year} {index}/{len(races)} {name}: {fetched} files fetched", flush=True)
