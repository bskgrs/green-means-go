"""Find cached weekends and open them as races and practice stints."""

import tomllib
from dataclasses import dataclass, field
from datetime import UTC, datetime
from functools import cached_property
from pathlib import Path

import numpy as np
import polars as pl

from pitwall.data import official
from pitwall.data.openf1 import SCHEMAS
from pitwall.data.race import DRY, Meta, Race

TOO_SLOW = 1.1  # times the best lap: the car never drove a quick lap
RUN = 6  # laps in a row that make a long run in practice


class RuleError(ValueError):
    """A season file asks for a rule this engine does not implement."""


@dataclass(frozen=True)
class Rules:
    """Tyre rules of one race."""

    min_dry_compounds: int = 1
    min_stops: int = 0
    max_stint: int | None = None


RULE_FIELDS = {
    "min_dry_compounds": "min_dry_compounds",
    "min_stops": "min_stops",
    "max_stint_laps": "max_stint",
}


@dataclass(frozen=True)
class Season:
    year: int
    dry: tuple[str, ...]
    wet: tuple[str, ...]
    passing_system: str
    laps: dict[str, int]
    entries: tuple[dict, ...] = field(repr=False)
    without_pit_records: tuple[str, ...] = ()  # circuits whose pit visits were not published
    teams: dict[str, dict] = field(default_factory=dict)  # name in the feed -> id, power_unit
    # circuit -> cars disqualified after the flag, where the feed shows the order on the track
    disqualified: dict[str, tuple[int, ...]] = field(default_factory=dict)
    # (circuit, date or None) -> hardest .. softest C; the date only where a season races twice
    nominated: dict[tuple[str, str | None], tuple[int, ...]] = field(default_factory=dict)
    # Circuits whose race was looked at, or read about, before the exam of this season.
    looked_at: tuple[str, ...] = ()

    @classmethod
    def load(cls, path: Path) -> "Season":
        raw = tomllib.loads(path.read_text())
        for rule in raw["rules"]:
            if rule["type"] not in RULE_FIELDS:
                raise RuleError(f"{path.name}: unknown rule type {rule['type']!r}")
            if not rule.get("source"):
                raise RuleError(f"{path.name}: rule {rule['type']!r} has no source")
        if len(raw["compounds"]["dry"]) != DRY:
            raise RuleError(f"{path.name}: the engine needs {DRY} slick compounds")
        return cls(raw["year"], tuple(raw["compounds"]["dry"]), tuple(raw["compounds"]["wet"]),
                   raw["passing"]["system"], {c["name"]: c["laps"] for c in raw["circuits"]},
                   tuple(raw["rules"]), tuple(raw.get("feed", {}).get("without_pit_records", ())),
                   {team["name"]: team for team in raw.get("teams", ())},
                   {d["circuit"]: tuple(d["cars"]) for d in raw.get("disqualified", ())},
                   {(c["name"], c.get("date")): tuple(c["nominated"]) for c in raw["circuits"]
                    if "nominated" in c}, tuple(raw.get("looked_at", ())))

    def rules(self, circuit: str) -> Rules:
        chosen: dict[str, int] = {}
        for rule in sorted(self.entries, key=lambda r: "circuit" in r):
            if rule.get("circuit", circuit) == circuit:
                chosen[RULE_FIELDS[rule["type"]]] = rule["value"]
        return Rules(**chosen)


@dataclass(frozen=True)
class Weekend:
    """A race and the practice sessions that ended before it."""

    race: Race
    rules: Rules
    season: Season
    practice: list[dict[str, pl.DataFrame]] = field(repr=False)
    qualifying: pl.DataFrame | None = field(default=None, repr=False)  # laps

    @property
    def key(self) -> str:
        return f"{self.season.year}-{self.race.meta.circuit}"

    @cached_property
    def team_ids(self) -> list[str]:
        """The same name for a team that was renamed; the feed's name when nothing is said."""
        return [self.season.teams.get(t, {}).get("id", t) for t in self.race.teams]

    @cached_property
    def power_units(self) -> list[str]:
        return [self.season.teams.get(t, {}).get("power_unit", t) for t in self.race.teams]

    @cached_property
    def nominated(self) -> tuple[float, ...]:
        """Numbers of the slicks brought to this race, hardest first; unknown without a source."""
        circuit = self.race.meta.circuit
        day = datetime.fromtimestamp(self.race.meta.start, UTC).date().isoformat()
        found = self.season.nominated
        return found.get((circuit, day), found.get((circuit, None), (np.nan,)))

    @property
    def hardness(self) -> float:
        """Mean number of the nominated slicks; a lower number is a harder tyre."""
        return float(np.mean(self.nominated))

    @property
    def tyre_step(self) -> float:
        """Numbers between the hardest and the softest nominated slick."""
        return float(max(self.nominated) - min(self.nominated))

    @cached_property
    def lap_length(self) -> float:
        """Best qualifying lap, else best practice lap, seconds."""
        for laps in (self.qualifying, *(p["laps"] for p in reversed(self.practice))):
            if laps is not None and (best := laps["lap_duration"].min()) is not None:
                return float(best)
        return np.nan

    @cached_property
    def before(self) -> dict[str, np.ndarray]:
        """What practice and qualifying said, per car; lap times in percent of the best."""
        race = self.race
        teams = np.array(self.team_ids)
        quali = _best(self.qualifying, race.numbers)
        practice = np.array([_best(p["laps"], race.numbers) for p in self.practice])
        practice = np.where(np.isfinite(practice), practice, np.inf).min(0, initial=np.inf)
        practice = np.where(practice < TOO_SLOW * practice.min(initial=np.inf), practice, np.nan)
        mates = np.full(len(quali), np.nan)
        for i, team in enumerate(teams):
            others = quali[(teams == team) & (np.arange(len(teams)) != i)]
            if np.isfinite(others).any():
                mates[i] = (quali[i] / np.nanmin(others) - 1) * 100
        trap = np.full(len(quali), np.nan)
        if self.qualifying is not None and "st_speed" in self.qualifying.columns:
            for i, number in enumerate(race.numbers):
                speeds = self.qualifying.filter(pl.col("driver_number") == int(number))[
                    "st_speed"].drop_nulls().to_numpy()
                if len(speeds):
                    trap[i] = np.quantile(speeds, 0.9)
        return {"quali": _percent(quali), "practice": _percent(practice), "quali_vs_mate": mates,
                "long_run": _long_runs(self.practice, race.numbers), "grid": race.grid,
                "quali_trap": trap - _median(trap)}


def _median(values: np.ndarray) -> float:
    known = values[np.isfinite(values)]
    return float(np.median(known)) if len(known) else np.nan


def _percent(times: np.ndarray) -> np.ndarray:
    known = times[np.isfinite(times)]
    return (times / known.min() - 1) * 100 if len(known) else times


def _best(laps: pl.DataFrame | None, numbers: np.ndarray) -> np.ndarray:
    """Quickest lap per car. Deleted laps are not marked in the archive and count too."""
    if laps is None:
        return np.full(len(numbers), np.nan)
    best = dict(laps.drop_nulls("lap_duration").group_by("driver_number").agg(
        pl.col("lap_duration").min()).iter_rows())
    return np.array([best.get(int(n), np.nan) for n in numbers])


def _long_runs(practice: list[dict[str, pl.DataFrame]], numbers: np.ndarray) -> np.ndarray:
    """Pace over runs of laps without a break, percent of the median car, mean of sessions."""
    found = []
    for session in practice:
        laps = session["laps"].drop_nulls("lap_duration").sort("driver_number", "lap_number")
        pace = np.full(len(numbers), np.nan)
        for i, number in enumerate(numbers):
            own = laps.filter((pl.col("driver_number") == int(number))
                              & ~pl.col("is_pit_out_lap").fill_null(False))
            times, count = own["lap_duration"].to_numpy(), own["lap_number"].to_numpy()
            if len(times) < RUN:
                continue
            steady = []
            for run in np.split(np.arange(len(times)), np.flatnonzero(np.diff(count) != 1) + 1):
                kept = run[times[run] < 1.03 * np.median(times[run])]
                if len(kept) >= RUN:
                    steady.extend(times[kept])
            if steady:
                pace[i] = np.median(steady)
        found.append((pace / _median(pace) - 1) * 100)
    table = np.array(found).reshape(-1, len(numbers))
    known = np.isfinite(table)
    return np.where(known.any(0), np.where(known, table, 0).sum(0) / np.maximum(known.sum(0), 1),
                    np.nan)


def open_weekend(session: dict, sessions: pl.DataFrame, tables: dict[str, pl.DataFrame],
                 season: Season) -> Weekend:
    circuit = session["circuit_short_name"]
    if circuit not in season.laps:
        raise RuleError(f"{season.year}: {circuit!r} is missing from the season file")
    meta = Meta(season.year, session["session_key"], circuit,
                session["date_start"].timestamp(), season.laps[circuit], season.dry + season.wet,
                circuit not in season.without_pit_records)
    earlier = sessions.filter(
        (pl.col("meeting_key") == session["meeting_key"])
        & pl.col("session_name").str.starts_with("Practice")
        & (pl.col("date_start") < session["date_start"])
    ).sort("date_start")
    practice = [
        {name: tables[name].filter(pl.col("session_key") == key) for name in ("laps", "stints")}
        for key in earlier["session_key"]
    ]
    quali = sessions.filter((pl.col("meeting_key") == session["meeting_key"])
                            & (pl.col("session_name") == "Qualifying")
                            & (pl.col("date_start") < session["date_start"]))["session_key"]
    qualifying = tables["laps"].filter(pl.col("session_key") == quali[0]) if len(quali) else None
    return Weekend(Race(meta, tables), season.rules(circuit), season, practice, qualifying)


class Store:
    def __init__(self, root: Path, seasons: Path) -> None:
        self.root, self.folder = root, seasons

    def season(self, year: int) -> Season:
        return Season.load(self.folder / f"{year}.toml")

    def years(self) -> list[int]:
        """Seasons in the cache, oldest first."""
        return sorted(int(path.name) for path in (self.root / "raw").iterdir())

    def sessions(self, year: int) -> pl.DataFrame:
        return pl.read_parquet(self.root / "raw" / str(year) / "sessions.parquet")

    def races(self, year: int) -> list[dict]:
        """Race sessions in calendar order."""
        table = self.sessions(year)
        return table.filter(pl.col("session_name") == "Race").sort("date_start").to_dicts()

    def tables(self, year: int, meeting: int) -> dict[str, pl.DataFrame]:
        folder = self.root / "raw" / str(year)
        return {name: pl.read_parquet(folder / f"{meeting}_{name}.parquet") for name in SCHEMAS}

    def result(self, year: int, session: dict) -> dict[int, tuple[int, bool]]:
        """Official result: car number -> (place, started). An answer, never an input."""
        out = self.season(year).disqualified.get(session["circuit_short_name"], ())
        return official.result(self.root, year, session, out)

    def weekend(self, year: int, session: dict) -> Weekend:
        return open_weekend(session, self.sessions(year),
                            self.tables(year, session["meeting_key"]), self.season(year))
