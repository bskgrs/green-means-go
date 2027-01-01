"""Command line: download, decide, exam and proof."""

import argparse
import json
import sys
from pathlib import Path

DATA, SEASONS = Path("data"), Path("seasons")
# Apart from `results/` itself, where the first version of the engine wrote.
RESULTS = Path("results/stacked")
CHOICE = RESULTS / "choice.json"
YEARS = [2023, 2024, 2025, 2026]


def main() -> None:
    parser = argparse.ArgumentParser(prog="pitwall", description=__doc__)
    parser.add_argument("--data", type=Path, default=DATA, help="folder with the raw archive")
    parser.add_argument("--workers", type=int, default=None)
    commands = parser.add_subparsers(dest="command", required=True)
    add = commands.add_parser("download", help="fetch the raw archive from OpenF1")
    add.add_argument("years", type=int, nargs="*", default=YEARS)
    commands.add_parser("history", help="fetch 2018-2022, which only teach, from two other sources")
    add = commands.add_parser("decide", help="one call for one car")
    for name in ("race", "driver"):
        add.add_argument(f"--{name}", required=True)
    add.add_argument("--year", type=int, required=True)
    add.add_argument("--lap", type=int, required=True, help="last completed lap")
    add = commands.add_parser("foresee", help="write down a forecast before a race starts")
    add.add_argument("--year", type=int, required=True)
    add.add_argument("--race", required=True)
    commands.add_parser("grade", help="score the written forecasts of races that have finished")
    commands.add_parser("select", help="choose the forecast on 2025, once")
    add = commands.add_parser("exam", help="run a season's exam and save it, once")
    add.add_argument("year", type=int)
    add.add_argument("--folder", help="name under results/stacked/, default is the year")
    commands.add_parser("report", help="rebuild all tables from the saved results")
    add = commands.add_parser("page", help="write one web page that replays the saved calls")
    add.add_argument("--out", type=Path, default=RESULTS / "replay.html")
    commands.add_parser("verify", help="tests, leakage, new season and known answers")
    options = parser.parse_args()
    globals()[f"_{options.command}"](options)


def _store(options: argparse.Namespace):
    from pitwall.data.store import Store

    return Store(options.data, SEASONS)


def _download(options: argparse.Namespace) -> None:
    from pitwall.data.openf1 import download

    download(options.data, options.years)


def _history(options: argparse.Namespace) -> None:
    from pitwall.data.history import prepare

    prepare(options.data)


def _decide(options: argparse.Namespace) -> None:
    from pitwall.decide.live import call_for

    call = call_for(_store(options), options.year, options.race, options.driver, options.lap,
                    RESULTS)
    print(json.dumps(call.as_dict(), indent=1))


def _register():
    from pitwall.exam.register import Register

    return Register(RESULTS / "register.jsonl")


def _foresee(options: argparse.Namespace) -> None:
    from pitwall.exam.foresee import foresee

    entry = foresee(_store(options), options.year, options.race, _register(),
                    options.workers or 1)
    print(json.dumps(entry, indent=1))


def _grade(options: argparse.Namespace) -> None:
    from pitwall.exam.foresee import grade

    for row in grade(_store(options), _register()):
        print(json.dumps(row))


def _select(options: argparse.Namespace) -> None:
    from pitwall.exam import ablation, duel, without
    from pitwall.exam.resume import alone
    from pitwall.exam.run import Exam
    from pitwall.exam.select import recipe, select

    if CHOICE.exists():
        sys.exit(f"{CHOICE} exists: the choice has been made.")
    exam = Exam(_store(options), 2025, RESULTS / "2025", options.data / "forecasts",
                options.workers)
    with alone(exam.cache):
        made = exam.walk()
    rule, table = select([r for r in made if r.year >= 2023], 2025)
    chosen = recipe(rule)
    for name, made_by in (
            ("ablation", lambda: {
                "stack": ablation.stack_without(made, 2025),
                "simulation": ablation.simulation_without(exam.store, [2023, 2024, 2025],
                                                          exam.workers),
                "calls": ablation.calls_without_traffic(150, 2025)}),
            # Invented races, no season: what each part of the forecast is worth to the pit call.
            ("without", lambda: without.run(600, exam.workers)),
            ("duel", lambda: duel.run(1500, exam.workers))):
        if not exam.results.has(name):
            exam.results.write(name, made_by())
    chosen.save(CHOICE, table)  # last: a broken run starts again and keeps its finished parts
    print(f"chosen: {chosen.candidate.name}; fallback: {chosen.fallback or 'none'}")


def _exam(options: argparse.Namespace) -> None:
    from pitwall.exam.run import Exam
    from pitwall.exam.select import Chosen

    folder = RESULTS / (options.folder or str(options.year))
    Exam(_store(options), options.year, folder, options.data / "forecasts",
         options.workers).run(Chosen.load(CHOICE))


def _exams(part: str) -> list[Path]:
    """Folders of the exams that have saved this part."""
    if not (found := sorted(p.parent for p in RESULTS.glob(f"*/{part}"))):
        sys.exit(f"No saved exam in {RESULTS}. Run `pitwall select` once, then "
                 "`pitwall exam 2025`.")
    return found


def _report(options: argparse.Namespace) -> None:
    from pitwall.exam import ablation
    from pitwall.exam.report import Report, insert, readme_table

    reports = {}
    for folder in _exams("forecasts.parquet"):
        report = Report(folder)
        text = report.full(f"Exam {folder.name}")
        if report.results.has("ablation"):
            text += "\n## Taking parts out\n\n" + "\n".join(
                ablation.lines(report.results.json("ablation"))) + "\n"
        if report.results.has("duel"):
            text += "\n## What the pit call loses without a part\n\n" + "\n".join(
                ablation.call_lines(*map(report.results.json, ("without", "duel")))) + "\n"
        (folder / "REPORT.md").write_text(text)
        reports[folder.name] = report
        print(f"{folder / 'REPORT.md'} written")
    insert(Path("README.md"), readme_table(reports))
    print("README.md table written")


def _page(options: argparse.Namespace) -> None:
    from pitwall.page import build

    build(_exams("calls.json"), options.out)
    print(f"{options.out} written")


def _verify(options: argparse.Namespace) -> None:
    from pitwall.exam.verify import verify

    sys.exit(verify())
