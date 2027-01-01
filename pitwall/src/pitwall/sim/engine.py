"""Everything learned about racing in one place, and how a live view becomes a simulation."""

import numpy as np

from pitwall.data.race import DECISION_DELAY, DRY, SC, View
from pitwall.data.store import Weekend
from pitwall.models.effects import RaceEffects
from pitwall.models.tracker import DIRTY, OFFSET, SHARED, TREND, WEAR, Tracked
from pitwall.sim.parts import (
    Neutral,
    Passing,
    PitLoss,
    Stops,
    lane_status,
    pressure,
    stop_features,
)
from pitwall.sim.plan import Plan, TyreWorld, solve
from pitwall.sim.race import Grid, World

REPLAN_EVERY = 5  # laps between tyre plans when learning how teams stop


class Racing:
    """Learned parts of a race; adapts after every race and is refitted every season."""

    def __init__(self) -> None:
        self.effects = RaceEffects()
        self._forget()

    def _forget(self) -> None:
        self.pit_loss, self.neutral = PitLoss(), Neutral()
        self.passing, self.stops = Passing(), Stops()
        self.finish_gaps = [3.0]  # seconds between neighbours at the flag, per race

    def fit(self, weekends: list[Weekend]) -> None:
        self._forget()
        self.effects.fit(weekends, self._learn_before, self._learn_after)
        self._refit()

    def update(self, weekend: Weekend) -> None:
        self._learn_before(weekend)
        self.effects.update(weekend)
        self._learn_after(weekend)
        self._refit()

    def _learn_before(self, weekend: Weekend) -> None:
        """How teams stopped, seen with the tyre effects known before the race."""
        self.stops.add(*self._stop_examples(weekend))
        self.pit_loss.add(weekend)

    def _learn_after(self, weekend: Weekend) -> None:
        """The simulation needs the pace both cars really had, so passing uses the whole race."""
        full = weekend.race.full
        self.neutral.add(weekend)
        self.passing.add(weekend, self.effects.track(weekend, full))
        flag = np.sort(full.cross[:, full.done.max()])
        if np.isfinite(flag).sum() > 5:
            self.finish_gaps.append(float(np.nanmedian(np.diff(flag))))

    def place_value(self) -> float:
        """What one position is worth in seconds: the usual gap between finishers."""
        return float(np.median(self.finish_gaps))

    def _refit(self) -> None:
        self.pit_loss.refit()
        self.passing.refit()
        self.stops.refit()

    def tyre_world(self, weekend: Weekend, state: Tracked) -> TyreWorld:
        slicks = slice(0, DRY)
        return TyreWorld(state.mean[OFFSET][slicks], state.mean[WEAR][slicks],
                         self.pit_loss.predict(weekend)[0], self.neutral.chain(weekend),
                         weekend.race.meta.laps, weekend.rules)

    def plan(self, weekend: Weekend, state: Tracked, view: View) -> Plan:
        oldest = np.nanmax(np.where(np.isfinite(view.age), view.age, 0)[:, 1:state.lap + 2])
        return solve(self.tyre_world(weekend, state), max(1, state.lap - 3), int(oldest))

    def grid(self, weekend: Weekend, view: View, cars: np.ndarray, plan: Plan) -> Grid:
        """State of the given cars after their latest completed lap."""
        done = view.done[cars]
        following = np.minimum(done + 1, view.compound.shape[1] - 1)
        laps = np.arange(view.compound.shape[1])
        stops = np.where(view.changed[cars] & (laps <= following[:, None]), laps, 0)
        used = np.zeros(len(cars), dtype=int)
        for i, row in enumerate(cars):
            tyres = view.compound[row, 1:following[i] + 1]
            for tyre in np.unique(tyres[(tyres >= 0) & (tyres < DRY)]):
                used[i] |= 1 << int(tyre)
            if (tyres >= DRY).any():
                used[i] = 2 ** DRY - 1  # wet-weather tyres lift the two-compound rule
        made = (stops > 0).sum(1)
        compound, age = view.compound[cars, following], view.age[cars, following] - 1
        status = min(view.status, SC)
        # A tyre the feed has not named yet: the medium at the start, later the plan's choice.
        fresh = plan.state(done, status, used, made, 1, 0)
        guess = np.where(made > 0, plan.pit[fresh].argmin(-1), 1)
        compound = np.where(compound < 0, guess, compound)
        used |= np.where(compound < DRY, 1 << np.minimum(compound, DRY - 1), 0)
        # A car that has just stopped still loses the rest of the stop on its next lap.
        lost = self._just_lost(weekend, view, cars, done)
        owed = lost * (1 - self.pit_loss.before_line(weekend))
        return Grid(done, view.cross[cars, done] + owed,
                    np.where(stops.any(1), stops.max(1) - 1, -99), compound, age, used, made,
                    status, lost)

    def _just_lost(self, weekend: Weekend, view: View, cars: np.ndarray,
                   laps: np.ndarray) -> np.ndarray:
        """Expected loss of the visit at the end of each car's given lap; 0 without one."""
        loss, _ = self.pit_loss.predict(weekend)
        return np.array([loss[lane_status(view, row, lap)] if view.inlap[row, lap] else 0.0
                         for row, lap in zip(cars, laps, strict=True)])

    def world(self, weekend: Weekend, state: Tracked, cars: np.ndarray, worlds: int,
              rng: np.random.Generator) -> World:
        """Sample what is not known: pace, wear, pit loss and the rest."""
        mean, cov = state.mean, state.cov
        root = np.linalg.cholesky(cov + 1e-9 * np.eye(len(mean)))
        drawn = mean + rng.standard_normal((worlds, len(mean))) @ root.T
        middle = (SHARED + len(mean)) // 2
        loss, spread = self.pit_loss.predict(weekend)
        shift = rng.standard_normal((worlds, 1)) * spread
        noise = state.noise
        step = np.sqrt(noise.lap ** 2 + noise.car_step ** 2) * state.scale
        slicks = slice(0, DRY)
        return World(
            base=drawn[:, 0], trend=drawn[:, TREND], level=drawn[:, SHARED:middle][:, cars],
            spell=drawn[:, middle:][:, cars], offset=drawn[:, OFFSET][:, slicks],
            wear=drawn[:, WEAR][:, slicks], dirty=drawn[:, DIRTY],
            pit_loss=np.maximum(loss + shift * loss / loss[0], 2.0), fade=noise.fade, noise=step,
            chain=self.neutral.chain(weekend), multipliers=self.neutral.multipliers(),
            passing=self.passing.sample(weekend, worlds, rng),
            hold=float(np.median(self.passing.holds)),
            stop_weights=self.stops.choice.weights, temperature=self.stops.choice.temperature,
            pit_scatter=self.pit_loss.scatter, laps=weekend.race.meta.laps,
            before_line=self.pit_loss.before_line(weekend))

    def _stop_examples(self, weekend: Weekend) -> tuple[np.ndarray, np.ndarray]:
        """What every car faced at the start of each lap, and whether it stopped."""
        race, full = weekend.race, weekend.race.full
        xs, ys = [], []
        plan = None
        later = 1 - self.pit_loss.before_line(weekend)
        for lap in range(3, min(full.done.max(), race.meta.laps - 1)):
            crossed = np.flatnonzero(np.isfinite(full.cross[:, lap - 1]))
            if len(crossed) < 4:
                continue
            leader = full.cross[crossed, lap - 1].min()
            view = race.at(leader + DECISION_DELAY)
            if view.wet or view.status > SC:
                plan = None
                continue
            if plan is None or lap % REPLAN_EVERY == 0:
                plan = self.plan(weekend, self.effects.track(weekend, view), view)
            compound = full.compound[crossed, lap]
            slick = (compound >= 0) & (compound < DRY)
            crossed, compound = crossed[slick], compound[slick]
            if not len(crossed):
                continue
            state = self._history(full, crossed, lap)
            status = np.array([full.status_at(t + DECISION_DELAY)
                               for t in full.cross[crossed, lap - 1]])
            where = plan.state(lap, np.minimum(status, SC), *state, compound,
                               full.age[crossed, lap] - 1)
            gain = plan.stay[where] - plan.pit[where].min(-1)
            lost = self._just_lost(weekend, full, crossed, np.full(len(crossed), lap - 1))
            pressed, answered = pressure((full.cross[crossed, lap - 1] + later * lost)[None],
                                         full.changed[None, crossed, lap], lost[None])
            legal = state[0] & (state[0] - 1) != 0
            xs.append(stop_features(gain, full.age[crossed, lap],
                                    np.full(len(crossed), race.meta.laps - lap), status, legal,
                                    pressed[0], answered[0]))
            ys.append(full.inlap[crossed, lap] & full.changed[crossed, lap + 1])
        if not xs:
            return np.empty((0, len(self.stops.choice.weights))), np.empty(0)
        return np.concatenate(xs), np.concatenate(ys).astype(float)

    @staticmethod
    def _history(full: View, cars: np.ndarray, lap: int) -> tuple[np.ndarray, np.ndarray]:
        used = np.zeros(len(cars), dtype=int)
        for tyre in range(DRY):
            used |= (full.compound[cars, 1:lap + 1] == tyre).any(1).astype(int) << tyre
        used[(full.compound[cars, 1:lap + 1] >= DRY).any(1)] = 2 ** DRY - 1
        return used, full.changed[cars, 2:lap + 1].sum(1)

