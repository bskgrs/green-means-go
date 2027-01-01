"""A season with new names and rules needs a season file and data, nothing else."""

import textwrap
from dataclasses import replace

import numpy as np
import pytest

import pitwall.models
from invent import Invented, write_season
from pitwall.data.race import GREEN, SC
from pitwall.data.store import RuleError, Season, Store
from pitwall.decide.call import NO_CALL, PIT_NOW, Strategist
from pitwall.exam.leakage import Learned, check
from pitwall.exam.record import from_result, mix
from pitwall.exam.walk import Walk
from pitwall.forecast import MODELS, P50, PACE
from pitwall.models import finish
from pitwall.models.form import Form
from pitwall.models.mixture import Mixture, Settings
from pitwall.sim.engine import Racing

OLD = Invented(year=2040)
NEW = replace(OLD, year=2041, dry=("PURPLE", "GREEN", "BLACK"), wet=("DAMP", "STORM"),
              system="boost", team="Rocket", first_number=60, seed=2, laps=38, stops=2,
              circuits=("Moon", "Beta", "Mars"),
              rules=(("min_dry_compounds", 3), ("min_stops", 2), ("max_stint_laps", 20)))


@pytest.fixture(scope="module")
def store(tmp_path_factory):
    root = tmp_path_factory.mktemp("seasons")
    write_season(root, OLD)
    write_season(root, NEW)
    return Store(root / "data", root / "seasons")


def open_all(store, year):
    return [store.weekend(year, s) for s in store.races(year)]


@pytest.fixture(scope="module")
def racing(store):
    racing = Racing()
    racing.fit(open_all(store, OLD.year))
    return racing


def drive(strategist, weekend, row, laps):
    """Follow the calls on a car whose recorded race does the same up to the first lap asked."""
    race = weekend.race
    for lap in laps:
        yield lap, strategist.decide(weekend, race.at(race.full.decision_time(row, lap)), row)


def test_calls_obey_new_rules(store, racing):
    names = set(NEW.dry)
    for weekend in open_all(store, NEW.year):
        strategist, full = Strategist(racing), weekend.race.full
        for row in (0, 5):
            for lap, call in drive(strategist, weekend, row, range(4, NEW.laps - 1, 3)):
                if call.action == NO_CALL:
                    assert "rules" in call.reason
                    continue
                compounds = {weekend.race.meta.compounds[c] for c in full.compound[row, 1:lap + 2]}
                made = int(full.changed[row, 2:lap + 2].sum())
                planned = call.planned_lap
                if call.compound:
                    assert call.compound in names
                if planned is None:  # no further stop: the rules are already met
                    assert len(compounds) == 3 and made >= 2
                    assert full.age[row, lap + 1] - 1 + NEW.laps - lap <= 20
                else:
                    assert lap < planned < NEW.laps
                    assert full.age[row, lap + 1] - 1 + planned - lap <= 20
        racing.update(weekend)


def test_finish_of_a_season_unlike_all_before(tmp_path):
    """New names, circuits, tyres and rules, and more cars: forecasts are whole and learn on."""
    larger = replace(NEW, cars=13)
    write_season(tmp_path, OLD)
    write_season(tmp_path, larger)
    store = Store(tmp_path / "data", tmp_path / "seasons")
    racing, form, model = Racing(), Form(), finish.Finish()
    racing.fit(open_all(store, OLD.year))
    for year in (OLD.year, larger.year):
        for weekend in open_all(store, year):
            laps = weekend.race.meta.laps
            sheet = finish.describe(weekend, racing, form, finish.laps_asked(laps, laps))
            if year == larger.year:
                said, late = model.ahead(sheet)["engine"], sheet.quarter > 0
                place = said[finish.PLACE]
                assert ((place >= 0) & (place <= 1)).all() and (np.diff(place, axis=1) >= 0).all()
                assert (place[:, larger.cars - 1:] == 1).all() and (place[:, 0] < 1).all()
                assert np.isfinite(said[finish.RETIRED]).all()
                assert np.isfinite(said[finish.NEXT_STOP][late]).all()
            order = np.argsort(weekend.race.full.cross[:, laps])
            model.learn(sheet, finish.answers(weekend, sheet, {
                int(weekend.race.numbers[row]): (n, True) for n, row in enumerate(order, 1)}))
            form.update(weekend)


def test_last_legal_moment_is_not_missed(tmp_path):
    """A car that has run one compound all race must be called in before it is too late."""
    truth = replace(NEW, stops=0, rules=(("min_dry_compounds", 2),), circuits=("Moon",))
    write_season(tmp_path, truth)
    write_season(tmp_path, OLD)
    store = Store(tmp_path / "data", tmp_path / "seasons")
    racing = Racing()
    racing.fit(open_all(store, OLD.year))
    weekend = open_all(store, truth.year)[0]
    call = Strategist(racing).decide(
        weekend, weekend.race.at(weekend.race.full.decision_time(0, truth.laps - 2)), 0)
    assert call.action == PIT_NOW and call.lap == truth.laps - 1


def test_safety_car_is_seen_and_priced(tmp_path):
    write_season(tmp_path, replace(OLD, neutral=(18, 21)))
    store = Store(tmp_path / "data", tmp_path / "seasons")
    weekend = open_all(store, OLD.year)[0]
    racing = Racing()
    racing.fit([weekend])
    view = weekend.race.at(weekend.race.full.decision_time(0, 19))
    assert view.status == SC
    loss, _ = racing.pit_loss.predict(weekend)
    assert loss[SC] < loss[GREEN]


def test_unknown_rule_is_an_error(tmp_path):
    write_season(tmp_path, replace(NEW, rules=(("refuel_litres", 40),)))
    with pytest.raises(RuleError, match="refuel_litres"):
        Season.load(tmp_path / "seasons" / f"{NEW.year}.toml")


def test_circuit_missing_from_season_file_is_an_error(store):
    session = store.races(NEW.year)[0] | {"circuit_short_name": "Atlantis"}
    with pytest.raises(RuleError, match="Atlantis"):
        store.weekend(NEW.year, session)


TRIAL = '''
    """Trial: remembers every car's lap time of past seasons and learns nothing in between."""
    import numpy as np
    from pitwall.forecast import KINDS, LEVELS, register

    @register
    class Stubborn:
        name, kinds, batched = "stubborn", ("car",), True

        def __init__(self):
            self.level = None

        def fit(self, weekends):
            times = [np.nanmedian(w.race.full.lap_time, axis=1) for w in weekends]
            self.level = np.median(times, axis=0) if times else 90 + 0.08 * np.arange(10)

        def update(self, weekend, papers):
            pass

        def predict(self, weekend, kind, moments):
            level = np.array([self.level[m.row] for m in moments])[:, None, None]
            flat = np.repeat(level + 0.4 * (LEVELS - 0.5), 4, axis=1)
            return {target: flat for target in KINDS[kind]}
'''


def test_reversed_world_moves_the_weights_and_a_model_is_one_file(tmp_path, monkeypatch):
    """The old season makes the stubborn model right; the next season makes it badly wrong."""
    steady = replace(OLD, offset=(0, 0, 0), wear=(0, 0, 0), trend=0, circuits=OLD.circuits[:4])
    turned = replace(steady, year=2041, base=93.0, seed=3,
                     circuits=("New 1", "New 2", "New 3", "New 4"))
    for season in (steady, turned):
        write_season(tmp_path, season)
    folder = tmp_path / "trial"
    folder.mkdir()
    (folder / "stubborn.py").write_text(textwrap.dedent(TRIAL))
    monkeypatch.setattr(pitwall.models, "__path__", [*pitwall.models.__path__, str(folder)])
    walk = Walk(Store(tmp_path / "data", tmp_path / "seasons"), ["stubborn", "last_lap"], 1)
    assert "stubborn" in MODELS
    records = [from_result(r, i) for i, r in enumerate(walk.run([2040, 2041]))]
    mixture, share = Mixture(Settings()), []
    for record in records:
        list(mix([record], mixture.settings, "mix", mixture=mixture))
        share.append(mixture.weights(PACE, ["last_lap", "stubborn"])[1, 0])
    MODELS.pop("stubborn")
    assert share[3] > 0.6, "the stubborn model is the better one in the old season"
    assert share[-1] < 0.1, "and must lose its weight when the world turns"
    last = records[-1]
    truth = last.answers["car"][PACE][:, 0]
    error = np.nanmean(np.abs(last.forecasts["car"]["mix"][PACE][:, 0, P50] - truth))
    stubborn = np.nanmean(np.abs(last.forecasts["car"]["stubborn"][PACE][:, 0, P50] - truth))
    assert error < 0.3 * stubborn


def test_learned_tyres_follow_a_reversed_season(tmp_path):
    """Soft was fastest and wore most; then hard is. The engine must turn its order around."""
    new = replace(OLD, year=2041, offset=OLD.offset[::-1], wear=OLD.wear[::-1], seed=4)
    write_season(tmp_path, OLD)
    write_season(tmp_path, new)
    store = Store(tmp_path / "data", tmp_path / "seasons")
    racing = Racing()
    racing.fit(open_all(store, OLD.year))
    weekends = open_all(store, new.year)

    def wear(weekend):
        prior = racing.effects.prior(weekend)[0]
        return prior[racing_wear()]

    before = wear(weekends[0])
    for weekend in weekends[:-1]:
        racing.update(weekend)
    after = wear(weekends[-1])
    assert before[0] > before[2]
    assert after[0] < after[2]


def racing_wear():
    from pitwall.models.tracker import WEAR
    return slice(WEAR.start - 1, WEAR.start + 2)  # effects do not include the track level


class Cheat:
    """Looks at the next lap."""

    kinds = ("car",)

    def predict(self, weekend, kind, moments):
        return {PACE: np.array([m.race.full.lap_time[m.row, m.lap + 1] for m in moments])}


class Remembering(Cheat):
    """Looks ahead once and repeats itself, so a shared model would hide it."""

    def __init__(self):
        self.said = {}

    def predict(self, weekend, kind, moments):
        key = moments[0].lap, moments[0].row
        self.said.setdefault(key, super().predict(weekend, kind, moments))
        return self.said[key]


class OnTime(Cheat):
    """Looks ahead only on the laps on which the exam asks about neighbours."""

    kinds = ("pair",)

    def predict(self, weekend, kind, moments):
        return {PACE: np.array([m.race.full.cross[m.row, m.lap + 5] if m.lap % 5 == 0 else 0.0
                                for m in moments])}


@pytest.mark.parametrize("cheat", [Cheat, Remembering, OnTime])
def test_leakage_check_catches_a_cheat(store, racing, cheat):
    """The proof is only worth something if it fails for a model that looks ahead."""
    session = store.races(NEW.year)[0]
    weekend = store.weekend(NEW.year, session)
    tables = store.tables(NEW.year, session["meeting_key"])
    caught = check(weekend, tables, Learned.of({"cheat": cheat()}, racing))
    assert {p.split(": ")[1] for p in caught.problems} == {"forecast cheat pace"}


def test_leakage_check_passes_an_honest_engine(store, racing):
    session = store.races(NEW.year)[0]
    tables = store.tables(NEW.year, session["meeting_key"])
    honest = check(store.weekend(NEW.year, session), tables, Learned.of({}, racing))
    assert honest.moments == 9 and honest.calls == 9 and honest.pairs and not honest.problems
