"""Versioned descriptive eligibility; never mutates completed observations."""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path

from .completed_laps import build_dataset, digest, number, rows, timeline

POLICY_VERSION = "analysis-eligibility/1.0.0"
SCHEMA_VERSION = 1
PROFILES = {
    "green_flag_pace": {
        "target": "Observed legal-line steady green running; traffic unadjusted",
        "required": ["clear_track", "no_pit", "not_start", "not_restart", "recovery_resolved", "not_deleted"],
        "conditioning": ["compound", "tyre_life_laps", "driver_number", "team", "lap_start_session_s", "rainfall_observed"],
    },
    "source_stint_description": {
        "target": "Timed contributions grouped by reported stint; not physical tyre degradation",
        "required": ["stint_known", "compound_known", "stint_member"],
        "conditioning": ["tyre_life_laps", "fresh_tyre", "track_status_raw", "is_inlap", "is_outlap", "lap_start_session_s"],
    },
    "pit_context_description": {
        "target": "Timed laps with recorded pit entry or exit; not serviced-stop or net loss",
        "required": ["pit_present"],
        "conditioning": ["compound", "tyre_life_laps", "track_status_raw", "rainfall_observed"],
    },
    "sc_exposure_description": {
        "target": "Timed laps intersecting a recorded SC period; not causal SC effects",
        "required": ["sc_present", "sc_member"],
        "conditioning": ["compound", "is_inlap", "is_outlap", "rainfall_observed", "lap_start_session_s"],
    },
    "vsc_exposure_description": {
        "target": "Timed laps intersecting VSC or VSC-ending; phases preserved",
        "required": ["vsc_present", "vsc_member"],
        "conditioning": ["compound", "is_inlap", "is_outlap", "rainfall_observed", "lap_start_session_s"],
    },
    "weather_observed_description": {
        "target": "Timed laps with temporally reviewable sampled weather; not wetness or causal effects",
        "required": ["weather_available", "weather_alignment"],
        "conditioning": ["driver_number", "team", "compound", "track_status_raw", "lap_start_session_s"],
    },
}
POLICY = {
    "version": POLICY_VERSION, "schema_version": SCHEMA_VERSION,
    "profiles": PROFILES, "required_base": ["completion", "timing", "non_generated"],
    "interval": "[start,end)", "recovery_horizon": None,
    "weather_stale_rule": "Reuse Task 2 weather_sample_stale; unresolved alignment -> unknown",
    "aggregation": "required fail > required unknown > eligible; advisory never gates",
    "comparability": "unknown: no comparison set specified",
}


def key(lap):
    return (lap["session_id"], lap["driver_number"], lap["lap_number"])


def source_key(lap, session):
    return (session, str(lap["DriverNumber"]), int(lap["LapNumber"]))


def combine(criteria):
    required = [c["result"] for c in criteria if c["required"]]
    if "fail" in required:
        return "ineligible"
    if "unknown" in required or "not_applicable" in required:
        return "unknown"
    return "eligible"


def criterion(name, result, evidence, required=False, reason=None):
    return {"criterion_id": name, "result": result, "required": required,
            "reason_code": reason or f"{name}.{result}", "evidence": evidence}


def boolean_test(value, expected):
    return "unknown" if type(value) is not bool else "pass" if value is expected else "fail"


def any_true(values):
    if any(value is True for value in values):
        return "pass"
    return "fail" if all(value is False for value in values) else "unknown"


def status_test(lap, codes, want_exposure):
    raw = lap.get("track_status_raw")
    observed = lap.get("track_status_codes")
    if (lap.get("track_context_complete") is not True or not raw or observed is None
            or not set(raw) <= set("124567") or set(raw) != set(observed)):
        return "unknown"
    fields = {"2": "yellow_flag", "4": "sc", "5": "red_flag", "6": "vsc", "7": "vsc_ending"}
    durations = [number(lap.get(fields[c] + "_overlap_s")) for c in codes]
    if any(v is None or v < 0 for v in durations):
        return "unknown"
    exposure = any(v > 0 for v in durations)
    return "pass" if exposure == want_exposure else "fail"


def make_episodes(confirmed, snapshot):
    """Source membership, not verified physical tyre identity or complete race coverage."""
    session = snapshot["metadata"]["session_id"]
    source = rows(snapshot, "laps")
    confirmed_keys = {key(lap) for lap in confirmed}
    episodes = []

    def add(kind, identity, members, start=None, end=None, refs=None, open_end=False):
        valid = [r for r in members if r.get("DriverNumber") is not None and number(r.get("LapNumber")) is not None]
        keys = sorted({source_key(r, session) for r in valid})
        kept = [k for k in keys if k in confirmed_keys]
        missing = [k for k in keys if k not in confirmed_keys]
        gaps = []
        by_driver = defaultdict(list)
        for k in keys:
            by_driver[k[1]].append(k[2])
        for driver, nums in sorted(by_driver.items()):
            gaps.extend((session, driver, n) for n in range(min(nums), max(nums) + 1) if n not in nums)
        episode_id = f"{session}:{kind}:{identity}"
        episodes.append({"episode_id": episode_id, "kind": kind,
                         "start_session_s": start, "end_session_s": end,
                         "source_member_keys": keys, "confirmed_member_keys": kept,
                         "source_row_indices": [i for i, r in enumerate(source) if any(r is member for member in members)],
                         "unconfirmed_member_keys": missing, "internal_gap_keys": gaps,
                         "membership_status": "incomplete" if missing or gaps or open_end else "complete_for_observed_source",
                         "physical_coverage": "unknown", "physical_tyre_set_identity": "unknown",
                         "source_event_refs": refs or [], "open_end": open_end})

    groups = defaultdict(list)
    for lap in source:
        if lap.get("DriverNumber") is not None and number(lap.get("Stint")) is not None:
            groups[(str(lap["DriverNumber"]), lap["Stint"])].append(lap)
    for (driver, stint), members in sorted(groups.items()):
        add("source_stint", f"{driver}:{stint}", members)
    states = timeline(snapshot, "track_status")
    for kind, codes in (("sc", {"4"}), ("vsc", {"6", "7"})):
        for i, (start, state) in enumerate(states):
            if state not in codes or (i and states[i - 1][1] in codes):
                continue
            j = i + 1
            while j < len(states) and states[j][1] in codes:
                j += 1
            end = states[j][0] if j < len(states) else None
            members = [lap for lap in source
                       if number(lap.get("LapStartTime")) is not None
                       and number(lap.get("Time")) is not None
                       and lap["Time"] > start and (end is None or lap["LapStartTime"] < end)]
            refs = [n for n, event in enumerate(rows(snapshot, "track_status"))
                    if number(event.get("Time")) is not None
                    and start <= event["Time"] and (end is None or event["Time"] <= end)]
            add(kind, str(i), members, start, end, refs, end is None)
    return episodes


def recovery_result(lap, snapshot):
    """No fabricated recovery duration: previous neutralization leaves an unresolved horizon."""
    start = number(lap.get("lap_start_session_s"))
    track = timeline(snapshot, "track_status")
    session = timeline(snapshot, "session_status")
    if start is None or not track or not session or track[0][0] > start or session[0][0] > start:
        return "unknown"
    if any(t <= start and state not in ("1", "2") for t, state in track):
        return "unknown"
    if any(t <= start and state in (None, "Aborted") for t, state in session):
        return "unknown"
    return "pass"


def evaluate_lap(lap, snapshot, membership):
    """Return one auditable row per descriptive profile, preserving advisory criteria."""
    evidence_fields = {
        "completion": ["completion_status"], "timing": ["lap_time_s"],
        "non_generated": ["source_generated"],
        "clear_track": ["track_context_complete", "track_status_raw", "track_status_codes", "sc_overlap_s", "vsc_overlap_s", "vsc_ending_overlap_s", "red_flag_overlap_s", "yellow_flag_overlap_s"],
        "pit_present": ["is_inlap", "is_outlap"], "no_pit": ["is_inlap", "is_outlap"],
        "not_start": ["is_race_start_lap"], "not_restart": ["is_restart_lap"],
        "not_deleted": ["source_deleted", "source_deleted_reason"],
        "stint_known": ["stint_number"], "compound_known": ["compound"],
        "sc_present": ["track_status_raw", "track_status_codes", "sc_overlap_s"],
        "vsc_present": ["track_status_raw", "track_status_codes", "vsc_overlap_s", "vsc_ending_overlap_s"],
        "weather_available": ["weather_sample_session_s", "air_temp_c", "track_temp_c", "humidity_pct", "pressure_mbar", "wind_speed_mps", "wind_direction_deg", "rainfall_observed"],
        "weather_alignment": ["weather_sample_age_at_lap_end_s", "weather_alignment_method", "quality_flags"],
    }
    pit = any_true([lap.get("is_inlap"), lap.get("is_outlap")])
    duration = number(lap.get("lap_time_s"))
    age = number(lap.get("weather_sample_age_at_lap_end_s"))
    flags = lap.get("quality_flags", [])
    results = {
        "completion": "pass" if lap.get("completion_status") == "confirmed" else "fail",
        "timing": "unknown" if duration is None else "pass" if duration > 0 else "fail",
        "non_generated": boolean_test(lap.get("source_generated"), False),
        "clear_track": status_test(lap, "24567", False),
        "pit_present": pit, "no_pit": {"pass": "fail", "fail": "pass", "unknown": "unknown"}[pit],
        "not_start": boolean_test(lap.get("is_race_start_lap"), False),
        "not_restart": boolean_test(lap.get("is_restart_lap"), False),
        "not_deleted": boolean_test(lap.get("source_deleted"), False),
        "stint_known": "pass" if number(lap.get("stint_number")) is not None else "unknown",
        "compound_known": "pass" if lap.get("compound") else "unknown",
        "sc_present": status_test(lap, "4", True), "vsc_present": status_test(lap, "67", True),
        "weather_available": "pass" if all(lap.get(f) is not None for f in evidence_fields["weather_available"]) else "unknown",
        "weather_alignment": "pass" if age is not None and age >= 0 and lap.get("weather_alignment_method") in ("first_within_lap", "last_before_lap") and "weather_sample_stale" not in flags else "unknown",
        "recovery_resolved": recovery_result(lap, snapshot),
    }
    for name, kind in (("stint_member", "source_stint"), ("sc_member", "sc"), ("vsc_member", "vsc")):
        results[name] = "pass" if membership.get(kind) else "unknown"
    output = []
    for profile, config in PROFILES.items():
        required = POLICY["required_base"] + config["required"]
        criteria = []
        for name in required:
            evidence = {f: lap.get(f) for f in evidence_fields.get(name, [])}
            if name.endswith("_member"):
                evidence["episode_ids"] = membership.get({"stint_member": "source_stint", "sc_member": "sc", "vsc_member": "vsc"}[name], [])
            if name == "recovery_resolved":
                evidence = {"lap_start_session_s": lap.get("lap_start_session_s"),
                            "track_timeline": timeline(snapshot, "track_status"),
                            "session_timeline": timeline(snapshot, "session_status"),
                            "recovery_horizon": None}
            criteria.append(criterion(name, results[name], evidence, True))
        advisory = {
            "source_accuracy": (boolean_test(lap.get("source_is_accurate"), True), {"source_is_accurate": lap.get("source_is_accurate")}),
            "sector_availability": ("pass" if all(lap.get(f"sector{i}_time_s") is not None for i in (1, 2, 3)) else "unknown", {f"sector{i}_time_s": lap.get(f"sector{i}_time_s") for i in (1, 2, 3)}),
            "tyre_age": ("pass" if number(lap.get("tyre_life_laps")) is not None else "unknown", {"tyre_life_laps": lap.get("tyre_life_laps")}),
            "timing_consistency": ("pass" if lap.get("timing_quality") == "checks_passed" else "unknown", {"timing_quality": lap.get("timing_quality"), "quality_flags": flags}),
            "deletion_context": (boolean_test(lap.get("source_deleted"), False), {"source_deleted": lap.get("source_deleted")}),
            "weather_quality": (results["weather_alignment"], {f: lap.get(f) for f in evidence_fields["weather_alignment"]}),
            "causal_identification": ("not_applicable", {"interpretation": "descriptive_only"}),
        }
        criteria.extend(criterion(name, result, evidence) for name, (result, evidence) in advisory.items())
        for c in criteria:
            c["source_ref"] = {"source_row_index": lap["source_row_index"], "snapshot_hash": lap["source_snapshot_sha256"]}
        output.append({
            **{f: lap[f] for f in ("session_id", "driver_number", "lap_number")},
            "analysis_profile": profile, "estimand": config["target"], "role": "descriptive_contribution",
            "eligibility_status": combine(criteria), "comparability_status": "unknown",
            "comparability_reason": "comparison_set_not_defined", "causal_identifiability": "not_assessed",
            "criteria": criteria, "reason_codes": [c["reason_code"] for c in criteria],
            "blocking_reason_codes": [c["reason_code"] for c in criteria if c["required"] and c["result"] in ("fail", "unknown")],
            "conditioning_values": {f: lap.get(f) for f in config["conditioning"]},
            "stratification_values": {f: lap.get(f) for f in ("session_id", "driver_number", "team", "compound", "stint_number", "track_status_raw")},
            "source_flags": {f: lap.get(f) for f in ("source_is_accurate", "source_generated", "source_deleted")},
            "quality_flags": list(flags), "episode_ids": sorted(e for ids in membership.values() for e in ids),
            "policy_version": POLICY_VERSION, "policy_hash": digest(POLICY), "eligibility_schema_version": SCHEMA_VERSION,
            "completion_rule_version": lap["observation_rule_version"], "fastf1_version": lap["fastf1_version"],
            "normalization_version": lap.get("normalization_version"), "snapshot_schema_version": snapshot["snapshot_schema_version"],
            "source_snapshot_hash": lap["source_snapshot_sha256"], "source_row_index": lap["source_row_index"],
            "information_scope": "retrospective_snapshot", "independence_assumed": False,
        })
    return output


def build_eligibility(confirmed, snapshot):
    expected, _ = build_dataset(snapshot)
    if not confirmed or digest(confirmed) != digest(expected):
        raise ValueError("Input must equal the complete Task 2 confirmed dataset rebuilt from this snapshot")
    episodes = make_episodes(confirmed, snapshot)
    membership = defaultdict(lambda: defaultdict(list))
    for episode in episodes:
        for member in episode["confirmed_member_keys"]:
            membership[tuple(member)][episode["kind"]].append(episode["episode_id"])
    decisions = []
    for lap in sorted(confirmed, key=key):
        decisions.extend(evaluate_lap(lap, snapshot, membership[key(lap)]))
    return decisions, episodes


def audit(confirmed, decisions, episodes):
    by_key = {key(lap): lap for lap in confirmed}
    report = {"policy_version": POLICY_VERSION, "profiles": {}, "confirmed_count": len(confirmed),
              "episode_counts": dict(Counter(e["kind"] for e in episodes)),
              "episode_membership_counts": dict(Counter(e["membership_status"] for e in episodes))}
    dimensions = ("driver_number", "stint_number", "compound", "rainfall_observed", "track_status_raw", "is_inlap", "is_outlap", "lap_number")
    important = ("tyre_life_laps", "sector1_time_s", "sector2_time_s", "sector3_time_s", "rainfall_observed", "weather_sample_session_s", "track_status_raw")
    for profile in PROFILES:
        subset = [r for r in decisions if r["analysis_profile"] == profile]
        counts = {state: sum(r["eligibility_status"] == state for r in subset) for state in ("eligible", "ineligible", "unknown")}
        distributions = {}
        for dim in dimensions:
            groups = defaultdict(Counter)
            for r in subset:
                value = by_key[key(r)].get(dim)
                groups[json.dumps(value, sort_keys=True)][r["eligibility_status"]] += 1
            distributions[dim] = {k: dict(v) for k, v in sorted(groups.items())}
        event_groups = defaultdict(Counter)
        for r in subset:
            ids = [e for e in r["episode_ids"] if ":sc:" in e or ":vsc:" in e]
            for eid in ids or ["no_recorded_sc_vsc_episode"]:
                event_groups[eid][r["eligibility_status"]] += 1
        distributions["control_episode"] = {k: dict(v) for k, v in sorted(event_groups.items())}
        stint_groups = defaultdict(Counter)
        for r in subset:
            for eid in [e for e in r["episode_ids"] if ":source_stint:" in e] or ["unknown_source_stint"]:
                stint_groups[eid][r["eligibility_status"]] += 1
        distributions["driver_source_stint"] = {k: dict(v) for k, v in sorted(stint_groups.items())}
        report["profiles"][profile] = {
            "total": len(subset), "counts": counts,
            "percentages": {s: 100 * n / len(subset) for s, n in counts.items()},
            "blocking_reasons": dict(Counter(code for r in subset for code in r["blocking_reason_codes"])),
            "important_missingness": {field: sum(by_key[key(r)].get(field) is None for r in subset) for field in important},
            "missingness_by_status": {state: {field: sum(by_key[key(r)].get(field) is None for r in subset if r["eligibility_status"] == state) for field in important} for state in counts},
            "distributions": distributions, "counts_reconcile": sum(counts.values()) == len(confirmed),
        }
    identities = [(*key(r), r["analysis_profile"]) for r in decisions]
    report["checks"] = {"unique_decision_keys": len(identities) == len(set(identities)),
                        "all_profiles_reconcile": all(v["counts_reconcile"] for v in report["profiles"].values()),
                        "expected_row_count": len(decisions) == len(confirmed) * len(PROFILES),
                        "all_have_criteria_and_provenance": all(r["criteria"] and r["source_snapshot_hash"] for r in decisions)}
    return report


def write_artifacts(output, confirmed_path, snapshot_path):
    output = Path(output)
    if output.exists():
        raise ValueError("Output directory exists; choose a new directory")
    files = {"completed": Path(confirmed_path), "snapshot": Path(snapshot_path)}
    raw = {name: path.read_bytes() for name, path in files.items()}
    confirmed, snapshot = (json.loads(raw[n]) for n in ("completed", "snapshot"))
    decisions, episodes = build_eligibility(confirmed, snapshot)
    report = audit(confirmed, decisions, episodes)
    if not all(report["checks"].values()):
        raise ValueError("Eligibility validation failed")
    manifest = {"policy_version": POLICY_VERSION, "policy_hash": digest(POLICY),
                "input_file_sha256": {n: hashlib.sha256(b).hexdigest() for n, b in raw.items()},
                "evaluator_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                "task2_builder_sha256": hashlib.sha256(Path(__file__).with_name("completed_laps.py").read_bytes()).hexdigest()}
    payloads = {"eligibility.json": decisions, "episodes.json": episodes, "validation.json": report, "policy.json": POLICY}
    encoded = {name: json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True, allow_nan=False).encode("utf-8") for name, value in payloads.items()}
    manifest["output_file_sha256"] = {n: hashlib.sha256(b).hexdigest() for n, b in encoded.items()}
    output.mkdir(parents=True, exist_ok=False)
    for name, data in encoded.items():
        (output / name).write_bytes(data)
    (output / "manifest.json").write_text(json.dumps(manifest, indent=2, sort_keys=True), encoding="utf-8")
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--completed", type=Path, required=True)
    parser.add_argument("--snapshot", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    report = write_artifacts(args.output, args.completed, args.snapshot)
    print(json.dumps({p: v["counts"] for p, v in report["profiles"].items()}, indent=2))


if __name__ == "__main__":
    main()


