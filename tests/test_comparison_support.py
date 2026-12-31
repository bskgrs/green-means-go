"""Statistical support semantics; no outcome modelling or causal inference."""
import copy
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest

from green_means_go.comparison_support import (
    POLICY_VERSION, estimands, evaluate_comparison, pair_support, validate_contract,
    build_comparisons, group_diagnostics, write_artifacts,
)
from green_means_go.completed_laps import build_dataset
from green_means_go.eligibility import build_eligibility, write_artifacts as write_eligibility
from green_means_go.recovery import build_recovery, write_artifacts as write_recovery
from test_eligibility import fixture


_validator_spec = importlib.util.spec_from_file_location(
    "task3_5_validator", Path(__file__).resolve().parents[1] / "scripts/validate_task3_5.py")
_validator = importlib.util.module_from_spec(_validator_spec)
_validator_spec.loader.exec_module(_validator)


class ReconciliationTests(unittest.TestCase):
    def fixture(self, field):
        reports, decisions, expected = [], [], []
        keys = ["1:42", "10:42", "4:42", "44:42"]
        status = "SUPPORTED" if field == "supported_keys" else "UNKNOWN"
        for c in estimands("fixture"):
            groups = c["comparison_groups"]["values"]
            reports.append({"estimand_id": c["estimand_id"], "recovery_definition": c["recovery_definition"],
                "comparison_mode": c["comparison_mode"], "groups": groups, "eligible_source_population": 4,
                "group_diagnostics": {g: {"observation_count": 2} for g in groups},
                "support_status": status, "supported_observations": 4 if status == "SUPPORTED" else 0,
                "unsupported_observations": 0, "unknown_observations": 4 if status == "UNKNOWN" else 0})
            for ident in keys:
                driver, lap = ident.split(":")
                decisions.append({"estimand_id": c["estimand_id"],
                    "observation_key": ["fixture", driver, int(lap)], "support_status": status})
            row = {"definition": c["recovery_definition"], "mode": c["comparison_mode"], "groups": groups,
                "eligible_source": 4, "group_counts": [2, 2], "support_status": status,
                "supported": 4 if status == "SUPPORTED" else 0, "unsupported": 0,
                "unknown": 4 if status == "UNKNOWN" else 0, "supported_keys": [], "unknown_keys": []}
            row[field] = keys.copy()
            expected.append(row)
        return reports, decisions, {"results": expected}

    def test_membership_order_is_nonsemantic(self):
        for field in ("supported_keys", "unknown_keys"):
            with self.subTest(field=field):
                self.assertTrue(_validator.compare_source_audit(*self.fixture(field))["matches"])

    def test_missing_or_extra_membership_fails(self):
        for field in ("supported_keys", "unknown_keys"):
            for change in ("missing", "extra"):
                with self.subTest(field=field, change=change):
                    reports, decisions, reference = self.fixture(field)
                    members = reference["results"][0][field]
                    if change == "missing":
                        members.pop()
                    else:
                        members.append("99:42")
                    result = _validator.compare_source_audit(reports, decisions, reference)
                    self.assertFalse(result["matches"])
                    self.assertIn(field, result["differences"][0]["differences"])

    def test_duplicate_membership_fails_on_either_or_both_sides(self):
        for field in ("supported_keys", "unknown_keys"):
            for side in ("production", "independent_audit", "both"):
                with self.subTest(field=field, side=side):
                    reports, decisions, reference = self.fixture(field)
                    if side in ("production", "both"):
                        decisions.append(copy.deepcopy(decisions[0]))
                    if side in ("independent_audit", "both"):
                        reference["results"][0][field].append("1:42")
                    result = _validator.compare_source_audit(reports, decisions, reference)
                    self.assertFalse(result["matches"])
                    self.assertEqual(result["differences"][0]["differences"][field]["reason"],
                                     "duplicate_membership_keys")


def contract(mode="between_driver", recovery="R0"):
    return next(c for c in estimands("fixture") if c["comparison_groups"]["values"] == ["HARD", "MEDIUM"]
                and c["comparison_mode"] == mode and c["recovery_definition"] == recovery)


def observation(driver="1", lap=2, compound="HARD", **updates):
    value = {"key": ["fixture", driver, lap], "driver_number": driver, "driver_code": driver,
             "source_stint": 1, "compound": compound, "tyre_age": 2, "lap_number": lap,
             "lap_start": 100, "lap_end": 190, "preceding_episode": "fixture:sc:1",
             "rainfall_context": False, "recovery_definition": "R0", "eligibility_status": "eligible",
             "source_row_index": int(driver)*100+lap, "source_snapshot_hash": "synthetic",
             "eligibility_reason_codes": [], "quality_flags": [], "source_flags": {}}
    value.update(updates)
    return value


def pair():
    return [observation(), observation("2", compound="MEDIUM")]


class ComparisonSupportTests(unittest.TestCase):
    def test_supported_joint_context(self):
        rows, report = evaluate_comparison(pair(), contract())
        self.assertEqual(report["support_status"], "SUPPORTED")
        self.assertEqual([r["population_status"] for r in rows], ["INCLUDED", "INCLUDED"])

    def test_absent_group_is_known_unsupported(self):
        _, report = evaluate_comparison(pair()[:1], contract())
        self.assertEqual(report["support_status"], "UNSUPPORTED")
        self.assertEqual(report["reason_code"], "support.group_absent")

    def test_presence_alone_not_support(self):
        values = pair()
        values[1]["preceding_episode"] = "other"
        self.assertEqual(evaluate_comparison(values, contract())[1]["support_status"], "UNSUPPORTED")

    def test_marginal_overlap_not_joint_support(self):
        values = [observation("1", 2, tyre_age=2),
                  observation("1", 3, tyre_age=3, lap_start=190, lap_end=280),
                  observation("2", 2, "MEDIUM", tyre_age=3),
                  observation("2", 3, "MEDIUM", tyre_age=2, lap_start=190, lap_end=280)]
        report = evaluate_comparison(values, contract())[1]
        self.assertEqual(report["marginal_overlap_ranges"]["tyre_age"]["intersection"], [2.0, 3.0])
        self.assertEqual(report["support_status"], "UNSUPPORTED")

    def test_partial_support_keeps_outside_rows(self):
        values = pair() + [observation("3", 2, "HARD", tyre_age=50)]
        rows, report = evaluate_comparison(values, contract())
        self.assertEqual(len(rows), 3)
        self.assertEqual(report["supported_observations"], 2)
        self.assertEqual(report["unsupported_observations"], 1)
        self.assertEqual(report["target_coverage"], "PARTIAL")

    def test_between_driver_only_not_within(self):
        self.assertEqual(evaluate_comparison(pair(), contract())[1]["support_status"], "SUPPORTED")
        self.assertEqual(evaluate_comparison(pair(), contract("within_driver"))[1]["support_status"], "UNSUPPORTED")

    def test_within_driver_contract_without_contemporaneous_requirement(self):
        c = contract("within_driver")
        c["support_variables"]["interval_overlap"] = False
        c["support_variables"]["bounded_distance"] = []
        values = [observation(), observation("1", 3, "MEDIUM", lap_start=190, lap_end=280)]
        self.assertEqual(evaluate_comparison(values, c)[1]["support_status"], "SUPPORTED")
        self.assertEqual(evaluate_comparison(values, contract("within_driver"))[1]["support_status"], "UNKNOWN")

    def test_same_driver_stint_required_only_for_that_estimand(self):
        c = contract("within_driver_stint")
        c["support_variables"]["interval_overlap"] = False
        c["support_variables"]["bounded_distance"] = []
        values = [observation(), observation("1", 3, "MEDIUM", source_stint=2)]
        self.assertEqual(evaluate_comparison(values, c)[1]["support_status"], "UNSUPPORTED")
        values[1]["source_stint"] = 1
        self.assertEqual(evaluate_comparison(values, c)[1]["support_status"], "SUPPORTED")

    def test_missing_age_unknown_not_false(self):
        values = pair()
        values[1]["tyre_age"] = None
        rows, report = evaluate_comparison(values, contract())
        self.assertEqual(report["support_status"], "UNKNOWN")
        self.assertEqual(report["unknown_observations"], 2)
        self.assertTrue(all(r["support_status"] == "UNKNOWN" for r in rows))

    def test_known_failure_dominates_missing_age(self):
        values = pair()
        values[1].update(tyre_age=None, preceding_episode="other")
        self.assertEqual(evaluate_comparison(values, contract())[1]["support_status"], "UNSUPPORTED")

    def test_known_support_with_other_unknown_candidates(self):
        values = pair() + [observation("3", 2, "HARD", tyre_age=None)]
        report = evaluate_comparison(values, contract())[1]
        self.assertEqual(report["support_status"], "SUPPORTED")
        self.assertEqual(report["target_coverage"], "UNKNOWN")
        self.assertEqual(report["unknown_observations"], 1)

    def test_unavailable_traffic_if_required_unknown(self):
        c = contract()
        c["support_variables"]["required_unavailable"] = ["traffic_exposure"]
        self.assertEqual(evaluate_comparison(pair(), c)[1]["support_status"], "UNKNOWN")

    def test_exact_weather_stratum(self):
        values = pair()
        values[1]["rainfall_context"] = True
        report = evaluate_comparison(values, contract())[1]
        self.assertEqual(report["support_status"], "UNSUPPORTED")
        self.assertTrue(all(c["presence"] == "one_group" for c in report["exact_cells"]))

    def test_unknown_weather_not_dry(self):
        values = pair()
        values[1]["rainfall_context"] = None
        self.assertEqual(evaluate_comparison(values, contract())[1]["support_status"], "UNKNOWN")

    def test_exact_time_endpoint_not_overlap(self):
        values = pair()
        values[1].update(lap_start=190, lap_end=280)
        self.assertEqual(evaluate_comparison(values, contract())[1]["support_status"], "UNSUPPORTED")

    def test_missing_time_unknown(self):
        values = pair()
        values[1]["lap_start"] = None
        self.assertEqual(evaluate_comparison(values, contract())[1]["support_status"], "UNKNOWN")

    def test_bounded_distance_with_explicit_synthetic_justification(self):
        c = contract()
        c["support_variables"]["exact"].remove("tyre_age")
        c["support_variables"]["bounded_distance"] = [{"field": "tyre_age", "maximum": 1,
            "justification": "Synthetic boundary test only", "evidence_ref": "synthetic:test"}]
        values = pair()
        values[1]["tyre_age"] = 3
        self.assertEqual(evaluate_comparison(values, c)[1]["support_status"], "SUPPORTED")
        values[1]["tyre_age"] = 4
        self.assertEqual(evaluate_comparison(values, c)[1]["support_status"], "UNSUPPORTED")

    def test_unresolved_bound_yields_unknown(self):
        c = contract()
        c["support_variables"]["bounded_distance"] = [{"field": "tyre_age", "maximum": None}]
        self.assertEqual(evaluate_comparison(pair(), c)[1]["support_status"], "UNKNOWN")

    def test_arbitrary_unjustified_bound_rejected(self):
        c = contract()
        c["support_variables"]["bounded_distance"] = [{"field": "tyre_age", "maximum": 7}]
        with self.assertRaises(ValueError):
            evaluate_comparison(pair(), c)

    def test_recovery_definitions_must_not_mix(self):
        values = pair()
        values[1]["recovery_definition"] = "R1"
        with self.assertRaises(ValueError):
            evaluate_comparison(values, contract())

    def test_all_four_contracts_explicit(self):
        for definition in ("R0", "R1", "R2", "R3"):
            values = pair()
            for r in values:
                r["recovery_definition"] = definition
            self.assertEqual(evaluate_comparison(values, contract(recovery=definition))[1]["recovery_definition"], definition)

    def test_r3_no_slick_groups(self):
        values = [observation(compound="INTERMEDIATE", recovery_definition="R3")]
        report = evaluate_comparison(values, contract(recovery="R3"))[1]
        self.assertEqual(report["support_status"], "UNSUPPORTED")
        self.assertEqual(report["group_diagnostics"]["HARD"]["observation_count"], 0)
        self.assertIsNone(report["group_diagnostics"]["HARD"]["ranges"]["tyre_age"]["min"])

    def test_duplicate_observation_rejected(self):
        with self.assertRaises(ValueError):
            evaluate_comparison(pair() + pair()[:1], contract())

    def test_provenance_and_version(self):
        rows, report = evaluate_comparison(pair(), contract())
        self.assertEqual(report["policy_version"], POLICY_VERSION)
        self.assertTrue(report["estimand_hash"])
        self.assertTrue(all(r["source_snapshot_hash"] and r["source_row_index"] for r in rows))

    def test_order_is_deterministic(self):
        self.assertEqual(evaluate_comparison(pair(), contract()), evaluate_comparison(list(reversed(pair())), contract()))

    def test_no_input_mutation(self):
        values, c = pair(), contract()
        before = copy.deepcopy((values, c))
        evaluate_comparison(values, c)
        self.assertEqual((values, c), before)

    def test_dependence_not_effective_sample_size(self):
        report = evaluate_comparison(pair(), contract())[1]
        self.assertIsNone(report["effective_sample_size"])
        self.assertEqual(report["group_diagnostics"]["HARD"]["driver_count"], 1)
        self.assertEqual(report["precision_adequacy"], "UNKNOWN")
        self.assertIn("singleton_supported_group", report["warnings"])

    def test_all_feasible_witnesses_no_matching_assignment(self):
        values = pair() + [observation("3", 2, "MEDIUM")]
        rows, _ = evaluate_comparison(values, contract())
        self.assertEqual(len(rows[0]["witnesses"]), 2)
        self.assertTrue(all(r["weight"] is None for r in rows))

    def test_future_weights_represented_not_invented(self):
        for rule in ("unweighted", "equal_observation", "future_cluster_aware", "future_target_population", "future_balancing"):
            c = contract()
            c["weighting_rule"] = rule
            rows, report = evaluate_comparison(pair(), c)
            self.assertEqual(report["weighting_rule"], rule)
            self.assertTrue(all(r["weight"] is None for r in rows))

    def test_causal_contract_rejected(self):
        c = contract()
        c["causal_interpretation_permitted"] = True
        with self.assertRaises(ValueError):
            evaluate_comparison(pair(), c)

    def test_ineligible_distinct_from_unsupported(self):
        values = pair()
        values[0]["eligibility_status"] = "ineligible"
        rows, report = evaluate_comparison(values, contract())
        self.assertIsNone(rows[0]["support_status"])
        self.assertEqual(rows[0]["reason_code"], "population.ineligible")
        self.assertEqual(report["support_status"], "UNSUPPORTED")

    def test_unknown_eligibility_not_known_absence(self):
        values = pair()
        values[0]["eligibility_status"] = "unknown"
        self.assertEqual(evaluate_comparison(values, contract())[1]["support_status"], "UNKNOWN")

    def test_missing_compound_possible_group(self):
        values = pair()
        values[1]["compound"] = None
        self.assertEqual(evaluate_comparison(values, contract())[1]["support_status"], "UNKNOWN")

    def test_wrong_session_rejected(self):
        c = contract()
        c["target_population"]["session_id"] = "other"
        with self.assertRaises(ValueError):
            evaluate_comparison(pair(), c)

    def test_absent_dimensions_not_presence_only(self):
        c = contract()
        c["support_variables"]["exact"] = []
        c["support_variables"]["interval_overlap"] = False
        with self.assertRaises(ValueError):
            evaluate_comparison(pair(), c)

    def test_source_stint_numbers_not_global_clusters(self):
        self.assertEqual(group_diagnostics(pair())["driver_source_stint_count"], 2)

    def test_integration_no_historical_mutation(self):
        source = fixture(Compound="HARD")
        source["laps"]["rows"].append(dict(source["laps"]["rows"][0], DriverNumber="2", Compound="MEDIUM"))
        laps, _ = build_dataset(source)
        base, _ = build_eligibility(laps, source)
        recovery, _ = build_recovery(laps, source)
        before = copy.deepcopy((laps, base, recovery))
        decisions, reports, contracts = build_comparisons(laps, base, recovery)
        self.assertEqual(len(contracts), 36)
        self.assertEqual(len(decisions), 72)
        self.assertEqual((laps, base, recovery), before)

    def test_provenance_mismatch_rejected(self):
        source = fixture()
        laps, _ = build_dataset(source)
        base, _ = build_eligibility(laps, source)
        recovery, _ = build_recovery(laps, source)
        recovery[0]["source_snapshot_hash"] = "wrong"
        with self.assertRaises(ValueError):
            build_comparisons(laps, base, recovery)

    def test_artifacts_deterministic_and_preserve_history(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = fixture(Compound="HARD")
            source["laps"]["rows"].append(dict(source["laps"]["rows"][0], DriverNumber="2", Compound="MEDIUM"))
            laps, _ = build_dataset(source)
            (root / "source_snapshot.json").write_text(json.dumps(source), encoding="utf-8")
            (root / "completed_laps.json").write_text(json.dumps(laps), encoding="utf-8")
            write_eligibility(root / "base", root / "completed_laps.json", root / "source_snapshot.json")
            write_recovery(root / "recovery", root / "completed_laps.json", root / "source_snapshot.json")
            before = {str(p.relative_to(root)): p.read_bytes() for p in root.rglob("*.json")}
            for name in ("a", "b"):
                write_artifacts(root / name, root, root / "base", root / "recovery")
            for file in (root / "a").iterdir():
                self.assertEqual(file.read_bytes(), (root / "b" / file.name).read_bytes())
            self.assertTrue(all((root / name).read_bytes() == value for name, value in before.items()))
            with self.assertRaises(ValueError):
                write_artifacts(root / "a", root, root / "base", root / "recovery")


if __name__ == "__main__":
    unittest.main()
