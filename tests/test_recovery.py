"""Recovery contract tests; synthetic outcomes do not identify physical recovery."""
import copy
import json
from pathlib import Path
import tempfile
import unittest

from green_means_go.completed_laps import build_dataset
from green_means_go.eligibility import build_eligibility
from green_means_go.recovery import POLICY_VERSION, audit, build_recovery, clean_result, write_artifacts
from test_eligibility import fixture


def sequence():
    snapshot = fixture()
    prototype = snapshot["laps"]["rows"][0]
    snapshot["laps"]["rows"] = [dict(prototype, LapNumber=1, LapStartTime=0, Time=100,
                                     LapTime=100, TrackStatus="14")]
    snapshot["laps"]["rows"] += [dict(prototype, LapNumber=n, LapStartTime=100 + (n-2)*90,
                                      Time=100 + (n-1)*90) for n in range(2, 9)]
    snapshot["track_status"]["rows"] = [{"Time": 0, "Status": "1"},
                                          {"Time": 20, "Status": "4"},
                                          {"Time": 100, "Status": "1"}]
    return snapshot


def evaluate(snapshot):
    confirmed, _ = build_dataset(snapshot)
    return build_recovery(confirmed, snapshot)


def decision(snapshot, lap=2, definition="R1", driver="1"):
    return next(r for r in evaluate(snapshot)[0] if r["lap_number"] == lap
                and r["sensitivity_definition"] == definition and r["driver_number"] == driver)


class RecoveryTests(unittest.TestCase):
    def test_r0_first_clean_lap(self):
        self.assertEqual(decision(sequence(), definition="R0")["eligibility_status"], "eligible")

    def test_r1_boundary(self):
        self.assertEqual(decision(sequence(), 2)["recovery_result"], "fail")
        self.assertEqual(decision(sequence(), 3)["recovery_result"], "pass")

    def test_r2_boundary(self):
        self.assertEqual(decision(sequence(), 3, "R2")["recovery_result"], "fail")
        self.assertEqual(decision(sequence(), 4, "R2")["recovery_result"], "pass")

    def test_r3_boundary(self):
        self.assertEqual(decision(sequence(), 4, "R3")["recovery_result"], "fail")
        self.assertEqual(decision(sequence(), 5, "R3")["recovery_result"], "pass")

    def test_candidate_never_its_own_witness(self):
        for row in evaluate(sequence())[0]:
            self.assertTrue(all(k[2] < row["lap_number"] for k in row["recovery"]["witness_keys"]))

    def test_pit_in_breaks_unattained_sequence(self):
        source = sequence()
        source["laps"]["rows"][2]["PitInTime"] = 270
        row = decision(source, 5, "R2")
        self.assertEqual(row["recovery_result"], "fail")
        self.assertTrue(row["recovery"]["sequence_breaks"])
        self.assertEqual(decision(source, 6, "R2")["recovery_result"], "pass")

    def test_pit_out_breaks_unattained_sequence(self):
        source = sequence()
        source["laps"]["rows"][2]["PitOutTime"] = 200
        self.assertEqual(decision(source, 5, "R2")["recovery_result"], "fail")

    def test_latch_survives_later_pit(self):
        source = sequence()
        source["laps"]["rows"][4]["PitInTime"] = 450
        self.assertEqual(decision(source, 5, "R3")["recovery_result"], "pass")
        self.assertEqual(decision(source, 5, "R3")["eligibility_status"], "ineligible")
        self.assertEqual(decision(source, 6, "R3")["recovery_result"], "pass")

    def test_yellow_break_before_attainment(self):
        source = sequence()
        source["track_status"]["rows"] += [{"Time": 190, "Status": "2"}, {"Time": 280, "Status": "1"}]
        source["laps"]["rows"][2]["TrackStatus"] = "2"
        self.assertEqual(decision(source, 5, "R2")["recovery_result"], "fail")

    def test_new_sc_resets_latch(self):
        source = sequence()
        source["track_status"]["rows"] += [{"Time": 350, "Status": "4"}, {"Time": 370, "Status": "1"}]
        source["laps"]["rows"][3]["TrackStatus"] = "14"
        row = decision(source, 5)
        self.assertEqual(row["recovery_result"], "fail")
        self.assertEqual(row["recovery"]["release_session_s"], 370)
        self.assertEqual(decision(source, 6)["recovery_result"], "pass")

    def test_vsc_ending_and_reset(self):
        source = sequence()
        source["track_status"]["rows"] += [{"Time": 330, "Status": "6"}, {"Time": 350, "Status": "7"}, {"Time": 370, "Status": "1"}]
        source["laps"]["rows"][3]["TrackStatus"] = "167"
        self.assertEqual(decision(source, 5)["recovery_result"], "fail")
        self.assertEqual(decision(source, 6)["recovery_result"], "pass")

    def test_composite_sc_vsc_is_continuous(self):
        source = sequence()
        source["track_status"]["rows"][2:] = [{"Time": 100, "Status": "6"}, {"Time": 190, "Status": "7"}, {"Time": 280, "Status": "1"}]
        source["laps"]["rows"][1]["TrackStatus"] = "6"
        source["laps"]["rows"][2]["TrackStatus"] = "7"
        decisions, episodes = evaluate(source)
        self.assertEqual(len(episodes), 1)
        self.assertEqual(decision(source, 4)["recovery_result"], "fail")
        self.assertEqual(decision(source, 5)["recovery_result"], "pass")

    def test_red_restart_procedure_unknown(self):
        source = sequence()
        source["track_status"]["rows"][1]["Status"] = "5"
        source["laps"]["rows"][0]["TrackStatus"] = "15"
        source["session_status"]["rows"] += [{"Time": 20, "Status": "Aborted"}, {"Time": 100, "Status": "Started"}]
        self.assertEqual(decision(source, 2, "R0")["eligibility_status"], "ineligible")
        row = decision(source, 6, "R0")
        self.assertEqual(row["recovery_result"], "unknown")
        self.assertIn("recovery.restart_procedure_unknown", row["reason_codes"])

    def test_session_only_interruption_is_not_inferred_clear(self):
        source = sequence()
        source["session_status"]["rows"] += [{"Time": 250, "Status": "Aborted"}, {"Time": 280, "Status": "Started"}]
        self.assertEqual(decision(source, 6, "R0")["recovery_result"], "unknown")

    def test_red_message_contradiction(self):
        source = sequence()
        source["race_control_messages"]["rows"] = [{"Time": 120, "Flag": "RED", "Message": "RED FLAG"}]
        self.assertEqual(decision(source, 3, "R0")["recovery_result"], "unknown")

    def test_pre_race_aborted_start_not_red(self):
        source = sequence()
        source["race_control_messages"]["rows"] = [{"Time": -10, "Message": "ABORTED START"}]
        self.assertEqual(decision(source, 3)["recovery_result"], "pass")

    def test_unknown_track_stream_cannot_be_repaired_by_lap_count(self):
        source = sequence()
        source["track_status"]["rows"] += [{"Time": 190, "Status": None}, {"Time": 280, "Status": "1"}]
        self.assertEqual(decision(source, 8, "R0")["recovery_result"], "unknown")

    def test_conflicting_release_unknown(self):
        source = sequence()
        source["track_status"]["rows"].append({"Time": 100, "Status": "4"})
        self.assertEqual(decision(source, 3, "R0")["recovery_result"], "unknown")

    def test_open_episode_unknown(self):
        source = sequence()
        source["track_status"]["rows"].pop()
        self.assertEqual(decision(source, 4, "R0")["recovery_result"], "unknown")

    def test_missing_candidate_start(self):
        source = sequence()
        source["laps"]["rows"][3]["LapStartTime"] = None
        self.assertEqual(decision(source, 4)["recovery_result"], "unknown")

    def test_missing_pit_column_preserves_unknown(self):
        source = sequence()
        source["laps"]["columns"].remove("PitInTime")
        self.assertEqual(decision(source, 3)["recovery_result"], "unknown")

    def test_quarantined_clean_history_unknown_then_new_witness_recovers(self):
        source = sequence()
        source["laps"]["rows"][1]["LapTime"] = None
        self.assertEqual(decision(source, 3)["recovery_result"], "unknown")
        self.assertEqual(decision(source, 4)["recovery_result"], "pass")

    def test_known_pit_quarantine_breaks_instead_of_counting(self):
        source = sequence()
        source["laps"]["rows"][1].update(LapTime=None, PitInTime=180)
        self.assertEqual(decision(source, 3)["recovery_result"], "fail")

    def test_internal_missing_member_unknown(self):
        source = sequence()
        del source["laps"]["rows"][2]
        self.assertEqual(decision(source, 4, "R2")["recovery_result"], "unknown")
        self.assertEqual(decision(source, 6, "R2")["recovery_result"], "pass")

    def test_unknown_first_member_not_assumed_absent(self):
        source = sequence()
        source["laps"]["rows"] = source["laps"]["rows"][2:]
        self.assertEqual(decision(source, 3)["recovery_result"], "unknown")

    def test_driver_specific_clock(self):
        source = sequence()
        extra = [dict(r, DriverNumber="2", Driver="OTHER", LapStartTime=r["LapStartTime"]-30,
                      Time=r["Time"]-30) for r in source["laps"]["rows"][1:]]
        extra[0]["TrackStatus"] = "14"
        source["laps"]["rows"] += extra
        self.assertEqual(decision(source, 3, driver="1")["recovery_result"], "pass")
        self.assertEqual(decision(source, 3, driver="2")["recovery_result"], "fail")

    def test_future_end_not_counted(self):
        source = sequence()
        source["laps"]["rows"][1]["Time"] = 200
        self.assertEqual(decision(source, 3)["recovery_result"], "fail")

    def test_deleted_counts_as_history_not_legal_candidate(self):
        source = sequence()
        source["laps"]["rows"][1]["Deleted"] = True
        self.assertEqual(decision(source, 2, "R0")["eligibility_status"], "ineligible")
        self.assertEqual(decision(source, 3)["recovery_result"], "pass")

    def test_inaccurate_history_retained(self):
        source = sequence()
        source["laps"]["rows"][1]["IsAccurate"] = False
        self.assertEqual(decision(source, 3)["recovery_result"], "pass")

    def test_compound_age_sector_not_history_gate(self):
        source = sequence()
        source["laps"]["rows"][1].update(Compound=None, TyreLife=None, Sector1Time=None)
        self.assertEqual(decision(source, 3)["recovery_result"], "pass")

    def test_provenance_reason_version(self):
        row = decision(sequence(), 3)
        self.assertEqual(row["recovery_policy_version"], POLICY_VERSION)
        self.assertEqual(row["policy_version"], "analysis-eligibility/1.0.0")
        self.assertIn("R1", row["analysis_id"])
        self.assertTrue(row["source_snapshot_hash"])
        self.assertIn("recovery.threshold_attained", row["reason_codes"])
        self.assertEqual(row["recovery"]["witness_keys"], [["fixture", "1", 2]])

    def test_no_input_or_historical_mutation(self):
        source = sequence()
        laps, _ = build_dataset(source)
        historical = build_eligibility(laps, source)
        before = copy.deepcopy((source, laps, historical))
        build_recovery(laps, source)
        self.assertEqual((source, laps, historical), before)
        self.assertEqual(build_eligibility(laps, source), historical)

    def test_deterministic_and_nested(self):
        source = sequence()
        first = evaluate(source)
        self.assertEqual(first, evaluate(source))
        self.assertTrue(all(audit(first[0])["checks"].values()))

    def test_artifacts_reproduce_and_refuse_overwrite(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = sequence()
            laps, _ = build_dataset(source)
            (root / "s.json").write_text(json.dumps(source), encoding="utf-8")
            (root / "l.json").write_text(json.dumps(laps), encoding="utf-8")
            for name in ("a", "b"):
                write_artifacts(root / name, root / "l.json", root / "s.json")
            for file in (root / "a").iterdir():
                self.assertEqual(file.read_bytes(), (root / "b" / file.name).read_bytes())
            with self.assertRaises(ValueError):
                write_artifacts(root / "a", root / "l.json", root / "s.json")

    def test_mismatched_completed_input_rejected(self):
        source = sequence()
        laps, _ = build_dataset(source)
        laps[1]["lap_time_s"] = 1
        with self.assertRaises(ValueError):
            build_recovery(laps, source)

    def test_missing_initial_track_coverage(self):
        source = fixture()
        source["track_status"]["rows"][0]["Time"] = 200
        self.assertEqual(decision(source, 2, "R0")["recovery_result"], "unknown")

    def test_no_prior_event_requires_no_waiting(self):
        self.assertEqual(decision(fixture(), 2, "R3")["recovery_result"], "pass")

    def test_latch_survives_yellow(self):
        source = sequence()
        source["track_status"]["rows"] += [{"Time": 370, "Status": "2"}, {"Time": 460, "Status": "1"}]
        source["laps"]["rows"][4]["TrackStatus"] = "2"
        self.assertEqual(decision(source, 6, "R3")["recovery_result"], "pass")

    def test_exact_release_end_is_not_clean_witness(self):
        row = decision(sequence(), 2)
        self.assertEqual(row["recovery"]["confirmed_clean_witness_count"], 0)
        self.assertEqual(row["recovery"]["history"][0]["reason"], "history.before_release_or_mixed")

    def test_missing_end_preserves_history_unknown(self):
        source = sequence()
        source["laps"]["rows"][1]["Time"] = None
        self.assertEqual(decision(source, 3)["recovery_result"], "unknown")

    def test_duplicate_quarantined_history_not_promoted(self):
        source = sequence()
        source["laps"]["rows"].append(dict(source["laps"]["rows"][1]))
        self.assertEqual(decision(source, 3)["recovery_result"], "unknown")

    def test_unplaceable_control_event_unknown(self):
        source = sequence()
        source["track_status"]["rows"].append({"Time": None, "Status": "4"})
        self.assertEqual(decision(source, 6, "R0")["recovery_result"], "unknown")

    def test_unassignable_source_identity_unknown(self):
        source = sequence()
        extra = dict(source["laps"]["rows"][1], DriverNumber=None)
        source["laps"]["rows"].append(extra)
        self.assertEqual(decision(source, 6)["recovery_result"], "unknown")

    def test_incomplete_episode_does_not_poison_known_post_release(self):
        source = sequence()
        source["laps"]["rows"][0]["LapTime"] = None
        _, episodes = evaluate(source)
        self.assertEqual(episodes[0]["membership_status"], "incomplete_or_unknown")
        self.assertEqual(decision(source, 3)["recovery_result"], "pass")


if __name__ == "__main__":
    unittest.main()
