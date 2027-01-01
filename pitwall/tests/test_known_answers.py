"""D: small invented races with a known right answer."""

import math
from dataclasses import replace

import numpy as np
import pytest

from pitwall.exam import known
from pitwall.sim.parts import pressure
from pitwall.sim.plan import solve
from pitwall.sim.race import Order, _Running, simulate


@pytest.mark.parametrize("case", known.CASES, ids=lambda c: c.name)
def test_right_call(case):
    result = known.grade(case)
    assert result["as_built"], "the case no longer tests what its name says"
    assert result["plan_legal"]
    assert result["engine"] == result["right"]
    assert result["loss"] < 0.05


def test_random_races_without_luck():
    rng = np.random.default_rng(9)
    results = [known.grade(replace(known.random_case(rng), chance=0.0,
                                   laps=int(rng.integers(6, 11)))) for _ in range(60)]
    assert all(r["plan_legal"] for r in results)
    assert np.mean([r["loss"] for r in results]) < 0.1
    assert np.mean([r["engine"] == r["right"] or r["margin"] < 0.05 for r in results]) >= 0.95


def test_random_races_with_safety_cars_beat_simple_policies():
    result = known.regret(np.random.default_rng(5), 25)
    assert result["illegal"] == 0
    assert result["engine"] < 0.5 * min(v for k, v in result.items() if k.startswith("fixed"))


def test_no_plan_when_the_rules_cannot_be_met():
    case = known.Case("two compounds needed, one lap left", "later", laps=1)
    assert known.engine_choice(case) is None


def test_full_search_respects_rules():
    case = replace(known.CASES[0], rules=known.Rules(2, 2, 6), laps=12)
    cost, stops = known.Arena(case, [0] * 12).search()
    assert math.isfinite(cost) and len(stops) >= 2
    assert max(np.diff([0, *stops, 12])) <= 6


def test_nobody_gains_time_when_the_car_ahead_pits():
    """Regression: the follower of a stopping leader used to finish at minus infinity."""
    case = known.Case("leader stops, follower would pass", "either", gaps=(0.0, 0.5),
                      level=(0.0, -5.0), tyre=(1, 1), age=(5, 5), used=(0b110, 0b110))
    tyres, grid, sample = known.setup(case)
    order = Order(0, np.full(40, 1), np.full(40, 0), only=True)
    cross = simulate(grid, sample(40), solve(tyres, 1, 5), case.laps, np.random.default_rng(1),
                     (order,))
    own_pace = sum(known.Arena.BASE - 5 + 0.15 * (5 + lap) for lap in range(1, 13))
    np.testing.assert_allclose(cross[:, 1, case.laps], 0.5 + own_pace)


def test_an_illegal_order_is_noticed(monkeypatch):
    """The exam must fail an engine that asks for the tyre the car already used."""
    case = next(c for c in known.CASES if c.name.startswith("last legal"))
    monkeypatch.setattr(known, "engine_choice", lambda case, seed=1: (1, 1))
    result = known.grade(case)
    assert not result["plan_legal"] and math.isinf(result["loss"])


def _lap(case, events=None, orders=(), worlds=1):
    tyres, grid, sample = known.setup(case)
    return simulate(grid, sample(worlds), solve(tyres, 1, max(case.age)), 1,
                    np.random.default_rng(1), orders)[0, :, 1]


THREE = {"laps": 12, "level": (0.0, 0.0, -5.0), "tyre": (1, 1, 1), "age": (0, 0, 0),
         "used": (0b110, 0b110, 0b110), "wear": (0, 0, 0), "offset": (0, 0, 0)}


def test_a_stop_ahead_does_not_open_the_way_past_a_distant_leader():
    case = known.Case("leader, stopping car 20 s back, fast car behind it", "either",
                      gaps=(0.0, 20.0, 20.5), **THREE)
    stop = Order(1, np.array([1]), np.array([0]), only=True)
    assert _lap(case, orders=(stop,))[2] > 20.5 + 85 - 1.0


def test_a_stopping_car_cannot_jump_the_safety_car_queue():
    case = known.Case("queue", "either", gaps=(0.0, 1.0, 2.0), status=2, neutral_laps=1, **THREE)
    stop = Order(1, np.array([1]), np.array([0]), only=True)
    cross = _lap(case, orders=(stop,))
    assert cross[1] >= cross[0] + known.HOLD + case.loss[2] - 1e-9


def test_rivals_make_their_mandatory_stop():
    case = known.Case("rival still needs a second compound", "either", laps=3, gaps=(0.0, 9.0),
                      level=(0.0, 0.0), tyre=(1, 1), age=(3, 3), used=(0b110, 0b010))
    tyres, grid, sample = known.setup(case)
    cross = simulate(grid, sample(50), solve(tyres, 1, 3), 3, np.random.default_rng(1))
    unstopped = 9 + 3 * known.Arena.BASE + sum(0.15 * (3 + n) for n in (1, 2, 3))
    assert (cross[:, 1, 3] > unstopped + 2).all()


def test_an_early_stop_uses_up_the_order():
    """A safety car stop on lap 2 replaces the stop ordered for lap 3."""
    case = known.Case("order", "either", laps=12, age=(9,), used=(0b010,), chance=0.3,
                      loss=(14.0, 9.0, 3.5))
    tyres, grid, sample = known.setup(case)
    order = Order(0, np.full(200, 3), np.full(200, 0))
    race = _Running(grid, sample(200), solve(tyres, 1, 6), np.random.default_rng(1), (order,), 1)
    race.run_lap(1)
    race.run_lap(2)
    early = race.made[:, 0] == 1
    assert 10 < early.sum() < 190
    race.run_lap(3)
    assert (race.made[:, 0] == 1).all()


def test_a_car_alone_is_searched_completely():
    """Four cheap safety car stops beat every plan with three."""
    case = known.Case("four stops", "either", laps=14, age=(8,), wear=(0.399, 0.398, 0.397),
                      loss=(13.0, 6.0, 2.01), offset=(-0.99, 0.0, 0.75))
    events = [2 if lap in (2, 5, 8, 11) else 0 for lap in range(1, 15)]
    cost, stops = known.Arena(case, events).search()
    assert stops == {2: 0, 5: 0, 8: 0, 11: 0}
    assert known.Arena(case, events).cost(stops) == pytest.approx(cost)


def test_a_legal_order_may_need_many_more_stops():
    case = known.Case("one lap per set", "either", laps=5, rules=known.Rules(2, 0, 1))
    assert known.can_finish(case, [0] * 5, 1, 0)


def test_three_cars_never_share_a_finish():
    case = known.Case("two fast cars", "either", laps=2, gaps=(0.0, 0.5, 1.0), ease=0.1,
                      level=(0.0, -0.7, -0.8), tyre=(1, 1, 1), age=(0, 0, 0),
                      used=(0b110,) * 3, wear=(0, 0, 0), offset=(0, 0, 0))
    ours, arena = _lap(case), known.Arena(case, [0, 0])
    np.testing.assert_allclose(ours, arena.lap(arena.start(), 1, None).time)
    assert len(set(ours.round(6))) == 3


def test_without_traffic_the_safety_car_queue_still_holds():
    case = known.Case("queue", "either", gaps=(0.0, 0.5, 1.0), status=2, neutral_laps=1, **THREE)
    tyres, grid, sample = known.setup(case)
    world = replace(sample(1), traffic=False)
    cross = simulate(grid, world, solve(tyres, 1, 1), 1, np.random.default_rng(1))[0, :, 1]
    assert (np.diff(cross) > 0).all()


def test_a_stop_far_down_the_order_still_counts_as_close():
    """Ten cars sit between the stopped car and the one it had just been racing."""
    cross = np.array([[0.0, *np.linspace(2.6, 19.0, 10), 21.0]])
    stopped = np.zeros(cross.shape, dtype=bool)
    stopped[0, -1] = True
    assert pressure(cross, stopped, stopped * 20.0)[1][0, 0]
