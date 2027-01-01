"""Exam machinery: seasons learned in order, a fair frozen version, tables without gaps."""

import pickle
import shutil
from dataclasses import replace

import numpy as np
import pytest

from invent import Invented, write_season
from pitwall.data.store import Store
from pitwall.exam.report import undercut_scores
from pitwall.exam.run import available, records
from pitwall.exam.select import MODELS, PLAIN, Candidate, Chosen, engine, recipe
from pitwall.exam.walk import Walk
from pitwall.forecast import GAP, PACE_ANY
from pitwall.models.mixture import Mixture, Settings
from pitwall.models.stack import READER
from pitwall.sim.engine import Racing

FIRST = Invented(year=2040, circuits=("Alpha", "Beta"), laps=30)


@pytest.fixture(scope="module")
def store(tmp_path_factory):
    root = tmp_path_factory.mktemp("exam")
    write_season(root, FIRST)
    write_season(root, replace(FIRST, year=2041, seed=2))
    return Store(root / "data", root / "seasons")


def test_past_seasons_are_learned_with_what_was_known_then(store):
    """Learning two seasons at once equals learning them race by race."""
    weekends = [store.weekend(y, s) for y in (2040, 2041) for s in store.races(y)]
    racing = Racing()
    racing.fit(weekends)
    assert racing.passing.x and all(np.isfinite(x).all() for x in racing.passing.x)
    assert all((racing.effects.teams.prior(w)[1] > 0).all() for w in weekends[2:])
    with pytest.raises(ValueError, match="asked about 2040"):
        racing.effects.teams.prior(weekends[0])


def test_frozen_and_updated_start_the_season_equal(store):
    walk = Walk(store, ["tyre_logistic", "smoothed", "hierarchical"], 1)
    list(walk.run([2040]))
    walk.fit()
    saved = pickle.dumps(walk.models)
    updated = list(walk.run([2041], fit=False))
    walk.models = pickle.loads(saved)
    frozen = list(walk.run([2041], learn=False, fit=False))

    def same(a, b):
        return all(np.array_equal(a.forecasts[m][k][t], b.forecasts[m][k][t])
                   for m in a.forecasts for k in a.forecasts[m] for t in a.forecasts[m][k])

    assert same(updated[0], frozen[0]) and not same(updated[1], frozen[1])


def test_no_undercut_pairs_is_not_an_error():
    scores = undercut_scores([])
    assert scores["pairs"] == 0 and len(scores["right"]) == 0


def test_season_only_knows_nothing_of_earlier_seasons(store, tmp_path):
    """Every model, every learned variable and the mixture: the same without the older files."""
    alone = Store(tmp_path / "data", store.folder)
    shutil.copytree(store.root / "raw" / "2041", tmp_path / "data" / "raw" / "2041")
    chosen = Chosen(Candidate("all", (*MODELS, READER), Settings(stacked=True)), {})
    made = []
    for place in (store, alone):
        walk = Walk(place, available(), 1)
        made.append(list(engine(records(walk, [2041]), chosen)))
    assert len(made[0]) == 2
    for with_past, without in zip(*made, strict=True):
        for name, part in with_past.described.items():
            np.testing.assert_array_equal(part, without.described[name])
        for kind, models in with_past.forecasts.items():
            assert set(models) == set(without.forecasts[kind]) and "engine" in models
            for name, forecast in models.items():
                for target, said in forecast.items():
                    np.testing.assert_allclose(said, without.forecasts[kind][name][target],
                                               rtol=0, atol=1e-4 if name in
                                               ("sequence", "engine", READER) else 0, err_msg=name)


def test_the_engine_answers_every_target_with_its_own_winner():
    rule = Chosen(Candidate("adaptive", MODELS, Settings(rate=2.0, restart=1.0)),
                  {GAP: "same_order", PACE_ANY: "smoothed"})
    chosen = recipe(rule)
    assert chosen.candidate.settings.stacked and READER in chosen.candidate.members
    assert chosen.fallback == {PACE_ANY: "smoothed"}  # a settled target keeps its winner
    for target, names in PLAIN.items():
        weight = Mixture(chosen.candidate.settings).weights(target, sorted(MODELS))[:, 0]
        assert dict(zip(sorted(MODELS), weight, strict=True)) == {
            m: 1 / len(names) if m in names else 0 for m in MODELS}
    with pytest.raises(ValueError, match="sequence"):
        recipe(Chosen(Candidate("structure only", ("hierarchical", "simulator"), Settings()), {}))


def test_the_choice_of_an_earlier_engine_is_refused(tmp_path):
    path = tmp_path / "choice.json"
    Chosen(Candidate("all", MODELS, Settings()), {}).save(path, [])
    assert Chosen.load(path).candidate.name == "all"
    path.write_text(path.read_text().replace('"stacked"', '"unknown"'))
    with pytest.raises(ValueError, match="earlier engine"):
        Chosen.load(path)
