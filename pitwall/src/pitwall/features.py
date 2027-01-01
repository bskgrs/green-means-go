"""What is known about every car at one moment, as numbers. The one source of model inputs.

`Describer` turns a view into a table [car, variable]. Every variable belongs to a group, so
groups can be added and removed in tests. `docs/VARIABLES.md` lists where each comes from.
Nothing here looks at `race.full`: only the view, facts published before the start, and what
`Racing` and `Form` learned from earlier races.
"""

from dataclasses import dataclass
from functools import cached_property

import numpy as np
from scipy.special import expit

from pitwall.data.pits import penalties_open
from pitwall.data.race import DRY, FEED_LAG, GREEN, SC, VSC, View
from pitwall.data.store import Weekend
from pitwall.models.form import Form
from pitwall.models.tracker import OFFSET, WEAR, Tracked, dirty_air
from pitwall.sim.engine import Racing
from pitwall.sim.parts import pressure, stop_features
from pitwall.sim.plan import FORBIDDEN, Plan

FAR = 60.0  # seconds: gaps beyond this are all the same
STOP_HORIZONS = (1, 3, 5, 10, 15)
RECENT = 5  # laps

CAR = {
    "tyre": ("softness", "wet_tyre", "age", "age_when_fitted", "stops", "compounds_used",
             "must_stop", "on_outlap", "tyre_named"),
    "gaps": ("gap_ahead", "gap_behind", "gap_ahead_2", "gap_behind_2", "gap_leader", "position",
             "gap_ahead_trend", "cars_within_3s", "laps_in_dirty_air"),
    "pace": ("level", "spell", "level_sd", "tyre_now", "wear_rate", "tyre_in_5", "tyre_in_10",
             "last_vs_expected", "recent_vs_expected", "slowing"),
    "plan": ("pit_gain", "planned_in", "stop_1", "stop_3", "stop_5", "stop_10", "stop_15",
             "rejoin_gap_ahead", "rejoin_gap_behind", "places_lost", "undercut_threat",
             "rival_answered"),
    "penalty": ("penalty_seconds", "penalty_stop"),
    "speed": ("speed_1", "speed_2", "speed_trap", "sector_1", "sector_2", "sector_3"),
    "weekend": ("quali", "practice", "long_run", "grid", "quali_vs_mate", "quali_trap"),
    "driver": ("driver_pace", "driver_vs_mate", "driver_wear", "driver_start", "driver_retires",
               "driver_races"),
    "team": ("team_pace", "team_sd", "team_retires", "team_stop_loss", "team_stop_spread",
             "team_stop_lap"),
    "unit": ("unit_pace", "unit_trap", "unit_retires"),
}
RACE = {
    "clock": ("lap", "laps_left", "share_done", "status_vsc", "status_sc", "laps_since_neutral",
              "neutral_laps", "wet"),
    "field": ("share_stopped", "mean_stops", "mean_age", "field_change", "trend", "base_level",
              "wear_soft", "wear_medium", "wear_hard", "offset_soft", "offset_hard", "running"),
    "circuit": ("pit_loss", "pit_loss_sc", "passing", "passing_sd", "hold", "vsc_rate", "sc_rate",
                "circuit_stops", "circuit_first_stop", "circuit_retires", "lap_length"),
    "weather": ("track_temp", "air_temp", "humidity", "wind", "pressure", "track_since_start",
                "track_last_20", "track_vs_practice", "rain"),
    "nominated": ("hardness", "tyre_step"),
}


@dataclass
class Moment:
    """All variables at one time."""

    cars: np.ndarray  # [car, len(car_names())]
    race: np.ndarray  # [len(race_names())]
    state: Tracked
    plan: Plan


def car_names() -> list[str]:
    return [name for names in CAR.values() for name in names]


def race_names() -> list[str]:
    return [name for names in RACE.values() for name in names]


def pair_names() -> list[str]:
    cars = car_names()
    return ["gap", *(f"front_{n}" for n in cars), *(f"behind_minus_front_{n}" for n in cars),
            *race_names()]


def pair_row(moment: Moment, view: View, front: int, behind: int, lap: int) -> np.ndarray:
    """Two cars at one moment: both rows come from the same table, so from the same view."""
    ahead, after = moment.cars[front], moment.cars[behind]
    gap = view.cross[behind, lap] - view.cross[front, lap]
    return np.concatenate([[gap], ahead, after - ahead, moment.race])


def group_of() -> dict[str, str]:
    return {name: group for table in (CAR, RACE) for group, names in table.items()
            for name in names}


def _apart(view: View, cars: np.ndarray, lap: np.ndarray) -> np.ndarray:
    """Seconds between the cars at the end of each car's latest lap [other, car].

    A running car that has not finished that lap yet is behind by at least the time gone since.
    Before that it is as far behind as at the end of its own latest lap.
    """
    apart = view.cross[:, lap] - view.cross[cars, lap]
    shared = np.minimum(view.done[:, None], lap[None])
    before = view.cross[cars[:, None], shared] - view.cross[cars[None], shared]
    waiting = view.time - FEED_LAG - view.cross[cars, lap]
    late = np.isnan(apart) & view.running[:, None]
    return np.where(late, np.maximum(before, waiting), apart)


class Describer:
    """Describes moments of one race. Everything learned is as it was before the race."""

    def __init__(self, weekend: Weekend, racing: Racing, form: Form) -> None:
        self.weekend, self.racing, self.race = weekend, racing, weekend.race
        self.cars_before = form.cars(weekend)  # [car, name]
        self.circuit_before = form.circuit(weekend)

    @cached_property
    def _loss(self) -> np.ndarray:
        return self.racing.pit_loss.predict(self.weekend)[0]

    def at(self, view: View) -> Moment:
        state = self.racing.effects.track(self.weekend, view)
        plan = self.racing.plan(self.weekend, state, view)
        cars = np.arange(len(view.done))
        lap = view.done
        following = np.minimum(lap + 1, view.compound.shape[1] - 1)
        found: dict[str, np.ndarray] = dict(self.cars_before)
        self._tyres(found, view, cars, following)
        self._gaps(found, view, cars, lap)
        self._pace(found, view, state, cars, lap)
        self._plan(found, view, state, plan, cars, lap)
        self._penalties(found, view)
        self._speeds(found, view, cars)
        table = np.column_stack([np.broadcast_to(np.asarray(found[n], float), len(cars))
                                 for n in car_names()])
        return Moment(table, self._race(view, state, following), state, plan)

    def _tyres(self, out: dict, view: View, cars: np.ndarray, following: np.ndarray) -> None:
        tyre = view.compound[cars, following]
        laps = np.arange(view.compound.shape[1])[None]
        soon = laps <= following[:, None]
        used = np.stack([((view.compound == t) & soon & (laps > 0)).any(1) for t in range(DRY)])
        slick = (tyre >= 0) & (tyre < DRY)
        rules = self.weekend.rules
        stops = (view.changed & soon).sum(1)
        out["softness"] = np.where(slick, DRY - 1 - tyre, np.nan)
        out["wet_tyre"] = tyre >= DRY
        out["tyre_named"] = tyre >= 0
        out["age"] = view.age[cars, following] - 1
        last = np.where(view.changed & soon, laps, 1).max(1)
        out["age_when_fitted"] = view.fitted_age[cars, last]
        out["stops"], out["compounds_used"] = stops, used.sum(0)
        wet = ((view.compound >= DRY) & soon).any(1)
        out["must_stop"] = ((used.sum(0) < rules.min_dry_compounds) & ~wet) \
            | (stops < rules.min_stops)
        out["on_outlap"] = view.inlap[cars, view.done]

    @staticmethod
    def _gaps(out: dict, view: View, cars: np.ndarray, lap: np.ndarray) -> None:
        """Gaps at the end of each car's latest lap, against the same lap of the others."""
        with np.errstate(invalid="ignore"):
            apart = _apart(view, cars, lap)
            ahead = np.sort(np.where(apart < 0, -apart, np.inf), axis=0)
            behind = np.sort(np.where(apart > 0, apart, np.inf), axis=0)
            before = np.maximum(lap - 3, 0)
            then = view.cross[:, before] - view.cross[cars, before]
            nearest = np.where(apart < 0, -apart, np.inf).argmin(0)
            out["cars_within_3s"] = (np.abs(apart) < 3).sum(0) - 1
        out["gap_ahead"] = np.minimum(ahead[0], FAR)
        out["gap_behind"] = np.minimum(behind[0], FAR)
        out["gap_ahead_2"] = np.minimum(ahead[min(1, len(cars) - 1)], FAR)
        out["gap_behind_2"] = np.minimum(behind[min(1, len(cars) - 1)], FAR)
        count = np.isfinite(ahead).sum(0)
        out["position"] = 1.0 + count
        out["gap_leader"] = np.where(count, np.max(np.where(np.isfinite(ahead), ahead, 0), 0), 0)
        out["gap_ahead_trend"] = np.where(count > 0, ahead[0] + then[nearest, cars], np.nan)
        close = dirty_air(view)
        recent = np.arange(view.cross.shape[1])[None] > lap[:, None] - RECENT
        out["laps_in_dirty_air"] = (close * recent * np.isfinite(view.cross)).sum(1)

    @staticmethod
    def _expected(state: Tracked, compound: np.ndarray, age: np.ndarray) -> np.ndarray:
        """Seconds a lap that the tyre adds; the medium stands in for an unnamed set."""
        known = np.where(compound < 0, 1, compound)
        return state.mean[OFFSET][known] + state.mean[WEAR][known] * np.nan_to_num(age)

    def _pace(self, out: dict, view: View, state: Tracked, cars: np.ndarray,
              lap: np.ndarray) -> None:
        middle = (len(state.mean) - len(state.levels()))
        following = np.minimum(lap + 1, view.compound.shape[1] - 1)
        tyre, age = view.compound[cars, following], view.age[cars, following]
        known = np.where(tyre < 0, 1, tyre)
        out["level"] = state.levels() - np.median(state.levels())
        out["spell"] = state.mean[middle:]
        first = middle - len(cars)
        out["level_sd"] = np.sqrt(np.diag(state.cov)[first:middle])
        out["wear_rate"] = state.mean[WEAR][known]
        out["tyre_now"] = self._expected(state, tyre, age)
        out["tyre_in_5"] = self._expected(state, tyre, age + 5)
        out["tyre_in_10"] = self._expected(state, tyre, age + 10)
        # How the car's laps compare with what the tracker makes of them, and their slope.
        laps = np.arange(view.cross.shape[1])
        level = state.mean[0] + state.mean[1] * (laps[None] - state.lap)
        rest = np.where(view.clean, view.lap_time, np.nan) - level - state.levels()[:, None] \
            - self._expected(state, view.compound, view.age)
        last, recent, slope = (np.full(len(cars), np.nan) for _ in range(3))
        for car in cars:
            ok = np.flatnonzero(np.isfinite(rest[car]) & (laps > lap[car] - 2 * RECENT))
            if len(ok):
                last[car] = rest[car, ok[-1]]
                recent[car] = np.median(rest[car, ok[-RECENT:]])
            if len(ok) >= RECENT:
                slope[car] = np.polyfit(ok, rest[car, ok], 1)[0]
        out["last_vs_expected"], out["recent_vs_expected"], out["slowing"] = last, recent, slope

    def _plan(self, out: dict, view: View, state: Tracked, plan: Plan, cars: np.ndarray,
              lap: np.ndarray) -> None:
        """What the tyre plan and the learned stopping habit expect of every car."""
        grid = self.racing.grid(self.weekend, view, cars, plan)
        laps = self.race.meta.laps
        status = np.full(len(cars), min(view.status, SC))
        late = 1 - self.racing.pit_loss.before_line(self.weekend)
        recent = grid.before == lap
        lost = grid.lost
        pressed, answered = pressure(grid.cross[None], recent[None], lost[None])
        out["undercut_threat"], out["rival_answered"] = pressed[0], answered[0]
        legal = (grid.used & (grid.used - 1)) != 0
        slick = grid.compound < DRY
        compound = np.minimum(grid.compound, DRY - 1)
        survive = np.ones(len(cars))
        planned = np.full(len(cars), np.nan)
        for ahead in range(1, STOP_HORIZONS[-1] + 1):
            now = lap + ahead
            racing = (now <= laps) & slick
            where = plan.state(now, status if ahead == 1 else np.zeros_like(status), grid.used,
                               grid.stops, compound, np.nan_to_num(grid.age) + ahead - 1)
            stay, pit = plan.stay[where], plan.pit[where].min(-1)
            gain = np.where(racing, stay - pit, -np.inf)
            if ahead == 1:
                out["pit_gain"] = np.clip(np.where(racing, gain, np.nan), -40, 40)
            planned = np.where(np.isnan(planned) & (gain > 0), ahead, planned)
            possible = racing & (now < laps) & (pit < FORBIDDEN / 2) & ~(recent & (ahead == 1))
            chance = expit(stop_features(
                np.where(racing, gain, 0.0), np.nan_to_num(grid.age) + ahead, laps - now,
                status if ahead == 1 else np.zeros_like(status), legal,
                pressed[0] & (ahead <= 3), answered[0] & (ahead == 1))
                @ self.racing.stops.choice.weights)
            survive = survive * (1 - np.where(possible, chance, 0.0))
            if ahead in STOP_HORIZONS:
                out[f"stop_{ahead}"] = 1 - survive
        out["planned_in"] = np.where(np.isnan(planned), STOP_HORIZONS[-1] + 5, planned)
        self._rejoin(out, view, cars, lap, late)

    def _rejoin(self, out: dict, view: View, cars: np.ndarray, lap: np.ndarray,
                late: float) -> None:
        """Where the car would come back if it stopped now."""
        loss = self._loss[min(view.status, SC)]
        with np.errstate(invalid="ignore"):
            apart = _apart(view, cars, lap) - loss
            apart[cars, cars] = np.nan
            running = view.running[:, None]
            front = np.where((apart < 0) & running, -apart, FAR)
            back = np.where((apart > 0) & running, apart, FAR)
            passed = (apart < 0) & (apart > -loss) & running
        out["rejoin_gap_ahead"] = np.minimum(front.min(0), FAR)
        out["rejoin_gap_behind"] = np.minimum(back.min(0), FAR)
        out["places_lost"] = passed.sum(0)

    @staticmethod
    def _penalties(out: dict, view: View) -> None:
        """Penalties given and not yet served; time penalties are added at the next stop."""
        out["penalty_seconds"], out["penalty_stop"] = penalties_open(view)

    @staticmethod
    def _speeds(out: dict, view: View, cars: np.ndarray) -> None:
        """Trap speeds and sector times of recent clean laps against the field."""
        clean = view.clean.copy()
        for name, table, count in (("speed_1", view.speeds[0], 99), ("speed_2", view.speeds[1], 99),
                                   ("speed_trap", view.speeds[2], 99),
                                   ("sector_1", view.sectors[0], RECENT),
                                   ("sector_2", view.sectors[1], RECENT),
                                   ("sector_3", view.sectors[2], RECENT)):
            recent = np.arange(clean.shape[1])[None] > view.done[:, None] - count
            values = np.where(clean & recent, table, np.nan)
            each = _median(values, 1)
            out[name] = each - _median(each[None], 1)[0]

    def _race(self, view: View, state: Tracked, following: np.ndarray) -> np.ndarray:
        meta, racing, weekend = self.race.meta, self.racing, self.weekend
        lap = int(view.done.max())
        cars = np.arange(len(view.done))
        running = view.running
        stops = (view.changed & (np.arange(view.changed.shape[1])[None] <= following[:, None])
                 ).sum(1)[running]
        age = view.age[cars, following][running]
        leader = view.lap_status[np.argmax(view.done), 1:lap + 1]
        neutral = np.flatnonzero(leader != GREEN)
        out: dict[str, float] = {
            "lap": lap, "laps_left": meta.laps - lap, "share_done": lap / meta.laps,
            "status_vsc": view.status == VSC, "status_sc": view.status == SC,
            "laps_since_neutral": lap - neutral[-1] - 1 if len(neutral) else 99,
            "neutral_laps": len(neutral), "wet": view.wet,
            "share_stopped": np.mean(stops > 0) if len(stops) else np.nan,
            "mean_stops": np.mean(stops) if len(stops) else np.nan,
            "mean_age": _median(age[None], 1)[0] if len(age) else np.nan,
            "field_change": self._field_change(view, lap), "running": running.sum(),
            "trend": state.mean[1], "base_level": state.mean[0],
            "wear_soft": state.mean[WEAR][0], "wear_medium": state.mean[WEAR][1],
            "wear_hard": state.mean[WEAR][2], "offset_soft": state.mean[OFFSET][0],
            "offset_hard": state.mean[OFFSET][2],
            "pit_loss": self._loss[GREEN], "pit_loss_sc": self._loss[SC],
        }
        shift, spread = racing.passing.expected(weekend)
        chain = racing.neutral.chain(weekend)
        out |= {"passing": shift, "passing_sd": spread,
                "hold": float(np.median(racing.passing.holds)),
                "vsc_rate": chain[GREEN, VSC], "sc_rate": chain[GREEN, SC]}
        out |= self.circuit_before | view.weather
        out |= {"hardness": weekend.hardness, "tyre_step": weekend.tyre_step}
        return np.array([float(out[name]) for name in race_names()])

    @staticmethod
    def _field_change(view: View, lap: int) -> float:
        """How much the same cars' clean laps changed over the last laps, seconds."""
        times = np.where(view.clean, view.lap_time, np.nan)
        now = _median(times[:, max(1, lap - RECENT + 1):lap + 1], 1)
        then = _median(times[:, max(1, lap - 2 * RECENT + 1):max(2, lap - RECENT + 1)], 1)
        return float(_median((now - then)[None], 1)[0])


def _median(values: np.ndarray, axis: int) -> np.ndarray:
    """Median of the finite values, nan when there are none, without warnings."""
    if values.shape[axis] == 0:
        return np.full(np.delete(values.shape, axis), np.nan)
    order = np.sort(values, axis=axis)  # nan sorts last
    count = np.isfinite(values).sum(axis)
    order = np.moveaxis(order, axis, -1)
    low, high = np.maximum((count - 1) // 2, 0), np.maximum(count // 2, 0)
    high = np.minimum(high, order.shape[-1] - 1)
    rows = np.indices(count.shape)
    result = (order[(*rows, low)] + order[(*rows, high)]) / 2
    return np.where(count > 0, result, np.nan)
