"""What each trip through the pit lane was, as far as the known records tell."""

from dataclasses import dataclass

import numpy as np

from pitwall.data.race import FEED_LAG, RED, UNKNOWN, View

CHANGE, POSSIBLE, THROUGH, UNCLEAR = "change", "possible change", "through only", "unknown"


@dataclass(frozen=True)
class Visit:
    row: int
    lap: int  # in-lap
    kind: str
    penalty: bool  # a penalty was open, so time may have been served in the box
    red_flag: bool


def visits(view: View) -> list[Visit]:
    """Every pit entry known at the view's time, in order of lap."""
    given = _penalties(view)
    found = []
    for lap, row in zip(*np.nonzero(view.inlap.T), strict=True):
        before = [n for n in np.flatnonzero(view.inlap[row, :lap])]
        since = view.cross[row, before[-1]] if before else -np.inf
        open_penalty = any(since < time <= view.cross[row, lap] for time in given.get(row, []))
        found.append(Visit(int(row), int(lap), _kind(view, row, lap), open_penalty,
                           bool(view.lap_status[row, lap:lap + 2].max() == RED)))
    return found


def penalty_open(view: View, row: int) -> bool:
    """A penalty was given since the car's last stop and may have to be served at the next."""
    stops = np.flatnonzero(view.inlap[row])
    since = view.cross[row, stops[-1]] if len(stops) else -np.inf
    return any(time > since for time in _penalties(view).get(row, []))


def penalties_open(view: View) -> tuple[np.ndarray, np.ndarray]:
    """Per car: seconds to serve at the next stop, and whether an extra stop is owed."""
    seconds, extra = np.zeros(len(view.done)), np.zeros(len(view.done), dtype=bool)
    for row in range(len(view.done)):
        stops = np.flatnonzero(view.inlap[row])
        since = view.cross[row, stops[-1]] if len(stops) else -np.inf
        since = max([since, *(time for time, car in view.race.served
                              if car == row and time + FEED_LAG <= view.time)])
        seconds[row] = sum(s for time, car, s in view.race.owed
                           if car == row and since < time <= view.time - FEED_LAG)
        extra[row] = any(car == row and no_stop and not served
                         and since < time <= view.time - FEED_LAG
                         for time, car, no_stop, served in view.race.penalties)
    return seconds, extra


def _kind(view: View, row: int, lap: int) -> str:
    if not view.changed[row, lap + 1]:
        return THROUGH
    if view.done[row] <= lap:
        return UNCLEAR  # the lap after it is not complete: tyre not published, or retired
    return CHANGE if view.compound[row, lap + 1] != UNKNOWN else POSSIBLE


def _penalties(view: View) -> dict[int, list[float]]:
    given: dict[int, list[float]] = {}
    for time, row, _, served in view.race.penalties:
        if time + FEED_LAG <= view.time and not served:
            given.setdefault(row, []).append(time)
    return given
