"""Origin-only views and synthetic-testable, token-preserving provenance joins.

Adapters supply frozen parent origin/link context with original source references.
This module does not estimate recovery or authorize historical execution.
"""

from copy import deepcopy
from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path

from .decimal_numeric import (IntegrityStop, NumberToken, binary_audit, binary_fraction,
                              canonical_decimal, parse_json_token, read_token_json,
                              subtract_exact)

CONTEXT = ("source_stint", "compound", "episode_id", "rainfall")
ORIGIN_FIELDS = ("session_id", "driver_number", "origin_lap", "R", "origin_time_s",
                 "retrospective_eligible", "source_stint", "compound", "tyre_age",
                 "episode_id", "track_status", "rainfall", "weather_time_s",
                 "context_status", "field_provenance", "direct_status")


def lap_key(session, driver, lap):
    return f"{session}|{driver}|{lap}"


def link_key(session, driver, lap, scenario):
    return f"{lap_key(session, driver, lap)}|{scenario}"


def require_integer(value, positive=False):
    if type(value) is not int or value < (1 if positive else 0):
        raise IntegrityStop("INVALID_ID_OR_COUNT")
    return value


@dataclass(frozen=True)
class BoundSources:
    laps: dict
    origins: dict
    links: dict
    b0: dict
    source: dict


@dataclass(frozen=True)
class OriginView:
    origin: dict
    laps: dict
    links: dict
    b0: dict
    source: dict


def bind_sources(laps, origins, links, b0, source):
    """Bind normalized adapter rows. All raw LapTime lexemes must be NumberToken."""
    maps = []
    for rows, kind in ((laps, "lap"), (origins, "origin"), (links, "link"), (b0, "b0")):
        index = {}
        for row in rows:
            session, driver = row["session_id"], row["driver_number"]
            if not isinstance(session, str) or not isinstance(driver, str):
                raise IntegrityStop("IDENTITY_TYPE")
            n = require_integer(row["lap_number" if kind == "lap" else "origin_lap"], True)
            key = lap_key(session, driver, n)
            if kind != "lap":
                if row["R"] not in ("R0", "R1", "R2", "R3"):
                    raise IntegrityStop("INVALID_R")
                key += "|" + row["R"]
            if key in index:
                raise IntegrityStop("DUPLICATE_SOURCE_IDENTITY")
            if kind == "lap":
                if not isinstance(row["lap_time_token"], NumberToken):
                    raise IntegrityStop("LOST_SOURCE_NUMBER_TOKEN")
                if parse_json_token(row["lap_time_token"]) <= 0:
                    raise IntegrityStop("NONPOSITIVE_SOURCE_LAPTIME")
            if kind == "link" and row["target_lap"] != n + 1:
                raise IntegrityStop("NONNUMBERED_TRANSITION")
            index[key] = deepcopy(row)
        maps.append(index)
    return BoundSources(*maps, deepcopy(source))


def load_bound_sources(manifest):
    """Read only explicitly allowlisted, hash-bound adapter inputs.

    Callers must supply session/role permissions; this is not a race launcher.
    The Phase A harness uses synthetic adapter files exclusively.
    """
    roles = {}
    seen = set()
    input_bindings = {}
    for item in manifest["inputs"]:
        path = Path(item["path"]).resolve()
        if path in seen or item["role"] in roles:
            raise IntegrityStop("DUPLICATE_INPUT_BINDING")
        seen.add(path)
        try:
            raw = path.read_bytes()
        except OSError as exc:
            raise IntegrityStop("SOURCE_UNAVAILABLE") from exc
        if sha256(raw).hexdigest() != item["sha256"]:
            raise IntegrityStop("SOURCE_HASH_MISMATCH")
        roles[item["role"]] = read_token_json(raw.decode("utf-8"))
        input_bindings[item["role"]] = (path, item["sha256"])
    if set(roles) != {"adapter"}:
        raise IntegrityStop("INPUT_ROLE_ALLOWLIST")
    adapter_path, adapter_hash = input_bindings["adapter"]
    # This normalized bundle contains every source/parent/ledger row it exposes.
    # Its metadata cannot claim an unrelated original source or ledger hash.
    for field in ("snapshot_sha256", "completed_sha256", "historical_issuance_sha256", "historical_scoring_sha256"):
        if manifest["source"][field] != adapter_hash:
            raise IntegrityStop("ADAPTER_SOURCE_BINDING_MISMATCH")
    for field in ("snapshot_path", "completed_path"):
        if Path(manifest["source"][field]).resolve() != adapter_path:
            raise IntegrityStop("ADAPTER_SOURCE_PATH_MISMATCH")
    # IDs/counts are converted only from integer lexemes, never float tokens.
    data = roles["adapter"]
    for kind in ("laps", "origins", "links", "b0"):
        for row in data[kind]:
            for field in ("lap_number", "origin_lap", "target_lap", "source_row_index",
                          "source_stint", "tyre_age", "origin_age"):
                if field in row and isinstance(row[field], NumberToken):
                    token = row[field]
                    if not token.isascii() or not token.isdigit():
                        raise IntegrityStop("INTEGER_TOKEN_REQUIRED")
                    row[field] = int(token)
            if kind == "laps":
                if "LapTime" not in row or not isinstance(row["LapTime"], NumberToken):
                    raise IntegrityStop("LOST_SOURCE_LAPTIME_TOKEN")
                row["lap_time_token"] = row.pop("LapTime")
            if kind == "b0":
                row["source_row_indices"] = [require_integer(int(v)) if isinstance(v, NumberToken) and v.isascii() and v.isdigit()
                                              else require_integer(v) for v in row["source_row_indices"]]
            if kind == "origins":
                for audit in row["field_provenance"]:
                    if isinstance(audit["value"], NumberToken):
                        value = audit["value"]
                        if not value.isascii() or not value.isdigit():
                            raise IntegrityStop("AUDIT_CONTEXT_INTEGER_TOKEN")
                        audit["value"] = int(value)
    result = bind_sources(data["laps"], data["origins"], data["links"], data["b0"], manifest["source"])
    if any(row["session_id"] not in manifest["sessions"] for row in result.laps.values()):
        raise IntegrityStop("SESSION_ALLOWLIST")
    return result


def construct_origin_view(sources, key):
    if key not in sources.origins:
        raise IntegrityStop("ORIGIN_NOT_BOUND")
    raw = sources.origins[key]
    origin = {f: deepcopy(raw[f]) for f in ORIGIN_FIELDS}
    n = origin["origin_lap"]
    cutoff = origin["origin_time_s"]
    session, driver, scenario = origin["session_id"], origin["driver_number"], origin["R"]
    if cutoff is None:
        own_key = lap_key(session, driver, n)
        own = {own_key: deepcopy(sources.laps[own_key])} if own_key in sources.laps else {}
        return OriginView(origin, own, {}, {}, deepcopy(sources.source))
    t = parse_json_token(cutoff)
    laps = {}
    for k, row in sources.laps.items():
        if row["session_id"] != session or row["driver_number"] != driver or row["lap_number"] > n:
            continue
        end = row["lap_end_session_s"]
        if end is not None and parse_json_token(end) <= t:
            laps[k] = deepcopy(row)
    links, forecasts = {}, {}
    for k, row in sources.links.items():
        if (row["session_id"], row["driver_number"], row["R"]) != (session, driver, scenario):
            continue
        if row["origin_lap"] >= n or row["target_lap"] > n:
            continue
        end = row["target_end_s"]
        if end is not None and parse_json_token(end) <= t:
            links[k] = deepcopy(row)
            if k in sources.b0:
                forecasts[k] = deepcopy(sources.b0[k])
    return OriginView(origin, laps, links, forecasts, deepcopy(sources.source))


def structural_status(view):
    q = view.origin
    selected = q["retrospective_eligible"]
    if selected is not None and type(selected) is not bool:
        raise IntegrityStop("ELIGIBILITY_TYPE")
    required = ("origin_time_s", "source_stint", "compound", "tyre_age", "episode_id",
                "track_status", "rainfall", "weather_time_s")
    unknown = any(q[f] is None for f in required) or q["context_status"] != "KNOWN"
    if q["rainfall"] is not None and type(q["rainfall"]) is not bool:
        raise IntegrityStop("RAINFALL_TYPE")
    if q["origin_time_s"] is not None and q["weather_time_s"] is not None:
        age = parse_json_token(q["origin_time_s"]) - parse_json_token(q["weather_time_s"])
        if age < 0:
            raise IntegrityStop("FUTURE_WEATHER_LEAKAGE")
        unknown |= age > 120
    if selected is False:
        return "OUTSIDE_COHORT"
    if selected is None or unknown:
        return "UNKNOWN"
    if q["track_status"] != "1":
        return "OUTSIDE_COHORT"
    return "ELIGIBLE"


def verify_frozen_b0(record, origin_lap, historical_origin):
    if record["model"] != "B0" or record["R"] != historical_origin["R"]:
        raise IntegrityStop("HISTORICAL_B0_IDENTITY")
    if record["issued"] is not True:
        return False
    if record["origin_lap"] != origin_lap["lap_number"] or record["target_lap"] != record["origin_lap"] + 1:
        raise IntegrityStop("HISTORICAL_B0_TARGET")
    origin_time = parse_json_token(historical_origin["origin_time_s"])
    if parse_json_token(record["max_admitted_time_s"]) > origin_time:
        raise IntegrityStop("HISTORICAL_OWN_PREFIX_LEAKAGE")
    if parse_json_token(record["max_admitted_time_s"]) != origin_time:
        raise IntegrityStop("HISTORICAL_B0_MAXIMUM_MISMATCH")
    expected = lap_key(record["session_id"], record["driver_number"], record["origin_lap"])
    if record["history_keys"] != [expected] or record["source_row_indices"] != [origin_lap["source_row_index"]]:
        raise IntegrityStop("HISTORICAL_B0_PROVENANCE")
    if parse_json_token(origin_lap["lap_end_session_s"]) != origin_time:
        raise IntegrityStop("HISTORICAL_ORIGIN_TIME_MISMATCH")
    # Historical B0 was binary64 persistence. This check does not set decimal ties.
    if binary_fraction(record["historical_binary_forecast_token"]) != binary_fraction(origin_lap["lap_time_token"]):
        raise IntegrityStop("HISTORICAL_B0_SOURCE_MISMATCH")
    return True


def reconstruct_residuals(view):
    q = view.origin
    status = structural_status(view)
    if status != "ELIGIBLE":
        return {"residuals": [], "suffix_lap_keys": [], "stop_reason": "origin_gate", "status": status}
    session, driver, n, scenario = q["session_id"], q["driver_number"], q["origin_lap"], q["R"]
    cutoff = parse_json_token(q["origin_time_s"])
    current, suffix, residuals, stop = n, [], [], "start_of_numbered_history"
    while current >= 1:
        key = lap_key(session, driver, current)
        lap = view.laps.get(key)
        if lap is None:
            stop = "missing_predecessor"
            break
        if lap["confirmed"] is not True:
            raise IntegrityStop("UNCONFIRMED_SOURCE_IN_ORIGIN_VIEW")
        if (lap["source_stint"], lap["compound"]) != (q["source_stint"], q["compound"]):
            stop = "source_context_change"
            break
        if lap["tyre_age"] is None:
            stop = "missing_required_history"
            break
        if current == n and parse_json_token(lap["lap_end_session_s"]) != cutoff:
            raise IntegrityStop("ORIGIN_COMPLETION_TIME_MISMATCH")
        suffix.append(key)
        previous = current - 1
        lk = link_key(session, driver, previous, scenario)
        link = view.links.get(lk)
        if link is None:
            stop = "previous_link_unavailable"
            break
        if link["target_lap"] != current or parse_json_token(link["target_end_s"]) != parse_json_token(lap["lap_end_session_s"]):
            raise IntegrityStop("LINK_SOURCE_TIMING_MISMATCH")
        if link["origin_eligible"] is not True or link["realized_status"] != "SUPPORTED":
            stop = "previous_link_not_compatible"
            break
        if link["track_status"] != "1" or link["context_status"] != "KNOWN" or link["weather_time_s"] is None:
            stop = "previous_link_not_compatible"
            break
        historical_weather_age = parse_json_token(link["origin_time_s"]) - parse_json_token(link["weather_time_s"])
        if historical_weather_age < 0:
            raise IntegrityStop("HISTORICAL_FUTURE_WEATHER")
        if historical_weather_age > 120:
            stop = "previous_link_not_compatible"
            break
        if any(link[f] != q[f] or link[f] is None for f in CONTEXT):
            stop = "previous_regime_change"
            break
        if link["origin_age"] is None or link["origin_age"] + 1 != lap["tyre_age"]:
            stop = "age_continuity_unknown_or_failed"
            break
        previous_lap = view.laps.get(lap_key(session, driver, previous))
        if previous_lap is None:
            stop = "missing_predecessor"
            break
        if (previous_lap["source_stint"], previous_lap["compound"]) != (q["source_stint"], q["compound"]) or previous_lap["tyre_age"] != link["origin_age"]:
            stop = "source_context_change"
            break
        if previous_lap["confirmed"] is not True:
            stop = "previous_link_not_compatible"
            break
        forecast = view.b0.get(lk)
        if forecast is not None and verify_frozen_b0(forecast, previous_lap, link):
            error = subtract_exact(lap["lap_time_token"], previous_lap["lap_time_token"])
            # Verify the immutable historical binary ledger independently of decimal ties.
            expected_binary_error = float(lap["lap_time_token"]) - float(forecast["historical_binary_forecast_token"])
            if binary_fraction(forecast["historical_binary_error_token"]) != binary_fraction(repr(expected_binary_error)):
                raise IntegrityStop("HISTORICAL_BINARY_ERROR_MISMATCH")
            residuals.append({
                "residual_key": lk, "session_id": session, "driver_number": driver,
                "origin_lap": previous, "target_lap": current, "R": scenario,
                **{f: link[f] for f in CONTEXT}, "origin_age": link["origin_age"],
                "historical_origin_time_s": canonical_decimal(parse_json_token(link["origin_time_s"])),
                "target_end_s": canonical_decimal(parse_json_token(link["target_end_s"])),
                "cutoff_relation": "EQUAL" if parse_json_token(link["target_end_s"]) == cutoff else "BEFORE",
                "origin_source_row_index": previous_lap["source_row_index"], "target_source_row_index": lap["source_row_index"],
                "origin_lap_time_token": str(previous_lap["lap_time_token"]), "target_lap_time_token": str(lap["lap_time_token"]),
                "origin_lap_time_decimal_s": canonical_decimal(parse_json_token(previous_lap["lap_time_token"])),
                "target_lap_time_decimal_s": canonical_decimal(parse_json_token(lap["lap_time_token"])),
                "error_decimal_s": canonical_decimal(error),
                "historical_binary_forecast_token": forecast["historical_binary_forecast_token"],
                "historical_binary_error_token": forecast["historical_binary_error_token"],
                "binary_reconstruction_difference_s": binary_audit(forecast["historical_binary_error_token"], error),
                "source_run_id": view.source["source_run_id"], "model_policy_version": "baseline-point-experiment/1.0.0",
                "issuance_record_ref": forecast["issuance_record_ref"], "scoring_record_ref": forecast["scoring_record_ref"],
                "snapshot_sha256": view.source["snapshot_sha256"],
            })
        current = previous
    residuals.sort(key=lambda r: r["origin_lap"])
    return {"residuals": residuals, "suffix_lap_keys": list(reversed(suffix)), "stop_reason": stop, "status": status}
