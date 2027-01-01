"""One command that checks an installed copy without a GPU and without downloaded data."""

from pathlib import Path

import pytest

SECTIONS = {
    "known right answers": ["tests/test_known_answers.py"],
    "new season, new rules, adapting": ["tests/test_new_season.py"],
    "small real race exam and legal calls": ["tests/test_real_races.py", "-k", "not cutoff"],
    "nothing after the decision moment is used": ["tests/test_real_races.py", "-k", "cutoff"],
    "everything else": ["tests", *(f"--ignore=tests/test_{n}.py" for n in (
        "known_answers", "new_season", "real_races"))],
}


def verify() -> int:
    if not Path("tests").is_dir():
        print("Run this from the repository folder.")
        return 2
    outcome = {}
    for title, choice in SECTIONS.items():
        print(f"\n== {title}", flush=True)
        outcome[title] = pytest.main(["-q", "--no-header", *choice])
    print()
    for title, code in outcome.items():
        print(f"{'passed' if code == 0 else 'FAILED'}  {title}")
    return int(any(outcome.values()))
