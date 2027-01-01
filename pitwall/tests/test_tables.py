"""Tables of the report from invented results whose answer is known beforehand."""

import numpy as np
import polars as pl
import pytest

from pitwall.exam import tables
from pitwall.exam.record import Record
from pitwall.exam.report import readme_table
from pitwall.exam.results import Results
from pitwall.exam.variants import FIRST_TRACK, VARIANTS, said_by
from pitwall.forecast import AHEAD, HORIZONS, PASSED, ROWS, WHO_STOPPED
from pitwall.models.stack import MEMBERS, READER

RACES = 12


def pairs(**offsets: float) -> pl.DataFrame:
    """The chance is off by the offset; race n has 10 n questions, so races must be equalised."""
    parts = []
    for order in range(1, RACES + 1):
        for ahead in (5, 10, 15):
            size = 10 * order
            truth = np.arange(size) % 2
            parts.append(pl.DataFrame({
                "order": np.full(size, order, dtype=np.int8), "circuit": [f"C{order}"] * size,
                "target": [AHEAD] * size, "ahead": np.full(size, ahead, dtype=np.int8),
                "lap": np.arange(size), "driver": np.full(size, 4), "behind": np.full(size, 9),
                "truth": truth.astype(float),
                **{f"{m}/p50": np.abs(truth - off - (order == 1) * 0.2)
                   for m, off in offsets.items()}}))
    return pl.concat(parts)


def finishes() -> pl.DataFrame:
    parts = []
    for version, model, off in [(v, m, o) for v in ("updated", "frozen", "season only")
                                for m, o in (("engine", 0.1), ("regression", 0.2),
                                             ("simulation", 0.1))]:
        for order in range(1, RACES + 1):
            for target in ("place", "win", "podium", "points", "retired", "stop within 5",
                           "stop within 10"):
                for quarter in range(4):
                    parts.append({"order": order, "circuit": f"C{order}", "version": version,
                                  "target": target, "model": model, "lap": 10 * quarter,
                                  "quarter": quarter, "car": 7, "chance": off, "happened": 0.0,
                                  "loss": off ** 2, "inside": 1.0})
    parts.append({**parts[0], "target": "did not start", "car": 99, "loss": None})
    return pl.DataFrame(parts)


@pytest.fixture(scope="module")
def results(tmp_path_factory):
    found = Results(tmp_path_factory.mktemp("results"))
    found.write("forecasts", pairs(engine=0.1, same_order=0.3))
    found.write("forecasts_frozen", pairs(engine=0.1))
    found.write("forecasts_season_only", pairs(engine=0.5))
    found.write("variants", pairs(**{"chosen setting": 0.1, "a race counts half after 24":
                                           0.05}))
    found.write("old_engine", pairs(engine=0.15)[::-1])  # another order of rows is fine
    found.write("finish", finishes())
    return found


def test_every_race_counts_one(results):
    table = results.table("forecasts")
    wanted = np.full(RACES, 0.1 ** 2)
    wanted[0] = 0.3 ** 2
    np.testing.assert_allclose(tables.who_ahead(table, "engine"), wanted)


def test_main_measure_with_and_without_the_races_seen_before(results):
    lines = tables.main_measure(results, {"same_order": "order stays"}, ["C1"])
    text = "\n".join(lines)
    assert "all races** (12 races; engine 0.01667)" in text
    assert "never looked at before: the primary result** (11 races; engine 0.01000)" in text
    rows = {line.split(" | ")[0].strip("| "): line for line in lines if line.startswith("| ")}
    assert "better**" in rows["order stays"] and "12 of 12" in text
    assert "worse**" in rows["a race counts half after 24"]
    assert "+0.00000" in rows["engine, frozen before the season"]
    assert "not shown" in rows["engine, frozen before the season"]
    assert "chosen setting" not in text


def test_a_misspelt_race_is_an_error_and_an_empty_group_is_said(results):
    with pytest.raises(tables.MismatchError, match="Melburne"):
        tables.main_measure(results, {}, ["C1", "Melburne"])
    text = "\n".join(tables.main_measure(results, {}, [f"C{n}" for n in range(1, RACES + 1)]))
    assert "never looked at before: the primary result**: none" in text


def test_tables_with_other_questions_are_refused(results, tmp_path):
    table = results.table("forecasts")
    old = results.table("old_engine")
    tables.same_questions(table, old, "old")
    for bad, message in ((old[1:], "1 questions missing, 0 unknown"),
                         (pl.concat([old, old[:1]]), "twice"),
                         (old.with_columns(behind=pl.lit(8)), "missing"),
                         (old.with_columns(truth=1 - pl.col("truth")), "answers differ")):
        with pytest.raises(tables.MismatchError, match=message):
            tables.same_questions(table, bad, "old")
    alone = Results(tmp_path)
    for name in ("forecasts", "forecasts_frozen", "forecasts_season_only", "variants"):
        alone.write(name, results.table(name))
    with pytest.raises(tables.MismatchError, match="old engine has not answered"):
        tables.main_measure(alone, {}, [])


def test_a_model_that_stays_silent_is_an_error(results):
    table = results.table("forecasts").with_columns(
        pl.when(pl.col("lap") == 3).then(None).otherwise(pl.col("same_order/p50"))
        .alias("same_order/p50"))
    with pytest.raises(tables.MismatchError, match="same_order left questions"):
        tables.who_ahead(table, "same_order")


def test_a_part_is_written_once_and_a_broken_one_again(tmp_path):
    found = Results(tmp_path / "exam")
    found.write("lost", {"left": "by a broken run"})
    found.write("forecasts", pairs(engine=0.1), {"lost": {"car": 1}})
    assert found.json("lost") == {"car": 1} and not list(found.folder.glob("*.draft"))
    with pytest.raises(FileExistsError):
        found.write("forecasts", pairs(engine=0.2))
    hidden = Results(found.folder, ("C1", "C2")).table("forecasts")
    assert hidden["circuit"].n_unique() == RACES - 2


def test_the_first_track_ignores_the_live_places():
    made, rng = records(), np.random.default_rng(1)
    for record in made:  # whoever was passed is behind for good
        record.described[PASSED] = (rng.random(120) < 0.3).astype(float)
        record.answers["pair"][AHEAD][record.described[PASSED] > 0] = 0
    last, passed = made[-1], made[-1].described[PASSED] > 0
    first = said_by(FIRST_TRACK, made, 2051)[-1]
    later = said_by("without pit states and pair network", made, 2051)[-1]
    assert last.order == 9
    np.testing.assert_array_equal(first[~passed], later[~passed])
    assert later[passed].mean() < first[passed].mean()


def test_by_number_shows_the_first_race_alone(results):
    lines = tables.by_number(results)
    first = next(line for line in lines if line.startswith("| race 1 |"))
    assert first.split(" | ")[1:4] == ["0.0900", "0.0900", "0.4900"]
    assert sum(line.startswith("| races 9 on |") for line in lines) == 2


def test_finish_table(results):
    text = "\n".join(tables.finish(results))
    assert "| win | before the start | 0.0100 | 0.0400 | 0.0100 |" in text
    assert "next stop within 5 laps | in the race" in text
    assert "next stop within 5 laps | before the start" not in text
    assert "C1 car 99" in text and "said 10%, was 0% (48)" in text


def records() -> list[Record]:
    """Two seasons of six races; in the second one the gap means the opposite."""
    rng, found = np.random.default_rng(4), []
    for year in (2050, 2051):
        for order in range(1, 10):
            x = rng.standard_normal((120, 3))
            truth = np.repeat(((x[:, 0] > 0) == (year == 2050)).astype(float)[:, None], 3, 1)
            said = {m: {AHEAD: np.full((120, 3), 0.5)} for m in (READER, *MEMBERS)}
            found.append(Record(year, f"C{order}", order, {}, {"pair": {
                AHEAD: truth, WHO_STOPPED: np.zeros((120, 3), dtype=int)}}, np.zeros(120, bool),
                {}, {"pair": said}, {ROWS: x, PASSED: np.full(120, np.nan)}))
    return found


def test_forgetting_helps_when_the_world_turns_around():
    made = records()
    last = {name: np.mean((said_by(name, made, 2051)[-1] - made[-1].answers["pair"][AHEAD]) ** 2)
            for name in ("chosen setting", "earlier seasons count half",
                         "last trees of this season only")}
    assert last["last trees of this season only"] < last["earlier seasons count half"] \
        < last["chosen setting"]


def test_a_variant_answers_from_earlier_races_only():
    made = records()
    for name in VARIANTS:
        said = said_by(name, made, 2051)
        for later in made[-3:]:
            later.answers["pair"][AHEAD] = 1 - later.answers["pair"][AHEAD]
        again = said_by(name, made, 2051)
        for later in made[-3:]:
            later.answers["pair"][AHEAD] = 1 - later.answers["pair"][AHEAD]
        for a, b in zip(said[:-2], again[:-2], strict=True):
            np.testing.assert_array_equal(a, b)


def test_a_race_without_questions_is_named_and_left_out_everywhere(results, tmp_path):
    def empty_third(table: pl.DataFrame) -> pl.DataFrame:
        return table.with_columns(pl.when(pl.col("order") == 3).then(pl.lit("gap"))
                                  .otherwise(pl.col("target")).alias("target"))

    found = Results(tmp_path / "exam")
    for name in ("forecasts", "forecasts_frozen", "forecasts_season_only", "variants",
                 "old_engine"):
        found.write(name, empty_third(results.table(name)))
    found.write("finish", results.table("finish"))
    text = "\n".join(tables.main_measure(found, {}, ["C1"]))
    assert "No question could be asked in: C3." in text and "nan" not in text
    assert f"all races** ({RACES - 1} races" in text
    assert "nan" not in "\n".join(tables.by_number(found))
    assert f"old engine, {RACES - 1} races" in tables.summary(found, [])[0][3]


def test_readme_rows_of_two_seasons_stay_on_their_question(results):
    class Season:
        def __init__(self, seen: list[str]) -> None:
            self.seen = seen

        def summary(self) -> list[tuple]:
            return tables.summary(results, self.seen)

    lines = readme_table({"2050": Season([]), "2051": Season(["C1"])}).split("\n")
    primary, everything = lines[2], lines[3]
    assert "primary" in primary and primary.count("| - ") == 3 and "11 races" in primary
    assert everything.count("12 races") == 2
    assert "Only the row marked primary" in lines[-1]
    for line in lines[4:-2]:  # both seasons hold the same invented finish
        cells = [cell.strip() for cell in line.strip("|").split("|")]
        assert cells[2:5] == cells[5:8]
    assert readme_table({}).count("\n") == 1


def test_old_engine_table_leaves_out_races_without_an_answer(tmp_path):
    def season(offset: float) -> pl.DataFrame:
        parts = []
        for target in HORIZONS:
            part = pairs(engine=offset).with_columns(
                pl.lit(target).alias("target"),
                *[pl.col("engine/p50").alias(f"engine/{name}") for name in ("p10", "p90", "crps")])
            parts.append(part.filter((pl.col("order") != 3) | (target == AHEAD)))
        return pl.concat(parts)

    found = Results(tmp_path / "exam")
    found.write("forecasts", season(0.1))
    found.write("old_engine", season(0.2))
    lines = tables.against_old(found)
    assert "nan" not in "\n".join(lines)
    assert "races with an answer" not in lines[2]
    assert all(f"({RACES - 1} races with an answer)" in line for line in lines[3:])
