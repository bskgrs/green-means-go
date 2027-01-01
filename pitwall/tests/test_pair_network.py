"""When the pair network trains, and what it says before that."""

from types import SimpleNamespace

import numpy as np
import pytest

from pitwall.forecast import AHEAD, GAP, Paper

pytest.importorskip("torch")

from pitwall.models import pair_network  # noqa: E402


@pytest.mark.parametrize(("first", "every", "expected"),
                         [(1, 4, [1, 5, 9]), (2, 3, [2, 5, 8]), (6, 2, [6, 8, 10])])
def test_first_training_and_rhythm_are_apart(monkeypatch, first, every, expected):
    """The second race has no pairs: it counts for the rhythm, and teaches nothing."""
    monkeypatch.setattr(pair_network, "FIRST_RACES", first)
    monkeypatch.setattr(pair_network, "EVERY", every)
    races = iter(range(1, 11))

    def sheet(*_, **__):
        size = 0 if next(races) == 2 else 3
        return SimpleNamespace(moments=[None] * size,
                               answers={AHEAD: np.ones((size, 3)), GAP: np.ones((size, 3))})

    monkeypatch.setattr(pair_network, "pair_sheet", sheet)
    net = pair_network.PairNetwork()
    net.racing = net.form = SimpleNamespace(update=lambda weekend: None)
    monkeypatch.setattr(net, "_describe", lambda *_: {"rows": np.zeros((3, 2))})
    trained = []

    def train():
        trained.append(net.seen)
        net.networks, net.trained_on = ["trained"], net.seen

    monkeypatch.setattr(net, "_train", train)
    for _ in range(10):
        assert net.silent == (not trained)
        net.update(SimpleNamespace(race=None), {"pair": Paper([], {}, {})})
    assert trained == expected and len(net.races) == 9
    assert np.isnan(pair_network.PairNetwork().predict(None, "pair", [None] * 2)[AHEAD]).all()
