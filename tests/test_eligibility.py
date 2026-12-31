"""Eligibility contracts: descriptive scope, unknowns and immutable provenance."""
import copy
import json
from pathlib import Path
import tempfile
import unittest

from green_means_go.completed_laps import build_dataset, digest
from green_means_go.eligibility import (
    POLICY_VERSION, PROFILES, audit, build_eligibility, combine, criterion,
    evaluate_lap, write_artifacts,
)


def fixture(**updates):
    lap = dict(DriverNumber="1", Driver="VER", Team="Team", LapNumber=2,
               LapStartTime=100.0, Time=190.0, LapTime=90.0,
               Sector1Time=30.0, Sector2Time=30.0, Sector3Time=30.0,
               Compound="MEDIUM", TyreLife=2.0, Stint=1, FreshTyre=True,
               PitInTime=None, PitOutTime=None, TrackStatus="1",
               IsAccurate=True, FastF1Generated=False, Deleted=False, DeletedReason=None)
    lap.update(updates)
    return {"snapshot_schema_version": 1,
            "metadata": dict(session_id="fixture", season=2025, round_number=1,
                             session_type="R", event_name="Synthetic", fastf1_version="fixture",
                             source_session_ref="synthetic:eligibility", normalization_version="fixture"),
            "laps": {"columns": list(lap), "rows": [lap]},
            "track_status": {"rows": [{"Time": 0, "Status": lap["TrackStatus"]}]},
            "session_status": {"rows": [{"Time": 0, "Status": "Started"}]},
            "weather_data": {"rows": [dict(Time=110, AirTemp=20, TrackTemp=25, Humidity=60,
                                             Pressure=1000, WindSpeed=2, WindDirection=90, Rainfall=False)]},
            "race_control_messages": {"rows": []}}


def run(source):
    laps, _ = build_dataset(source)
    decisions, episodes = build_eligibility(laps, source)
    return laps, {r["analysis_profile"]: r for r in decisions}, episodes


class EligibilityTests(unittest.TestCase):
    def test_eligible_clear_lap(self):
        self.assertEqual(run(fixture())[1]["green_flag_pace"]["eligibility_status"], "eligible")

    def test_sc_analysis_specific_decision(self):
        _, result, _ = run(fixture(TrackStatus="4", IsAccurate=False))
        self.assertEqual(result["green_flag_pace"]["eligibility_status"], "ineligible")
        self.assertEqual(result["sc_exposure_description"]["eligibility_status"], "eligible")

    def test_vsc_and_ending_are_exposure(self):
        for code in ("6", "7"):
            result = run(fixture(TrackStatus=code))[1]
            self.assertEqual(result["vsc_exposure_description"]["eligibility_status"], "eligible")
            self.assertEqual(result["green_flag_pace"]["eligibility_status"], "ineligible")

    def test_pit_entry_and_exit(self):
        for field, value in (("PitInTime", 180), ("PitOutTime", 110)):
            result = run(fixture(**{field: value}))[1]
            self.assertEqual(result["pit_context_description"]["eligibility_status"], "eligible")
            self.assertEqual(result["green_flag_pace"]["eligibility_status"], "ineligible")

    def test_deleted_is_profile_specific(self):
        result = run(fixture(Deleted=True, PitInTime=180))[1]
        self.assertEqual(result["green_flag_pace"]["eligibility_status"], "ineligible")
        self.assertEqual(result["pit_context_description"]["eligibility_status"], "eligible")

    def test_inaccurate_is_advisory(self):
        result = run(fixture(IsAccurate=False))[1]["green_flag_pace"]
        self.assertEqual(result["eligibility_status"], "eligible")
        c = next(c for c in result["criteria"] if c["criterion_id"] == "source_accuracy")
        self.assertEqual(c["result"], "fail")
        self.assertFalse(c["required"])

    def test_missing_age_does_not_invent_degradation(self):
        result = run(fixture(TyreLife=None))[1]["source_stint_description"]
        self.assertEqual(result["eligibility_status"], "eligible")
        self.assertIn("tyre_age.unknown", result["reason_codes"])
        self.assertIn("not physical", result["estimand"])

    def test_missing_sector_not_whole_lap_exclusion(self):
        result = run(fixture(Sector1Time=None))[1]["green_flag_pace"]
        self.assertEqual(result["eligibility_status"], "eligible")
        self.assertIn("sector_availability.unknown", result["reason_codes"])

    def test_stale_weather_unknown(self):
        source = fixture()
        source["weather_data"]["rows"][0]["Time"] = 0
        result = run(source)[1]
        self.assertEqual(result["weather_observed_description"]["eligibility_status"], "unknown")
        self.assertEqual(result["green_flag_pace"]["eligibility_status"], "eligible")

    def test_missing_weather_unknown_not_dry(self):
        source = fixture()
        source["weather_data"] = None
        self.assertEqual(run(source)[1]["weather_observed_description"]["eligibility_status"], "unknown")

    def test_unknown_track_context(self):
        source = fixture()
        source["track_status"] = None
        self.assertEqual(run(source)[1]["green_flag_pace"]["eligibility_status"], "unknown")

    def test_status_conflict_unknown(self):
        source = fixture(TrackStatus="4")
        source["track_status"]["rows"][0]["Status"] = "1"
        self.assertEqual(run(source)[1]["sc_exposure_description"]["eligibility_status"], "unknown")

    def test_red_flag_exclusion_not_global(self):
        result = run(fixture(TrackStatus="5"))[1]
        self.assertEqual(result["green_flag_pace"]["eligibility_status"], "ineligible")
        self.assertEqual(result["source_stint_description"]["eligibility_status"], "eligible")

    def test_restart_and_unresolved_recovery(self):
        source = fixture()
        source["session_status"]["rows"] += [{"Time": 20, "Status": "Aborted"}, {"Time": 90, "Status": "Started"}]
        self.assertEqual(run(source)[1]["green_flag_pace"]["eligibility_status"], "ineligible")
        source = fixture()
        source["track_status"]["rows"] += [{"Time": 20, "Status": "4"}, {"Time": 50, "Status": "1"}]
        self.assertEqual(run(source)[1]["green_flag_pace"]["eligibility_status"], "unknown")

    def test_not_applicable_is_explicit(self):
        result = run(fixture())[1]["green_flag_pace"]
        self.assertIn("causal_identification.not_applicable", result["reason_codes"])
        self.assertEqual(result["comparability_status"], "unknown")

    def test_required_fail_dominates_unknown(self):
        self.assertEqual(combine([criterion("a", "unknown", {}, True), criterion("b", "fail", {}, True)]), "ineligible")
        self.assertEqual(combine([criterion("a", "not_applicable", {}, False), criterion("b", "unknown", {}, True)]), "unknown")

    def test_provenance_policy_reasons(self):
        laps, result, _ = run(fixture())
        for row in result.values():
            self.assertEqual(row["policy_version"], POLICY_VERSION)
            self.assertEqual(row["source_snapshot_hash"], laps[0]["source_snapshot_sha256"])
            self.assertTrue(all(c["source_ref"] and c["reason_code"] for c in row["criteria"]))
            self.assertFalse(row["independence_assumed"])

    def test_no_mutation_and_determinism(self):
        source = fixture()
        laps, _ = build_dataset(source)
        before = copy.deepcopy((laps, source))
        a = build_eligibility(laps, source)
        b = build_eligibility(laps, source)
        self.assertEqual(a, b)
        self.assertEqual((laps, source), before)

    def test_mismatched_input_rejected(self):
        source = fixture()
        laps, _ = build_dataset(source)
        laps[0]["lap_time_s"] = 1
        with self.assertRaises(ValueError):
            build_eligibility(laps, source)

    def test_generated_not_promoted(self):
        source = fixture(FastF1Generated=True)
        laps, _ = build_dataset(source)
        with self.assertRaises(ValueError):
            build_eligibility(laps, source)

    def test_episode_marks_quarantined_members(self):
        source = fixture(TrackStatus="4")
        extra = dict(source["laps"]["rows"][0], LapNumber=3, LapStartTime=190, Time=280, LapTime=None)
        source["laps"]["rows"].append(extra)
        _, _, episodes = run(source)
        self.assertTrue(any(e["unconfirmed_member_keys"] and e["membership_status"] == "incomplete" for e in episodes))
        self.assertTrue(all(e["physical_tyre_set_identity"] == "unknown" for e in episodes))

    def test_episode_half_open_end(self):
        source = fixture(TrackStatus="4")
        source["track_status"]["rows"] = [{"Time": 0, "Status": "1"}, {"Time": 190, "Status": "4"}]
        _, _, episodes = run(source)
        self.assertFalse(next(e for e in episodes if e["kind"] == "sc")["confirmed_member_keys"])

    def test_reconciliation_and_null_distribution(self):
        source = fixture(TyreLife=None)
        laps, _ = build_dataset(source)
        decisions, episodes = build_eligibility(laps, source)
        report = audit(laps, decisions, episodes)
        self.assertTrue(all(report["checks"].values()))
        self.assertEqual(len(decisions), len(PROFILES))
        self.assertEqual(report["profiles"]["green_flag_pace"]["important_missingness"]["tyre_life_laps"], 1)

    def test_artifact_hashes_and_refuse_overwrite(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            source = fixture()
            laps, _ = build_dataset(source)
            (root / "snapshot.json").write_text(json.dumps(source), encoding="utf-8")
            (root / "laps.json").write_text(json.dumps(laps), encoding="utf-8")
            for name in ("a", "b"):
                write_artifacts(root / name, root / "laps.json", root / "snapshot.json")
            for file in (root / "a").iterdir():
                self.assertEqual(file.read_bytes(), (root / "b" / file.name).read_bytes())
            with self.assertRaises(ValueError):
                write_artifacts(root / "a", root / "laps.json", root / "snapshot.json")


if __name__ == "__main__":
    unittest.main()
