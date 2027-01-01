"""The stacked forecast: silent without a live feed, moved by a pass that the feed has shown."""

import numpy as np
import pytest

from pitwall.forecast import AHEAD, GAP, LEVELS, PASSED, ROWS
from pitwall.models import stack
from pitwall.models.mixture import Mixture, Settings
from pitwall.models.pit_states import CASES, FIRST_RACES, PitStates
from pitwall.models.stack import MEMBERS, READER, TREES, Stack

RNG = np.random.default_rng(3)


def race(live: bool, size: int = 150):
    """The gap decides, and a car that got past has mostly done so for good."""
    gap, passed = RNG.uniform(0, 3, size), RNG.random(size) < 0.2
    ahead = np.where(passed, RNG.random(size) < 0.15, RNG.random(size) < 0.55 + gap / 8)
    truth = np.repeat(ahead[:, None].astype(float), 3, 1)
    truth[:5] = np.nan
    said = {name: {AHEAD: np.repeat(0.55 + gap[:, None] / 8, 3, 1)} for name in (READER, *MEMBERS)}
    rows = np.column_stack([gap, RNG.standard_normal((size, 4))])
    seen = passed.astype(float) if live else np.full(size, np.nan)
    stopped = np.repeat(RNG.integers(0, 5, size)[:, None], 3, 1)
    return {ROWS: rows, PASSED: seen}, said, truth, stopped


@pytest.fixture(scope="module")
def taught() -> Stack:
    found = Stack()
    for n in range(24):
        found.learn(*race(live=n >= 12))
    return found


def test_a_pass_on_the_feed_lowers_the_chance(taught):
    described, said, *_ = race(live=True)
    chance = taught.ahead(described, said)
    still = taught.ahead({**described, PASSED: np.zeros(len(chance))}, said)
    passed = described[PASSED] > 0
    np.testing.assert_array_equal(chance[~passed], still[~passed])
    assert (chance[passed] < still[passed]).all() and chance[passed].mean() < 0.35


def test_without_a_feed_step_one_answers(taught):
    described, said, *_ = race(live=False)
    chance = taught.ahead(described, said)
    still = taught.ahead({**described, PASSED: np.zeros(len(chance))}, said)
    np.testing.assert_array_equal(chance, still)
    assert ((chance > 0) & (chance < 1)).all()


def test_before_enough_races_the_members_are_averaged():
    described, said, *answers = race(live=True)
    young = Stack()
    young.learn(described, said, *answers)
    np.testing.assert_allclose(young.ahead(described, said), said[MEMBERS[0]][AHEAD])
    assert len(young.x) < stack.FIRST_RACES


def test_old_forecasts_of_step_one_are_from_before_the_race(taught):
    """Step two learns from what was said then, not from trees that know the answers."""
    described, said, *answers = race(live=True)
    before = taught._first(taught._inputs(described[ROWS], said), said)
    taught.learn(described, said, *answers)
    np.testing.assert_array_equal(taught.live[-1][0], before)


def test_the_mixture_asks_for_the_variables():
    _, said, *_ = race(live=True)
    with pytest.raises(ValueError, match="variables"):
        Mixture(Settings(stacked=True)).combine("pair", said)


def test_a_target_can_take_the_plain_mean_of_named_models():
    flat = np.ones((4, 3, len(LEVELS))) * np.arange(len(LEVELS))
    said = {name: {AHEAD: np.full((4, 3), share), GAP: flat + add}
            for name, share, add in (("a", 0.2, 0.0), ("b", 0.4, 2.0), ("c", 0.9, 50.0))}
    mixture = Mixture(Settings(plain={GAP: ("a", "b")}))
    mixture.losses[GAP, "a"] = np.full(3, 9.0)  # what was learned plays no part here
    np.testing.assert_allclose(mixture.combine("pair", said)[GAP], flat + 1)
    with pytest.raises(ValueError, match="needs"):
        mixture.combine("pair", {"a": said["a"]})


def test_the_pair_network_is_read_by_the_trees_only():
    """Before its first training it says nan; averages must not see it, the trees may."""
    flat = np.ones((4, 3, len(LEVELS))) * np.arange(len(LEVELS))
    said = {"a": {AHEAD: np.full((4, 3), 0.4), GAP: flat},
            READER: {AHEAD: np.full((4, 3), np.nan), GAP: flat * np.nan}}
    mixed = Mixture(Settings()).combine("pair", said)
    np.testing.assert_allclose(mixed[AHEAD], 0.4)
    np.testing.assert_allclose(mixed[GAP], flat)


def test_who_stops_is_learned_and_read_per_horizon():
    """The car in front stays ahead unless it stops; who stops can be seen in one variable."""
    states = PitStates(TREES, (0,))
    for n in range(FIRST_RACES + 1):
        x = RNG.standard_normal((150, 4))
        case = np.stack([x[:, h] > 0 for h in range(3)], 1).astype(int)
        truth = (case == 0).astype(float)
        said = states.inputs(x)
        if n < FIRST_RACES:
            assert np.isnan(said).all()
        states.learn(x, truth, case)
    for h in range(3):
        stops = case[:, h] == 1
        assert said[stops, h, 1].mean() > 0.9 and said[~stops, h, 1].mean() < 0.1
        assert said[stops, h, -1].mean() < 0.1 and said[~stops, h, -1].mean() > 0.9
        np.testing.assert_allclose(said[:, h, :CASES].sum(1), 1)
