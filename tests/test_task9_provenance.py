from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import tempfile
import unittest

from green_means_go.task9_experiment.decimal_numeric import IntegrityStop, NumberToken
from green_means_go.task9_experiment.provenance import bind_sources, load_bound_sources, reconstruct_residuals
from validate_task9_phase_a import synthetic_fixture, fixture_view, fixture_record


class ProvenanceTests(unittest.TestCase):
    def test_origin_only_projection(self):
        f = synthetic_fixture()
        q = next(q for q in f["origins"] if q["origin_lap"] == 12 and q["R"] == "R0")
        q["target_lap_time"] = "999"
        view = fixture_view(f)
        self.assertNotIn("target_lap_time", view.origin)
        self.assertTrue(all(row["lap_number"] <= 12 for row in view.laps.values()))
        self.assertTrue(all(row["origin_lap"] < 12 for row in view.links.values()))

    def test_cutoff_before_equal(self):
        r = reconstruct_residuals(fixture_view(synthetic_fixture()))["residuals"]
        self.assertEqual(len(r), 11)
        self.assertEqual(sum(x["cutoff_relation"] == "EQUAL" for x in r), 1)
        self.assertEqual(sum(x["cutoff_relation"] == "BEFORE" for x in r), 10)

    def test_future_link_excluded(self):
        f = synthetic_fixture()
        for link in f["links"]:
            if link["origin_lap"] == 11:
                link["target_end_s"] = "2500"
        self.assertEqual(reconstruct_residuals(fixture_view(f))["residuals"], [])

    def test_gap_no_skip(self):
        f = synthetic_fixture()
        f["laps"] = [r for r in f["laps"] if r["lap_number"] != 9]
        h = reconstruct_residuals(fixture_view(f))
        self.assertEqual([r["origin_lap"] for r in h["residuals"]], [10, 11])
        self.assertEqual(h["stop_reason"], "missing_predecessor")

    def test_episode_reset(self):
        f = synthetic_fixture()
        for link in f["links"]:
            if link["origin_lap"] == 9:
                link["episode_id"] = "old:episode"
        self.assertEqual([r["origin_lap"] for r in reconstruct_residuals(fixture_view(f))["residuals"]], [10, 11])

    def test_context_resets(self):
        for field, value in (("compound", "SOFT"), ("source_stint", 2), ("rainfall", True), ("track_status", "4"), ("realized_status", "UNKNOWN")):
            f = synthetic_fixture()
            for link in f["links"]:
                if link["origin_lap"] == 9:
                    link[field] = value
            self.assertEqual(len(reconstruct_residuals(fixture_view(f))["residuals"]), 2)

    def test_age_continuity(self):
        f = synthetic_fixture()
        for link in f["links"]:
            if link["origin_lap"] == 11:
                link["origin_age"] = None
        self.assertEqual(reconstruct_residuals(fixture_view(f))["residuals"], [])

    def test_r_isolation(self):
        f = synthetic_fixture()
        for link in f["links"]:
            if link["R"] == "R1":
                link["realized_status"] = "UNSUPPORTED"
        self.assertEqual(len(reconstruct_residuals(fixture_view(f))["residuals"]), 11)
        f["key"] = f["key"].replace("R0", "R1")
        self.assertEqual(reconstruct_residuals(fixture_view(f))["residuals"], [])

    def test_own_prefix_leakage_stops(self):
        f = synthetic_fixture()
        f["b0"][0]["max_admitted_time_s"] = "201"
        with self.assertRaisesRegex(IntegrityStop, "OWN_PREFIX"):
            fixture_record(f)

    def test_original_b0_source_mismatch_stops(self):
        f = synthetic_fixture()
        f["b0"][0]["historical_binary_forecast_token"] = "101"
        with self.assertRaisesRegex(IntegrityStop, "SOURCE_MISMATCH"):
            fixture_record(f)

    def test_duplicate_identity_stops(self):
        f = synthetic_fixture()
        f["laps"].append(deepcopy(f["laps"][0]))
        with self.assertRaisesRegex(IntegrityStop, "DUPLICATE"):
            fixture_view(f)

    def test_lost_token_stops(self):
        f = synthetic_fixture()
        f["laps"][0]["lap_time_token"] = "100"
        with self.assertRaisesRegex(IntegrityStop, "LOST_SOURCE"):
            fixture_view(f)

    def test_missing_b0_retains_suffix_without_gap_closing(self):
        f = synthetic_fixture()
        f["b0"] = [b for b in f["b0"] if b["origin_lap"] != 5]
        h = reconstruct_residuals(fixture_view(f))
        self.assertEqual(len(h["suffix_lap_keys"]), 12)
        self.assertEqual(len(h["residuals"]), 10)
        self.assertNotIn(5, [r["origin_lap"] for r in h["residuals"]])

    def test_binary_error_integrity(self):
        f = synthetic_fixture()
        f["b0"][0]["historical_binary_error_token"] = "5"
        with self.assertRaisesRegex(IntegrityStop, "BINARY_ERROR_MISMATCH"):
            fixture_record(f)

    def test_hash_bound_loader(self):
        f = synthetic_fixture(errors=())
        data = {k: deepcopy(f[k]) for k in ("laps", "origins", "links", "b0")}
        for lap in data["laps"]:
            lap["LapTime"] = int(lap.pop("lap_time_token"))
        with tempfile.TemporaryDirectory(prefix="task9_synthetic_") as temp:
            path = Path(temp) / "adapter.json"
            path.write_text(json.dumps(data), encoding="utf-8")
            manifest = {"inputs": [{"path": str(path), "sha256": sha256(path.read_bytes()).hexdigest(), "role": "adapter"}],
                        "sessions": ["SYNTHETIC"], "source": f["source"]}
            for field in ("snapshot_sha256", "completed_sha256", "historical_issuance_sha256", "historical_scoring_sha256"):
                manifest["source"][field] = manifest["inputs"][0]["sha256"]
            for field in ("snapshot_path", "completed_path"):
                manifest["source"][field] = str(path)
            loaded = load_bound_sources(manifest)
            self.assertIsInstance(next(iter(loaded.laps.values()))["lap_time_token"], NumberToken)
            path.write_text("{}", encoding="utf-8")
            with self.assertRaisesRegex(IntegrityStop, "HASH_MISMATCH"):
                load_bound_sources(manifest)

    def test_session_driver_isolation(self):
        f = synthetic_fixture()
        for lap in deepcopy(f["laps"]):
            lap["driver_number"] = "2"
            f["laps"].append(lap)
        for lap in deepcopy(f["laps"][:14]):
            lap["session_id"] = "OTHER_SYNTHETIC"
            f["laps"].append(lap)
        view = fixture_view(f)
        self.assertTrue(all(r["driver_number"] == "1" and r["session_id"] == "SYNTHETIC" for r in view.laps.values()))
        self.assertEqual(len(reconstruct_residuals(view)["residuals"]), 11)

    def test_unissued_historical_forecast_is_not_a_residual(self):
        f = synthetic_fixture()
        f["b0"][0]["issued"] = False
        self.assertEqual(len(reconstruct_residuals(fixture_view(f))["residuals"]), 10)
