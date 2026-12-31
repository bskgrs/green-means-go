from copy import deepcopy
from fractions import Fraction
from hashlib import sha256
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from validate_task9_phase_a import fixture_record, synthetic_fixture
from validate_task9_phase_b import independent_reference, ROOT, run_acceptance
from green_means_go.task9_experiment.decimal_numeric import IntegrityStop
from green_means_go.task9_experiment.schemas import canonical_bytes as issuance_bytes
from green_means_go.task9_experiment.sensitivity import (
    bind_diagnostics, canonical_bytes, diagnose, enumerate_blocks,
    sensitivity_schema, validate_diagnostics)


class SensitivityTests(unittest.TestCase):
    def setUp(self):
        self.source = fixture_record()

    def test_full_enumeration_count(self):
        d = diagnose(self.source)
        self.assertEqual(len(d["blocks"]), 11 * 12 // 2)
        self.assertEqual(len({tuple(b["removed_residual_keys"]) for b in d["blocks"]}), 66)

    def test_b1(self):
        blocks = [b for b in diagnose(self.source)["blocks"] if b["b"] == 1]
        self.assertEqual(len(blocks), 11)
        self.assertEqual([b["start_position"] for b in blocks], list(range(1, 12)))

    def test_b2(self):
        blocks = [b for b in diagnose(self.source)["blocks"] if b["b"] == 2]
        self.assertEqual(len(blocks), 10)
        self.assertTrue(all(b["origin_lap_span"][1] == b["origin_lap_span"][0] + 1 for b in blocks))

    def test_longer_blocks(self):
        for b in range(3, 12):
            self.assertEqual(sum(x["b"] == b for x in diagnose(self.source)["blocks"]), 12 - b)

    def test_complete_removal_null(self):
        last = diagnose(self.source)["blocks"][-1]
        self.assertEqual(last["remaining_m"], 0)
        self.assertEqual(last["status"], "EMPTY_REMAINDER")
        self.assertIsNone(last["quantile_changes"])
        self.assertIsNone(last["ranks"])
        self.assertIsNone(last["rank_spacing"])
        self.assertEqual(last["tail_geometry"], [])

    def test_empty_summary_is_null(self):
        rows = [s for s in diagnose(self.source)["summaries"] if s["b"] == 11]
        self.assertEqual(len(rows), 3)
        for s in rows:
            self.assertEqual((s["attempted"], s["defined"], s["undefined"]), (1, 0, 1))
            self.assertIsNone(s["maximum_absolute_change_decimal_s"])

    def test_counterfactual_failure_not_hidden(self):
        b = next(x for x in diagnose(self.source)["blocks"] if x["b"] == 10)
        self.assertFalse(b["counterfactual_screen"]["would_admit"])
        self.assertIn("SINGLE_RESIDUAL_NO_TAIL_RESOLUTION", b["counterfactual_screen"]["reasons"])
        self.assertIsNotNone(b["quantile_changes"])

    def test_anchor_fixed(self):
        d = diagnose(self.source)
        self.assertTrue(all(b["anchor_decimal_s"] == self.source["prediction"]["b0_anchor_decimal_s"] for b in d["blocks"]))

    def test_hand_exact_change(self):
        b = diagnose(self.source)["blocks"][0]
        self.assertEqual([q["signed_change_decimal_s"] for q in b["quantile_changes"]], ["0", "0", "0"])
        # Removing the first ten leaves residual 10: old residual quantiles 1,5,9.
        b = next(b for b in diagnose(self.source)["blocks"] if b["b"] == 10 and b["start_position"] == 1)
        self.assertEqual([q["signed_change_decimal_s"] for q in b["quantile_changes"]], ["9", "5", "1"])

    def test_partial_ties_admitted(self):
        r = fixture_record(synthetic_fixture([-1] + [0] * 4 + [1] * 5 + [2]))
        d = diagnose(r)
        self.assertEqual(d["status"], "COMPLETE")
        self.assertEqual(independent_reference(r, d)["status"], "PASS")

    def test_collapsed_counterfactual_kept(self):
        r = fixture_record(synthetic_fixture([-1] + [0] * 11 + [1, 2, 3, 4]))
        self.assertTrue(r["decision"]["issued"])
        d = diagnose(r)
        collapsed = [b for b in d["blocks"] if "COLLAPSED_TAIL_RANGE" in b["counterfactual_screen"]["reasons"] and b["remaining_m"] > 0]
        self.assertTrue(collapsed)
        self.assertTrue(all(b["quantile_changes"] is not None for b in collapsed))

    def test_gaps_do_not_join(self):
        f = synthetic_fixture(range(15))
        f["b0"] = [r for r in f["b0"] if r["origin_lap"] not in (3, 7)]
        r = fixture_record(f)
        self.assertTrue(r["decision"]["issued"])
        d = diagnose(r)
        self.assertEqual([run["residual_count"] for run in d["sequence_runs"]], [2, 3, 8])
        self.assertEqual(len(d["blocks"]), 3 + 6 + 36)
        self.assertFalse(any(b["remaining_m"] == 0 for b in d["blocks"]))
        self.assertEqual(independent_reference(r, d)["blocks_verified"], 45)

    def test_no_value_sorted_adjacency(self):
        f = synthetic_fixture(list(reversed(range(11))))
        r = fixture_record(f)
        d = diagnose(r)
        self.assertEqual(d["blocks"][0]["removed_residual_keys"], [r["residual_history"]["residual_keys"][0]])

    def test_singleton_original_abstains(self):
        r = fixture_record(synthetic_fixture([1]))
        d = diagnose(r)
        self.assertEqual(d["status"], "NOT_RUN_ABSTAINED")
        self.assertIsNone(d["blocks"])
        self.assertIsNone(d["summaries"])
        self.assertEqual(d["original_m"], 1)

    def test_empty_original_abstains(self):
        d = diagnose(fixture_record(synthetic_fixture([])))
        self.assertEqual(d["status"], "NOT_RUN_ABSTAINED")
        self.assertIsNone(d["blocks"])
        self.assertEqual(d["original_m"], 0)

    def test_tied_original_abstains(self):
        d = diagnose(fixture_record(synthetic_fixture([0] * 15)))
        self.assertIsNone(d["blocks"])

    def test_input_immutability(self):
        before, saved = issuance_bytes(self.source), deepcopy(self.source)
        d = diagnose(self.source)
        self.assertEqual(saved, self.source)
        self.assertEqual(before, issuance_bytes(self.source))
        d["blocks"].pop()
        self.assertEqual(before, issuance_bytes(self.source))
        self.assertEqual(saved["decision"], self.source["decision"])

    def test_no_source_diagnostic_fields_filled(self):
        diagnose(self.source)
        self.assertEqual(self.source["sensitivity"]["status"], "PENDING_AT_ISSUANCE")
        self.assertIsNone(self.source["sensitivity"]["diagnostic_ref"])
        self.assertIsNone(self.source["sensitivity"]["diagnostic_sha256"])

    def test_deterministic_roundtrip(self):
        a = canonical_bytes(diagnose(self.source))
        self.assertEqual(a, canonical_bytes(json.loads(a)))
        self.assertEqual(a, canonical_bytes(diagnose(deepcopy(self.source))))

    def test_binding_actual_hashes(self):
        d = diagnose(self.source)
        index = bind_diagnostics(self.source, d, "sensitivity.json")
        self.assertEqual(index["issuance_sha256"], sha256(issuance_bytes(self.source)).hexdigest())
        self.assertEqual(index["diagnostic_sha256"], sha256(canonical_bytes(d)).hexdigest())

    def test_wrong_run_binding_rejected(self):
        d = diagnose(self.source)
        wrong = deepcopy(self.source)
        wrong["identity"]["experiment_id"] = "OTHER_SYNTHETIC"
        with self.assertRaisesRegex(IntegrityStop, "BINDING"):
            bind_diagnostics(wrong, d, "sensitivity.json")

    def test_diagnostic_mutation_rejected(self):
        d = diagnose(self.source)
        d["blocks"][0]["quantile_changes"][0]["signed_change_decimal_s"] = "9"
        with self.assertRaisesRegex(IntegrityStop, "CONTENT_MISMATCH"):
            validate_diagnostics(self.source, d)

    def test_missing_block_rejected(self):
        d = diagnose(self.source)
        d["blocks"].pop()
        with self.assertRaises(IntegrityStop):
            validate_diagnostics(self.source, d)

    def test_r0_r3_isolation(self):
        for scenario in ("R0", "R1", "R2", "R3"):
            r = fixture_record(synthetic_fixture(scenario=scenario))
            d = diagnose(r)
            self.assertEqual(d["identity"]["R"], scenario)
            self.assertTrue(all(k.endswith("|" + scenario) for b in d["blocks"] for k in b["removed_residual_keys"]))
            self.assertEqual(independent_reference(r, d)["status"], "PASS")

    def test_wrong_r_residual_rejected(self):
        r = deepcopy(self.source)
        r["residual_history"]["residuals"][0]["R"] = "R1"
        with self.assertRaises(IntegrityStop):
            diagnose(r)

    def test_duplicate_input_rejected(self):
        rows = deepcopy(self.source["residual_history"]["residuals"])
        rows.append(deepcopy(rows[0]))
        with self.assertRaisesRegex(IntegrityStop, "DUPLICATE"):
            enumerate_blocks(rows)

    def test_schema_file_matches(self):
        saved = json.loads((ROOT / "docs/task9_schemas/sensitivity.schema.json").read_text())
        self.assertEqual(saved, sensitivity_schema())

    def test_no_inferential_claims(self):
        interpretation = diagnose(self.source)["interpretation"]
        self.assertEqual(interpretation["validation_status"], "NOT_VALIDATED")
        self.assertIsNone(interpretation["selection_threshold"])
        for f in ("confidence_interval", "effective_sample_size", "independence_correction", "calibration_claim"):
            self.assertIs(interpretation[f], False)

    def test_output_root_collision_rejected(self):
        with tempfile.TemporaryDirectory(prefix="task9_b_collision_") as temp:
            with self.assertRaisesRegex(IntegrityStop, "OUTPUT_EXISTS"):
                run_acceptance(Path(temp))

    def test_stop_prevents_later_gates(self):
        class ExpectedFailure(unittest.TestCase):
            def runTest(self):
                self.fail("EXPECTED_PHASE_B_RUNNER_FAILURE")
        with tempfile.TemporaryDirectory(prefix="task9_b_stop_") as temp:
            output = Path(temp) / "expected_stop"
            with patch.object(unittest.defaultTestLoader, "loadTestsFromName", return_value=unittest.TestSuite([ExpectedFailure()])):
                with self.assertRaises(IntegrityStop):
                    run_acceptance(output)
            state = json.loads((output / "gate_state.json").read_text())
            self.assertEqual(state["synthetic_tests"], "FAIL_STOP")
            self.assertTrue(all(v == "NOT_RUN" for k, v in state.items() if k != "synthetic_tests"))
            self.assertFalse((output / "acceptance.json").exists())

    def test_exhaustive_raw_small_runs(self):
        for m in range(1, 9):
            rows = self.source["residual_history"]["residuals"][:m]
            blocks = enumerate_blocks(rows)
            expected = {tuple(r["residual_key"] for r in rows[a:b]) for a in range(m) for b in range(a + 1, m + 1)}
            self.assertEqual({tuple(b["removed_residual_keys"]) for b in blocks}, expected)

    def test_context_boundary_in_raw_enumerator(self):
        rows = deepcopy(self.source["residual_history"]["residuals"][:4])
        for r in rows[2:]:
            r["episode_id"] = "next:episode"
        blocks = enumerate_blocks(rows)
        self.assertEqual(len(blocks), 6)
        self.assertFalse(any(b["b"] > 2 for b in blocks))

    def test_fractional_exact_recomputation(self):
        r = fixture_record(synthetic_fixture([Fraction(i, 1000) for i in range(11)]))
        d = diagnose(r)
        self.assertEqual(independent_reference(r, d)["status"], "PASS")
        b = next(x for x in d["blocks"] if x["b"] == 10 and x["start_position"] == 1)
        self.assertEqual([q["signed_change_decimal_s"] for q in b["quantile_changes"]], ["0.009", "0.005", "0.001"])

    def test_raw_enumerator_order_deterministic(self):
        rows = deepcopy(self.source["residual_history"]["residuals"])
        self.assertEqual(enumerate_blocks(rows), enumerate_blocks(list(reversed(rows))))

    def test_nonpositive_counterfactual_not_clipped(self):
        r = fixture_record(synthetic_fixture([-99] + [0] * 4 + [1] * 5 + [2]))
        self.assertTrue(r["decision"]["issued"])
        d = diagnose(r)
        b = next(b for b in d["blocks"] if b["b"] == 10 and b["start_position"] == 2)
        self.assertEqual([q["prediction_quantile_decimal_s"] for q in b["quantile_changes"]], ["-91", "-91", "-91"])
        self.assertIn("NONPOSITIVE_PREDICTIVE_QUANTILE", b["counterfactual_screen"]["reasons"])
        self.assertFalse(b["counterfactual_screen"]["would_admit"])
        self.assertEqual(independent_reference(r, d)["status"], "PASS")
