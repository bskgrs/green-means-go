"""The season files in the repository: complete, with sources, and read for the right race."""

import re
import tomllib
from datetime import UTC, datetime
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest

from pitwall.data.store import Season, Weekend
from pitwall.features import car_names, race_names

FILES = sorted((Path(__file__).parents[1] / "seasons").glob("*.toml"))


@pytest.mark.parametrize("path", FILES, ids=lambda p: p.stem)
def test_teams_and_tyres_are_complete_and_have_sources(path):
    season, raw = Season.load(path), tomllib.loads(path.read_text())
    assert season.year == int(path.stem) and len(season.teams) >= 10
    assert len({team["id"] for team in raw["teams"]}) in (10, 11)  # ids: a renamed team is one
    assert all(team["source"].startswith("https://") for team in raw["teams"])
    for circuit in raw["circuits"]:
        if season.year == 2018:
            assert "nominated" not in circuit  # the tyres had no comparable numbers yet
            continue
        hard, medium, soft = circuit["nominated"]
        assert 0 <= hard < medium < soft <= 6, circuit["name"]
        assert circuit["nominated_source"].startswith("https://")


def race(season: Season, circuit: str, *day: int) -> Weekend:
    start = datetime(*day, 13, tzinfo=UTC).timestamp()
    meta = SimpleNamespace(circuit=circuit, start=start)
    return Weekend(SimpleNamespace(meta=meta), None, season, [])


def test_two_races_at_one_circuit_keep_their_own_tyres():
    season = Season.load(FILES[0].parent / "2020.toml")
    first, second = race(season, "Silverstone", 2020, 8, 2), race(season, "Silverstone", 2020, 8, 9)
    assert (first.nominated, second.nominated) == ((1, 2, 3), (2, 3, 4))
    assert second.hardness == first.hardness + 1 and first.tyre_step == 2
    assert race(season, "Monza", 2020, 9, 6).nominated == (2, 3, 4)
    assert np.isnan(race(season, "Nowhere", 2020, 9, 6).hardness)


def test_every_variable_is_in_the_catalogue():
    text = (Path(__file__).parents[1] / "docs" / "VARIABLES.md").read_text()
    listed = set(re.findall(r"`([a-z0-9_]+)`", text))
    assert not {*car_names(), *race_names()} - listed
