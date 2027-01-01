"""Small races with rivals that stop: the search is complete and the answer comes a lap later."""

from dataclasses import replace
from itertools import product

import numpy as np

from pitwall.exam import duel, known
from pitwall.exam.duel import ANSWERS, FIXED, Track, draw, seen


def drive(track, plan):
    state = track.begin()
    for lap, box in enumerate(plan, 1):
        state = track.step(state, lap, box)
        if state is None:
            return np.inf, None
    return track.total(state), state


def test_every_plan_is_searched():
    for seed in range(4):
        race = draw(seed, ANSWERS)
        laps = 5
        short = replace(race, case=replace(race.case, laps=laps),
                        lap=tuple(min(n, laps - 1) for n in race.lap))
        track = Track(short)
        every = [drive(track, plan)[0] for plan in product((None, 0, 1, 2), repeat=laps)]
        assert track.best() == min(every)


def test_without_stopping_rivals_it_is_the_other_simulator():
    for seed in range(4):
        race = draw(seed, FIXED)
        cars = len(race.case.gaps)
        case = replace(race.case, used=(race.case.used[0], *[0b111] * (cars - 1)))
        track = Track(replace(race, case=case, lap=(0,) * cars))
        plan = {3: (case.tyre[0] + 1) % 3}
        cost, _ = drive(track, [plan.get(lap) for lap in range(1, case.laps + 1)])
        assert cost == known.Arena(case, track.events).cost(plan)


def test_a_close_rival_answers_one_lap_later():
    race = draw(1, ANSWERS)
    case = replace(race.case, gaps=(0.0, 1.0), level=(0.0, 0.0), tyre=(1, 1), age=(3, 3),
                   used=(2, 2), laps=8)
    for kind, lap in ((ANSWERS, 3), (FIXED, 7)):
        track = Track(duel.Duel(case, kind, (0, 7), (0, 2)))
        _, state = drive(track, [None, 0, *[None] * 6])
        assert state.last == (2, lap)


def test_the_engine_is_not_told_the_plan():
    race = draw(2, FIXED)
    track, other = Track(race), Track(replace(race, kind=ANSWERS, lap=(1,) * len(race.lap)))
    told = [seen(t, t.begin(), 1) for t in (track, other)]
    assert told[0][0].__dict__ | {"name": ""} == told[1][0].__dict__ | {"name": ""}
    for a, b in zip(vars(told[0][1]).values(), vars(told[1][1]).values(), strict=True):
        np.testing.assert_array_equal(a, b)
