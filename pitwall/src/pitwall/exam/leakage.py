"""Proof that nothing after the decision moment is used.

Raw rows that could not be known at the cutoff are deleted, or filled with nonsense; the
race is rebuilt, and features, forecasts and calls must come out bit for bit the same.
When a row becomes known is stated here again, on purpose not imported from `data.race`.
"""

import pickle
from collections.abc import Iterator
from dataclasses import dataclass, fields, replace

import numpy as np
import polars as pl

from pitwall.data.race import Race, View
from pitwall.data.store import Weekend
from pitwall.decide.call import Strategist
from pitwall.exam.questions import PAIR_EVERY, car_question, pair_question
from pitwall.exam.select import Chosen, combined
from pitwall.features import Describer
from pitwall.forecast import Forecast, Model
from pitwall.models.finish import Finish, Sheet, at_moment, describe
from pitwall.models.form import Form
from pitwall.models.mixture import Mixture
from pitwall.sim.engine import Racing

LAG = pl.duration(seconds=3)
NONSENSE = ("RED", "SAFETY CAR DEPLOYED", "PIT ENTRY CLOSED", "CHEQUERED", "Track")
SHARES = (0.2, 0.45, 0.7)  # of the race distance: moments that are checked
FIELDS = ("start", "lap_time", "cross", "done", "inlap", "outlap", "lane", "compound", "age",
          "changed", "fitted_age", "lap_status", "gap_ahead", "clean", "running", "status",
          "status_changes", "pit_open", "finished", "raining", "wet", "sectors", "speeds",
          "led_through", "place")


def cut(tables: dict[str, pl.DataFrame], session: int, now, rng: np.random.Generator | None,
        ) -> dict[str, pl.DataFrame]:
    """Tables without (rng None) or with garbled information newer than `now`."""
    result = {}
    ends = _lap_ends(tables["laps"].filter(pl.col("session_key") == session))
    for name, table in tables.items():
        mine = table.filter(pl.col("session_key") == session)
        rest = table.filter(pl.col("session_key") != session)
        if name == "laps":
            mine = _cut_laps(mine, now, rng)
        elif name == "stints":
            mine = _cut_stints(mine, tables["pit"].filter(pl.col("session_key") == session),
                               ends, now, rng)
        elif "date" in mine.columns:
            late = pl.col("date").is_null() | (pl.col("date") + LAG > now)
            mine = mine.filter(~late) if rng is None else pl.concat(
                [mine.filter(~late), _garble(mine.filter(late), rng)])
        result[name] = pl.concat([rest, mine])
    return result


def _lap_ends(laps: pl.DataFrame) -> dict[tuple[int, int], object]:
    """Earliest record of when each lap ended: its own start plus time, or the next start."""
    ends = {}
    for car, lap, start, length in laps.select(
            "driver_number", "lap_number", "date_start", "lap_duration").iter_rows():
        if start is None:
            continue
        found = [(car, lap - 1, start)]
        if length is not None:
            found.append((car, lap, start + pl.select(pl.duration(
                microseconds=round(length * 1e6))).item()))
        for *key, moment in found:
            ends[tuple(key)] = min(moment, ends.get(tuple(key), moment))
    return ends


def _cut_laps(laps: pl.DataFrame, now, rng: np.random.Generator | None) -> pl.DataFrame:
    started = (pl.col("date_start") + LAG <= now).fill_null(False)
    over = (pl.col("date_start") + pl.duration(microseconds=pl.col("lap_duration") * 1e6)
            + LAG <= now).fill_null(False)
    early, late = laps.filter(started), laps.filter(~started)
    open_ = early.filter(~over)
    size = len(open_)
    # What is measured on a lap still being driven, its sectors and speeds too: gone, or wrong.
    measured = [name for name, kind in laps.schema.items() if kind.is_float()]
    if rng is None:
        return pl.concat([early.filter(over), open_.with_columns(
            pl.lit(None, dtype=laps.schema[name]).alias(name) for name in measured)])
    running = (now - open_["date_start"]).dt.total_microseconds() / 1e6
    wrong = [pl.Series(name, rng.uniform(0, 400, size)).cast(laps.schema[name])
             for name in measured if name != "lap_duration"]
    wrong.append((running + rng.uniform(10, 500, size)).alias("lap_duration"))  # ends later
    return pl.concat([early.filter(over), open_.with_columns(wrong), _garble(late, rng)])


def _cut_stints(stints: pl.DataFrame, pits: pl.DataFrame, ends: dict, now,
                rng: np.random.Generator | None) -> pl.DataFrame:
    """A tyre set becomes known when the first lap on it ends.

    The archive may number that lap one too high or too low. A row is kept once the lap it
    names is over, and with it the lap after a published stop right around it; without such a
    stop one lap later.
    """
    lag = pl.select(LAG).item()
    published = set(pits.filter(pl.col("date") + LAG <= now).select(
        "driver_number", "lap_number").iter_rows())

    def over(car: int, lap: int) -> bool:
        end = ends.get((car, lap))
        return end is not None and end + lag <= now

    known = []
    for car, number, first in stints.select(
            "driver_number", "stint_number", "lap_start").iter_rows():
        if first is None:
            known.append(False)
        elif number == 1:
            known.append(over(car, first))
        else:
            near = [n for n in (first - 2, first - 1, first) if (car, n) in published]
            known.append(any(over(car, max(n + 1, first)) for n in near) or over(car, first + 1))
    mask = pl.Series(known, dtype=pl.Boolean)
    early = stints.filter(mask).with_columns(pl.lit(None, dtype=pl.Int64).alias("lap_end"))
    if rng is None:
        return early
    late = stints.filter(~mask)
    names = np.array(["SOFT", "MEDIUM", "HARD", "WET", "NONSENSE"])
    return pl.concat([early, late.with_columns(
        pl.Series("compound", names[rng.integers(0, 5, len(late))].tolist(), dtype=pl.String),
        pl.Series("tyre_age_at_start", rng.integers(0, 30, len(late)), dtype=pl.Int64))])


def _garble(rows: pl.DataFrame, rng: np.random.Generator) -> pl.DataFrame:
    """Same keys, still in the future, but every value is wrong."""
    size, columns = len(rows), []
    for name, kind in rows.schema.items():
        if name in ("session_key", "driver_number", "lap_number"):
            continue
        if kind == pl.String:
            texts = np.array(NONSENSE)
            values = texts[rng.integers(0, 5, size)].tolist()
        elif kind == pl.Boolean:
            values = rng.random(size) < 0.5
        elif isinstance(kind, pl.Datetime):
            shift = pl.Series(rng.integers(0, 900, size), dtype=pl.Int64)
            columns.append((pl.col(name) + pl.duration(seconds=shift)).alias(name))
            continue
        else:
            values = rng.integers(0, 200, size)
        columns.append(pl.Series(name, values).cast(kind))
    return rows.with_columns(columns)


@dataclass(frozen=True)
class Learned:
    """What existed before the race: models, decision engine, mixture weights, the choice.

    Every version of the race gets its own copy, so nothing can be remembered from another.
    """

    state: bytes

    @classmethod
    def of(cls, models: dict[str, Model], racing: Racing, mixture: Mixture | None = None,
           chosen: Chosen | None = None, finish: tuple[Finish, Form] | None = None) -> "Learned":
        return cls(pickle.dumps((models, racing, mixture, chosen, finish)))

    def copy(self) -> tuple[dict[str, Model], Racing, Mixture | None, Chosen | None,
                            tuple[Finish, Form] | None]:
        return pickle.loads(self.state)


@dataclass
class Check:
    race: str
    moments: int
    pairs: int  # moments at which a neighbour question was asked
    forecasts: int
    calls: int
    problems: list[str]


def check(weekend: Weekend, tables: dict[str, pl.DataFrame], learned: Learned) -> Check:
    """Compare original, deleted and garbled versions of one race.

    At each share of the distance three cars are asked, each at its own decision time: the
    closest followers in the front, middle and rear of the field, on laps where the exam asks.
    """
    race, meta = weekend.race, weekend.race.meta
    result = Check(weekend.key, 0, 0, 0, 0, _grid_problems(weekend, tables, learned))
    for i, share in enumerate(SHARES):
        lap = PAIR_EVERY * max(1, round(share * meta.laps / PAIR_EVERY))
        order = np.argsort(race.full.cross[:, lap])
        order = order[np.isfinite(race.full.cross[order, lap])]
        if len(order) < 4:
            continue
        gaps = np.diff(race.full.cross[order, lap])
        for part in np.array_split(np.arange(len(gaps)), 3):
            row = int(order[1 + part[gaps[part].argmin()]])
            time = race.full.decision_time(row, lap)
            now = pl.select(pl.from_epoch(pl.lit(round((meta.start + time) * 1e6)), "us")
                            .dt.replace_time_zone("UTC")).item()
            ask = (time, lap, row, learned)
            truth = list(_answers(weekend, *ask))
            for name, rng in (("deleted", None), ("garbled", np.random.default_rng([i, row]))):
                other = replace(weekend, race=Race(meta, cut(
                    tables, meta.session_key, now, rng)))
                answers = list(_answers(other, *ask))
                if [a for a, _ in truth] != [b for b, _ in answers]:
                    result.problems.append(f"{weekend.key} lap {lap}, future {name}: questions")
                    continue
                result.problems += [
                    f"{weekend.key} lap {lap}, future {name}: {label}"
                    for (label, a), (_, b) in zip(truth, answers, strict=True) if not _same(a, b)]
            result.moments += 1
            result.pairs += any(a == "question pair" and b is not None for a, b in truth)
            result.forecasts += sum(label.startswith("forecast") for label, _ in truth)
            result.calls += sum(label.startswith("call") for label, _ in truth)
    return result


def _grid_problems(weekend: Weekend, tables: dict[str, pl.DataFrame],
                   learned: Learned) -> list[str]:
    """The forecast before the start, with the whole race deleted or garbled."""
    if not learned.copy()[-1]:
        return []
    meta = weekend.race.meta
    now = pl.select(pl.from_epoch(pl.lit(round(meta.start * 1e6)), "us")
                    .dt.replace_time_zone("UTC")).item()
    said = []
    for rng in (False, None, np.random.default_rng(3)):
        other = weekend if rng is False else replace(
            weekend, race=Race(meta, cut(tables, meta.session_key, now, rng)))
        _, racing, _, _, (model, form) = learned.copy()  # models remember what they were asked
        said.append(list(_told(describe(other, racing, form, {0: True}), model)))
    return [f"{weekend.key} on the grid, race {name}: {label}"
            for name, answers in (("deleted", said[1]), ("garbled", said[2]))
            for (label, a), (_, b) in zip(said[0], answers, strict=True) if not _same(a, b)]


def _answers(weekend: Weekend, time: float, lap: int, row: int,
             learned: Learned) -> Iterator[tuple[str, object]]:
    """Everything the exam would derive at this moment: view, questions, forecasts, call."""
    models, racing, mixture, chosen, finish = learned.copy()
    race = weekend.race
    view: View = race.at(time)
    for name in FIELDS:
        yield f"feature {name}", getattr(view, name)
    asked = {"car": car_question(race, time, lap, row), "pair": pair_question(race, time, lap, row)}
    for kind, moment in asked.items():
        yield f"question {kind}", None if moment is None else (moment.row, moment.behind)
        if moment is None:
            continue
        said: dict[str, Forecast] = {}
        for name, model in models.items():
            if kind in model.kinds:
                said[name] = model.predict(weekend, kind, [moment])
                for target, values in said[name].items():
                    yield f"forecast {name} {target}", values
        if chosen:
            for target, values in combined(mixture, chosen, kind, said).items():
                yield f"forecast engine {target}", values
    yield "call", Strategist(racing).decide(weekend, view, row).as_dict()
    if finish:
        yield from _finish(weekend, view, racing, *finish)


def _finish(weekend: Weekend, view: View, racing: Racing, model: Finish,
            form: Form) -> Iterator[tuple[str, object]]:
    """Place, retirement and next stop of every running car."""
    yield from _told(at_moment(Describer(weekend, racing, form), view, np.random.default_rng(1)),
                     model)


def _told(sheet: Sheet, model: Finish) -> Iterator[tuple[str, object]]:
    for field in fields(sheet):
        yield f"feature finish {field.name}", getattr(sheet, field.name)
    for name, forecast in model.ahead(sheet).items():
        for target, values in forecast.items():
            yield f"forecast finish {name} {target}", values


def _same(a: object, b: object) -> bool:
    if isinstance(a, np.ndarray):
        return a.shape == b.shape and np.array_equal(a, b, equal_nan=a.dtype.kind == "f")
    return a == b
