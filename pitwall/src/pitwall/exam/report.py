"""Turns saved exam results into tables. Reads the result folders and nothing else."""

from pathlib import Path

import numpy as np
import polars as pl

from pitwall.data.race import DECISION_DELAY
from pitwall.exam import behaviour, tables
from pitwall.exam.results import Results
from pitwall.exam.score import SMALL, Difference, by_race, compare, interval
from pitwall.exam.select import RAW, RIVALS
from pitwall.forecast import AHEAD, GAP, HORIZONS, KINDS, PACE, PACE_ANY

NAMES = {
    "last_lap": "last clean lap*",
    "last_lap_driven": "last lap as driven",
    "mean_of_5": "mean of last 5 clean laps*", "smoothed": "smoothed clean laps*",
    "same_order": "order stays", "tyre_logistic": "gap and tyre regression",
    "hierarchical": "hierarchical only", "simulator": "simulation only",
    "sequence": "network only", "pair_network": "pair network only", "engine": "engine"}
KIND = {target: kind for kind, targets in KINDS.items() for target in targets}
UNIT = {"error": "s", "crps": "s", "brier": "", "right": ""}
START, END = "<!-- results:start -->", "<!-- results:end -->"


class Report:
    """All sections for one exam folder."""

    def __init__(self, folder: Path, hidden: tuple[str, ...] = ()) -> None:
        self.results = Results(folder, hidden)
        self.seen = set(self.results.json("circuits_before"))
        self.table = self.results.table("forecasts")

    def best_rival(self, target: str, ahead: int, measure: str, table: pl.DataFrame) -> str:
        """The simple rival with the best mean here: the hardest one to beat."""
        means = {rival: _mean(table, target, ahead, rival, measure)
                 for rival in rivals_of(target, measure)}
        return min(means, key=lambda rival: np.nan_to_num(means[rival], nan=np.inf))

    def against_best(self, target: str, ahead: int, measure: str,
                     table: pl.DataFrame | None = None) -> tuple[str, Difference]:
        table = self.table if table is None else table
        rival = self.best_rival(target, ahead, measure, table)
        return rival, compare(table, target, ahead, "engine", rival, measure)

    def pace(self) -> list[str]:
        lines = []
        for target, title in ((PACE_ANY, "every measurable lap"),
                              (PACE, "conditional: green laps on the same tyre, no pit "
                                     "lane in between")):
            lines += [f"**{title}** (mean absolute error, seconds)", "",
                      _row("laps ahead", *(NAMES[r] for r in rivals_of(target, "error")), "engine",
                           "difference to best rival [95 %]", "verdict", "races", "samples"),
                      _rule(10)]
            for ahead in HORIZONS[target]:
                _, d = self.against_best(target, ahead, "error")
                others = [_mean(self.table, target, ahead, r, "error")
                          for r in rivals_of(target, "error")]
                lines.append(_row(f"+{ahead}", *(f"{v:.3f}" for v in others), f"{d.model:.3f}",
                                  _span(d), _verdict(d), d.races, f"{d.samples:,}"))
            lines.append("")
        return lines

    def intervals(self) -> list[str]:
        lines = [_row("forecast", "laps ahead", "inside P10-P90", "width", "Winkler",
                      "best rival's Winkler", "difference [95 %]", "verdict"), _rule(8)]
        for target, title in ((PACE_ANY, "lap time, all"), (PACE, "lap time, conditional"),
                              (GAP, "gap")):
            for ahead in HORIZONS[target]:
                mine = by_race(self.table, target, ahead, "engine")
                _, d = self.against_best(target, ahead, "winkler")
                share = mine["inside"].mean()
                mark = "" if 0.75 <= share <= 0.85 else " (outside 75-85 %)"
                lines.append(_row(title, f"+{ahead}", f"{share:.0%}{mark}",
                                  f"{mine['width'].mean():.2f} s", f"{d.model:.2f}",
                                  f"{d.rival:.2f}", _span(d, 2), _verdict(d)))
        return lines

    def order(self, table: pl.DataFrame | None = None) -> list[str]:
        table = self.table if table is None else table
        lines = [_row("laps ahead", "measure", *(NAMES[r] for r in RIVALS["pair"]), "engine",
                      "difference to best rival [95 %]", "verdict", "races", "samples"), _rule(9)]
        for target, measure, title in ((AHEAD, "brier", "who is ahead, Brier"),
                                       (AHEAD, "right", "who is ahead, share right"),
                                       (GAP, "error", "gap error, s"),
                                       (GAP, "crps", "gap CRPS, s")):
            for ahead in HORIZONS[target]:
                if measure == "right":
                    rival = max(RIVALS["pair"], key=lambda r, a=ahead: np.nan_to_num(
                        _mean(table, AHEAD, a, r, "right"), nan=-1))
                    d = compare(table, target, ahead, "engine", rival, measure)
                    verdict = _verdict(d, higher_is_better=True)
                else:
                    _, d = self.against_best(target, ahead, measure, table)
                    verdict = _verdict(d)
                others = [_mean(table, target, ahead, r, measure)
                          for r in RIVALS["pair"]]
                lines.append(_row(f"+{ahead}", title, *(f"{v:.3f}" for v in others),
                                  f"{d.model:.3f}", _span(d), verdict, d.races,
                                  f"{d.samples:,}"))
        return lines

    def undercut(self) -> list[str]:
        data = self.results.json("undercut")
        lines = [_row("who stops first", "pairs", "races", "first stopper ends up ahead",
                      "simulation right", "best constant answer right (known afterwards)",
                      "simulation minus constant [95 %]", "Brier"), _rule(8)]
        for rear, title in ((True, "the car behind"), (False, "the car in front"), (None, "all")):
            s = undercut_scores([r for r in data["pairs"] if rear in (None, r["undercut"])])
            if not s["pairs"]:
                lines.append(_row(title, 0, 0, *["-"] * 5))
                continue
            constant = max(s["first"], 1 - s["first"], key=np.mean)
            gain = s["right"] - constant
            low, high = interval(gain)
            lines.append(_row(title, s["pairs"], len(gain), f"{s['first'].mean():.0%}",
                              f"{s['right'].mean():.0%}", f"{constant.mean():.0%}",
                              f"{gain.mean():+.0%} [{low:+.0%}, {high:+.0%}]",
                              f"{s['brier'].mean():.3f}"))
        return [*lines, "", "Pairs left out: " + _counts(data["lost"])]

    def known(self) -> list[str]:
        data = self.results.json("known")
        lines = [_row("situation", "right call", "engine", "cost of the call, s"), _rule(4)]
        lines += [_row(c["case"], c["right"], c["engine"], f"{c['loss']:.2f}")
                  for c in data["cases"]]
        random = data["random"]
        costs = ", ".join(f"{name} {value:.1f} s" for name, value in random.items()
                          if name not in ("races", "illegal", "most_stops"))
        return [*lines, "", f"{random['races']} random races, mean cost above the best plan found "
                f"in hindsight: {costs}. Illegal plans: {random['illegal']}. With rivals on the "
                f"track that plan is the best with up to {random['most_stops']} further stops, so "
                "more stops could in rare cases beat it; for a car alone the search is exact."]

    def behaviour(self) -> dict:
        data = self.results.json("calls")
        rows = behaviour.summary(data["cars"], data["rivals"])

        def mean(values: list[list[float]]) -> tuple[float, int, np.ndarray]:
            races: dict[str, list[float]] = {}
            for row, value in zip(rows, values, strict=True):
                if value:
                    races.setdefault(row["race"], []).append(float(np.mean(value)))
            each = np.array([np.mean(v) for v in races.values()])
            return float(each.mean()), len(each), each

        def share(top: str, bottom: str) -> tuple[float, int, np.ndarray]:
            """Races weigh the same: counts are summed within a race first."""
            races: dict[str, np.ndarray] = {}
            for row in rows:
                races[row["race"]] = races.get(row["race"], np.zeros(2)) + [row[top], row[bottom]]
            each = np.array([a / b for a, b in races.values() if b])
            return float(each.mean()), len(each), each

        return {
            "rows": rows, "calls": sum(r["calls"] for r in rows),
            "no_call": sum(r["no_call"] for r in rows),
            "no_moment": sum(r["no_moment"] for r in rows),
            "pit_now": sum(r["pit_now"] for r in rows),
            "late": sum(r["late_stop"] for r in rows),
            "stops": sum(r["team_stops"] for r in rows),
            "at_stop": sum(r["pit_now_at_team_stop"] for r in rows),
            "near_stop": sum(r["pit_now_within_2"] for r in rows),
            "at_share": share("pit_now_at_team_stop", "team_stops")[0],
            "near_share": share("pit_now_within_2", "team_stops")[0],
            "now_share": share("pit_now", "calls")[0],
            "late_share": share("late_stop", "calls")[0],
            "away": mean([r["away"] for r in rows]),
            "rivals": {name: mean([r["rival_away"][name] for r in rows])
                       for name in data["rivals"]},
            "moves": mean([r["plan_moves"] for r in rows])[0],
            "jumps": mean([[float(m >= 5) for m in r["plan_moves"]] for r in rows])[0]}

    def behaviour_lines(self) -> list[str]:
        b = self.behaviour()
        lines = [
            f"{b['calls']:,} calls for 4 cars per race (grid slots 1, 5, 10, 15); "
            f"{b['no_call']} more laps got no call (wet, red flag, last lap); {b['no_moment']} "
            "have no crossing time in the archive.", "",
            _row("what", "mean over races", "all laps together"), _rule(3),
            _row("PIT NOW on the lap the team came in", f"{b['at_share']:.0%}",
                 f"{b['at_stop']} of {b['stops']}"),
            _row("PIT NOW within two laps of it", f"{b['near_share']:.0%}",
                 f"{b['near_stop']} of {b['stops']}"),
            _row("share of all calls that say PIT NOW", f"{b['now_share']:.0%}",
                 f"{b['pit_now']:,} of {b['calls']:,}"),
            _row("planned lap moves from lap to lap, mean", f"{b['moves']:.1f} laps", ""),
            _row("... by five laps or more", f"{b['jumps']:.0%} of laps", ""),
            _row("plans to stop in the last three laps", f"{b['late_share']:.1%}",
                 f"{b['late']:,} of {b['calls']:,}"),
            _row("distance to the team's first stop, mean", f"{b['away'][0]:.1f} laps", "")]
        for name, (value, races, each) in b["rivals"].items():
            low, high = interval(b["away"][2] - each)
            lines.append(_row(f"same distance for the rule: {name}",
                              f"{value:.1f} laps (engine minus rule {b['away'][0] - value:+.1f} "
                              f"[{low:+.1f}, {high:+.1f}], {races} races)", ""))
        return lines

    def adaptation(self) -> list[str]:
        new = [c for c in self.table["circuit"].unique() if c not in self.seen]
        groups = {"all races": pl.lit(True), "first 5 races": pl.col("order") <= 5,
                  f"new circuits ({', '.join(sorted(new)) or 'none'})":
                      pl.col("circuit").is_in(new)}
        versions = {"updated": self.table}
        for name in ("frozen", "season_only"):
            versions[name] = self.results.table(f"forecasts_{name}")
        lines = [_row("races", "forecast", "updated after every race", "frozen before the season",
                      "this season only", "updated minus frozen [95 %]", "verdict", "races"),
                 _rule(8)]
        for title, chosen in groups.items():
            for target, ahead, measure, what in (
                    (PACE, 1, "error", "lap time +1, s"), (PACE, 10, "error", "lap time +10, s"),
                    (AHEAD, 10, "brier", "who is ahead +10, Brier"),
                    (GAP, 10, "error", "gap +10, s")):
                per = {n: by_race(t.filter(chosen), target, ahead, "engine")[measure].to_numpy()
                       for n, t in versions.items()}
                if not len(per["updated"]):
                    continue
                gap = per["updated"] - per["frozen"]
                d = Difference(per["updated"].mean(), per["frozen"].mean(), gap.mean(),
                               *interval(gap), len(gap), 0)
                lines.append(_row(title, what, *(f"{per[n].mean():.3f}" for n in versions),
                                  _span(d), _verdict(d), d.races))
        return lines

    def without_stints(self) -> list[str]:
        table = self.results.table("forecasts_no_stints")
        lines = [_row("forecast", "laps ahead", "engine", "engine without tyre records",
                      "best rival without them", "difference [95 %]", "verdict"), _rule(7)]
        for target, measure, title in ((PACE_ANY, "error", "lap time, all, s"),
                                       (PACE, "error", "lap time, conditional, s"),
                                       (AHEAD, "brier", "who is ahead, Brier"),
                                       (GAP, "error", "gap, s")):
            for ahead in HORIZONS[target]:
                _, d = self.against_best(target, ahead, measure, table)
                usual = _mean(self.table, target, ahead, "engine", measure)
                lines.append(_row(title, f"+{ahead}", f"{usual:.3f}", f"{d.model:.3f}",
                                  f"{d.rival:.3f}", _span(d), _verdict(d)))
        return lines

    def parts(self) -> list[str]:
        """What each ingredient gives alone, same questions."""
        lines = [_row("forecast", "laps ahead", "engine", "structure only", "network only"),
                 _rule(5)]
        for target, measure, title in ((PACE, "error", "lap time, conditional, s"),
                                       (AHEAD, "brier", "who is ahead, Brier"),
                                       (GAP, "error", "gap, s")):
            solid = "hierarchical" if target == PACE else "simulator"
            for ahead in HORIZONS[target]:
                values = [_mean(self.table, target, ahead, m, measure)
                          for m in ("engine", solid, "sequence")]
                lines.append(_row(title, f"+{ahead}", *(f"{v:.3f}" for v in values)))
        return lines

    def full(self, title: str) -> str:
        neutral = self.table.filter(pl.col("safety_car"))
        races = neutral["order"].n_unique()
        lost = self.results.json("lost")
        sections = [
            ("Main measure: who is ahead, 5, 10 and 15 laps equal",
             tables.main_measure(self.results, NAMES, self.results.json("looked_at"))),
            ("Against the engine this one replaces", tables.against_old(self.results)),
            ("A. Lap time", self.pace()), ("B. Uncertainty", self.intervals()),
            ("C1. Who is ahead later", self.order()),
            ("C2. Simulation given the real stop laps (not used for any choice)", self.undercut()),
            ("D. Known right answers", self.known()),
            ("E. Calls in real races (a team's choice is not the right answer)",
             self.behaviour_lines()),
            ("F. Adapting", [*self.adaptation(), "", *tables.by_number(self.results)]),
            (f"G. C1 with the safety car out ({races} races"
             + (", too few for a verdict)" if races < SMALL else ")"), self.order(neutral)),
            ("Finish and next stop", tables.finish(self.results)),
            ("Main results without the undated tyre records", [
                "The tyre records carry no publication time, so here no forecast sees those of "
                "its own race, in the exam year or in the past races it learned from. Tyre "
                "effects are still measured from the full records of finished races.", "",
                *self.without_stints()]),
            ("Ingredients on their own", self.parts()),
            ("Questions that could not be measured", [
                f"Lap time: {_counts(lost['car'])}.", "", f"Pairs: {_counts(lost['pair'])}."])]
        if looked_at := self.results.json("looked_at"):
            rest = Report(self.results.folder, tuple(looked_at))
            if len(rest.table):
                sections.append((
                    f"Without the races looked at before ({', '.join(looked_at)})",
                    ["The main measure above is split the same way. Calls, undercuts, adapting, "
                     "the safety-car table, the results without tyre records and the ingredients "
                     "are given for all races only.", "",
                     *tables.against_old(rest.results), "", *rest.pace(), *rest.intervals(), "",
                     *rest.order(), "", *tables.finish(rest.results)]))
        lines = [f"# {title}", "", "Every race weighs the same. Differences are engine minus the "
                 "best simple rival on the same questions; 95 % intervals resample whole races "
                 "10,000 times. The best rival is picked after the fact, in the rival's favour. "
                 f"Forecasts and calls are made {DECISION_DELAY:.0f} s after the car crossed the "
                 "line. Rivals marked * are corrected by the median error they made in past races, "
                 "which makes them harder to beat than the plain version; the last lap as driven "
                 "is not corrected (where it is missing, the last clean lap stands in).",
                 ""]
        for name, body in sections:
            lines += [f"## {name}", "", *body, ""]
        return "\n".join(lines)

    def summary(self) -> list[tuple[str, str, str, str, str]]:
        """Rows of the README table: (exam, question, engine, rival, verdict)."""
        rows = tables.summary(self.results, self.results.json("looked_at"))
        for target, ahead, measure, exam, what in (
                *((PACE_ANY, h, "error", "A", f"lap time in {h} laps, all laps, error (s)")
                  for h in HORIZONS[PACE_ANY]),
                *((PACE, h, "error", "A", f"same, conditional on green and same tyre, +{h} (s)")
                  for h in HORIZONS[PACE]),
                *((AHEAD, h, "brier", "C1", f"who is ahead in {h} laps, Brier")
                  for h in HORIZONS[AHEAD]),
                *((GAP, h, "error", "C1", f"gap in {h} laps, error (s)") for h in HORIZONS[GAP])):
            rival, d = self.against_best(target, ahead, measure)
            rows.append((exam, what, f"{d.model:.3f}", f"{d.rival:.3f} ({NAMES[rival]})",
                         f"{_verdict(d)}, {_span(d)}"))
        inside = [by_race(self.table, t, h, "engine")["inside"].mean()
                  for t in (PACE_ANY, PACE, GAP) for h in HORIZONS[t]]
        good = sum(0.75 <= s <= 0.85 for s in inside)
        rows.append(("B", "share of results inside P10-P90 (target 75-85 %)",
                     f"{min(inside):.0%} to {max(inside):.0%}", "-",
                     f"{good} of {len(inside)} on target"))
        s = undercut_scores(self.results.json("undercut")["pairs"])
        rows.append(("C2", "undercut outcome when both stop laps are given, share right",
                     f"{_percent(s['right'])}, {s['pairs']} pairs",
                     f"{_percent(s['first'])} (first stopper wins)",
                     "auxiliary"))
        known = self.results.json("known")
        cases, random = known["cases"], known["random"]
        fixed = min(v for k, v in random.items() if k.startswith("fixed"))
        right = sum(c["engine"] == c["right"] and c["plan_legal"] for c in cases)
        rows.append(("D", "right call in races with a known answer", f"{right} of {len(cases)}",
                     "-", "passed" if right == len(cases) else "NOT passed"))
        rows.append(("D", f"cost above hindsight in {random['races']} random races (s)",
                     f"{random['engine']:.1f}", f"{fixed:.1f} (best fixed lap)",
                     f"{random['illegal']} illegal plans"))
        b = self.behaviour()
        name, (value, _, each) = min(b["rivals"].items(), key=lambda item: item[1][0])
        low, high = interval(b["away"][2] - each)
        d = Difference(b["away"][0], value, b["away"][0] - value, low, high, len(each), 0)
        rows.append(("E", "distance to the team's first stop (laps)", f"{b['away'][0]:.1f}",
                     f"{value:.1f} ({name})", f"{_verdict(d)}, {_span(d, 1)}"))
        rows.append(("E", "PIT NOW on the lap the team came in",
                     f"{b['at_share']:.0%} of a race's stops", "-", "descriptive"))
        frozen = self.results.table("forecasts_frozen")
        for target, ahead, measure, what in ((PACE, 10, "error", "lap time +10 (s)"),
                                             (AHEAD, 10, "brier", "who is ahead +10, Brier")):
            a = by_race(self.table, target, ahead, "engine")[measure].to_numpy()
            c = by_race(frozen, target, ahead, "engine")[measure].to_numpy()
            d = Difference(a.mean(), c.mean(), (a - c).mean(), *interval(a - c), len(a), 0)
            rows.append(("F", f"learning during the season, {what}", f"{d.model:.3f}",
                         f"{d.rival:.3f} (frozen version)", f"{_verdict(d)}, {_span(d)}"))
        neutral = self.table.filter(pl.col("safety_car"))
        rival, d = self.against_best(AHEAD, 10, "brier", neutral)
        rows.append(("G", f"who is ahead in 10 laps, safety car out, Brier ({d.races} races)",
                     f"{d.model:.3f}", f"{d.rival:.3f} ({NAMES[rival]})",
                     f"{_verdict(d)}, {_span(d)}"))
        return rows


def undercut_scores(pairs: list[dict]) -> dict:
    """Per race: share where the first stopper won, share right, and the Brier score."""
    races: dict[str, list[dict]] = {}
    for pair in pairs:
        races.setdefault(pair["race"], []).append(pair)
    rows = np.array([[np.mean([p["ahead"] for p in r]),
                      np.mean([(p["chance"] > 0.5) == p["ahead"] for p in r]),
                      np.mean([(p["chance"] - p["ahead"]) ** 2 for p in r])]
                     for r in races.values()]).reshape(-1, 3)
    return {"pairs": len(pairs)} | dict(zip(("first", "right", "brier"), rows.T, strict=True))


def readme_table(reports: dict[str, Report]) -> str:
    """One table, one pair of columns per exam year."""
    found = {year: report.summary() for year, report in reports.items()}
    head = ["exam", "question"]
    for year in found:
        head += [f"{year} engine", f"{year} simple rival", f"{year} result"]
    lines = [_row(*head), _rule(len(head))]
    # A season with races seen before has one more row of the main measure.
    longest = max(found.values(), key=len, default=[])
    for rows in found.values():
        rows[:0] = [("main", longest[0][1], "-", "-", "-")] * (len(longest) - len(rows))
    for rows in zip(*found.values(), strict=True):
        question = rows[0][1] if len({r[1] for r in rows}) == 1 else rows[0][1].split(" (")[0]
        lines.append(_row(rows[0][0], question, *(cell for r in rows for cell in r[2:])))
    if any("primary" in row[1] for row in longest):
        lines += ["", "Only the row marked primary leaves out the races whose data were looked at "
                  "before the exam. Every other row counts all races."]
    return "\n".join(lines)


def insert(readme: Path, table: str) -> None:
    text = readme.read_text()
    before, rest = text.split(START, 1)
    readme.write_text(before + START + "\n" + table + "\n" + END + rest.split(END, 1)[1])


def rivals_of(target: str, measure: str) -> tuple[str, ...]:
    """Simple rivals for a target. The lap as driven is one number, so it has no interval."""
    names = RIVALS[KIND[target]]
    return (*names, RAW) if KIND[target] == "car" and measure == "error" else names


def _percent(shares: np.ndarray) -> str:
    return f"{shares.mean():.0%}" if len(shares) else "-"


def _mean(table: pl.DataFrame, target: str, ahead: int, model: str, measure: str) -> float:
    value = by_race(table, target, ahead, model)[measure].mean()
    return np.nan if value is None else float(value)


def _row(*cells: object) -> str:
    return "| " + " | ".join(str(c) for c in cells) + " |"


def _rule(columns: int) -> str:
    return "|" + "---|" * columns


def _span(d: Difference, digits: int = 3) -> str:
    return f"{d.value:+.{digits}f} [{d.low:+.{digits}f}, {d.high:+.{digits}f}]"


def _verdict(d: Difference, higher_is_better: bool = False) -> str:
    if d.races < SMALL:
        return "no verdict"
    better, worse = d.high < 0, d.low > 0
    if higher_is_better:
        better, worse = worse, better
    return "**better**" if better else "**worse**" if worse else "did not beat it"


def _counts(lost: dict[str, int]) -> str:
    return "; ".join(f"{reason} {count:,}" for reason, count in lost.items()) or "none"
