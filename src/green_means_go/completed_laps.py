"""Build confirmed completed-driver-lap observations from FastF1 timing data.

No telemetry, interpolation, prediction, or pace-based exclusion is used.
The standard-library transformation can also rebuild a saved source snapshot.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
from collections import Counter
from pathlib import Path

RULE_VERSION = "completed-driver-lap/1.0.0"
NORMALIZATION_VERSION = "fastf1-snapshot/1.1.0"
TIMING_TOLERANCE_S = 0.003
WEATHER_STALE_AFTER_S = 120.0
KEY = ("session_id", "driver_number", "lap_number")
TRACK_CODES = {"1", "2", "4", "5", "6", "7"}
TIME_FIELDS = {
    "LapStartTime", "Time", "LapTime", "PitInTime", "PitOutTime",
    "Sector1Time", "Sector2Time", "Sector3Time", "Sector1SessionTime",
    "Sector2SessionTime", "Sector3SessionTime",
}


def number(value):
    if isinstance(value, bool) or value is None:
        return None
    try:
        result = float(value)
        return result if math.isfinite(result) else None
    except (TypeError, ValueError):
        return None


def integer(value):
    result = number(value)
    return int(result) if result is not None and result.is_integer() else None


def text(value):
    return str(value).strip() if value is not None and str(value).strip() else None


def boolean(value):
    return value if isinstance(value, bool) else None


def canonical_bytes(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=False,
                      allow_nan=False, separators=(",", ":")).encode("utf-8")


def digest(value):
    return hashlib.sha256(canonical_bytes(value)).hexdigest()


def session_time_origin(session, pd):
    """Read FastF1's UTC/session origin without inventing a replacement.

    FastF1 3.8.3 computes this property while loading telemetry. Missing data
    can still leave the property unavailable even when telemetry was requested.
    """
    from fastf1.exceptions import DataNotLoadedError

    try:
        origin = session.t0_date
    except (AttributeError, DataNotLoadedError):
        return None
    if origin is None or pd.isna(origin):
        return None
    origin = pd.Timestamp(origin)
    return origin.tz_localize("UTC") if origin.tzinfo is None else origin.tz_convert("UTC")


def source_table(session, name, pd):
    """Preserve unavailable tables as null, not as an observed empty table."""
    from fastf1.exceptions import DataNotLoadedError

    try:
        table = getattr(session, name)
    except (AttributeError, DataNotLoadedError):
        return None
    if table is None:
        return None
    records = []
    has_utc_times = False
    unaligned_utc_times = False
    for row in table.to_dict("records"):
        normalized = {}
        for key, value in row.items():
            if pd.isna(value):
                normalized[key] = None
            elif key in TIME_FIELDS and isinstance(value, pd.Timedelta):
                normalized[key] = value.total_seconds()
            elif key == "Time" and isinstance(value, pd.Timestamp):
                # Race control uses UTC; other timelines use session seconds.
                has_utc_times = True
                timestamp = value.tz_localize("UTC") if value.tzinfo is None else value.tz_convert("UTC")
                normalized["TimeUtc"] = timestamp.isoformat()
                origin = session_time_origin(session, pd)
                unaligned_utc_times = unaligned_utc_times or origin is None
                normalized[key] = ((timestamp - origin).total_seconds()
                                   if origin is not None else None)
            elif isinstance(value, pd.Timestamp):
                normalized[key] = value.isoformat()
            elif hasattr(value, "item"):
                normalized[key] = value.item()
            else:
                normalized[key] = value
        records.append(normalized)
    columns = list(table.columns)
    if has_utc_times:
        columns.append("TimeUtc")
        for record in records:
            record.setdefault("TimeUtc", None)
    return {"columns": columns, "rows": records,
            "time_alignment": "unknown_origin" if unaligned_utc_times else "session_seconds"}


def capture_session(session, season, round_number, session_type):
    """Capture only timing/context inputs, retaining FastF1 source flags."""
    import fastf1
    import pandas as pd

    origin = session_time_origin(session, pd)
    return {
        "snapshot_schema_version": 1,
        "metadata": {
            "session_id": f"{season}-{round_number:02d}-{session_type}",
            "season": season, "round_number": round_number,
            "session_type": session_type,
            "event_name": str(session.event["EventName"]),
            "fastf1_version": fastf1.__version__,
            "source_session_ref": session.api_path,
            "normalization_version": NORMALIZATION_VERSION,
            "source_time_origin_utc": origin.isoformat() if origin is not None else None,
        },
        **{name: source_table(session, name, pd) for name in (
            "laps", "track_status", "session_status", "weather_data",
            "race_control_messages")},
    }


def rows(snapshot, name):
    table = snapshot.get(name)
    return table["rows"] if table is not None else []


def timeline(snapshot, name):
    """Conflicting simultaneous states become unknown; never interpolate."""
    grouped = {}
    for row in rows(snapshot, name):
        time = number(row.get("Time"))
        if time is not None:
            grouped.setdefault(time, set()).add(text(row.get("Status")))
    return [(time, next(iter(states)) if len(states) == 1 else None)
            for time, states in sorted(grouped.items())]


def overlaps(states, start, end, known_codes):
    """Intersect [lap_start, lap_end) with right-continuous status intervals.

    The last state remains effective to the requested lap end. A missing
    initial state or an unknown state makes duration estimates unavailable.
    """
    if start is None or end is None or end <= start:
        return None
    durations = {code: 0.0 for code in known_codes}
    covered = 0.0
    for index, (time, state) in enumerate(states):
        next_time = states[index + 1][0] if index + 1 < len(states) else end
        duration = max(0.0, min(end, next_time) - max(start, time))
        if duration and state not in known_codes:
            return None
        if duration:
            durations[state] += duration
            covered += duration
    return durations if math.isclose(covered, end - start, abs_tol=1e-7) else None


def weather_context(snapshot, start, end):
    mapping = {"AirTemp": "air_temp_c", "TrackTemp": "track_temp_c",
               "Humidity": "humidity_pct", "Pressure": "pressure_mbar",
               "WindSpeed": "wind_speed_mps", "WindDirection": "wind_direction_deg"}
    result = {name: None for name in mapping.values()}
    result.update(rainfall_observed=None, weather_sample_session_s=None,
                  weather_sample_age_at_lap_end_s=None, weather_alignment_method=None)
    if start is None or end is None:
        return result
    samples = sorted((row for row in rows(snapshot, "weather_data")
                      if number(row.get("Time")) is not None), key=lambda row: row["Time"])
    within = [row for row in samples if start <= row["Time"] < end]
    before = [row for row in samples if row["Time"] < start]
    sample = within[0] if within else before[-1] if before else None
    if sample is None:
        return result
    result.update({target: number(sample.get(source)) for source, target in mapping.items()})
    result.update(rainfall_observed=boolean(sample.get("Rainfall")),
                  weather_sample_session_s=sample["Time"],
                  weather_sample_age_at_lap_end_s=end - sample["Time"],
                  weather_alignment_method="first_within_lap" if within else "last_before_lap")
    return result


def event_refs(snapshot, driver, start, end):
    if snapshot.get("race_control_messages") is None or start is None or end is None:
        return None
    # Unplaceable messages mean unknown coverage, not a known empty interval.
    if any(number(event.get("Time")) is None for event in rows(snapshot, "race_control_messages")):
        return None
    refs = []
    for index, event in enumerate(rows(snapshot, "race_control_messages")):
        time = number(event.get("Time"))
        if time is None or not start <= time < end:
            continue
        scope = (text(event.get("Scope")) or "").lower()
        racing_number = text(event.get("RacingNumber"))
        if scope == "driver" or racing_number is not None:
            if racing_number != driver:
                continue
        # Sector messages are context, not proof the driver encountered a flag.
        refs.append(index)
    return refs


def build_dataset(snapshot):
    if snapshot.get("snapshot_schema_version") != 1:
        raise ValueError("Unsupported source snapshot schema")
    meta = snapshot["metadata"]
    for field in ("session_id", "fastf1_version", "source_session_ref"):
        if not text(meta.get(field)):
            raise ValueError(f"Missing source metadata: {field}")
    if snapshot.get("laps") is None:
        raise ValueError("The source laps table is unavailable")
    source_rows = rows(snapshot, "laps")
    source_columns = set(snapshot["laps"]["columns"])
    snapshot_hash = digest(snapshot)
    keys = [(text(row.get("DriverNumber")), integer(row.get("LapNumber")))
            for row in source_rows]
    key_counts = Counter(keys)
    nonmonotonic_keys = set()
    for driver in {key[0] for key in keys}:
        ordered = sorted(((key, number(row.get("Time"))) for row, key in zip(source_rows, keys)
                          if key[0] == driver and key[1] is not None), key=lambda item: item[0][1])
        for (previous_key, previous_end), (current_key, current_end) in zip(ordered, ordered[1:]):
            if previous_key != current_key and previous_end is not None and current_end is not None and current_end <= previous_end:
                nonmonotonic_keys.update((previous_key, current_key))
    track_timeline = timeline(snapshot, "track_status")
    session_timeline = timeline(snapshot, "session_status")
    restart_times = []
    aborted = False
    for time, state in session_timeline:
        if state == "Aborted":
            aborted = True
        elif state == "Started" and aborted:
            restart_times.append(time)
            aborted = False
    restart_keys = set()
    for restart in restart_times:
        for driver in {key[0] for key in keys}:
            candidates = [(number(row.get("LapStartTime")), key)
                          for row, key in zip(source_rows, keys)
                          if key[0] == driver and number(row.get("LapStartTime")) is not None
                          and number(row.get("LapStartTime")) >= restart]
            if candidates:
                restart_keys.add(min(candidates, key=lambda item: item[0])[1])
    confirmed, unconfirmed = [], []
    for source_index, (lap, key) in enumerate(zip(source_rows, keys)):
        driver, lap_number = key
        start, end = number(lap.get("LapStartTime")), number(lap.get("Time"))
        lap_time = number(lap.get("LapTime"))
        generated = boolean(lap.get("FastF1Generated"))
        reasons, quality, comparison = [], [], []
        if driver is None or lap_number is None or lap_number <= 0:
            reasons.append("invalid_identity")
        if key_counts[key] > 1:
            reasons.append("duplicate_driver_lap_key")
        if key in nonmonotonic_keys:
            reasons.append("nonmonotonic_driver_lap_end_times")
        if generated is not False:
            reasons.append("source_generated" if generated else "source_generated_unknown")
        if lap_time is None or lap_time <= 0:
            reasons.append("missing_or_nonpositive_lap_time")
        if end is None or end < 0:
            reasons.append("missing_or_invalid_end_time")
        if start is not None and (start < 0 or (end is not None and end <= start)):
            reasons.append("invalid_boundary_order")
        record = {
            **meta, "driver_number": driver, "driver_code": text(lap.get("Driver")),
            "team": text(lap.get("Team")), "lap_number": lap_number,
            "lap_start_session_s": start, "lap_end_session_s": end,
            "lap_time_s": lap_time,
            **{f"sector{i}_time_s": number(lap.get(f"Sector{i}Time")) for i in (1, 2, 3)},
            "compound": text(lap.get("Compound")),
            "tyre_life_laps": number(lap.get("TyreLife")),
            "stint_number": integer(lap.get("Stint")),
            "fresh_tyre": boolean(lap.get("FreshTyre")),
            "pit_in_session_s": number(lap.get("PitInTime")),
            "pit_out_session_s": number(lap.get("PitOutTime")),
            "is_inlap": lap.get("PitInTime") is not None if "PitInTime" in source_columns else None,
            "is_outlap": lap.get("PitOutTime") is not None if "PitOutTime" in source_columns else None,
            "track_status_raw": text(lap.get("TrackStatus")),
            "source_is_accurate": boolean(lap.get("IsAccurate")),
            "source_generated": generated,
            "source_deleted": boolean(lap.get("Deleted")),
            "source_deleted_reason": text(lap.get("DeletedReason")),
            "completion_status": "confirmed" if not reasons else "unknown",
            "completion_evidence": "source_timed_lap_non_generated" if not reasons else None,
            "completion_exclusion_reasons": reasons,
            "source_type": "fastf1.session.laps", "source_row_index": source_index,
            "source_snapshot_sha256": snapshot_hash,
            "observation_rule_version": RULE_VERSION,
            "is_race_start_lap": lap_number == 1 if meta.get("session_type") in ("R", "S") else None,
            "is_restart_lap": key in restart_keys if session_timeline else None,
            "race_control_event_refs": event_refs(snapshot, driver, start, end),
            **weather_context(snapshot, start, end),
        }
        sectors = [record[f"sector{i}_time_s"] for i in (1, 2, 3)]
        record["sector_sum_error_s"] = (sum(sectors) - lap_time
                                        if all(value is not None for value in sectors)
                                        and lap_time is not None else None)
        record["boundary_duration_error_s"] = (end - start - lap_time
                                               if None not in (start, end, lap_time) else None)
        if start is None:
            quality.append("missing_lap_start")
        if any(value is None for value in sectors):
            quality.append("missing_sector_time")
        if any(value is not None and value <= 0 for value in sectors):
            quality.append("nonpositive_sector_time")
        for field in ("sector_sum_error_s", "boundary_duration_error_s"):
            if record[field] is not None and abs(record[field]) > TIMING_TOLERANCE_S + 1e-9:
                quality.append(field.removesuffix("_s") + "_exceeds_tolerance")
        status_durations = overlaps(track_timeline, start, end, TRACK_CODES)
        record["track_context_complete"] = status_durations is not None
        record["track_status_codes"] = (sorted(code for code, duration in status_durations.items()
                                               if duration > 0) if status_durations is not None else None)
        for name, code in (("sc", "4"), ("vsc", "6"), ("vsc_ending", "7"), ("red_flag", "5"), ("yellow_flag", "2")):
            record[f"{name}_overlap_s"] = status_durations[code] if status_durations is not None else None
            if status_durations is not None and status_durations[code] > 0:
                comparison.append(name)
        # Preserve source context even when event-timeline coverage is absent.
        raw_status = record["track_status_raw"]
        for name, code in (("sc", "4"), ("vsc", "6"), ("vsc_ending", "7"), ("red_flag", "5"), ("yellow_flag", "2")):
            if raw_status and code in raw_status:
                comparison.append(f"source_{name}")
        if status_durations is None:
            quality.append("track_context_unknown")
        if not session_timeline:
            quality.append("session_context_unknown")
        if record["race_control_event_refs"] is None:
            quality.append("race_control_context_unknown")
        if record["weather_sample_session_s"] is None:
            quality.append("weather_unavailable")
        elif record["weather_sample_age_at_lap_end_s"] > WEATHER_STALE_AFTER_S:
            quality.append("weather_sample_stale")
        if record["source_is_accurate"] is not True:
            quality.append("source_accuracy_false_or_unknown")
        if record["source_deleted"] is None:
            quality.append("source_deletion_unknown")
        for field in ("compound", "tyre_life_laps", "stint_number", "fresh_tyre"):
            if record[field] is None:
                quality.append(f"missing_{field}")
        for field in ("is_inlap", "is_outlap", "is_race_start_lap", "is_restart_lap", "source_deleted"):
            if record[field] is True:
                comparison.append(field)
        if record["is_inlap"] is None or record["is_outlap"] is None:
            quality.append("pit_context_unknown")
        record["quality_flags"] = sorted(set(quality))
        record["comparison_exclusion_reasons"] = sorted(set(comparison))
        record["timing_quality"] = "review_required" if any(
            flag.startswith(("missing_lap_start", "missing_sector", "nonpositive_sector"))
            or "exceeds_tolerance" in flag for flag in quality) else "checks_passed"
        (unconfirmed if reasons else confirmed).append(record)
    confirmed.sort(key=lambda row: (row["driver_number"], row["lap_number"]))
    return confirmed, unconfirmed


def validation_report(snapshot, confirmed, unconfirmed):
    keys = [tuple(row[field] for field in KEY) for row in confirmed]
    checks = {
        "nonempty_dataset": bool(confirmed),
        "unique_keys": len(keys) == len(set(keys)),
        "only_confirmed": all(row["completion_status"] == "confirmed" for row in confirmed),
        "positive_lap_times": all(row["lap_time_s"] > 0 for row in confirmed),
        "no_generated_laps": all(row["source_generated"] is False for row in confirmed),
        "all_source_rows_accounted_for": len(rows(snapshot, "laps")) == len(confirmed) + len(unconfirmed),
        "source_and_derived_flags_separate": all("source_is_accurate" in row and "quality_flags" in row for row in confirmed),
        "overlaps_within_boundaries": all(
            all(row[f"{name}_overlap_s"] is None or
                0 <= row[f"{name}_overlap_s"] <= row["lap_end_session_s"] - row["lap_start_session_s"] + 1e-7
                for name in ("sc", "vsc", "vsc_ending", "red_flag", "yellow_flag"))
            for row in confirmed),
    }
    missingness = {field: {"count": sum(row[field] is None for row in confirmed),
                            "fraction": sum(row[field] is None for row in confirmed) / len(confirmed)}
                   for field in confirmed[0]} if confirmed else {}
    consistency = {}
    for field in ("sector_sum_error_s", "boundary_duration_error_s"):
        values = [row[field] for row in confirmed if row[field] is not None]
        consistency[field] = {"available": len(values), "min": min(values) if values else None,
                              "max": max(values) if values else None,
                              "above_tolerance": sum(abs(value) > TIMING_TOLERANCE_S + 1e-9 for value in values)}
    special = {}
    for flag in ("is_inlap", "is_outlap", "source_deleted", "is_race_start_lap", "is_restart_lap"):
        special[flag] = {"confirmed": sum(row[flag] is True for row in confirmed),
                         "unconfirmed": sum(row[flag] is True for row in unconfirmed)}
    for status, code in (("sc", "4"), ("vsc", "6"), ("red_flag", "5")):
        special[status] = {"confirmed": sum(code in (row["track_status_raw"] or "") for row in confirmed),
                           "unconfirmed": sum(code in (row["track_status_raw"] or "") for row in unconfirmed)}
    return {"metadata": snapshot["metadata"], "observation_rule_version": RULE_VERSION,
            "source_snapshot_sha256": digest(snapshot), "checks": checks,
            "confirmed_count": len(confirmed), "unconfirmed_count": len(unconfirmed),
            "completion_exclusion_counts": dict(Counter(reason for row in unconfirmed for reason in row["completion_exclusion_reasons"])),
            "quality_flag_counts": dict(Counter(flag for row in confirmed for flag in row["quality_flags"])),
            "special_laps": special, "missingness": missingness, "consistency": consistency,
            "timing_tolerance_s": TIMING_TOLERANCE_S,
            "interval_rule": "[lap_start, lap_end); right-continuous states; unknown coverage -> null",
            "independence_assumed": False}


def write_outputs(directory, snapshot, confirmed, unconfirmed, report):
    directory.mkdir(parents=True, exist_ok=False)
    payloads = {"source_snapshot.json": snapshot, "completed_laps.json": confirmed,
                "unconfirmed_laps.json": unconfirmed, "validation.json": report}
    for filename, value in payloads.items():
        (directory / filename).write_text(json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False), encoding="utf-8")
    if confirmed:
        with (directory / "completed_laps.csv").open("w", newline="", encoding="utf-8") as handle:
            writer = csv.DictWriter(handle, fieldnames=list(confirmed[0]))
            writer.writeheader()
            for row in confirmed:
                writer.writerow({key: json.dumps(value) if isinstance(value, (list, dict)) else value
                                 for key, value in row.items()})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--snapshot", type=Path, help="Rebuild from a normalized source snapshot, offline")
    parser.add_argument("--year", type=int)
    parser.add_argument("--round", dest="round_number", type=int)
    parser.add_argument("--session", choices=("R", "S"), default="R")
    parser.add_argument("--cache", type=Path)
    parser.add_argument("--output", type=Path, required=True, help="New output directory; existing directories are refused")
    args = parser.parse_args()
    if args.output.exists():
        parser.error("Output directory already exists; select a new directory")
    if args.snapshot:
        snapshot = json.loads(args.snapshot.read_text(encoding="utf-8"))
    else:
        if args.year is None or args.round_number is None or args.cache is None:
            parser.error("Live loading requires --year, --round and --cache")
        import fastf1

        args.cache.mkdir(parents=True, exist_ok=True)
        fastf1.Cache.enable_cache(str(args.cache))
        session = fastf1.get_session(args.year, args.round_number, args.session)
        # Telemetry loading supplies t0_date for UTC race-control alignment.
        # Lap boundaries and completed durations still come only from laps.
        session.load(laps=True, telemetry=True, weather=True, messages=True)
        snapshot = capture_session(session, args.year, args.round_number, args.session)
    confirmed, unconfirmed = build_dataset(snapshot)
    report = validation_report(snapshot, confirmed, unconfirmed)
    report["builder_sha256"] = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
    write_outputs(args.output, snapshot, confirmed, unconfirmed, report)
    print(json.dumps({"confirmed_count": len(confirmed), "unconfirmed_count": len(unconfirmed),
                      "checks": report["checks"]}, indent=2))
    if not all(report["checks"].values()):
        raise SystemExit("Validation failed; inspect validation.json")


if __name__ == "__main__":
    main()
