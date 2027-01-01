"""Nine real race weekends: a small exam run, calls within the time limit, and leakage."""

import time
from pathlib import Path

import numpy as np
import pytest

from pitwall.data.store import Store
from pitwall.decide.call import NO_CALL, PIT_NOW, STAY_OUT, Strategist
from pitwall.exam.leakage import Learned, check
from pitwall.exam.record import from_result
from pitwall.exam.run import available
from pitwall.exam.select import MODELS, Candidate, Chosen, engine
from pitwall.exam.walk import Walk
from pitwall.forecast import AHEAD, GAP, HORIZONS, KINDS, LEVELS, PASSED
from pitwall.models import finish, pair_network, pit_states, sequence, stack
from pitwall.models.form import Form
from pitwall.models.mixture import Mixture, Settings
from pitwall.models.stack import READER
from pitwall.sim.engine import Racing

ROOT = Path(__file__).parent
STORE = Store(ROOT / "fixtures", ROOT.parent / "seasons")
RACES = [(year, i) for year in (2024, 2025, 2026) for i in range(3)]
SECONDS_PER_CALL = 2.0


class Before:
    """What had been learned before each race, walking through all nine in order."""

    def __init__(self):
        self.learned, self.records = {}, []


@pytest.fixture(scope="module")
def before():
    """The network is barely trained here: these tests are about the path, not the quality."""
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(sequence, "FIRST_STEPS", 15)
        patch.setattr(sequence, "UPDATE_STEPS", 15)
        patch.setattr(stack, "FIRST_RACES", 1)
        patch.setattr(pit_states, "FIRST_RACES", 1)
        patch.setattr(pair_network, "FIRST_RACES", 1)
        patch.setattr(pair_network, "STEPS", 15)
        patch.setattr(pair_network, "GROUPS", 1)
        patch.setattr(stack, "FIRST_LIVE_RACES", 2)
        yield _walk()


def _walk() -> Before:
    kept, walk, racing = Before(), Walk(STORE, available(), 2), Racing()
    model, form = finish.Finish(), Form()
    everything = Candidate("all", (*MODELS, READER), Settings(stacked=True))
    chosen = Chosen(everything, {GAP: "tyre_logistic"})
    mixture = Mixture(chosen.candidate.settings)
    walk_through = walk.run([2024, 2025, 2026])
    for (year, place), result in zip(RACES, walk_through, strict=True):
        if place == 0:
            racing.fit(list(walk.finished))
            mixture.new_season()
        kept.learned[year, place] = Learned.of(walk.models, racing, mixture, chosen, (model, form))
        kept.records += engine(iter([from_result(result, place)]), chosen, mixture=mixture)
        teach(model, form, result.weekend, racing)
        racing.update(result.weekend)
        form.update(result.weekend)
    return kept


def teach(model: finish.Finish, form: Form, weekend, racing: Racing) -> None:
    """The fixtures hold no official result: the order on the road stands in for it."""
    full, laps = weekend.race.full, weekend.race.meta.laps
    last = full.cross[np.arange(len(full.done)), full.done]
    order = np.lexsort((last, -full.done))
    place = {int(weekend.race.numbers[row]): (n, True) for n, row in enumerate(order, 1)}
    sheet = finish.describe(weekend, racing, form, finish.laps_asked(laps, laps))
    model.learn(sheet, finish.answers(weekend, sheet, place))


def test_small_exam(before):
    records = [r for r in before.records if r.year == 2024]
    assert len(records) == 3
    for record in records:
        for kind, targets in KINDS.items():
            asked = len(record.asked[kind])
            assert asked > 50
            for name, forecast in record.forecasts[kind].items():
                if name == READER and record is records[0]:
                    assert np.isnan(forecast[AHEAD]).all()  # not trained yet, and says so
                    continue
                for target in targets:
                    said, shape = forecast[target], (asked, len(HORIZONS[target]))
                    assert np.isfinite(said).all(), name
                    if target == AHEAD:
                        assert said.shape == shape and ((said >= 0) & (said <= 1)).all()
                    else:
                        assert said.shape == (*shape, len(LEVELS))
                        assert (np.diff(said, axis=-1) >= -1e-6).all(), f"{name} quantiles cross"
        front = record.answers["pair"][GAP]
        assert np.nanmean(np.abs(front) < 30) > 0.6


def test_a_car_seen_past_on_the_feed_is_mostly_ahead_five_laps_later(before):
    records = [r for r in before.records if r.year < 2026]
    passed = np.concatenate([r.described[PASSED] for r in records])
    ahead = np.concatenate([r.answers["pair"][AHEAD][:, 0] for r in records])
    assert (passed == 1).sum() >= 10
    assert np.nanmean(ahead[passed == 1]) < 0.6 < np.nanmean(ahead[passed == 0])


@pytest.mark.parametrize(("year", "place"), RACES)
def test_calls_are_legal_and_quick(before, year, place):
    weekend = STORE.weekend(year, STORE.races(year)[place])
    race, full = weekend.race, weekend.race.full
    strategist = Strategist(before.learned[year, place].copy()[1])
    row = int(np.argmax(full.done))
    strategist.decide(weekend, race.at(full.decision_time(row, 4)), row)  # warm-up
    for lap in range(5, int(full.done[row]), 12):
        begun = time.perf_counter()
        call = strategist.decide(weekend, race.at(full.decision_time(row, lap)), row)
        assert time.perf_counter() - begun < SECONDS_PER_CALL
        assert call.action in (PIT_NOW, STAY_OUT, NO_CALL) and call.reason
        if call.planned_lap is not None:
            assert lap < call.planned_lap < race.meta.laps
            assert call.compound in weekend.season.dry


@pytest.mark.parametrize(("year", "place"), RACES)
def test_nothing_after_the_cutoff_is_used(before, year, place):
    session = STORE.races(year)[place]
    result = check(STORE.weekend(year, session), STORE.tables(year, session["meeting_key"]),
                   before.learned[year, place])
    assert result.moments == 9 and result.forecasts > 200 and result.calls == 9
    assert result.pairs > 0
    assert not result.problems
