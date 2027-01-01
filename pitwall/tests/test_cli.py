"""Commands given what they cannot work with say so in one line."""

import sys
from pathlib import Path

import pytest

from pitwall import cli


@pytest.mark.parametrize("lap", ["0", "-2", "-1000"])
def test_a_call_needs_a_completed_lap(lap, monkeypatch, tmp_path):
    """A negative number used to count from the end of the race."""
    monkeypatch.setattr(sys, "argv", ["pitwall", "--data", str(tmp_path), "decide", "--year",
                                      "2025", "--race", "Any", "--driver", "AAA", "--lap", lap])
    with pytest.raises(SystemExit, match="at least one completed lap"):
        cli.main()


@pytest.mark.parametrize("command", ["page", "report"])
@pytest.mark.parametrize("begun", [True, False])
def test_without_an_exam_page_and_report_say_what_to_run(command, begun, monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)
    if begun:
        Path(cli.RESULTS, "2025").mkdir(parents=True)
    monkeypatch.setattr(sys, "argv", ["pitwall", command])
    with pytest.raises(SystemExit, match="pitwall select"):
        cli.main()
