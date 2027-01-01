"""What is lost when one ingredient is taken out. Run on the selection year only."""

from dataclasses import replace

import numpy as np

from pitwall.data.store import Store, Weekend
from pitwall.exam import known
from pitwall.exam.record import Record, mix
from pitwall.exam.run import records
from pitwall.exam.select import NETWORK, RIVALS, STRUCTURE, Chosen, losses
from pitwall.exam.walk import Walk
from pitwall.forecast import AHEAD, HORIZONS, register
from pitwall.models.simulator import Simulator
from pitwall.sim.engine import Racing
from pitwall.sim.parts import Neutral
from pitwall.sim.race import World


class _Changed(Racing):
    """The usual engine with one ingredient of the simulated world replaced."""

    def world(self, *args, **kwargs) -> World:
        return self.change(super().world(*args, **kwargs))


class _NoRivalStops(_Changed):
    def change(self, world: World) -> World:
        never = np.zeros_like(world.stop_weights)
        never[0] = -1e6
        return replace(world, stop_weights=never)


class _Calm(Neutral):
    def chain(self, weekend: Weekend) -> np.ndarray:
        chain = super().chain(weekend)
        chain[0] = [1.0, 0.0, 0.0]
        return chain


class _NoSafetyCar(Racing):
    """Neither the tyre plan nor the simulation expects a safety car that is not out yet."""

    def _forget(self) -> None:
        super()._forget()
        self.neutral = _Calm()


class _NoTraffic(_Changed):
    def change(self, world: World) -> World:
        return replace(world, traffic=False, dirty=np.zeros_like(world.dirty))


@register
class NoRivalStops(Simulator):
    name, engine = "simulator with only compulsory rival stops", _NoRivalStops

    def __init__(self) -> None:
        super().__init__()
        self.racing = self.engine()


@register
class NoSafetyCar(NoRivalStops):
    name, engine = "simulator without future safety cars", _NoSafetyCar


@register
class NoTraffic(NoRivalStops):
    name, engine = "simulator without traffic on green laps", _NoTraffic


def mixture_without(made: list[Record], chosen: Chosen, year: int) -> list[dict]:
    """The chosen mixture with groups of members removed."""
    members, asked = chosen.candidate.members, [r for r in made if r.year == year]
    simple = (*RIVALS["car"], *RIVALS["pair"])
    table = []
    for title, gone in (("nothing", ()), ("network", NETWORK), ("structure", STRUCTURE),
                        ("simple rivals", simple)):
        kept = [m for m in members if m not in gone]
        if not kept:
            continue
        list(mix(made, chosen.candidate.settings, "mix", kept))
        table.append({"removed": title} | {
            t: [round(float(x), 4) for x in v] for t, v in losses(asked, "mix").items()})
    return table


def simulation_without(store: Store, years: list[int], workers: int) -> list[dict]:
    names = [Simulator.name, NoRivalStops.name, NoSafetyCar.name, NoTraffic.name]
    made = [r for r in records(Walk(store, names, workers), years) if r.year == years[-1]]
    return [{"model": n, "brier": [round(float(x), 4) for x in losses(made, n)[AHEAD]]}
            for n in names]


def calls_without_traffic(races: int, seed: int) -> dict[str, float]:
    """D's random races when the engine is not told about the other cars."""
    costs: dict[str, list[float]] = {"all cars known": [], "own car only": []}
    rng = np.random.default_rng(seed)
    for _ in range(races):
        case = known.random_case(rng)
        events = known.draw_events(case, rng)
        best = known.Arena(case, events).search()[0]
        costs["all cars known"].append(known.drive(case, events, known.engine_policy) - best)
        costs["own car only"].append(known.drive(
            case, events, lambda now, lap: known.engine_policy(known.alone(now), lap)) - best)
    return {name: round(float(np.mean(v)), 2) for name, v in costs.items()}


def lines(result: dict) -> list[str]:
    """Markdown for the report."""
    heads = [f"{t} +{h}" for t in HORIZONS for h in HORIZONS[t]]
    out = ["Loss of the mixture (CRPS in seconds; Brier for `ahead`) with members removed:", "",
           "| removed | " + " | ".join(heads) + " |", "|---|" + "---|" * len(heads)]
    out += [f"| {row['removed']} | " + " | ".join(f"{x:.3f}" for t in HORIZONS for x in row[t])
            + " |" for row in result["mixture"]]
    out += ["", "Who is ahead (Brier) when the simulation lacks one ingredient:", "",
            "| model | +5 | +10 | +15 |", "|---|---|---|---|"]
    out += [f"| {row['model']} | " + " | ".join(f"{x:.3f}" for x in row["brier"]) + " |"
            for row in result["simulation"]]
    costs = "; ".join(f"{name} {value:.1f} s" for name, value in result["calls"].items())
    return [*out, "", f"Cost above hindsight of calls in random invented races: {costs}."]
