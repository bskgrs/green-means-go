"""One race as raw events, and `at(t)`: only what could have been known at time t.

Every raw row gets the time it happened and the earliest time it could have been known.
`Race.at` drops later rows first and derives everything else from what is left, so no
feature can look ahead. The archive is not a recording of the live feed: the lags below are
cautious assumptions, and tyre stints carry no publication time at all (see STINT_KNOWN).
"""

import re
from dataclasses import dataclass
from functools import cached_property

import numpy as np
import polars as pl

FEED_LAG = 3.0  # OpenF1 states about 3 seconds between an event and its publication
# A decision is taken this long after the car crosses the line. By then nine in ten stops on
# the lap just finished have been published; the next pit entry is most of a lap away.
DECISION_DELAY = 30.0
RESTART_LAP = 180.0  # seconds behind the safety car after a red flag when no message ends it
STINT_KNOWN = "end of the first lap on the new tyre"  # assumption, no timestamp in the archive

GREEN, VSC, SC, RED = 0, 1, 2, 3
UNKNOWN = -1
DRY = 3  # compounds are indexed softest slick to hardest slick, then wet-weather tyres

# A drive-through or stop-and-go is served without touching the tyres.
SERVED = re.compile(r"PENALTY SERVED .*PENALTY FOR CAR (\d+)")
OWED = re.compile(r"(\d+) SECOND TIME PENALTY FOR CAR (\d+)")
SECTORS = ("duration_sector_1", "duration_sector_2", "duration_sector_3")
SPEEDS = ("i1_speed", "i2_speed", "st_speed")
WEATHER = ("track_temperature", "air_temperature", "humidity", "wind_speed", "pressure")
PRACTICE_OVER = 3 * 3600.0  # weather older than this before the start is from another session
PENALTY = re.compile(r"(SECOND TIME|DRIVE THROUGH|STOP.{0,3}GO) PENALTY FOR CAR (\d+)")

OFFSET_WINDOW = 10  # laps used to average out the jitter of OpenF1 lap start times
CLOCK_ERROR = 2.0  # seconds: records of one moment further apart contradict each other


@dataclass(frozen=True)
class Meta:
    year: int
    session_key: int
    circuit: str
    start: float
    laps: int  # scheduled distance, published before the race
    compounds: tuple[str, ...]  # names used this season: DRY slicks, then wet-weather tyres
    pit_records: bool = True  # whether the source publishes pit visits at this race


def seconds(column: pl.Series, origin: float) -> np.ndarray:
    return column.dt.epoch("us").cast(pl.Float64).to_numpy() / 1e6 - origin


def _columns(table: pl.DataFrame, names: tuple[str, ...]) -> np.ndarray:
    """[name, row]; a column the table does not have is nan."""
    return np.array([table[name].cast(pl.Float64).fill_null(np.nan).to_numpy()
                     if name in table.columns else np.full(table.height, np.nan)
                     for name in names]).reshape(len(names), table.height)


class Race:
    """Raw events of one race. Times are seconds after the scheduled start."""

    def __init__(self, meta: Meta, tables: dict[str, pl.DataFrame]) -> None:
        self.meta = meta
        own = {name: t.filter(pl.col("session_key") == meta.session_key)
               for name, t in tables.items()}
        drivers = own["drivers"].unique("driver_number").sort("driver_number")
        self.numbers = drivers["driver_number"].to_numpy()
        self.teams = [team or "?" for team in drivers["team_name"]]
        self.names = [name or str(n) for name, n in zip(
            drivers["name_acronym"], self.numbers, strict=True)]
        self.size = max(meta.laps, int(own["laps"]["lap_number"].max() or 1))
        self._laps(own["laps"])
        self._pits(own["pit"])
        self._stints(own["stints"])
        self._control(own["race_control"])
        weather = own["weather"].drop_nulls("date").sort("date")
        self.weather_time = seconds(weather["date"], meta.start)
        self.rain = weather["rainfall"].fill_null(0).to_numpy() > 0
        self.weather = _columns(weather, WEATHER)
        before = tables["weather"].drop_nulls("date")
        before = before.filter(seconds(before["date"], meta.start) < -PRACTICE_OVER)
        warm = _columns(before, WEATHER[:1])[0]
        self.practice_track_temperature = float(np.nanmean(warm)) if np.isfinite(warm).any() \
            else np.nan
        self._grid(own["position"])

    def _index(self, table: pl.DataFrame) -> np.ndarray:
        lookup = {int(n): i for i, n in enumerate(self.numbers)}
        return np.array([lookup.get(n, -1) for n in table["driver_number"]], dtype=int)

    def _laps(self, table: pl.DataFrame) -> None:
        shape = (len(self.numbers), self.size + 2)
        self.lap_start = np.full(shape, np.nan)
        self.lap_time = np.full(shape, np.nan)
        rows = self._index(table)
        laps = table["lap_number"].to_numpy()
        ok = (rows >= 0) & (laps >= 1) & (laps <= self.size)
        self.lap_start[rows[ok], laps[ok]] = seconds(table["date_start"], self.meta.start)[ok]
        self.lap_time[rows[ok], laps[ok]] = table["lap_duration"].to_numpy()[ok]
        self.sectors, self.speeds = (np.full((3, *shape), np.nan) for _ in range(2))
        for target, names in ((self.sectors, SECTORS), (self.speeds, SPEEDS)):
            target[:, rows[ok], laps[ok]] = _columns(table, names)[:, ok]

    def _pits(self, table: pl.DataFrame) -> None:
        table = table.drop_nulls(["date", "lap_number"]).sort("date")
        rows = self._index(table)
        self.pits = [
            (time, row, lap, lane)
            for time, row, lap, lane in zip(
                seconds(table["date"], self.meta.start), rows, table["lap_number"],
                table["lane_duration"].fill_null(np.nan), strict=True)
            if row >= 0 and 1 <= lap <= self.size
        ]

    def _stints(self, table: pl.DataFrame) -> None:
        names = self.meta.compounds
        table = table.drop_nulls("lap_start").sort("driver_number", "stint_number")
        # Per car in order: (first lap by the archive's count, compound, age, not the first set)
        self.stints: dict[int, list[tuple[int, int, float, bool]]] = {}
        for row, lap, name, age, number in zip(
                self._index(table), table["lap_start"], table["compound"],
                table["tyre_age_at_start"].fill_null(0), table["stint_number"], strict=True):
            if row >= 0 and 1 <= lap <= self.size:
                self.stints.setdefault(int(row), []).append((
                    lap, names.index(name) if name in names else UNKNOWN, float(age), number > 1))

    def _control(self, table: pl.DataFrame) -> None:
        table = table.drop_nulls("date").sort("date")
        self.control = list(zip(
            seconds(table["date"], self.meta.start), table["flag"].fill_null(""),
            table["scope"].fill_null(""), table["message"].fill_null("").str.to_uppercase(),
            strict=True))
        cars = {int(number): i for i, number in enumerate(self.numbers)}
        self.penalties: list[tuple[float, int, bool, bool]] = []  # time, car, no stop, served
        for time, _, _, text in self.control:
            match = PENALTY.search(text)
            if match and int(match[2]) in cars:
                self.penalties.append((time, cars[int(match[2])], match[1] != "SECOND TIME",
                                       "PENALTY SERVED" in text))
        # Seconds to be served at the next stop, and the moments a penalty was served.
        self.owed = [(time, cars[int(m[2])], float(m[1])) for time, _, _, text in self.control
                     if (m := OWED.search(text)) and int(m[2]) in cars
                     and "PENALTY SERVED" not in text]
        self.served = [(time, cars[int(m[1])]) for time, _, _, text in self.control
                       if (m := SERVED.search(text)) and int(m[1]) in cars]

    def _grid(self, table: pl.DataFrame) -> None:
        """Last published position before the start, nan when unknown, and all published ones."""
        self.grid = np.full(len(self.numbers), np.nan)
        table = table.drop_nulls(["date", "position"]).sort("date")
        rows, times = self._index(table), seconds(table["date"], self.meta.start)
        self.places = [(time, row, place) for time, row, place in zip(
            times, rows, table["position"].to_numpy(), strict=True) if row >= 0]
        for time, row, place in self.places:
            if time <= 0:
                self.grid[row] = place

    def at(self, time: float, hide_stints: bool = False) -> "View":
        if not np.isfinite(time):
            raise ValueError("The moment of the decision is not known.")
        return View(self, time, hide_stints)

    @cached_property
    def full(self) -> "View":
        """Everything, for labels and for learning from a finished race. Never a live input."""
        return View(self, np.inf, False)


class View:
    """State of a race built only from rows known at `time`.

    Arrays are [driver, lap]; lap 0 is the grid. `cross[d, n]` is when d finished lap n.
    """

    def __init__(self, race: Race, time: float, hide_stints: bool) -> None:
        self.race, self.time, self.meta = race, time, race.meta
        known = race.lap_start + FEED_LAG <= time
        self.start = np.where(known, race.lap_start, np.nan)
        end = race.lap_start + race.lap_time
        self.lap_time = np.where(end + FEED_LAG <= time, race.lap_time, np.nan)
        self.cross = self._crossings()
        self.done = np.where(np.isfinite(self.cross), np.arange(self.cross.shape[1]), 0).max(1)
        self._control()
        self.lap_status = self._lap_status()
        self._tyres(hide_stints)
        past = race.weather_time + FEED_LAG <= time
        self.raining = bool(past.any() and race.rain[past][-3:].any())
        ended = np.isfinite(self.lap_time)  # published with the lap
        self.sectors = np.where(ended, race.sectors, np.nan)
        self.speeds = np.where(ended, race.speeds, np.nan)

    def _crossings(self) -> np.ndarray:
        """Line crossing times: summed lap times, anchored to the average of recent starts.

        A start that contradicts the others is left out: one wrong row would move ten laps. With
        no two in agreement the newest one counts.
        """
        starts, times = self.start, self.lap_time
        cross = np.full(starts.shape, np.nan)
        cross[:, 0] = starts[:, 1]
        total = np.zeros(len(starts))
        # Offsets between summed lap times and published starts since the last gap in the data.
        recent = np.full((len(starts), OFFSET_WINDOW), np.nan)
        for lap in range(1, min(starts.shape[1] - 1, self._latest_lap() + 2)):
            total = total + times[:, lap]
            following = starts[:, lap + 1]
            restart = np.isnan(total) & np.isfinite(following)
            recent[restart] = np.nan
            total[restart] = 0.0
            recent[:, lap % OFFSET_WINDOW] = following - total
            ordered = np.sort(recent, axis=1)  # unknown ones last
            known = np.isfinite(ordered).sum(1)
            rows = np.arange(len(starts))
            middle = (ordered[rows, np.maximum(known - 1, 0) // 2] + ordered[rows, known // 2]) / 2
            known = np.abs(recent - middle[:, None]) <= CLOCK_ERROR
            count = known.sum(1)
            mean = np.where(known, recent, 0.0).sum(1) / np.maximum(count, 1)
            newest = np.where(np.isfinite(following), following, cross[:, lap - 1] + times[:, lap])
            cross[:, lap] = np.where(count > 0, total + mean, newest)
        return cross

    def _latest_lap(self) -> int:
        return int(np.flatnonzero(np.isfinite(self.start).any(0)).max(initial=0))

    def _control(self) -> None:
        known = [event for event in self.race.control if event[0] + FEED_LAG <= self.time]
        track = _Track(self.meta.start)
        for event in known:
            track.hear(*event)
        track.wait(self.time)
        self.status_changes = track.changes
        self.status = self.status_changes[-1][1]
        self.pit_open = True  # assumed until the race control says otherwise
        # Times during which the safety car led everybody through the pit lane.
        changes = [time for time, _ in self.status_changes[1:]] + [np.inf]
        self.led_through = [(time, next(c for c in changes if c > time)) for time, _, _, text
                            in known if "SAFETY CAR THROUGH THE PIT LANE" in text]
        self.finished = any(flag == "CHEQUERED" for _, flag, _, _ in known)
        for _, _, _, text in known:
            if found := re.search(r"PIT (?:LANE )?ENTRY (OPEN|CLOSED)", text):
                self.pit_open = found[1] == "OPEN"

    def _lap_status(self) -> np.ndarray:
        """Most serious track status met during each lap."""
        begin = np.concatenate([self.cross[:, :1] * np.nan, self.cross[:, :-1]], axis=1)
        result = np.zeros(self.cross.shape, dtype=int)
        until = [time for time, _ in self.status_changes[1:]] + [np.inf]
        for (since, status), end in zip(self.status_changes, until, strict=True):
            if status != GREEN:
                hit = (begin < end) & (self.cross > since)
                result[hit] = np.maximum(result[hit], status)
        return result

    def _tyres(self, hide_stints: bool) -> None:
        """A pit visit fits another set, unless something says the car only drove through.

        The compound stays UNKNOWN until the feed has named it.
        """
        shape = self.cross.shape
        self.inlap = np.zeros(shape, dtype=bool)
        self.lane = np.full(shape, np.nan)
        visits: dict[int, dict[int, float]] = {}
        for time, row, lap, lane in self.race.pits:
            if time + FEED_LAG <= self.time:
                self.inlap[row, lap] = True
                self.lane[row, lap] = lane
                visits.setdefault(int(row), {})[int(lap)] = time
        self.compound = np.full(shape, UNKNOWN)
        self.age = np.full(shape, np.nan)  # laps on the tyre at the end of the lap
        self.changed = np.zeros(shape, dtype=bool)  # first lap on another set
        self.fitted_age = np.full(shape, np.nan)
        laps = np.arange(shape[1])
        for row in range(shape[0]):
            stops = visits.get(row, {})
            served = self._served(row, stops)
            fitted, kept = ({}, set()) if hide_stints else self._fitted(
                row, [n for n in sorted(stops) if n not in served])
            led = {n for n, time in stops.items()
                   if any(since <= time < end for since, end in self.led_through)}
            through = served | kept | (led - {first - 1 for first in fitted})
            for first in sorted({1, *fitted, *(n + 1 for n in stops if n not in through)}):
                compound, age = fitted.get(first, (UNKNOWN, 0.0))
                self.changed[row, first] = first > 1
                self.compound[row, first:] = compound
                self.age[row, first:] = age + laps[first:] - first + 1
                self.fitted_age[row, first] = age
        self.outlap = np.zeros(shape, dtype=bool)
        self.outlap[:, 1:] = self.inlap[:, :-1]
        if not self.meta.pit_records:  # a new set still means a stop, except under a red flag
            unseen = self.changed & (np.roll(self.lap_status, 1, axis=1) != RED)
            self.outlap |= unseen
            self.inlap[:, :-1] |= unseen[:, 1:]

    def _fitted(self, row: int, stops: list[int]) -> tuple[dict[int, tuple[int, float]], set[int]]:
        """First lap on every set named so far with (compound, age), and visits without one.

        The archive may number a set one lap off, and in one race many laps. So sets and stops
        are paired in order, each stop once: with a stop next to the set's lap, else with the
        latest unpaired stop before it. A set without any stop is an error of the archive. A
        set of the same compound whose age simply runs on is the old set: nothing was fitted.
        """
        found, kept, last, before = {}, set(), 0, None
        for lap, compound, age, later in self.race.stints.get(row, []):
            first, known = lap, lap  # named when this lap is over
            if later and self.meta.pit_records:
                free = [n for n in stops if n > last]
                near = next((n for n in (lap - 1, lap, lap - 2) if n in free), None)
                stop = near if near is not None else max((n for n in free if n < lap), default=0)
                if not stop:
                    continue
                first, known = stop + 1, lap + 1 if near is None else max(stop + 1, lap)
            elif later:
                known = lap + 1  # a stop on `lap` itself would show by then
            if self.time == np.inf:
                known = min(known, self.done[row])
            if known < first or not np.isfinite(self.cross[row, known]):
                continue
            goes_on = before is not None and age > 0 and compound == before[1] \
                and abs(before[2] + lap - before[0] - age) <= 1
            if goes_on:
                kept.add(first - 1)
            else:
                found[first] = compound, age
            last, before = first - 1, (lap, compound, age)
        return found, kept

    def _served(self, row: int, stops: dict[int, float]) -> set[int]:
        """Visits that served a drive-through or stop-and-go: the first one after each."""
        given = [time for time, car, no_stop, done in self.race.penalties
                 if car == row and no_stop and not done and time + FEED_LAG <= self.time]
        after = [[lap for lap, time in stops.items() if time >= moment] for moment in given]
        return {min(laps) for laps in after if laps}

    def status_at(self, time: float) -> int:
        return next(s for since, s in reversed(self.status_changes) if since <= time)

    @cached_property
    def place(self) -> np.ndarray:
        """Latest published place of every car; nan for all while only the grid is published.

        Newer than the last line crossing: it follows the cars around the lap.
        """
        result, live = np.full(len(self.done), np.nan), False
        for time, row, place in self.race.places:
            if time + FEED_LAG > self.time:
                break
            result[row] = place
            live |= time > 0
        return result if live else result * np.nan

    @cached_property
    def gap_ahead(self) -> np.ndarray:
        """Seconds to the car in front at the start of each lap, comparing equal lap numbers."""
        begin = np.full(self.cross.shape, np.nan)
        begin[:, 1:] = self.cross[:, :-1]
        order = np.argsort(begin, axis=0)  # unknown times sort last
        gaps = np.full(begin.shape, np.inf)
        with np.errstate(invalid="ignore"):  # unknown minus unknown
            steps = np.diff(np.take_along_axis(begin, order, 0), axis=0)
        np.put_along_axis(gaps, order[1:], np.where(np.isfinite(steps), steps, np.inf), 0)
        return gaps

    @cached_property
    def running(self) -> np.ndarray:
        """Cars still circulating: crossed the line recently for the current pace."""
        rows = np.arange(len(self.done))
        last = self.cross[rows, self.done]
        recent = self.lap_time[:, max(1, self.done.max() - 2):self.done.max() + 1]
        lap = np.nanmedian(recent) if np.isfinite(recent).any() else 100.0
        limit = 1e4 if self.status == RED else 60 + 1.6 * lap
        return np.isfinite(last) & (self.done > 0) & (min(self.time, 1e9) - last < limit)

    @cached_property
    def wet(self) -> bool:
        """Rain now, or cars on wet-weather tyres on their latest lap."""
        rows = np.arange(len(self.done))
        now = self.compound[rows, np.minimum(self.done + 1, self.compound.shape[1] - 1)]
        return bool(self.raining or (now[self.running] >= DRY).mean() > 0.2
                    if self.running.any() else self.raining)

    @cached_property
    def clean(self) -> np.ndarray:
        """Green racing laps without a pit visit, first lap or obvious incident."""
        median = np.full(self.lap_time.shape[1], np.nan)
        good = np.isfinite(self.lap_time) & (self.lap_status == GREEN)
        good &= ~self.inlap & ~self.outlap
        good[:, 1:] &= self.lap_status[:, :-1] != RED  # standing restart
        good[:, :2] = False
        for lap in np.flatnonzero(good.any(0)):
            median[lap] = np.median(self.lap_time[good[:, lap], lap])
        return good & (self.lap_time < 1.07 * median)

    @cached_property
    def weather(self) -> dict[str, float]:
        """Latest published weather, and how the track temperature has moved."""
        race = self.race
        known = np.flatnonzero(race.weather_time + FEED_LAG <= self.time)
        names = ("track_temp", "air_temp", "humidity", "wind", "pressure")
        now = race.weather[:, known[-1]] if len(known) else np.full(len(names), np.nan)

        def track_at(time: float) -> float:
            past = known[race.weather_time[known] <= time]
            return race.weather[0, past[-1]] if len(past) else np.nan

        return dict(zip(names, now, strict=True)) | {
            "rain": float(self.raining),
            "track_since_start": now[0] - track_at(0.0),
            "track_last_20": now[0] - track_at(self.time - 1200),
            "track_vs_practice": now[0] - race.practice_track_temperature}

    @cached_property
    def retired(self) -> np.ndarray:
        """Cars whose last lap ended before the winner finished. Only for a finished race."""
        rows, laps = np.arange(len(self.done)), self.done.max()
        finish = np.nanmin(self.cross[:, laps]) if laps else np.inf
        return ~(self.cross[rows, self.done] >= finish)

    def decision_time(self, row: int, lap: int) -> float:
        """When a call for the lap after `lap` is made for this car."""
        return self.cross[row, lap] + DECISION_DELAY


class _Track:
    """Track status told by race control, starting green.

    After a red flag the messages announce when the race resumes: a lap behind the safety car,
    then a start. "Track clear" during a red flag does not end it, and the green light at the
    pit exit says nothing about the track.
    """

    def __init__(self, origin: float) -> None:
        self.origin = origin  # epoch seconds of time zero
        self.changes = [(-np.inf, GREEN)]
        self.resume = np.inf  # announced end of a red flag
        self.unlimited = False  # the safety car stays until a message ends it

    @property
    def status(self) -> int:
        return self.changes[-1][1]

    def set(self, time: float, status: int) -> None:
        if status != self.status:
            self.changes.append((time, status))
        if status in (GREEN, RED):
            self.resume, self.unlimited = np.inf, False

    def wait(self, until: float) -> None:
        """Announced changes that need no further message."""
        if not np.isfinite(self.resume):
            return
        if self.status == RED and self.resume <= until:
            self.changes.append((self.resume, SC))
        if self.status == SC and self.resume + RESTART_LAP <= until and not self.unlimited:
            self.set(self.resume + RESTART_LAP, GREEN)

    def hear(self, time: float, flag: str, scope: str, text: str) -> None:
        self.wait(time)
        if flag == "RED" or text.startswith("RED FLAG"):
            self.set(time, RED)
        elif re.search(r"START BEHIND THE SAFETY CAR|SAFETY CAR WILL STAY OUT", text):
            self.unlimited = True
            if self.status != RED:
                self.set(time, SC)
        elif found := re.search(r"WILL RESUME AT \d+:(\d+)", text):
            # Local time; only the minute is the same everywhere. Restarts are announced less
            # than an hour ahead (16 minutes at most in 2023-2025).
            wait = (int(found[1]) * 60 - (time + self.origin)) % 3600
            self.resume = time + (wait if wait < 3000 else 0.0)
        elif "SAFETY CAR DEPLOYED" in text or "VSC DEPLOYED" in text:
            self.set(time, VSC if "VIRTUAL" in text or "VSC" in text else SC)
            self.resume = np.inf
        elif self._over(flag, scope, text):
            self.set(time, GREEN)

    def _over(self, flag: str, scope: str, text: str) -> bool:
        if re.search(r"^(STANDING|ROLLING) START|: ROLLING START PROCEDURE$", text):
            return True
        clear = scope == "Track" and flag in ("GREEN", "CLEAR") and "PIT EXIT" not in text
        return clear and self.status != RED
