"""What is lost when one ingredient is taken out. Run on the selection year only."""

from dataclasses import replace

import numpy as np

from pitwall.data.store import Store, Weekend
from pitwall.exam import known
from pitwall.exam.record import Record
from pitwall.exam.run import records
from pitwall.exam.score import interval
from pitwall.exam.select import losses
from pitwall.exam.walk import Walk
from pitwall.forecast import AHEAD, PASSED, ROWS, WHO_STOPPED, register
from pitwall.models.simulator import Simulator
from pitwall.models.stack import MEMBERS, READER, Stack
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


def stack_without(made: list[Record], year: int) -> list[dict]:
    """Who is ahead in `year` when the stacked forecast never saw one kind of input."""
    asked = [r for r in made if r.year == year]
    table, whole = [], None
    for title, hidden in (("nothing", ()), ("variables", (ROWS,)), ("live places", (PASSED,)),
                          ("pair network", (READER,)), ("other forecasts", MEMBERS)):
        stack, loss = Stack(), []
        for record in made:
            described = {name: values * np.nan if name in hidden else values
                         for name, values in record.described.items()}
            said = {name: {AHEAD: record.forecasts["pair"][name][AHEAD]
                           * (np.nan if name in hidden else 1)} for name in (READER, *MEMBERS)}
            truth = record.answers["pair"][AHEAD]
            if record in asked:
                with np.errstate(invalid="ignore"):
                    loss.append(np.nanmean((stack.ahead(described, said) - truth) ** 2, axis=0))
            stack.learn(described, said, truth, record.answers["pair"][WHO_STOPPED])
        each = np.array(loss)
        whole = each if whole is None else whole
        worse = (each - whole).mean(1)
        table.append({"removed": title, "brier": [round(float(x), 5) for x in each.mean(0)],
                      "worse": round(float(worse.mean()), 5),
                      "interval": [round(x, 5) for x in interval(worse)]})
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
    out = ["Who is ahead (Brier) when the stacked forecast never sees one kind of input:", "",
           "| removed | +5 | +10 | +15 | mean loss against all inputs [95 %] |",
           "|---|---|---|---|---|"]
    out += [f"| {row['removed']} | " + " | ".join(f"{x:.4f}" for x in row["brier"])
            + f" | {row['worse']:+.5f} [{row['interval'][0]:+.5f}, {row['interval'][1]:+.5f}] |"
            for row in result["stack"]]
    out += ["", "Who is ahead (Brier) when the simulation lacks one ingredient:", "",
            "| model | +5 | +10 | +15 |", "|---|---|---|---|"]
    out += [f"| {row['model']} | " + " | ".join(f"{x:.3f}" for x in row["brier"]) + " |"
            for row in result["simulation"]]
    costs = "; ".join(f"{name} {value:.1f} s" for name, value in result["calls"].items())
    return [*out, "", f"Cost above hindsight of calls in random invented races: {costs}."]


def call_lines(without: dict, duel: dict) -> list[str]:
    """What calls cost when one part of the forecast is closed: `without.run` and `duel.run`."""
    def row(*cells: object) -> str:
        return "| " + " | ".join(str(c) for c in cells) + " |"

    def worse(part: dict) -> str:
        low, high = part["worse_by"]
        return f"[{low:+.3f}, {high:+.3f}] " + (
            "**needed**" if low > 0 else "**harmful**" if high < 0 else "not shown")

    out = [f"{without['races']} invented races; the engine believes a noisy version of the truth, "
           "a second simulator drives and searches all plans. Everything on: "
           f"{without['full']:.3f} s above the best race known afterwards.", "",
           row("closed", "loss, s", "worse by, s [95 %]", "races worse / better",
               "races with another call"), "|---" * 5 + "|"]
    out += [row(p["off"], f"{p['loss']:.3f}", worse(p), f"{p['worse']} / {p['better']}",
                p["races_parting"]) for p in without["parts"]]
    out += ["", f"{duel['races']} small races of each kind against rivals that stop on a fixed lap "
            "or answer a stop; every legal plan is driven to find the best:", "",
            row("rivals", "engine", "loss, s", "worse by, s [95 %]", "races worse / better",
                "races with another call"), "|---" * 6 + "|"]
    return out + [row(p["rivals"], p["engine"], f"{p['loss']:.3f}",
                      "-" if p["engine"] == "full" else worse(p), f"{p['worse']} / {p['better']}",
                      p["races_parting"]) for p in duel["table"]]
