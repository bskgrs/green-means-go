"""Synthetic edge-case tests; these do not replace real-session validation."""

import copy
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

import pandas as pd
from fastf1.exceptions import DataNotLoadedError

from green_means_go.completed_laps import (
    build_dataset, capture_session, main, overlaps, source_table,
    validation_report, write_outputs,
)


def lap(**updates):
    result = dict(DriverNumber="1", Driver="VER", Team="Red Bull Racing",
                  LapNumber=2, LapStartTime=100.0, Time=190.0, LapTime=90.0,
                  Sector1Time=30.0, Sector2Time=30.0, Sector3Time=30.0,
                  Compound="MEDIUM", TyreLife=2.0, Stint=1,
                  FreshTyre=True, PitInTime=None, PitOutTime=None,
                  TrackStatus="1", IsAccurate=True, FastF1Generated=False,
                  Deleted=False, DeletedReason=None)
    result.update(updates)
    return result


def snapshot(*laps):
    return {
        "snapshot_schema_version": 1,
        "metadata": dict(session_id="fixture", season=2025, round_number=1,
                         session_type="R", event_name="Synthetic fixture",
                         fastf1_version="fixture", source_session_ref="synthetic:not-real-data"),
        "laps": {"columns": list(lap()), "rows": list(laps)},
        "track_status": {"rows": [{"Time": 0.0, "Status": "1"}]},
        "session_status": {"rows": [{"Time": 0.0, "Status": "Started"}]},
        "weather_data": {"rows": []},
        "race_control_messages": {"rows": []},
    }


class CompletedLapTests(unittest.TestCase):
    def test_confirmed_identity_and_consistency(self):
        source = snapshot(lap())
        good, bad = build_dataset(source)
        self.assertEqual(len(good), 1)
        self.assertEqual(bad, [])
        self.assertEqual(good[0]["sector_sum_error_s"], 0)
        self.assertEqual(good[0]["boundary_duration_error_s"], 0)
        self.assertTrue(all(validation_report(source, good, bad)["checks"].values()))

    def test_no_duration_or_current_lap_time_imputation(self):
        good, bad = build_dataset(snapshot(lap(LapTime=None, current_lap_time=90)))
        self.assertFalse(good)
        self.assertIsNone(bad[0]["lap_time_s"])

    def test_generated_and_unknown_generated_are_not_confirmed(self):
        for generated in (True, None):
            good, bad = build_dataset(snapshot(lap(FastF1Generated=generated)))
            self.assertFalse(good)
            self.assertEqual(bad[0]["completion_status"], "unknown")

    def test_duplicate_keys_quarantine_all_candidates(self):
        good, bad = build_dataset(snapshot(lap(), lap(LapTime=91)))
        self.assertFalse(good)
        self.assertEqual(len(bad), 2)
        self.assertTrue(all("duplicate_driver_lap_key" in row["completion_exclusion_reasons"] for row in bad))

    def test_special_completed_laps_are_preserved(self):
        source = snapshot(lap(PitInTime=180, PitOutTime=105, TrackStatus="1465",
                              Deleted=True, IsAccurate=False))
        source["track_status"]["rows"] = [
            {"Time": 0, "Status": "1"}, {"Time": 110, "Status": "4"},
            {"Time": 130, "Status": "6"}, {"Time": 160, "Status": "5"}]
        good, bad = build_dataset(source)
        self.assertFalse(bad)
        self.assertEqual(good[0]["sc_overlap_s"], 20)
        self.assertEqual(good[0]["vsc_overlap_s"], 30)
        self.assertEqual(good[0]["red_flag_overlap_s"], 30)
        self.assertTrue(good[0]["source_deleted"])
        self.assertTrue(good[0]["is_inlap"])
        self.assertTrue(good[0]["is_outlap"])

    def test_half_open_boundaries_do_not_double_count(self):
        states = [(0, "1"), (100, "4"), (190, "1")]
        self.assertEqual(overlaps(states, 100, 190, {"1", "4"})["4"], 90)
        self.assertEqual(overlaps(states, 190, 200, {"1", "4"})["4"], 0)

    def test_missing_initial_state_and_unknown_code_produce_null(self):
        self.assertIsNone(overlaps([(110, "1")], 100, 190, {"1"}))
        self.assertIsNone(overlaps([(0, "3")], 100, 190, {"1"}))

    def test_missing_tables_do_not_invent_clear_or_dry(self):
        source = snapshot(lap())
        source.update(track_status=None, weather_data=None, session_status=None)
        good, _ = build_dataset(source)
        self.assertIsNone(good[0]["sc_overlap_s"])
        self.assertIsNone(good[0]["rainfall_observed"])
        self.assertIsNone(good[0]["is_restart_lap"])

    def test_missing_start_and_sector_preserve_confirmed_timing(self):
        good, bad = build_dataset(snapshot(lap(LapStartTime=None, Sector2Time=None)))
        self.assertEqual(len(good), 1)
        self.assertFalse(bad)
        self.assertIsNone(good[0]["boundary_duration_error_s"])
        self.assertIsNone(good[0]["sector_sum_error_s"])

    def test_invalid_boundaries_and_nonpositive_times_rejected(self):
        for updates in ({"Time": None}, {"LapTime": 0}, {"LapTime": -1},
                        {"Time": 50}, {"LapNumber": 2.5}, {"DriverNumber": None}):
            good, bad = build_dataset(snapshot(lap(**updates)))
            self.assertFalse(good)
            self.assertEqual(len(bad), 1)

    def test_consistency_errors_are_flags_not_duration_replacements(self):
        good, _ = build_dataset(snapshot(lap(LapTime=95)))
        self.assertEqual(good[0]["lap_time_s"], 95)
        self.assertEqual(good[0]["boundary_duration_error_s"], -5)
        self.assertEqual(good[0]["timing_quality"], "review_required")

    def test_weather_uses_one_real_sample_without_interpolation(self):
        source = snapshot(lap())
        source["weather_data"]["rows"] = [
            {"Time": 90, "AirTemp": 20, "Rainfall": False},
            {"Time": 150, "AirTemp": 22, "Rainfall": True},
            {"Time": 200, "AirTemp": 30, "Rainfall": False}]
        good, _ = build_dataset(source)
        self.assertEqual(good[0]["air_temp_c"], 22)
        self.assertIs(good[0]["rainfall_observed"], True)
        self.assertIsNone(good[0]["track_temp_c"])
        self.assertEqual(good[0]["weather_sample_session_s"], 150)

    def test_driver_scoped_events_and_exact_end_are_filtered(self):
        source = snapshot(lap())
        source["race_control_messages"]["rows"] = [
            {"Time": 110, "Scope": "Driver", "RacingNumber": "1"},
            {"Time": 120, "Scope": "Driver", "RacingNumber": "44"},
            {"Time": 130, "Scope": "Sector", "Sector": 2},
            {"Time": 190, "Scope": "Track"}]
        good, _ = build_dataset(source)
        self.assertEqual(good[0]["race_control_event_refs"], [0, 2])

    def test_same_timestamp_conflicting_status_is_unknown(self):
        source = snapshot(lap())
        source["track_status"]["rows"] = [
            {"Time": 0, "Status": "1"}, {"Time": 0, "Status": "4"}]
        good, _ = build_dataset(source)
        self.assertIsNone(good[0]["sc_overlap_s"])

    def test_nonmonotonic_driver_timing_is_quarantined(self):
        good, bad = build_dataset(snapshot(lap(), lap(LapNumber=3, LapStartTime=50, Time=180)))
        self.assertFalse(good)
        self.assertEqual(len(bad), 2)

    def test_restart_first_lap_for_each_driver_is_flagged(self):
        source = snapshot(lap(), lap(LapNumber=3, LapStartTime=250, Time=340))
        source["session_status"]["rows"] = [
            {"Time": 0, "Status": "Started"}, {"Time": 195, "Status": "Aborted"},
            {"Time": 240, "Status": "Started"}]
        good, _ = build_dataset(source)
        self.assertFalse(good[0]["is_restart_lap"])
        self.assertTrue(good[1]["is_restart_lap"])

    def test_absent_pit_columns_remain_unknown(self):
        source = snapshot(lap())
        source["laps"]["columns"].remove("PitInTime")
        source["laps"]["columns"].remove("PitOutTime")
        good, _ = build_dataset(source)
        self.assertIsNone(good[0]["is_inlap"])
        self.assertIsNone(good[0]["is_outlap"])

    def test_deterministic_without_mutating_source(self):
        source = snapshot(lap())
        original = copy.deepcopy(source)
        self.assertEqual(build_dataset(source), build_dataset(source))
        self.assertEqual(source, original)

    def test_output_refuses_overwrite_and_keeps_snapshot(self):
        source = snapshot(lap())
        good, bad = build_dataset(source)
        report = validation_report(source, good, bad)
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "result"
            write_outputs(path, source, good, bad, report)
            self.assertTrue((path / "source_snapshot.json").exists())
            with self.assertRaises(FileExistsError):
                write_outputs(path, source, good, bad, report)

    def test_race_control_utc_is_aligned_and_original_timestamp_preserved(self):
        session = SimpleNamespace(
            t0_date=pd.Timestamp("2025-03-16T04:00:00"),
            race_control_messages=pd.DataFrame([{
                "Time": pd.Timestamp("2025-03-16T04:02:00"), "Scope": "Track"}]))
        result = source_table(session, "race_control_messages", pd)
        self.assertEqual(result["rows"][0]["Time"], 120.0)
        self.assertEqual(result["rows"][0]["TimeUtc"], "2025-03-16T04:02:00+00:00")
        self.assertEqual(result["time_alignment"], "session_seconds")

    def test_timezone_aware_message_and_naive_fastf1_origin_align(self):
        session = SimpleNamespace(
            t0_date=pd.Timestamp("2025-03-16T04:00:00"),
            race_control_messages=pd.DataFrame([{
                "Time": pd.Timestamp("2025-03-16T07:02:00+03:00")}]))
        result = source_table(session, "race_control_messages", pd)
        self.assertEqual(result["rows"][0]["Time"], 120.0)

    def test_unloaded_origin_preserves_message_and_unknown_lap_association(self):
        class TimingOnlySession:
            race_control_messages = pd.DataFrame([{
                "Time": pd.Timestamp("2025-03-16T04:02:00"), "Scope": "Track"}])

            @property
            def t0_date(self):
                raise DataNotLoadedError("Telemetry was not loaded")

        normalized = source_table(TimingOnlySession(), "race_control_messages", pd)
        self.assertEqual(len(normalized["rows"]), 1)
        self.assertIsNone(normalized["rows"][0]["Time"])
        self.assertIsNotNone(normalized["rows"][0]["TimeUtc"])
        self.assertEqual(normalized["time_alignment"], "unknown_origin")
        source = snapshot(lap())
        source["race_control_messages"] = normalized
        good, bad = build_dataset(source)
        self.assertEqual(len(good), 1)
        self.assertFalse(bad)
        self.assertIsNone(good[0]["race_control_event_refs"])
        self.assertIn("race_control_context_unknown", good[0]["quality_flags"])

    def test_null_or_nat_origin_is_not_replaced_by_race_start(self):
        for origin in (None, pd.NaT):
            with self.subTest(origin=origin):
                session = SimpleNamespace(t0_date=origin,
                    session_start_time=pd.Timedelta(seconds=10),
                    race_control_messages=pd.DataFrame([{
                        "Time": pd.Timestamp("2025-03-16T04:02:00")}]))
                result = source_table(session, "race_control_messages", pd)
                self.assertIsNone(result["rows"][0]["Time"])

    def test_relative_timing_does_not_require_utc_origin(self):
        class TimingOnlySession:
            track_status = pd.DataFrame([{"Time": pd.Timedelta(seconds=100), "Status": "4"}])

            @property
            def t0_date(self):
                raise AssertionError("Relative timing must not access UTC origin")

        result = source_table(TimingOnlySession(), "track_status", pd)
        self.assertEqual(result["rows"][0]["Time"], 100.0)
        self.assertEqual(result["rows"][0]["Status"], "4")

    def test_capture_records_origin_and_normalization_provenance(self):
        session = SimpleNamespace(t0_date=pd.Timestamp("2025-03-16T04:00:00"),
                                  event={"EventName": "Synthetic fixture"}, api_path="fixture",
                                  laps=pd.DataFrame([{"LapTime": pd.Timedelta(seconds=90)}]))
        captured = capture_session(session, 2025, 1, "R")
        self.assertEqual(captured["metadata"]["source_time_origin_utc"], "2025-03-16T04:00:00+00:00")
        self.assertEqual(captured["metadata"]["normalization_version"], "fastf1-snapshot/1.1.0")
        self.assertEqual(captured["laps"]["rows"][0]["LapTime"], 90)

    def test_cli_requests_telemetry_to_supply_time_origin(self):
        session = Mock()
        with tempfile.TemporaryDirectory() as temp:
            arguments = ["gmg-completed-laps", "--year", "2025", "--round", "1",
                         "--cache", str(Path(temp) / "cache"), "--output", str(Path(temp) / "result")]
            with patch("sys.argv", arguments), patch("fastf1.get_session", return_value=session), \
                 patch("fastf1.Cache.enable_cache"), \
                 patch("green_means_go.completed_laps.capture_session", return_value=snapshot(lap())):
                main()
        session.load.assert_called_once_with(laps=True, telemetry=True, weather=True, messages=True)


if __name__ == "__main__":
    unittest.main()
