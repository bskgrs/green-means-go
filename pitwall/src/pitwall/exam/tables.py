"""Tables of the main measure and of the finish. Read saved results, like `report.py`."""

import numpy as np
import polars as pl

from pitwall.exam.results import Results
from pitwall.exam.score import SMALL, by_race, interval
from pitwall.forecast import AHEAD, GAP, HORIZONS, PACE, PACE_ANY

NUMBERS = {"race 1": (1, 1), "race 2": (2, 2), "race 3": (3, 3), "races 4-8": (4, 8),
           "races 9 on": (9, 99)}
PRIMARY = "races never looked at before: the primary result"
IN_RACE = pl.col("quarter") > 0
TARGETS = {"place": "place (mean over all places)", "win": "win", "podium": "podium",
           "points": "points", "retired": "retirement"}
KEYS = ["target", "ahead", "order", "circuit", "lap", "driver", "behind"]
TOLERANCE = 0.002  # seconds; the tables hold thousandths
OLD = "old_engine"  # the engine this one replaces, run by its own code on the same races


class MismatchError(ValueError):
    """Two tables do not hold the same questions, so their errors cannot be subtracted."""


def same_questions(ours: pl.DataFrame, theirs: pl.DataFrame, name: str) -> pl.DataFrame:
    """`theirs`, if it has exactly our questions with exactly our answers."""
    a, b = (t.filter(pl.col("target").is_in(theirs["target"].unique().implode())).select(
        *(pl.col(k).cast(pl.Int64) if t.schema[k].is_integer() else pl.col(k) for k in KEYS),
        pl.col("truth").cast(pl.Float32)).sort(KEYS) for t in (ours, theirs))
    for side, t in (("the engine", a), (name, b)):
        if t.select(KEYS).is_duplicated().any():
            raise MismatchError(f"{side} holds a question twice")
    lost, extra = (x.join(y, on=KEYS, how="anti") for x, y in ((a, b), (b, a)))
    if len(lost) or len(extra):
        raise MismatchError(f"{name}: {len(lost)} questions missing, {len(extra)} unknown, first "
                            f"{(lost if len(lost) else extra).row(0)}")
    wrong = (a["truth"] - b["truth"]).abs() > TOLERANCE
    if wrong.any():
        raise MismatchError(f"{name}: {wrong.sum()} answers differ, first {a.filter(wrong).row(0)}")
    return theirs


def who_ahead(table: pl.DataFrame, model: str) -> np.ndarray:
    """[race] Brier error, the three horizons equal: the main measure. Only races in which a
    question about it could be asked; `_asked` names them."""
    return _mean_by_race(table.filter(pl.col("target") == AHEAD), AHEAD, "brier", model)


def _asked(table: pl.DataFrame) -> dict[int, str]:
    """Race number -> circuit, as in `who_ahead`."""
    rows = table.filter(pl.col("target") == AHEAD).group_by("order").agg(pl.col("circuit").first())
    return dict(rows.sort("order").iter_rows())


def _mean_by_race(table: pl.DataFrame, target: str, measure: str,
                  model: str = "engine") -> np.ndarray:
    """[race] Mean over horizons. A race without answers for a horizon uses the others."""
    column = f"{model}/{'crps' if measure == 'crps' else 'p50'}"
    silent = table.filter(pl.col("target") == target)[column]
    if silent.is_null().any() or silent.is_nan().any():
        raise MismatchError(f"{model} left questions about {target} unanswered")
    each = [dict(by_race(table, target, h, model).select("order", measure).iter_rows())
            for h in HORIZONS[target]]
    return np.array([np.nanmean([part.get(order, np.nan) for part in each])
                     for order in sorted(table["order"].unique())])


def main_measure(results: Results, names: dict[str, str], seen: list[str]) -> list[str]:
    """The engine against everything that answered the same questions. `seen`: circuits whose data
    were looked at before the exam; the engine is scored without them too."""
    table = results.table("forecasts")
    variants = same_questions(table, results.table("variants"), "variants")
    mine, circuits = who_ahead(table, "engine"), list(_asked(table).values())
    everywhere = set(table["circuit"])
    others = {names.get(m, m): (table, m) for m in _models(table) if m != "engine"}
    if unknown := set(seen) - everywhere:
        raise MismatchError(f"No race of this exam is at {', '.join(sorted(unknown))}.")
    others |= {m: (variants, m) for m in _models(variants) if m != "chosen setting"}
    for name, title in (("forecasts_frozen", "engine, frozen before the season"),
                        ("forecasts_season_only", "engine, this season only")):
        others[title] = (same_questions(table, results.table(name), name), "engine")
    if not results.has(OLD):
        raise MismatchError("The old engine has not answered yet: see scripts/old_engine.py.")
    others["old engine"] = (same_questions(table, results.table(OLD), OLD), "engine")
    groups = {"all races": np.ones(len(mine), dtype=bool)}
    if seen:
        groups[PRIMARY] = np.array([c not in seen for c in circuits])
    lines = []
    if silent := everywhere - set(circuits):
        lines += [f"No question could be asked in: {', '.join(sorted(silent))}.", ""]
    for title, chosen in groups.items():
        if not chosen.any():
            lines += [f"**{title}**: none, so no result.", ""]
            continue
        lines += [f"**{title}** ({chosen.sum()} races; engine {mine[chosen].mean():.5f})", "",
                  "| against | its error | engine minus it [95 %] | races the engine is better in |"
                  " verdict |", "|---|---|---|---|---|"]
        for name, (source, model) in others.items():
            theirs = who_ahead(source, model)
            gap = (mine - theirs)[chosen & np.isfinite(theirs)]
            lines.append(f"| {name} | {theirs[chosen].mean():.5f} | {_change(gap)} | "
                         f"{(gap < 0).sum()} of {len(gap)} | {_said(gap)} |")
        lines.append("")
    return lines


def summary(results: Results, seen: list[str]) -> list[tuple[str, str, str, str, str]]:
    """Rows of the README table: the main measure, and the finish against the regression."""
    table, rows = results.table("forecasts"), []
    old = same_questions(table, results.table(OLD), OLD)
    groups = {"": table["order"] > 0}
    if seen:
        groups = {", races not seen before (**primary**)": ~table["circuit"].is_in(seen),
                  ", all races": groups[""]}
    for title, chosen in groups.items():
        orders = table.filter(chosen & (table["target"] == AHEAD))["order"].unique()
        if not len(orders):
            continue
        mine, theirs = (who_ahead(t.filter(pl.col("order").is_in(orders.implode())), "engine")
                        for t in (table, old))
        rows.append(("main", f"who is ahead in 5, 10, 15 laps, Brier{title}", f"{mine.mean():.4f}",
                     f"{theirs.mean():.4f} (old engine, {len(mine)} races)",
                     f"{_said(mine - theirs)}, {_change(mine - theirs)}"))
    made = results.table("finish").filter(pl.col("version") == "updated")
    for when, chosen in (("before the start", ~IN_RACE), ("in the race", IN_RACE)):
        for target in (*TARGETS, *(["stop within 10"] if when == "in the race" else [])):
            part = made.filter(chosen)
            mine, theirs = (np.array(list(_by_race(part.filter(pl.col("model") == m), target)
                                          .values())) for m in ("engine", "regression"))
            title = TARGETS.get(target, f"next {target} laps")
            rows.append(("finish", f"{title}, {when}, Brier", f"{mine.mean():.4f}",
                         f"{theirs.mean():.4f} (regression)",
                         f"{_said(mine - theirs)}, {_change(mine - theirs)}"))
    return rows


def against_old(results: Results) -> list[str]:
    """Every target of the old engine, same questions, all horizons equal."""
    table = results.table("forecasts")
    old = same_questions(table, results.table(OLD), OLD)
    lines = ["| forecast | engine | old engine | engine minus old [95 %] | verdict |",
             "|---" * 5 + "|"]
    for target, title, measure in (
            (AHEAD, "who is ahead, Brier", "brier"), (GAP, "gap, CRPS in s", "crps"),
            (PACE, "lap time, same tyre and green, CRPS in s", "crps"),
            (PACE_ANY, "lap time, every lap, CRPS in s", "crps")):
        mine, theirs = (_mean_by_race(t.filter(pl.col("target") == target), target, measure)
                        for t in (table, old))
        measured = np.isfinite(mine)  # the questions, so also the gaps, are the same in both
        if measured.sum() < table["order"].n_unique():
            title += f" ({measured.sum()} races with an answer)"
        mine, theirs = mine[measured], theirs[measured]
        lines.append(f"| {title} | {mine.mean():.4f} | {theirs.mean():.4f} | "
                     f"{_change(mine - theirs)} | {_said(mine - theirs)} |")
    return lines


def by_number(results: Results) -> list[str]:
    """Carrying old seasons over, forgetting them, and starting from nothing, by race number."""
    table, variants = results.table("forecasts"), results.table("variants")
    versions = {"updated": who_ahead(table, "engine"),
                "frozen": who_ahead(results.table("forecasts_frozen"), "engine"),
                "season only": who_ahead(results.table("forecasts_season_only"), "engine")}
    versions |= {m: who_ahead(variants, m) for m in _models(variants)
                 if "count" in m or "season" in m}
    order = np.array(list(_asked(table)))
    lines = ["Who is ahead, Brier error, horizons equal:", "",
             "| races | " + " | ".join(versions) + " |", "|---" * (len(versions) + 1) + "|"]
    for title, (low, high) in (*NUMBERS.items(), ("all", (1, 99))):
        chosen = (order >= low) & (order <= high)
        if chosen.any():
            lines.append(f"| {title} | " + " | ".join(
                f"{np.nanmean(v[chosen]):.4f}" for v in versions.values()) + " |")
    lines += ["", "Updated minus each of them [95 %]: " + "; ".join(
        f"{name} {_change(versions['updated'] - v)}" for name, v in versions.items()
        if name != "updated") + "."]
    if results.has("finish"):
        finish = results.table("finish").filter(pl.col("model") == "engine")
        lines += ["", "Place at the finish, error by the same versions, every moment equal:", "",
                  "| races | updated | frozen | season only |", "|---|---|---|---|"]
        each = {v: _by_race(finish.filter(pl.col("version") == v), "place")
                for v in ("updated", "frozen", "season only")}
        for title, (low, high) in (*NUMBERS.items(), ("all", (1, 99))):
            picked = [[x for n, x in e.items() if low <= n <= high] for e in each.values()]
            if picked[0]:
                lines.append(f"| {title} | " + " | ".join(f"{np.mean(p):.4f}" for p in picked)
                             + " |")
    return lines


def finish(results: Results) -> list[str]:
    """Place, win, podium, points, retirement and next stop, before the start and in the race."""
    table = results.table("finish").filter(pl.col("version") == "updated")
    lines = ["| forecast | when | engine | regression | simulation | engine minus regression "
             "[95 %] | engine minus simulation [95 %] | questions |", "|---" * 8 + "|"]
    stops = {t: f"next stop {t.removeprefix('stop ')} laps" for t in
             sorted((t for t in table["target"].unique() if t.startswith("stop")),
                    key=lambda t: int(t.split()[-1]))}
    for when, chosen in (("before the start", ~IN_RACE), ("in the race", IN_RACE)):
        for target, title in (TARGETS | (stops if when == "in the race" else {})).items():
            part = table.filter(chosen)
            each = {m: _by_race(part.filter(pl.col("model") == m), target)
                    for m in ("engine", "regression", "simulation")}
            values = {m: np.array([e[n] for n in sorted(e)]) for m, e in each.items()}
            size = part.filter((pl.col("target") == target) & (pl.col("model") == "engine")).height
            lines.append(f"| {title} | {when} | " + " | ".join(
                f"{v.mean():.4f}" for v in values.values()) + " | " + " | ".join(
                f"{_change(values['engine'] - values[m])} {_said(values['engine'] - values[m])}"
                for m in ("regression", "simulation")) + f" | {size:,} |")
    engine = table.filter(pl.col("model") == "engine")
    inside = engine.filter(pl.col("target") == "place").group_by("order").agg(
        pl.col("inside").mean())["inside"].mean()
    gone = engine.filter(pl.col("target") == "did not start")
    names = ", ".join(f"{c} car {n}" for c, n in gone.select("circuit", "car").iter_rows())
    lines += ["", "Error: mean squared distance between chance and what happened (for the place: "
              "over all places).", "", f"Final place inside the engine's 80 % range: {inside:.0%}. "
              "Places are whole numbers, so the range is meant to hold at least 80 %.", "",
              "Cars asked about that never started, left out of the score only: "
              f"{names or 'none'}.", "", "How often it happened when the engine said so:", "",
              "| forecast | " + " | ".join(f"{low}-{low + 20} %" for low in range(0, 100, 20))
              + " |", "|---" * 6 + "|"]
    for target, title in [*list(TARGETS.items())[1:], *stops.items()]:
        cells = []
        for low in np.arange(0, 1, 0.2):
            part = engine.filter((pl.col("target") == target) & (pl.col("chance") >= low)
                                 & (pl.col("chance") < low + 0.2 + 1e-6 * (low > 0.7)))
            cells.append(f"said {part['chance'].mean():.0%}, was {part['happened'].mean():.0%} "
                         f"({part.height:,})" if part.height else "-")
        lines.append(f"| {title} | " + " | ".join(cells) + " |")
    return lines


def _by_race(table: pl.DataFrame, target: str) -> dict[int, float]:
    """Race number -> loss, every moment of the race equal."""
    each = table.filter(pl.col("target") == target).group_by("order", "lap").agg(
        pl.col("loss").mean()).group_by("order").agg(pl.col("loss").mean())
    return dict(each.sort("order").iter_rows())


def _models(table: pl.DataFrame) -> list[str]:
    rows = table.filter(pl.col("target") == AHEAD)
    return [c.removesuffix("/p50") for c in table.columns if c.endswith("/p50")
            and rows[c].null_count() < rows.height]


def _change(gap: np.ndarray) -> str:
    low, high = interval(gap)
    return f"{gap.mean():+.5f} [{low:+.5f}, {high:+.5f}]"


def _said(gap: np.ndarray) -> str:
    if len(gap) < SMALL:
        return "no verdict"
    low, high = interval(gap)
    return "**better**" if high < 0 else "**worse**" if low > 0 else "not shown"
