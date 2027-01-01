"""Exam questions of one race and their true answers."""

from collections import Counter
from dataclasses import dataclass, field

import numpy as np

from pitwall.data.race import GREEN, RED, SC, Race, View
from pitwall.forecast import (
    AHEAD,
    GAP,
    PACE,
    PACE_ANY,
    PACE_HORIZONS,
    PAIR_HORIZONS,
    WHO_STOPPED,
    Moment,
)

MIN_CLEAN_LAPS = 3  # laps a car must have shown before its pace is asked
PAIR_EVERY = 5
PAIR_GAP = 3.0


@dataclass
class Sheet:
    """Moments of one kind with answers; nan marks an answer that cannot be measured."""

    kind: str
    moments: list[Moment] = field(default_factory=list)
    answers: dict[str, np.ndarray] = field(default_factory=dict)
    safety_car: np.ndarray | None = None
    lost: Counter = field(default_factory=Counter)


def car_sheet(race: Race, hide_stints: bool = False) -> Sheet:
    """A: lap time 1, 5, 10 and 15 laps ahead, for every car on every lap.

    Which questions are asked depends only on what was known at that moment.
    """
    full, sheet = race.full, Sheet("car")
    rows = []
    for lap in range(4, race.meta.laps):
        for row in np.flatnonzero(np.isfinite(full.cross[:, lap])):
            moment = car_question(race, full.decision_time(row, lap), lap, row, hide_stints)
            if moment is None:
                sheet.lost["fewer than 3 clean laps so far"] += 1
                continue
            sheet.moments.append(moment)
            rows.append([_lap_answer(full, row, lap, h, sheet.lost) for h in PACE_HORIZONS])
    values = np.array(rows, dtype=float).reshape(-1, len(PACE_HORIZONS), 2)
    sheet.answers = {PACE: values[..., 0], PACE_ANY: values[..., 1]}
    return sheet


def car_question(race: Race, time: float, lap: int, row: int,
                 hide_stints: bool = False) -> Moment | None:
    """The lap-time question about this car at `time`, if its pace can be known by then."""
    moment = Moment(race, time, lap, row, hide_stints=hide_stints)
    return moment if moment.view.clean[row].sum() >= MIN_CLEAN_LAPS else None


def pair_question(race: Race, time: float, lap: int, behind: int, hide_stints: bool = False,
                  gap: float = PAIR_GAP) -> Moment | None:
    """The question about this car and the one just in front, if they are close at `time`."""
    view = race.at(time, hide_stints)
    front = car_in_front(view, behind, lap, gap)
    if front is None:
        return None
    moment = Moment(race, time, lap, front, behind, hide_stints)
    vars(moment)["view"] = view  # already built
    return moment


def car_in_front(view: View, row: int, lap: int, gap: float) -> int | None:
    """The car that ended `lap` just before this one, if at most `gap` seconds earlier."""
    earlier = view.cross[row, lap] - view.cross[:, lap]
    earlier[~(earlier > 0)] = np.inf
    front = int(earlier.argmin())
    return front if earlier[front] <= gap else None


def _lap_answer(full, row: int, lap: int, ahead: int, lost: Counter) -> tuple[float, float]:
    target = lap + ahead
    if target > full.done[row]:
        lost["race over or car retired"] += 1
        return np.nan, np.nan
    value = full.lap_time[row, target]
    if not np.isfinite(value) or full.lap_status[row, target] == RED:
        lost["no lap time or red flag"] += 1
        return np.nan, np.nan
    # Conditional: racing laps on the same set, so any trip through the pit lane ends it.
    path = slice(lap + 1, target + 1)
    steady = (full.lap_status[row, path] == GREEN).all() and not (
        full.inlap[row, path] | full.outlap[row, path] | full.changed[row, path]).any()
    return (value if steady else np.nan), value


def pair_sheet(race: Race, hide_stints: bool = False, every: int = PAIR_EVERY,
               gap: float = PAIR_GAP) -> Sheet:
    """C1: neighbours at most `gap` seconds apart, chosen from what was known at the moment."""
    full, sheet = race.full, Sheet("pair")
    rows, neutral = [], []
    for lap in range(every, race.meta.laps, every):
        for behind in np.flatnonzero(np.isfinite(full.cross[:, lap])):
            moment = pair_question(race, full.decision_time(behind, lap), lap, int(behind),
                                   hide_stints, gap)
            if moment is None:
                continue
            sheet.moments.append(moment)
            neutral.append(moment.view.status == SC)
            rows.append([_gap_answer(full, moment.row, behind, lap + h, sheet.lost)
                         for h in PAIR_HORIZONS])
    gaps = np.array(rows, dtype=float).reshape(-1, len(PAIR_HORIZONS))
    sheet.answers = {AHEAD: np.where(np.isfinite(gaps), gaps > 0, np.nan), GAP: gaps,
                     WHO_STOPPED: who_stopped(full, sheet.moments)}
    sheet.safety_car = np.array(neutral, dtype=bool)
    return sheet


def who_stopped(full: View, moments: list[Moment]) -> np.ndarray:
    """[question, horizon]: 0 nobody came in, 1 only the front car, 2 only the one behind,
    3 both and the front car not later, 4 both and the one behind first."""
    never, reach = 99, PAIR_HORIZONS[-1]
    found = np.zeros((len(moments), len(PAIR_HORIZONS)), dtype=int)
    for i, m in enumerate(moments):
        laps = full.inlap[[m.row, m.behind], m.lap + 1:m.lap + reach + 1]
        front, behind = np.where(laps.any(1), laps.argmax(1) + 1, never)
        for h, ahead in enumerate(PAIR_HORIZONS):
            a, b = front <= ahead, behind <= ahead
            found[i, h] = (3 if front <= behind else 4) if a and b else a + 2 * b
    return found


def _gap_answer(full, front: int, behind: int, lap: int, lost: Counter) -> float:
    if lap > full.done.max():
        lost["race over"] += 1
        return np.nan
    value = full.cross[behind, lap] - full.cross[front, lap]
    if not np.isfinite(value):
        lost["a car retired or was lapped at the flag"] += 1
    return value


