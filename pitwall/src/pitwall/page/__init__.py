"""One self-contained page that replays saved calls lap by lap."""

import base64
import json
from pathlib import Path

from pitwall.exam.results import Results

TEMPLATE = Path(__file__).with_name("replay.html")
FONT = Path(__file__).with_name("archivo.woff2")
MARK = "/*DATA*/null"
KEPT = ("lap", "action", "compound", "planned_lap", "window", "alternative", "gain_seconds",
        "gain_places", "gain_total", "spread", "reason", "conditions", "position", "status",
        "tyre", "age", "gap_ahead", "gap_behind")


def build(folders: list[Path], target: Path) -> None:
    """Write `target` from the saved calls of the given exam folders, newest season first."""
    seasons = {}
    for folder in sorted(folders, reverse=True):
        cars = Results(folder).json("calls")["cars"]
        seasons[folder.name] = [
            {k: v for k, v in car.items() if k != "calls"}
            | {"calls": [[_short(call[k]) for k in KEPT] for call in car["calls"]]}
            for car in cars]
    data = json.dumps({"fields": KEPT, "seasons": seasons}, separators=(",", ":"))
    font = base64.b64encode(FONT.read_bytes()).decode()
    page = TEMPLATE.read_text().replace("/*FONT*/", f"data:font/woff2;base64,{font}")
    page = page.replace(MARK, data.replace("</", "<\\/"))
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(page)


def _short(value: object) -> object:
    return round(value, 2) if isinstance(value, float) else value
