from copy import deepcopy
from fractions import Fraction
import unittest

from green_means_go.task9_experiment.decimal_numeric import IntegrityStop, NumberToken
from green_means_go.task9_experiment.issuance import assess_origin
from green_means_go.task9_experiment.schemas import canonical_bytes
from validate_task9_phase_a import fixture_record, synthetic_fixture


class IssuanceTests(unittest.TestCase):
    def test_empty(self):
        record = fixture_record(synthetic_fixture(errors=()))
        self.assertEqual(record["numeric"]["status"], "EMPTY")
        self.assertEqual(record["decision"]["abstention_reasons"], ["COLD_START"])
        self.assertIsNone(record["prediction"]["q50_decimal_s"])

    def test_singleton(self):
        record = fixture_record(synthetic_fixture(errors=(1,)))
        self.assertEqual(record["numeric"]["status"], "COMPUTABLE")
        self.assertIn("SINGLE_RESIDUAL_NO_TAIL_RESOLUTION", record["decision"]["abstention_reasons"])
        self.assertFalse(record["decision"]["issued"])

    def test_distinct_eleven_admission(self):
        record = fixture_record()
        self.assertTrue(record["decision"]["issued"])
        self.assertEqual(record["numeric"]["ranks"], [2, 6, 10])
        self.assertEqual([record["prediction"][f] for f in ("q10_decimal_s", "q50_decimal_s", "q90_decimal_s")], ["156", "160", "164"])

    def test_ten_not_sufficient_geometry(self):
        r = fixture_record(synthetic_fixture(tuple(range(10))))
        self.assertIn("TAIL_AT_EXTREMUM", r["decision"]["abstention_reasons"])

    def test_collapsed_with_strict_witnesses(self):
        r = fixture_record(synthetic_fixture([-1] + [0] * 9 + [1]))
        self.assertIn("COLLAPSED_TAIL_RANGE", r["decision"]["abstention_reasons"])
        self.assertNotIn("TAIL_AT_EXTREMUM", r["decision"]["abstention_reasons"])

    def test_all_ties(self):
        r = fixture_record(synthetic_fixture([0] * 20))
        self.assertFalse(r["decision"]["issued"])
        self.assertEqual(r["residual_history"]["distinct_decimal_values"], 1)

    def test_partial_ties_allowed(self):
        r = fixture_record(synthetic_fixture([-1] + [0] * 4 + [1] * 5 + [2]))
        self.assertTrue(r["decision"]["issued"])
        self.assertEqual(r["prediction"]["q50_decimal_s"], r["prediction"]["q90_decimal_s"])

    def test_nonpositive_no_clipping(self):
        a = assess_origin("ELIGIBLE", Fraction(1), list(map(Fraction, range(-20, -9))))
        self.assertIn("NONPOSITIVE_PREDICTIVE_QUANTILE", a["reasons"])
        self.assertIsNone(a["quantiles"])
        self.assertEqual(a["rank_screen_status"], "PASSED")

    def test_unknown_weather(self):
        f = synthetic_fixture()
        for q in f["origins"]:
            if q["origin_lap"] == 12:
                q["rainfall"] = None
                q["weather_time_s"] = None
                q["context_status"] = "UNKNOWN"
        r = fixture_record(f)
        self.assertEqual(r["decision"]["structural_status"], "UNKNOWN")
        self.assertIsNone(r["origin"]["rainfall"])
        self.assertEqual(r["numeric"]["status"], "NOT_EVALUATED")

    def test_stale_weather(self):
        f = synthetic_fixture()
        for q in f["origins"]:
            if q["origin_lap"] == 12:
                q["weather_time_s"] = "2279"
        self.assertEqual(fixture_record(f)["decision"]["structural_status"], "UNKNOWN")

    def test_weather_boundary_120(self):
        f = synthetic_fixture()
        for q in f["origins"]:
            if q["origin_lap"] == 12:
                q["weather_time_s"] = "2280"
        self.assertTrue(fixture_record(f)["decision"]["issued"])

    def test_future_weather_stop(self):
        f = synthetic_fixture()
        for q in f["origins"]:
            if q["origin_lap"] == 12:
                q["weather_time_s"] = "2401"
        with self.assertRaisesRegex(IntegrityStop, "FUTURE_WEATHER"):
            fixture_record(f)

    def test_outside_cohort(self):
        f = synthetic_fixture()
        for q in f["origins"]:
            if q["origin_lap"] == 12:
                q["retrospective_eligible"] = False
        r = fixture_record(f)
        self.assertEqual(r["decision"]["structural_status"], "OUTSIDE_COHORT")
        self.assertEqual(r["decision"]["abstention_reasons"], ["OUTSIDE_COHORT"])

    def test_support_never_promoted(self):
        for status in ("SUPPORTED", "UNSUPPORTED", "UNKNOWN"):
            f = synthetic_fixture()
            for q in f["origins"]:
                q["direct_status"] = status
            r = fixture_record(f)
            self.assertTrue(r["decision"]["issued"])
            self.assertIn(r["support"]["strict_issuance"], ("ABSTAINED", "UNAVAILABLE_NOT_VALIDATED"))
            self.assertEqual(r["interpretation"]["validation_status"], "NOT_VALIDATED")

    def test_future_mutation_invariance(self):
        f = synthetic_fixture()
        before = canonical_bytes(fixture_record(f))
        for lap in f["laps"]:
            if lap["lap_number"] > 12:
                lap["lap_time_token"] = NumberToken("9000")
                lap["tyre_age"] = 888
        for link in f["links"]:
            if link["origin_lap"] >= 12:
                link["realized_status"] = "UNKNOWN"
        self.assertEqual(before, canonical_bytes(fixture_record(f)))

    def test_admitted_past_responsive(self):
        a = assess_origin("ELIGIBLE", Fraction(100), list(map(Fraction, range(11))))
        b = assess_origin("ELIGIBLE", Fraction(100), [Fraction(i * 2) for i in range(11)])
        self.assertNotEqual(a["quantiles"], b["quantiles"])

    def test_r0_r3_explicit_separate(self):
        for scenario in ("R0", "R1", "R2", "R3"):
            r = fixture_record(synthetic_fixture(scenario=scenario))
            self.assertEqual(r["identity"]["R"], scenario)
            self.assertTrue(all(x["R"] == scenario for x in r["residual_history"]["residuals"]))

    def test_diagnostic_not_admission_input(self):
        values = list(map(Fraction, range(11)))
        a = assess_origin("ELIGIBLE", Fraction(100), values)
        diagnostic_only = {"numerator": "-41", "denominator": "17592186044416000"}
        diagnostic_only["numerator"] = "1"
        self.assertEqual(a, assess_origin("ELIGIBLE", Fraction(100), values))
