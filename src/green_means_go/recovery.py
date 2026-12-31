"""Explicit R0--R3 descriptive sensitivity; never a physical recovery estimate."""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from copy import deepcopy
import hashlib
import json
from pathlib import Path

from .completed_laps import build_dataset, digest, number, rows, timeline
from .eligibility import POLICY as BASE_POLICY, build_eligibility, combine, criterion, key, status_test

POLICY_VERSION = "recovery-sensitivity/1.0.0"
DEFINITIONS = {f"R{k}": k for k in range(4)}
POLICY = {
    "version": POLICY_VERSION, "schema_version": 1,
    "base_policy_version": BASE_POLICY["version"],
    "definitions": DEFINITIONS, "default_definition": None,
    "target": "green_flag_pace legal-line descriptive sensitivity",
    "cutoff": "candidate lap start; prior lap end <= cutoff; prior lap number < candidate",
    "interval": "[start,end)", "attainment": "consecutive; latched until next neutralization",
    "history": "confirmed positive LapTime; coherent clear track; no pit/start/restart",
    "unknown": "lower/upper possible consecutive and attained counts; episode uncertainty dominates",
    "red_restart": "unknown procedure remains unknown after release; no inferred standing/rolling",
    "physical_recovery": "not_identified", "independence_assumed": False,
}


def result_of(results):
    return "fail" if "fail" in results else "unknown" if "unknown" in results else "pass"


def clean_result(lap):
    """Known non-clean context dominates uncertain completion, without imputation."""
    duration = number(lap.get("lap_time_s"))
    tests = {"completion": "pass" if lap.get("completion_status") == "confirmed"
             and duration is not None and duration > 0 else "unknown",
             "clear_track": status_test(lap, "24567", False)}
    for field in ("is_inlap", "is_outlap", "is_race_start_lap", "is_restart_lap"):
        value = lap.get(field)
        tests[field] = "fail" if value is True else "pass" if value is False else "unknown"
    return result_of(list(tests.values())), tests


def control_episodes(snapshot, source_laps, base_episodes):
    """Union touching SC/VSC/red intervals; retain original episode references.

    Unknown transitions do not assert release. Session Aborted is an interruption,
    not an inferred restart procedure. Message text only adds red uncertainty.
    """
    track = timeline(snapshot, "track_status")
    session = timeline(snapshot, "session_status")
    sid = snapshot["metadata"]["session_id"]
    primitives = []
    for i, (start, state) in enumerate(track):
        if state not in ("4", "5", "6", "7") or (i and track[i - 1][1] in ("4", "5", "6", "7")):
            continue
        j = i + 1
        while j < len(track) and track[j][1] in ("4", "5", "6", "7"):
            j += 1
        codes = {v for _, v in track[i:j]}
        kind = "red" if "5" in codes else "sc" if codes == {"4"} else "vsc" if codes <= {"6", "7"} else "composite"
        end = track[j][0] if j < len(track) and track[j][1] in ("1", "2") else None
        # A VSC-ending state never releases recovery. Clear must be observed.
        if codes & {"6", "7"} and j < len(track) and track[j][1] == "2":
            while j < len(track) and track[j][1] == "2":
                j += 1
            end = track[j][0] if j < len(track) and track[j][1] == "1" else None
        refs = [e["episode_id"] for e in base_episodes if e["kind"] in ("sc", "vsc")
                and e["start_session_s"] >= start
                and (end is None or e["start_session_s"] < end)]
        primitives.append({"episode_id": f"{sid}:{kind}:{i}", "start_session_s": start,
                           "end_session_s": end, "kinds": sorted({{"4": "sc", "5": "red", "6": "vsc", "7": "vsc"}[c] for c in codes}),
                           "source_episode_ids": refs, "source_refs": [{"table": "track_status", "time": start}],
                           "restart_procedure": "unknown" if "5" in codes else "not_applicable"})
    for i, (start, state) in enumerate(session):
        if state != "Aborted" or (i and session[i - 1][1] == "Aborted"):
            continue
        following = [(t, s) for t, s in session[i + 1:] if s == "Started"]
        end = following[0][0] if following else None
        primitives.append({"episode_id": f"{sid}:interruption:{i}", "start_session_s": start,
                           "end_session_s": end, "kinds": ["red_restart"], "source_episode_ids": [],
                           "source_refs": [{"table": "session_status", "time": start}],
                           "restart_procedure": "unknown"})
    merged = []
    for event in sorted(primitives, key=lambda e: (e["start_session_s"], e["episode_id"])):
        if merged and (merged[-1]["end_session_s"] is None or event["start_session_s"] <= merged[-1]["end_session_s"]):
            previous = merged[-1]
            ends = (previous["end_session_s"], event["end_session_s"])
            previous["end_session_s"] = None if None in ends else max(ends)
            previous["kinds"] = sorted(set(previous["kinds"] + event["kinds"]))
            previous["source_episode_ids"] = sorted(set(previous["source_episode_ids"] + event["source_episode_ids"]))
            previous["source_refs"].extend(event["source_refs"])
            if event["restart_procedure"] == "unknown":
                previous["restart_procedure"] = "unknown"
        else:
            merged.append(deepcopy(event))
    for event in merged:
        start, end = event["start_session_s"], event["end_session_s"]
        members, unplaced = [], []
        for lap in source_laps:
            a, b = number(lap.get("lap_start_session_s")), number(lap.get("lap_end_session_s"))
            if a is None or b is None or b <= a:
                unplaced.append(lap["source_row_index"])
            elif b > start and (end is None or a < end):
                members.append(lap)
        event.update(confirmed_member_keys=[list(key(l)) for l in members if l["completion_status"] == "confirmed"],
                     unconfirmed_member_keys=[list(key(l)) for l in members if l["completion_status"] != "confirmed"],
                     unplaceable_source_row_indices=sorted(unplaced),
                     membership_status="incomplete_or_unknown" if unplaced or end is None or any(l["completion_status"] != "confirmed" for l in members) else "complete_for_observed_source",
                     physical_coverage="unknown", release_source="track_status/session_status; no message averaging")
    return merged


def context_at(cutoff, snapshot, episodes):
    if cutoff is None:
        return None, "unknown", ["recovery.missing_candidate_start"]
    prior = [e for e in episodes if e["start_session_s"] <= cutoff]
    event = prior[-1] if prior else None
    track, session = timeline(snapshot, "track_status"), timeline(snapshot, "session_status")
    reasons = []
    lower = event["start_session_s"] if event else float("-inf")
    for name, states, allowed in (("track_status", track, set("124567")),
                                  ("session_status", session, {"Inactive", "Started", "Aborted", "Finished", "Finalised", "Ends"})):
        coverage_start = event["start_session_s"] if event else cutoff
        if not states or states[0][0] > coverage_start:
            reasons.append(f"recovery.{name}_initial_coverage_unknown")
        if any(number(r.get("Time")) is None for r in rows(snapshot, name)):
            reasons.append(f"recovery.{name}_unplaceable_event")
        if any(lower <= t <= cutoff and s not in allowed for t, s in states):
            reasons.append(f"recovery.{name}_history_unknown")
    # Structured red messages can reveal contradictions; aborted START is not red.
    starts = [t for t, s in session if s == "Started"]
    race_start = min(starts) if starts else None
    for index, message in enumerate(rows(snapshot, "race_control_messages")):
        is_red = str(message.get("Flag", "")).upper() == "RED" or "RED FLAG" in str(message.get("Message", "")).upper()
        if not is_red:
            continue
        time = number(message.get("Time"))
        if time is None or (race_start is not None and max(race_start, lower) <= time <= cutoff):
            reasons.append(f"recovery.red_message_procedure_unknown:{index}")
    if reasons:
        return event, "unknown", sorted(set(reasons))
    if event:
        end = event["end_session_s"]
        if end is None:
            return event, "unknown", ["recovery.release_unknown"]
        if cutoff < end:
            return event, "fail", ["recovery.neutralization_active"]
        if event["restart_procedure"] == "unknown":
            return event, "unknown", ["recovery.restart_procedure_unknown"]
    return event, "pass", ["recovery.release_observed" if event else "recovery.no_prior_intervention"]


def history_at(candidate, source_laps, event):
    """Enumerate only prior driver laps, maintaining attainable lower/upper bounds.

    This deliberately recomputes each history at its own cutoff. A future-ended
    lap cannot enter via iteration order, and driver clocks are never pooled.
    """
    empty = {"prior_clean_streak_lower": 0, "prior_clean_streak_upper": 0,
             "prior_attained_lower": 0, "prior_attained_upper": 0,
             "history": [], "witness_keys": [], "sequence_breaks": [],
             "bounds_capped_at": 3, "confirmed_clean_witness_count": 0}
    cutoff = number(candidate.get("lap_start_session_s"))
    if event is None or event["end_session_s"] is None or cutoff is None or cutoff < event["end_session_s"]:
        return empty
    release = event["end_session_s"]
    prior = [l for l in source_laps if l["driver_number"] == candidate["driver_number"]
             and l["lap_number"] is not None and l["lap_number"] < candidate["lap_number"]]
    # An observed pre-release lap anchors the driver's numbering. No fake prefix
    # is inserted when the candidate or first source lap starts exactly at release.
    anchors = [l["lap_number"] for l in prior if number(l.get("lap_start_session_s")) is not None
               and l["lap_start_session_s"] < release]
    first = max(anchors) if anchors else min([l["lap_number"] for l in prior] + [candidate["lap_number"]])
    grouped = defaultdict(list)
    for lap in prior:
        if lap["lap_number"] >= first:
            grouped[lap["lap_number"]].append(lap)
    low = high = attained_low = attained_high = 0
    history, witnesses, breaks = [], [], []
    first_rows = grouped.get(first, [])
    first_start = number(first_rows[0].get("lap_start_session_s")) if len(first_rows) == 1 else cutoff
    if not anchors and first_start != release:
        high = attained_high = 3
        history.append({"reason": "history.initial_membership_unknown", "result": "unknown", "key": None})
    for lap_number in range(first, candidate["lap_number"]):
        members = grouped.get(lap_number, [])
        pointer = [candidate["session_id"], candidate["driver_number"], lap_number]
        detail = {"key": pointer, "source_row_indices": [l["source_row_index"] for l in members]}
        if len(members) != 1:
            clean, reason = "unknown", "history.missing_member" if not members else "history.duplicate_member"
        else:
            lap = members[0]
            start, end = number(lap.get("lap_start_session_s")), number(lap.get("lap_end_session_s"))
            clean, tests = clean_result(lap)
            detail.update(clean_criteria=tests, start_session_s=start, end_session_s=end,
                          completion_status=lap["completion_status"])
            reason = "history.clean" if clean == "pass" else f"history.{clean}"
            if start is not None and start < release:
                clean, reason = "fail", "history.before_release_or_mixed"
            elif end is not None and end > cutoff:
                clean, reason = "fail", "history.not_completed_before_candidate"
            elif start is None or end is None:
                clean = result_of([clean, "unknown"])
                reason = "history.boundary_unknown" if clean == "unknown" else "history.fail"
        if clean == "pass":
            low, high = min(3, low + 1), min(3, high + 1)
            witnesses.append(pointer)
        elif clean == "fail":
            low = high = 0
            breaks.append({"key": pointer, "reason": reason})
        else:
            low, high = 0, min(3, high + 1)
        attained_low, attained_high = max(attained_low, low), max(attained_high, high)
        detail.update(result=clean, reason=reason, streak_lower=low, streak_upper=high,
                      attained_lower=attained_low, attained_upper=attained_high)
        history.append(detail)
    # A source row without assignable identity can hide a break or a witness.
    # Its timing cannot be silently assigned to a particular numbered sequence.
    unassigned = [l["source_row_index"] for l in source_laps
                  if (l["driver_number"] is None or (l["driver_number"] == candidate["driver_number"] and l["lap_number"] is None))
                  and (number(l.get("lap_end_session_s")) is None or l["lap_end_session_s"] > release)
                  and (number(l.get("lap_start_session_s")) is None or l["lap_start_session_s"] < cutoff)]
    if unassigned:
        low = attained_low = 0
        high = attained_high = 3
        history.append({"reason": "history.unassignable_identity", "result": "unknown",
                        "key": None, "source_row_indices": unassigned})
    return {"prior_clean_streak_lower": low, "prior_clean_streak_upper": high,
            "prior_attained_lower": attained_low, "prior_attained_upper": attained_high,
            "history": history, "witness_keys": witnesses, "sequence_breaks": breaks,
            "bounds_capped_at": 3, "confirmed_clean_witness_count": len(witnesses)}


def build_recovery(confirmed, snapshot):
    base, base_episodes = build_eligibility(confirmed, snapshot)
    rebuilt, quarantined = build_dataset(snapshot)
    source_laps = sorted(rebuilt + quarantined, key=lambda l: l["source_row_index"])
    episodes = control_episodes(snapshot, source_laps, base_episodes)
    base_by_key = {key(r): r for r in base if r["analysis_profile"] == "green_flag_pace"}
    decisions = []
    for lap in sorted(confirmed, key=key):
        event, context, context_reasons = context_at(number(lap.get("lap_start_session_s")), snapshot, episodes)
        history = history_at(lap, source_laps, event)
        for definition, threshold in DEFINITIONS.items():
            if context != "pass":
                result, reason = context, context_reasons[0]
            elif event is None or history["prior_attained_lower"] >= threshold:
                result, reason = "pass", "recovery.no_prior_intervention" if event is None else "recovery.threshold_attained"
            elif history["prior_attained_upper"] >= threshold:
                result, reason = "unknown", "recovery.history_ambiguous"
            else:
                result, reason = "fail", "recovery.threshold_not_yet_attained"
            original = base_by_key[key(lap)]
            decision = deepcopy(original)
            evidence = {"definition": definition, "required_prior_clean_laps": threshold,
                        "cutoff_session_s": lap.get("lap_start_session_s"),
                        "episode_id": event["episode_id"] if event else None,
                        "episode_context_result": context, "context_reason_codes": context_reasons,
                        "release_session_s": event["end_session_s"] if event else None, **history}
            replacement = criterion("recovery_resolved", result, evidence, True, reason)
            replacement["source_ref"] = {"source_row_index": lap["source_row_index"], "snapshot_hash": lap["source_snapshot_sha256"]}
            decision["criteria"] = [replacement if c["criterion_id"] == "recovery_resolved" else c for c in decision["criteria"]]
            decision.update(recovery_policy_version=POLICY_VERSION, recovery_policy_hash=digest(POLICY),
                            sensitivity_definition=definition, analysis_id=f"green_flag_pace/{POLICY_VERSION}/{definition}",
                            recovery_result=result, recovery_status={"pass": "eligible", "fail": "ineligible", "unknown": "unknown"}[result],
                            recovery=evidence, physical_recovery_status="not_identified",
                            base_eligibility_status=original["eligibility_status"],
                            driver_code=lap.get("driver_code"), compound=lap.get("compound"), source_stint=lap.get("stint_number"))
            decision["eligibility_status"] = combine(decision["criteria"])
            decision["reason_codes"] = [c["reason_code"] for c in decision["criteria"]]
            decision["blocking_reason_codes"] = [c["reason_code"] for c in decision["criteria"] if c["required"] and c["result"] in ("fail", "unknown")]
            decisions.append(decision)
    return decisions, episodes


def audit(decisions):
    report = {"recovery_policy_version": POLICY_VERSION, "definitions": {}, "checks": {}}
    sets = {}
    dimensions = ("driver_number", "lap_number", "compound", "source_stint", "driver_source_stint", "preceding_episode")
    for definition in DEFINITIONS:
        selected = [r for r in decisions if r["sensitivity_definition"] == definition]
        counts = {s: sum(r["eligibility_status"] == s for r in selected) for s in ("eligible", "ineligible", "unknown")}
        distributions = {}
        for dim in dimensions:
            grouped = defaultdict(Counter)
            for r in selected:
                value = [r["driver_number"], r["source_stint"]] if dim == "driver_source_stint" else r["recovery"]["episode_id"] if dim == "preceding_episode" else r.get(dim)
                grouped[json.dumps(value, sort_keys=True)][r["eligibility_status"]] += 1
            distributions[dim] = {g: {s: c.get(s, 0) for s in counts} for g, c in sorted(grouped.items())}
        report["definitions"][definition] = {"total": len(selected), "counts": counts,
            "percentages": {s: 100 * n / len(selected) if selected else None for s, n in counts.items()},
            "distributions": distributions, "reason_counts": dict(Counter(c for r in selected for c in r["blocking_reason_codes"]))}
        sets[definition] = {key(r) for r in selected if r["eligibility_status"] == "eligible"}
    identities = [(*key(r), r["sensitivity_definition"]) for r in decisions]
    report["checks"] = {"unique_decisions": len(identities) == len(set(identities)),
                        "four_decisions_per_observation": all(n == 4 for n in Counter(key(r) for r in decisions).values()),
                        "nested_eligible_sets": all(sets[f"R{k}"] <= sets[f"R{k-1}"] for k in (1, 2, 3)),
                        "provenance_present": all(r["source_snapshot_hash"] and r["recovery_policy_version"] == POLICY_VERSION for r in decisions)}
    return report


def encoded(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=False, indent=2, allow_nan=False).encode("utf-8")


def write_artifacts(output, completed_path, snapshot_path):
    output = Path(output)
    if output.exists():
        raise ValueError("Output directory exists; choose a new directory")
    inputs = {"completed": Path(completed_path).read_bytes(), "snapshot": Path(snapshot_path).read_bytes()}
    decisions, episodes = build_recovery(json.loads(inputs["completed"]), json.loads(inputs["snapshot"]))
    report = audit(decisions)
    if not all(report["checks"].values()):
        raise ValueError("Recovery structural validation failed")
    payloads = {"recovery.json": decisions, "episodes.json": episodes, "validation.json": report, "policy.json": POLICY}
    data = {n: encoded(v) for n, v in payloads.items()}
    manifest = {"recovery_policy_version": POLICY_VERSION, "definitions": list(DEFINITIONS),
                "policy_hash": digest(POLICY), "base_policy_hash": digest(BASE_POLICY),
                "input_file_sha256": {n: hashlib.sha256(v).hexdigest() for n, v in inputs.items()},
                "code_sha256": {n: hashlib.sha256(Path(__file__).with_name(n).read_bytes()).hexdigest()
                                for n in ("recovery.py", "eligibility.py", "completed_laps.py")},
                "output_file_sha256": {n: hashlib.sha256(v).hexdigest() for n, v in data.items()}}
    data["manifest.json"] = encoded(manifest)
    output.mkdir(parents=True, exist_ok=False)
    for name, content in data.items():
        (output / name).write_bytes(content)
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--completed", required=True, type=Path)
    parser.add_argument("--snapshot", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--all-definitions", action="store_true", required=True,
                        help="Explicitly evaluate all R0/R1/R2/R3; no default policy")
    args = parser.parse_args()
    report = write_artifacts(args.output, args.completed, args.snapshot)
    print(json.dumps({k: v["counts"] for k, v in report["definitions"].items()}, indent=2))


if __name__ == "__main__":
    main()
