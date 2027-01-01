"""Which forecast becomes the engine's: candidates, the rule, and its result as a file."""

import json
from collections.abc import Iterator
from dataclasses import asdict, dataclass, replace
from pathlib import Path

import numpy as np

from pitwall.exam.record import Record, mix
from pitwall.forecast import AHEAD, GAP, HORIZONS, KINDS, PACE, Forecast, crps, require_finite
from pitwall.models.mixture import Mixture, Settings
from pitwall.models.stack import READER

RIVALS = {"car": ("last_lap", "mean_of_5", "smoothed"), "pair": ("same_order", "tyre_logistic")}
RAW = "last_lap_driven"  # shown in the report as a rival, never part of a mixture
VARIABLES = "variables"  # no forecast: the inputs of a stacked one
STRUCTURE = ("hierarchical", "simulator")
NETWORK = ("sequence",)
MODELS = (*RIVALS["car"], *RIVALS["pair"], *STRUCTURE, *NETWORK)
# Settled on past races, one family of models per target (docs/LOG.md). Who is ahead: `Stack`.
PLAIN = {GAP: ("simulator", "sequence"), PACE: ("hierarchical", "sequence")}
TIE = 0.005  # candidates this close (relative loss) are equal: the simpler one wins


@dataclass(frozen=True)
class Candidate:
    """A mixture of `members`; a single member per kind is that model alone."""

    name: str
    members: tuple[str, ...]
    settings: Settings


def candidates() -> list[Candidate]:
    """Simplest first."""
    equal, simple = Settings(equal=True), (*RIVALS["car"], *RIVALS["pair"])
    found = [Candidate("structure only", STRUCTURE, equal),
             Candidate("network only", NETWORK, equal),
             Candidate("equal, no network", (*simple, *STRUCTURE), equal),
             Candidate("equal, all", MODELS, equal)]
    for members, label in (((*simple, *STRUCTURE), "no network"), (MODELS, "all")):
        for restart in (1.0, 0.3):
            for rate in (1.0, 2.0, 4.0):
                found.append(Candidate(f"adaptive {label}, rate {rate:g}, keep {restart:g}",
                                       members, Settings(rate=rate, restart=restart)))
    return found


@dataclass(frozen=True)
class Chosen:
    candidate: Candidate
    fallback: dict[str, str]  # target -> simple rival used instead

    def save(self, path: Path, table: list[dict]) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps({"candidate": asdict(self.candidate),
                                    "fallback": self.fallback, "table": table}, indent=1) + "\n")

    @classmethod
    def load(cls, path: Path) -> "Chosen":
        raw = json.loads(path.read_text())
        one = raw["candidate"]
        if "stacked" not in one["settings"]:
            raise ValueError(f"{path} was chosen for an earlier engine. Run `pitwall select`.")
        return cls(Candidate(one["name"], tuple(one["members"]), Settings(**one["settings"])),
                   raw["fallback"])


def engine(records: Iterator[Record], chosen: Chosen, name: str = "engine",
           mixture: Mixture | None = None, learn: bool = True) -> Iterator[Record]:
    """Add the engine's forecast to every record, learning only from earlier races."""
    for record in mix(records, chosen.candidate.settings, name, list(chosen.candidate.members),
                      mixture, learn):
        for kind, models in record.forecasts.items():
            models[name] = with_fallback(models[name], chosen, kind, models)
        yield record


def combined(mixture: Mixture, chosen: Chosen, kind: str,
             said: dict[str, Forecast]) -> Forecast:
    """The engine's forecast from those of single models, without learning anything."""
    members = {name: said[name] for name in chosen.candidate.members if name in said}
    return with_fallback(mixture.combine(kind, members, said.get(VARIABLES)), chosen, kind, said)


def with_fallback(mixed: Forecast, chosen: Chosen, kind: str,
                  said: dict[str, Forecast]) -> Forecast:
    return {target: said[chosen.fallback[target]][target] if target in chosen.fallback
            else mixed[target] for target in KINDS[kind]}


def losses(records: list[Record], model: str) -> dict[str, np.ndarray]:
    """Mean over races of the race's mean loss, per target and horizon."""
    found = {target: [] for targets in KINDS.values() for target in targets}
    for record in records:
        for kind, targets in KINDS.items():
            if model in record.forecasts[kind]:
                require_finite(model, kind, record.forecasts[kind][model],
                               f"at {record.year} {record.circuit}")
            for target in targets if model in record.forecasts[kind] else ():
                truth, said = record.answers[kind][target], record.forecasts[kind][model][target]
                loss = (said - truth) ** 2 if target == AHEAD else crps(said, truth)
                known = np.isfinite(loss)
                with np.errstate(invalid="ignore"):
                    found[target].append(np.where(known, loss, 0).sum(0) / known.sum(0))
    return {t: np.nanmean(v, axis=0) if v else np.full(len(HORIZONS[t]), np.nan)
            for t, v in found.items()}


def recipe(rule: Chosen) -> Chosen:
    """The engine: the winner of each target. The mixture found by `select` keeps the rest."""
    found = rule.candidate
    if missing := {name for names in PLAIN.values() for name in names} - set(found.members):
        raise ValueError(f"The chosen mixture lacks {', '.join(sorted(missing))}.")
    settings = replace(found.settings, stacked=True, plain=PLAIN)
    return Chosen(Candidate(f"per target; rest {found.name}", (*found.members, READER), settings),
                  {t: m for t, m in rule.fallback.items() if t != AHEAD and t not in PLAIN})


def select(records: list[Record], year: int) -> tuple[Chosen, list[dict]]:
    """Apply the written rule to `year`; earlier years only teach the weights."""
    asked = [r for r in records if r.year == year]
    rivals = {m: losses(asked, m) for names in RIVALS.values() for m in names}
    bar = {t: np.nanmin([r[t] for r in rivals.values()], axis=0) for t in HORIZONS}
    table = []
    for candidate in candidates():
        list(mix(records, candidate.settings, "mix", list(candidate.members)))
        mine = losses(asked, "mix")
        ratio = {t: float((mine[t] / bar[t]).mean()) for t in HORIZONS}
        table.append({"name": candidate.name, "score": float(np.mean(list(ratio.values()))),
                      **ratio})
    best = min(row["score"] for row in table)
    place = next(i for i, row in enumerate(table) if row["score"] <= best + TIE)
    winner = candidates()[place]
    fallback = {}
    for target in HORIZONS:
        name, value = min(((m, float(r[target].mean())) for m, r in rivals.items()
                           if np.isfinite(r[target]).all()), key=lambda item: item[1])
        list(mix(records, winner.settings, "mix", list(winner.members)))
        if value <= losses(asked, "mix")[target].mean():
            fallback[target] = name
    return Chosen(winner, fallback), table
