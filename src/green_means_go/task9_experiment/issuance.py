"""Deterministic exploratory issuance. No evaluation or sensitivity computation."""

from fractions import Fraction

from .decimal_numeric import (IntegrityStop, LEVELS, canonical_decimal, parse_json_token,
                              rational_to_record, type1_ranks, type1_values)
from .provenance import lap_key, reconstruct_residuals


def assess_origin(status, anchor, values):
    if status not in ("ELIGIBLE", "OUTSIDE_COHORT", "UNKNOWN"):
        raise IntegrityStop("INVALID_STRUCTURAL_STATE")
    m = len(values)
    ranks, selected, geometry, reasons = None, None, [], []
    if status != "ELIGIBLE":
        reasons.append("REQUIRED_CONTEXT_UNKNOWN" if status == "UNKNOWN" else "OUTSIDE_COHORT")
        numeric_status = "NOT_EVALUATED"
    elif m == 0:
        reasons.append("COLD_START")
        numeric_status = "EMPTY"
    else:
        numeric_status = "COMPUTABLE"
        ranks, selected = type1_ranks(m), type1_values(values)
        for tau, k, selected_value in zip(LEVELS, ranks, selected):
            below = sum(v < selected_value for v in values)
            equal = sum(v == selected_value for v in values)
            above = sum(v > selected_value for v in values)
            geometry.append({"tau": rational_to_record(tau), "k": k, "below_count": below,
                             "equal_count": equal, "above_count": above,
                             "first_tie_rank": below + 1, "last_tie_rank": below + equal})
        if m == 1:
            reasons.append("SINGLE_RESIDUAL_NO_TAIL_RESOLUTION")
        if geometry[0]["below_count"] == 0 or geometry[2]["above_count"] == 0:
            reasons.append("TAIL_AT_EXTREMUM")
        if selected[0] == selected[2]:
            reasons.append("COLLAPSED_TAIL_RANGE")
        if anchor is None:
            raise IntegrityStop("ELIGIBLE_ANCHOR_MISSING")
        prediction = tuple(anchor + v for v in selected)
        if not prediction[0] <= prediction[1] <= prediction[2]:
            raise IntegrityStop("QUANTILE_CROSSING")
        if any(v <= 0 for v in prediction):
            reasons.append("NONPOSITIVE_PREDICTIVE_QUANTILE")
    issued = not reasons
    screen = ("NOT_EVALUATED" if ranks is None else
              "FAILED" if any(r in reasons for r in ("SINGLE_RESIDUAL_NO_TAIL_RESOLUTION", "TAIL_AT_EXTREMUM", "COLLAPSED_TAIL_RANGE")) else "PASSED")
    return {"numeric_status": numeric_status, "ranks": ranks, "geometry": geometry,
            "reasons": reasons, "issued": issued, "rank_screen_status": screen,
            "quantiles": tuple(anchor + v for v in selected) if issued else None}


def sequence_runs(residuals):
    runs = []
    for r in residuals:
        if not runs or r["origin_lap"] != runs[-1]["last_origin_lap"] + 1:
            runs.append({"run_id": f"run:{r['residual_key']}", "ordered_residual_keys": [],
                         "first_origin_lap": r["origin_lap"], "last_origin_lap": r["origin_lap"], "residual_count": 0})
        run = runs[-1]
        run["ordered_residual_keys"].append(r["residual_key"])
        run["last_origin_lap"] = r["origin_lap"]
        run["residual_count"] += 1
    return runs


def issue_experimental(view, experiment_id, code_manifest_sha256, evaluation_manifest_sha256):
    from .schemas import validate_record

    h = reconstruct_residuals(view)
    q, residuals = view.origin, h["residuals"]
    current = view.laps.get(lap_key(q["session_id"], q["driver_number"], q["origin_lap"]))
    anchor = parse_json_token(current["lap_time_token"]) if current is not None else None
    if h["status"] == "ELIGIBLE" and current is None:
        raise IntegrityStop("CONFIRMED_ORIGIN_MISSING")
    values = [parse_json_token(r["error_decimal_s"]) for r in residuals]
    a = assess_origin(h["status"], anchor, values)
    m = len(residuals)
    ages = [r["origin_age"] for r in residuals]
    at = sum(r["cutoff_relation"] == "EQUAL" for r in residuals)
    quantiles = [canonical_decimal(v) for v in a["quantiles"]] if a["issued"] else [None] * 3
    def decimal(value):
        return canonical_decimal(parse_json_token(value)) if value is not None else None

    source = view.source
    record = {
        "identity": {"experiment_id": experiment_id, "session_id": q["session_id"], "driver_number": q["driver_number"],
                     "origin_lap": q["origin_lap"], "target_lap": q["origin_lap"] + 1, "horizon": 1, "R": q["R"],
                     "method_id": "B0_LOCATION_LEVEL0_TYPE1_DECIMAL"},
        "contracts": {"design_version": "task9-exploratory-design/0.1.0", "numeric_policy": "snapshot-token-exact-decimal/1.0.0",
                      "forecast_schema": "task9-experimental-forecast/0.1.0+schema-v3", "information_time": "information-time/pseudo-realtime/1.0.0",
                      "transition_support": "forecast-transition-support/1.0.0", "baseline_policy": "baseline-point-experiment/1.0.0",
                      "recovery_policy": "recovery-sensitivity/1.0.0", "admission_policy": "strict-side-tail-geometry/0.1.0",
                      "sensitivity_policy": "all-consecutive-blocks-diagnostic-only/0.1.0",
                      "evaluation_manifest_sha256": evaluation_manifest_sha256, "code_manifest_sha256": code_manifest_sha256},
        "source": {f: source[f] for f in ("snapshot_path", "snapshot_sha256", "completed_path", "completed_sha256",
                                          "source_run_id", "historical_issuance_sha256", "historical_scoring_sha256")},
        "origin": {"origin_time_s": decimal(q["origin_time_s"]), "max_admitted_time_s": decimal(q["origin_time_s"]),
                   "information_mode": "RETROSPECTIVE_PSEUDO_REAL_TIME", "before_count": m - at, "at_cutoff_count": at,
                   "retrospective_eligible": q["retrospective_eligible"],
                   **{f: q[f] for f in ("source_stint", "compound", "tyre_age", "episode_id", "track_status", "rainfall", "context_status", "field_provenance")},
                   "weather_time_s": decimal(q["weather_time_s"]),
                   "weather_freshness_s": decimal(canonical_decimal(parse_json_token(q["origin_time_s"]) - parse_json_token(q["weather_time_s"])))
                   if q["origin_time_s"] is not None and q["weather_time_s"] is not None else None},
        "support": {"direct_status": q["direct_status"], "strict_issuance": "ABSTAINED" if q["direct_status"] != "SUPPORTED" else "UNAVAILABLE_NOT_VALIDATED",
                    "strict_reasons": [q["direct_status"]] if q["direct_status"] != "SUPPORTED" else ["NOT_VALIDATED"],
                    "transport_scope": "LEVEL_0", "transport_assumption": "FULL_SUFFIX_EXPERIMENTAL"},
        "residual_history": {"suffix_lap_keys": h["suffix_lap_keys"], "residual_keys": [r["residual_key"] for r in residuals],
                             "residuals": residuals, "m": m, "distinct_decimal_values": len(set(values)),
                             "age_min": min(ages) if ages else None, "age_max": max(ages) if ages else None,
                             "age_span": max(ages) - min(ages) if ages else None,
                             "extrapolation_distance": q["tyre_age"] + 1 - max(ages) if ages and q["tyre_age"] is not None else None,
                             "sequence_runs": sequence_runs(residuals), "history_stop_reason": h["stop_reason"], "rejection_reason_counts": {}},
        "numeric": {"status": a["numeric_status"], "quantile_definition": "TYPE_1", "levels": [rational_to_record(p) for p in LEVELS],
                    "ranks": list(a["ranks"]) if a["ranks"] else None, "rank_spacing": rational_to_record(Fraction(1, m)) if m else None,
                    "tail_geometry": a["geometry"], "historical_binary_preserved": True, "upstream_measurement_resolution": "UNKNOWN"},
        "prediction": {"b0_anchor_decimal_s": canonical_decimal(anchor) if anchor is not None else None,
                       "q10_decimal_s": quantiles[0], "q50_decimal_s": quantiles[1], "q90_decimal_s": quantiles[2],
                       "lower_decimal_s": quantiles[0], "upper_decimal_s": quantiles[2], "interval_level": rational_to_record(Fraction(4, 5))},
        "decision": {"structural_status": h["status"], "exploratory_admission": "ADMITTED" if a["issued"] else "ABSTAINED",
                     "issued": a["issued"], "issuance_status": "ISSUED_EXPERIMENTAL" if a["issued"] else "ABSTAINED",
                     "abstention_reasons": a["reasons"], "numeric_computable": True if a["numeric_status"] == "COMPUTABLE" else False if a["numeric_status"] == "EMPTY" else None,
                     "rank_screen_status": a["rank_screen_status"], "pipeline_status": "SUCCESS", "failure_categories": []},
        "interpretation": {"forecast_kind": "MODEL_BASED_EXPERIMENT", "extrapolation_status": "EXTRAPOLATED_AGE" if a["issued"] else "NOT_EVALUATED",
                           "validation_status": "NOT_VALIDATED", "evaluation_role": "RETROSPECTIVE_INTERNAL_RESEARCH",
                           "uncertainty_claim": "EXPLORATORY_EMPIRICAL_QUANTILES_NO_CALIBRATION_CLAIM", "live_validated": False,
                           "upstream_accuracy_known": False, "fresh_validation": "DEFERRED_NOT_AUTHORIZED"},
        "sensitivity": {"policy_version": "all-consecutive-blocks-diagnostic-only/0.1.0",
                        "status": "PENDING_AT_ISSUANCE" if a["issued"] else "NOT_RUN_ABSTAINED", "diagnostic_ref": None, "diagnostic_sha256": None},
    }
    record["source"].update({"origin_source_row_index": current["source_row_index"] if current else None,
                             "origin_lap_time_token": str(current["lap_time_token"]) if current else None,
                             "origin_lap_time_decimal_s": canonical_decimal(anchor) if anchor else None})
    validate_record(record)
    return record
