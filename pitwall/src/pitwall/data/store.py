"""Find cached weekends and open them as races and practice stints."""

import tomllib
from dataclasses import dataclass, field
from pathlib import Path

import polars as pl

from pitwall.data.openf1 import SCHEMAS
from pitwall.data.race import DRY, Meta, Race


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
                   tuple(raw["rules"]), tuple(raw.get("feed", {}).get("without_pit_records", ())))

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

    @property
    def key(self) -> str:
        return f"{self.season.year}-{self.race.meta.circuit}"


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
    return Weekend(Race(meta, tables), season.rules(circuit), season, practice)


class Store:
    def __init__(self, root: Path, seasons: Path) -> None:
        self.root, self.folder = root, seasons

    def season(self, year: int) -> Season:
        return Season.load(self.folder / f"{year}.toml")

    def sessions(self, year: int) -> pl.DataFrame:
        return pl.read_parquet(self.root / "raw" / str(year) / "sessions.parquet")

    def races(self, year: int) -> list[dict]:
        """Race sessions in calendar order."""
        table = self.sessions(year)
        return table.filter(pl.col("session_name") == "Race").sort("date_start").to_dicts()

    def tables(self, year: int, meeting: int) -> dict[str, pl.DataFrame]:
        folder = self.root / "raw" / str(year)
        return {name: pl.read_parquet(folder / f"{meeting}_{name}.parquet") for name in SCHEMAS}

    def weekend(self, year: int, session: dict) -> Weekend:
        return open_weekend(session, self.sessions(year),
                            self.tables(year, session["meeting_key"]), self.season(year))
