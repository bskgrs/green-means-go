"""From a live view to a pit call with its alternative, uncertainty and reason."""

from dataclasses import asdict, dataclass, field

import numpy as np

from pitwall.data.pits import penalty_open
from pitwall.data.race import DRY, GREEN, RED, SC, VSC, View
from pitwall.data.store import Weekend
from pitwall.decide.orders import NO_STOP, Comparison, Option, choose
from pitwall.sim.engine import Racing

PIT_NOW, STAY_OUT, NO_CALL = "PIT NOW", "STAY OUT", "NO CALL"
CLOSE_CALL = 1.0  # seconds: laps this close to the best one belong to the pit window


@dataclass
class Call:
    action: str
    reason: str
    lap: int  # the lap about to be run; PIT NOW means at the end of it
    compound: str | None = None
    planned_lap: int | None = None  # None: no further stop planned
    window: tuple[int, int] | None = None
    alternative: str | None = None
    # Expected advantage over the alternative (positive is good for the call): race time,
    # places gained, and both together with a
    # place valued at the usual gap between finishers. The call maximises the last one.
    gain_seconds: float | None = None
    gain_places: float | None = None
    gain_total: float | None = None
    spread: float | None = None  # standard deviation of `gain_total` between possible races
    conditions: list[str] = field(default_factory=list)

    def as_dict(self) -> dict:
        return asdict(self)


class Strategist:
    """Makes calls with whatever `racing` has learned so far.

    `alarms` names forecasts whose intervals missed too often in recent races.
    """

    def __init__(self, racing: Racing, alarms: list[str] | None = None) -> None:
        self.racing, self.alarms = racing, alarms or []

    def decide(self, weekend: Weekend, view: View, row: int) -> Call:
        lap = int(view.done[row]) + 1
        blocked = self._blocked(weekend, view, row, lap)
        if blocked:
            return Call(NO_CALL, blocked, lap)
        state = self.racing.effects.track(weekend, view)
        cars = np.flatnonzero(view.running)
        car = int(np.searchsorted(cars, row))
        tyres = self.racing.tyre_world(weekend, state)
        plan = self.racing.plan(weekend, state, view)
        grid = self.racing.grid(weekend, view, cars, plan)
        seed = weekend.race.meta.session_key * 1000 + lap
        rng = np.random.default_rng(seed)
        found = choose(tyres, plan, grid, car,
                       lambda n: self.racing.world(weekend, state, cars, n, rng),
                       self.racing.place_value(), view.pit_open, seed)
        if found is None:
            return Call(NO_CALL, "No plan satisfies the tyre rules from here.", lap)
        first, final = found
        return self._call(weekend, view, row, lap, first, final, tyres, int(grid.compound[car]))

    @staticmethod
    def _blocked(weekend: Weekend, view: View, row: int, lap: int) -> str | None:
        if view.finished or lap > weekend.race.meta.laps:
            return "The race is over."
        if view.status == RED:
            return "Red flag: tyres can be changed for free; the restart order is not modelled."
        if view.wet:
            return "Wet or drying track: crossover between tyre types is not modelled."
        if view.compound[row, lap] >= DRY:
            return "The car is on wet-weather tyres: the crossover to slicks is not modelled."
        if not view.running[row]:
            return "The car is not running."
        if lap >= weekend.race.meta.laps:
            return "Last lap."
        return None

    def _call(self, weekend: Weekend, view: View, row: int, lap: int, first: Comparison,
              final: Comparison, tyres, tyre: int) -> Call:
        """`tyre` is the set the car is on, guessed while the feed has not named it."""
        names = weekend.season.dry
        chosen = final.options[final.best]
        now = chosen.lap == lap
        # The alternative is the best plan that asks for something else on this very lap. Other
        # ways to wait are covered by the window.
        rivals = [i for i, o in enumerate(final.options)
                  if (o.lap == lap) != now or (now and o.compound != chosen.compound)]
        call = Call(PIT_NOW if now else STAY_OUT, "", lap)
        call.compound = names[chosen.compound] if chosen.lap != NO_STOP else None
        call.planned_lap = chosen.lap or None
        call.window = _window(first, final, chosen)
        if rivals:
            other = min(rivals, key=lambda i: final.mean(final.cost[i]))
            total = final.cost[other] - final.cost[final.best]
            call.alternative = _describe(final.options[other], lap, names)
            call.gain_seconds = float(final.mean(final.seconds[other] - final.seconds[final.best]))
            call.gain_places = float(final.mean(final.place[other] - final.place[final.best]))
            call.gain_total = float(final.mean(total))
            call.spread = float(np.sqrt(final.mean((total - call.gain_total) ** 2)))
        call.reason = _reason(view, row, lap, chosen, call, tyres, tyre)
        if view.compound[row, lap] < 0:
            call.conditions.append(
                f"Assumes the car is on {names[tyre]}: the feed has not named the set yet. The "
                "tyre rules are counted on that assumption.")
        if not view.pit_open:
            call.conditions.append("Pit lane reported closed; valid once it opens.")
        if penalty_open(view, row):
            call.conditions.append("A penalty may have to be served at the next stop.")
        if call.compound:
            call.conditions.append("Assumes the chosen tyre set is available.")
        if self.alarms:
            call.conditions.append("Forecast drift alarm, ranges widened: "
                                   + ", ".join(self.alarms) + ".")
        return call


def _window(first: Comparison, final: Comparison, chosen: Option) -> tuple[int, int] | None:
    """Laps around the chosen one that cost about the same."""
    if chosen.lap == NO_STOP:
        return None
    costs: dict[int, float] = {}
    for result in (first, final):  # the second round is more precise and overrides the first
        mean = result.mean(result.cost)
        laps = {o.lap for o in result.options if o.lap != NO_STOP}
        costs |= {lap: min(c for o, c in zip(result.options, mean, strict=True) if o.lap == lap)
                  - mean.min() for lap in laps}
    start = end = chosen.lap
    while costs.get(start - 1, np.inf) < CLOSE_CALL:
        start -= 1
    while costs.get(end + 1, np.inf) < CLOSE_CALL:
        end += 1
    return start, end


def _describe(option: Option, lap: int, names: tuple[str, ...]) -> str:
    if option.lap == NO_STOP:
        return "run to the flag"
    when = "now" if option.lap == lap else f"on lap {option.lap}"
    return f"stop {when} for {names[option.compound]}"


def _reason(view: View, row: int, lap: int, chosen: Option, call: Call, tyres,
            tyre: int) -> str:
    age = int(np.nan_to_num(view.age[row, lap])) - 1  # laps completed on the set
    wear = tyres.wear[tyre]
    loss = tyres.pit_loss[min(view.status, SC)]
    if chosen.lap == NO_STOP:
        return (f"Tyres lose about {wear:.2f} s per lap; a stop costs {loss:.0f} s and there "
                f"are too few laps left to win it back.")
    if chosen.lap == lap:
        if view.status in (VSC, SC):
            return f"Neutralised track: a stop costs about {loss:.0f} s instead of " \
                   f"{tyres.pit_loss[GREEN]:.0f} s."
        limit = tyres.rules.max_stint
        if limit is not None and age + 1 >= limit:
            return f"Tyre set reaches the {limit}-lap limit."
        behind = view.cross[:, lap - 1] - view.cross[row, lap - 1]
        near = behind[(behind > 0) & (behind < 2.5)]
        press = " and a car close behind could undercut" if len(near) else ""
        return f"Tyres are {age} laps old and lose about {wear:.2f} s per lap{press}."
    worth = "" if call.gain_total is None else \
        f", worth {call.gain_total:.1f} s over stopping now with places counted in seconds"
    return (f"Tyres are {age} laps old and lose about {wear:.2f} s per lap; the stop fits best "
            f"around lap {chosen.lap}{worth}.")
