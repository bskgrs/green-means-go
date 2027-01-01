"""Forecasts locked before the result: late, second and changed ones are refused."""

from datetime import UTC, datetime, timedelta

import pytest

from pitwall.exam.register import Register, RegisterError

START = datetime(2041, 3, 1, 13, tzinfo=UTC)


def book(path, minutes):
    return Register(path, lambda: START + timedelta(minutes=minutes))


def test_a_forecast_is_kept_and_the_first_one_counts(tmp_path):
    path = tmp_path / "register.jsonl"
    book(path, -60).write("2041 Alpha", "grid", START, {"win": {"T01": 0.6}}, "v1")
    book(path, -30).write("2041 Beta", "grid", START, {"win": {"T01": 0.5}}, "v1")
    with pytest.raises(RegisterError, match="already"):
        book(path, -10).write("2041 Alpha", "grid", START, {"win": {"T01": 1.0}}, "v1")
    assert [e["forecast"]["win"]["T01"] for e in Register(path).entries()] == [0.6, 0.5]


def test_after_the_start_it_is_too_late(tmp_path):
    with pytest.raises(RegisterError, match="too late"):
        book(tmp_path / "r.jsonl", 0).write("2041 Alpha", "grid", START, {}, "v1")
    assert not (tmp_path / "r.jsonl").exists()


@pytest.mark.parametrize("change", ["edit", "remove", "swap"])
def test_changes_show(tmp_path, change):
    path = tmp_path / "register.jsonl"
    for i, name in enumerate(("Alpha", "Beta", "Gamma")):
        book(path, i - 60).write(name, "grid", START, {"win": {"T01": 0.5}}, "v1")
    lines = path.read_text().splitlines()
    path.write_text("\n".join({
        "edit": [lines[0].replace("0.5", "0.9"), *lines[1:]],
        "remove": [lines[0], lines[2]], "swap": [lines[1], lines[0], lines[2]]}[change]) + "\n")
    with pytest.raises(RegisterError, match="changed"):
        Register(path).entries()
