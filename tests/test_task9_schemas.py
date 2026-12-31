from copy import deepcopy
from fractions import Fraction
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from green_means_go.task9_experiment.decimal_numeric import IntegrityStop, SAFE_INTEGER
from green_means_go.task9_experiment.schemas import (canonical_bytes, forecast_schema, hash_record,
                                                    validate_manifest_binding, validate_rational, validate_record)
from validate_task9_phase_a import fixture_record, ROOT, run_acceptance


class SchemaTests(unittest.TestCase):
    def test_roundtrip(self):
        r = fixture_record()
        payload = canonical_bytes(r)
        self.assertEqual(payload, canonical_bytes(json.loads(payload)))
        self.assertFalse(payload.startswith(b"\xef\xbb\xbf"))

    def test_key_order_determinism(self):
        r = fixture_record()
        reverse = {k: r[k] for k in reversed(list(r))}
        self.assertEqual(canonical_bytes(r), canonical_bytes(reverse))

    def test_hash_determinism(self):
        self.assertEqual(hash_record(fixture_record()), hash_record(fixture_record()))

    def test_schema_file_identity(self):
        saved = json.loads((ROOT / "docs/task9_schemas/forecast.schema.json").read_text())
        self.assertEqual(saved, forecast_schema())

    def test_missing_extra_fields(self):
        r = fixture_record()
        del r["prediction"]["q50_decimal_s"]
        with self.assertRaises(IntegrityStop):
            validate_record(r)
        r = fixture_record()
        r["prediction"]["extra"] = None
        with self.assertRaises(IntegrityStop):
            validate_record(r)

    def test_decimal_float_rejected(self):
        r = fixture_record()
        r["prediction"]["q10_decimal_s"] = 156.0
        with self.assertRaises(IntegrityStop):
            validate_record(r)

    def test_decimal_noncanonical_rejected(self):
        r = fixture_record()
        r["prediction"]["q10_decimal_s"] = "156.00"
        with self.assertRaises(IntegrityStop):
            validate_record(r)

    def test_integer_rational_wrong_types(self):
        for n in (True, 1.0, "1", None):
            with self.assertRaises(IntegrityStop):
                validate_rational({"numerator": n, "denominator": 10})

    def test_integer_rational_capacity(self):
        with self.assertRaises(IntegrityStop):
            validate_rational({"numerator": 1, "denominator": SAFE_INTEGER + 1})

    def test_rational_not_reduced(self):
        for rational in ({"numerator": 2, "denominator": 4}, {"numerator": 0, "denominator": 2}, {"numerator": 1, "denominator": -1}):
            with self.assertRaises(IntegrityStop):
                validate_rational(rational)

    def test_big_rational_allowed_only_audit(self):
        r = {"numerator": "-41", "denominator": "17592186044416000"}
        self.assertEqual(validate_rational(r, audit=True), Fraction(-41, 17592186044416000))
        with self.assertRaises(IntegrityStop):
            validate_rational(r)

    def test_audit_grammar_rejects(self):
        for n, d in (("-0", "1"), ("01", "2"), ("+1", "2"), ("1", "0"), ("1", "-2"), ("1", "02"), ("1e2", "1"), (" 1", "2"), ("2", "4"), (1, "2")):
            with self.assertRaises(IntegrityStop):
                validate_rational({"numerator": n, "denominator": d}, audit=True)

    def test_audit_value_mismatch_stops(self):
        r = fixture_record()
        r["residual_history"]["residuals"][0]["binary_reconstruction_difference_s"] = {"numerator": "1", "denominator": "1"}
        with self.assertRaisesRegex(IntegrityStop, "AUDIT_VALUE"):
            validate_record(r)

    def test_count_mismatch_stops(self):
        r = fixture_record()
        r["residual_history"]["m"] += 1
        with self.assertRaises(IntegrityStop):
            validate_record(r)

    def test_future_provenance_stops(self):
        r = fixture_record()
        r["origin"]["field_provenance"][0]["source_event_time"] = "2401"
        with self.assertRaisesRegex(IntegrityStop, "CUTOFF"):
            validate_record(r)

    def test_target_provenance_stops(self):
        r = fixture_record()
        r["origin"]["field_provenance"][0]["availability_class"] = "D"
        with self.assertRaisesRegex(IntegrityStop, "PROHIBITED"):
            validate_record(r)

    def test_status_promotion_stops(self):
        r = fixture_record()
        r["interpretation"]["validation_status"] = "VALIDATED"
        with self.assertRaises(IntegrityStop):
            validate_record(r)

    def test_source_binding_fail_closed(self):
        with tempfile.TemporaryDirectory(prefix="task9_contract_") as temp:
            p = Path(temp) / "contract"
            p.write_bytes(b"x")
            with self.assertRaises(IntegrityStop):
                validate_manifest_binding(temp, {"contract": "0" * 64})
            with self.assertRaises(IntegrityStop):
                validate_manifest_binding(temp, {"../outside": "0" * 64})

    def test_sequential_stop_behavior(self):
        class ExpectedFailure(unittest.TestCase):
            def runTest(self):
                self.fail("INTENTIONAL_RUNNER_SELF_TEST")
        calls = []
        def load(name):
            calls.append(name)
            return unittest.TestSuite([ExpectedFailure()])
        with tempfile.TemporaryDirectory(prefix="task9_stop_selftest_") as temp:
            output = Path(temp) / "expected_stop"
            with patch.object(unittest.defaultTestLoader, "loadTestsFromName", load):
                with self.assertRaises(IntegrityStop):
                    run_acceptance(output)
            state = json.loads((output / "gate_state.json").read_text())
            self.assertEqual(calls, ["test_task9_decimal_numeric"])
            self.assertEqual(state["decimal_numeric"], "FAIL_STOP")
            self.assertTrue(all(v == "NOT_RUN" for k, v in state.items() if k != "decimal_numeric"))
            self.assertFalse((output / "acceptance.json").exists())

    def test_numeric_state_mismatch_stops(self):
        r = fixture_record()
        r["decision"]["numeric_computable"] = None
        with self.assertRaisesRegex(IntegrityStop, "PIPELINE_STATE"):
            validate_record(r)
