"""Forecasts written down before the result: an append-only file whose lines lock each other.

Every line holds the hash of the line before it, so a changed line, a line taken out of the middle
and a line put in between all show. That guards against accidents. It does *not* show lines cut
off the end, or a file made anew as a whole, and the time is this computer's clock. Whoever
wants to prove more must publish the last hash before the race.
"""

import hashlib
import json
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

START = "0" * 64


class RegisterError(ValueError):
    """The file was changed, or a forecast comes too late."""


def now() -> datetime:
    return datetime.now(UTC)


@dataclass(frozen=True)
class Register:
    path: Path
    clock: Callable[[], datetime] = now

    def entries(self) -> list[dict]:
        """All lines, after checking that none was changed."""
        if not self.path.exists():
            return []
        found, before = [], START
        for number, line in enumerate(self.path.read_text().splitlines(), 1):
            entry = json.loads(line)
            said = entry.pop("hash")
            if entry["before"] != before or _hash(entry) != said:
                raise RegisterError(f"{self.path}, line {number}: changed after it was written.")
            found.append(entry | {"hash": said})
            before = said
        return found

    def still_open(self, race: str, closes: datetime) -> datetime:
        """The time now, if a forecast can still be written."""
        made = self.clock()
        if made >= closes:
            raise RegisterError(f"{race}: too late. This forecast had to be written before "
                                f"{closes:%Y-%m-%d %H:%M} UTC.")
        return made

    def write(self, race: str, asked_at: str, closes: datetime, forecast: dict,
              version: str) -> dict:
        """Add a forecast for `race`. `closes` is when the first answer could be known."""
        made = self.still_open(race, closes)
        past = self.entries()
        if any(e["race"] == race and e["asked_at"] == asked_at for e in past):
            raise RegisterError(f"{race} {asked_at} is already written down. The first one counts.")
        entry = {"race": race, "asked_at": asked_at, "made": made.isoformat(),
                 "closes": closes.isoformat(), "version": version, "forecast": forecast,
                 "before": past[-1]["hash"] if past else START}
        entry["hash"] = _hash(entry)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.path.open("a") as file:
            file.write(json.dumps(entry, sort_keys=True) + "\n")
        return entry


def _hash(entry: dict) -> str:
    return hashlib.sha256(json.dumps(entry, sort_keys=True).encode()).hexdigest()
