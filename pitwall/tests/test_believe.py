"""Weighted worlds say what the forecast says, and nothing changes without one."""

import numpy as np

from pitwall.decide.believe import Belief, weigh, world_weights
from pitwall.decide.orders import Option, compare
from pitwall.exam import believed, known
from pitwall.sim.plan import solve

RNG = np.random.default_rng(5)


def test_shares_move_to_the_forecast():
    pace = RNG.standard_normal(4000)
    ahead = np.column_stack([pace > 0.5, pace + RNG.standard_normal(4000) > 0])
    wanted = np.array([0.6, 0.7])
    weight = weigh(ahead, wanted, doubt=1e-6)
    np.testing.assert_allclose(weight.mean(), 1)
    np.testing.assert_allclose(weight @ ahead / len(ahead), wanted, atol=1e-3)
    assert weight @ pace / len(pace) > pace.mean() + 0.3  # what goes with being ahead moves too


def test_doubt_keeps_part_of_the_simulation():
    ahead = RNG.random((2000, 1)) < 0.3
    near, far = (weigh(ahead, np.array([0.9]), d) @ ahead / 2000 for d in (1e-6, 0.5))
    assert 0.3 < far[0] < near[0] <= 0.9 + 1e-3


def test_agreement_impossible_events_and_missing_forecasts_change_nothing():
    ahead = np.column_stack([np.arange(100) < 40, np.ones(100), np.zeros(100), np.arange(100) < 7])
    weight = weigh(ahead, np.array([0.4, 0.2, 0.9, np.nan]))
    np.testing.assert_allclose(weight, 1, atol=1e-4)


def test_a_forecast_reaches_the_comparison_of_orders():
    """Also from lap 0, where a guard once took the forecast for a missing one."""
    case = known.Case("two cars", "either", laps=14, gaps=(0.0, 1.0), level=(0.0, -0.2),
                      tyre=(1, 2), age=(3, 2), used=(0b010, 0b111))
    belief = believed.Known(np.array([0.0, -0.2]), np.array([0.0, 0.5]), 0.6)
    tyres, grid, _ = known.setup(case)
    plan, world = solve(tyres, 1, 3), belief.worlds(case, 400, np.random.default_rng(0))
    options = [Option(6, 2), Option(1, 2)]
    plain = compare(options, grid, world, plan, 0, 3.0, 1)
    assert (plain.weight == 1).all()
    places = []
    for chance in (0.05, 0.95):
        asked = [Belief(0, 1, 0, np.array([chance, chance, np.nan]))]
        found = compare(options, grid, world, plan, 0, 3.0, 1, asked)
        np.testing.assert_array_equal(found.cost, plain.cost)  # same races, other weights
        places.append(found.mean(found.place)[0])
    assert places[0] > places[1] + 0.3
    beyond = [Belief(0, 1, 10, np.array([0.1, 0.1, 0.1]))]
    assert (world_weights(beyond, grid, world, plan, 1) == 1).all()  # the race ends before
