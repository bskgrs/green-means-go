"""Exhaustive consecutive-block diagnostics; never a forecast/selection policy."""

from copy import deepcopy
from fractions import Fraction
from hashlib import sha256
import json
from pathlib import Path

from .decimal_numeric import (IntegrityStop, LEVELS, canonical_decimal, parse_json_token,
                              rational_to_record, type1_ranks, type1_values)
from .issuance import assess_origin
from .schemas import (FIELDS, hash_record, validate_json_schema, validate_record,
                      hash_string)

POLICY = "all-consecutive-blocks-diagnostic-only/0.1.0"
SCHEMA = "task9-sensitivity/0.1.0"
CONTEXT = ("session_id", "driver_number", "R", "source_stint", "compound", "episode_id", "rainfall")


def _runs(residuals):
    ordered = sorted(residuals, key=lambda r: r["origin_lap"])
    seen_keys, seen_transitions, runs = set(), set(), []
    for r in ordered:
        n = r["origin_lap"]
        if type(n) is not int or n < 1 or type(r["target_lap"]) is not int or r["target_lap"] != n + 1:
            raise IntegrityStop("INVALID_RESIDUAL_TRANSITION")
        context = tuple(r[f] for f in CONTEXT)
        transition = context + (n,)
        if r["residual_key"] in seen_keys or transition in seen_transitions:
            raise IntegrityStop("DUPLICATE_DIAGNOSTIC_RESIDUAL")
        seen_keys.add(r["residual_key"])
        seen_transitions.add(transition)
        if not runs or n != runs[-1][-1]["origin_lap"] + 1 or context != tuple(runs[-1][-1][f] for f in CONTEXT):
            runs.append([])
        runs[-1].append(r)
    return runs


def enumerate_blocks(chronological_residuals):
    """Every within-run block in run, length, start order; no gap closing."""
    blocks = []
    for run in _runs(chronological_residuals):
        run_id = "run:" + run[0]["residual_key"]
        for b in range(1, len(run) + 1):
            for start in range(len(run) - b + 1):
                removed = run[start:start + b]
                blocks.append({"run_id": run_id, "b": b, "start_position": start + 1,
                               "removed_residual_keys": [r["residual_key"] for r in removed],
                               "origin_lap_span": [removed[0]["origin_lap"], removed[-1]["origin_lap"]],
                               "target_lap_span": [removed[0]["target_lap"], removed[-1]["target_lap"]]})
    return blocks


def _run_metadata(residuals):
    return [{"run_id": "run:" + run[0]["residual_key"], "ordered_residual_keys": [r["residual_key"] for r in run],
             "first_origin_lap": run[0]["origin_lap"], "last_origin_lap": run[-1]["origin_lap"],
             "residual_count": len(run)} for run in _runs(residuals)]


def _build(issuance):
    residuals = issuance["residual_history"]["residuals"]
    runs = _run_metadata(residuals)
    if runs != issuance["residual_history"]["sequence_runs"]:
        raise IntegrityStop("DIAGNOSTIC_SOURCE_RUN_MISMATCH")
    anchor_string = issuance["prediction"]["b0_anchor_decimal_s"]
    result = {"schema_version": SCHEMA, "policy_version": POLICY, "scope": "DIAGNOSTIC_ONLY",
              "identity": deepcopy(issuance["identity"]), "contracts": deepcopy(issuance["contracts"]),
              "original_issuance_sha256": hash_record(issuance),
              "original_anchor_decimal_s": anchor_string,
              "original_quantiles_decimal_s": [issuance["prediction"][f] for f in ("q10_decimal_s", "q50_decimal_s", "q90_decimal_s")],
              "original_m": len(residuals), "sequence_runs": runs,
              "status": "COMPLETE" if issuance["decision"]["issued"] else "NOT_RUN_ABSTAINED",
              "blocks": None, "summaries": None,
              "interpretation": {"validation_status": "NOT_VALIDATED", "transport_assumption": "FULL_SUFFIX_EXPERIMENTAL_UNVERIFIED",
                                 "confidence_interval": False, "effective_sample_size": False,
                                 "independence_correction": False, "calibration_claim": False,
                                 "selection_threshold": None}}
    if not issuance["decision"]["issued"]:
        return result
    anchor = parse_json_token(anchor_string)
    values = [parse_json_token(r["error_decimal_s"]) for r in residuals]
    original = type1_values(values)
    if original is None:
        raise IntegrityStop("ISSUED_WITHOUT_RESIDUALS")
    original_keys = [r["residual_key"] for r in residuals]
    blocks = []
    for descriptor in enumerate_blocks(residuals):
        removed = set(descriptor["removed_residual_keys"])
        retained = [(r, v) for r, v in zip(residuals, values) if r["residual_key"] not in removed]
        remaining_values = [v for r, v in retained]
        remaining_m = len(retained)
        assessment = assess_origin("ELIGIBLE", anchor, remaining_values)
        selected = type1_values(remaining_values)
        changes = None
        if selected is not None:
            changes = [{"tau": rational_to_record(tau), "residual_quantile_decimal_s": canonical_decimal(q),
                        "prediction_quantile_decimal_s": canonical_decimal(anchor + q),
                        "signed_change_decimal_s": canonical_decimal(q - old),
                        "absolute_change_decimal_s": canonical_decimal(abs(q - old))}
                       for tau, q, old in zip(LEVELS, selected, original)]
        blocks.append({**descriptor, "remaining_residual_keys": [r["residual_key"] for r, v in retained],
                       "remaining_m": remaining_m, "status": "COMPUTABLE_DIAGNOSTIC" if remaining_m else "EMPTY_REMAINDER",
                       "anchor_decimal_s": anchor_string, "ranks": list(type1_ranks(remaining_m)) if remaining_m else None,
                       "rank_spacing": rational_to_record(Fraction(1, remaining_m)) if remaining_m else None,
                       "tail_geometry": assessment["geometry"], "quantile_changes": changes,
                       "counterfactual_screen": {"numeric_status": assessment["numeric_status"],
                                                  "rank_screen_status": assessment["rank_screen_status"],
                                                  "would_admit": assessment["issued"], "reasons": assessment["reasons"]}})
    expected_count = sum(run["residual_count"] * (run["residual_count"] + 1) // 2 for run in runs)
    if len(blocks) != expected_count or any(set(b["remaining_residual_keys"]) | set(b["removed_residual_keys"]) != set(original_keys) for b in blocks):
        raise IntegrityStop("DIAGNOSTIC_BLOCK_ACCOUNTING")
    summaries = []
    for b in sorted({block["b"] for block in blocks}):
        group = [block for block in blocks if block["b"] == b]
        for i, tau in enumerate(LEVELS):
            signed = [parse_json_token(block["quantile_changes"][i]["signed_change_decimal_s"])
                      for block in group if block["quantile_changes"] is not None]
            summaries.append({"b": b, "tau": rational_to_record(tau), "attempted": len(group), "defined": len(signed),
                              "undefined": len(group) - len(signed),
                              "minimum_signed_change_decimal_s": canonical_decimal(min(signed)) if signed else None,
                              "maximum_signed_change_decimal_s": canonical_decimal(max(signed)) if signed else None,
                              "maximum_absolute_change_decimal_s": canonical_decimal(max(abs(v) for v in signed)) if signed else None})
    result["blocks"], result["summaries"] = blocks, summaries
    return result


def diagnose(immutable_issuance):
    before = hash_record(immutable_issuance)
    local = deepcopy(immutable_issuance)
    diagnostic = _build(local)
    _validate_structure(diagnostic)
    if hash_record(immutable_issuance) != before:
        raise IntegrityStop("ISSUANCE_MUTATED_BY_DIAGNOSTIC")
    return diagnostic


def _validate_structure(diagnostic):
    path = Path(__file__).resolve().parents[3] / "docs/task9_schemas/sensitivity.schema.json"
    validate_json_schema(diagnostic, json.loads(path.read_text(encoding="utf-8")))


def canonical_bytes(diagnostic):
    _validate_structure(diagnostic)
    try:
        return json.dumps(diagnostic, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False).encode("utf-8")
    except (TypeError, ValueError, UnicodeError) as exc:
        raise IntegrityStop("DIAGNOSTIC_SERIALIZATION") from exc


def validate_diagnostics(issuance, diagnostic):
    validate_record(issuance)
    _validate_structure(diagnostic)
    if diagnostic["original_issuance_sha256"] != hash_record(issuance) or diagnostic["identity"] != issuance["identity"] or diagnostic["contracts"] != issuance["contracts"]:
        raise IntegrityStop("DIAGNOSTIC_ISSUANCE_BINDING")
    if canonical_bytes(diagnostic) != canonical_bytes(_build(deepcopy(issuance))):
        raise IntegrityStop("DIAGNOSTIC_CONTENT_MISMATCH")
    return diagnostic


def bind_diagnostics(issuance, diagnostic, diagnostic_ref):
    validate_diagnostics(issuance, diagnostic)
    if type(diagnostic_ref) is not str or not diagnostic_ref:
        raise IntegrityStop("DIAGNOSTIC_REFERENCE_REQUIRED")
    return {"schema_version": "task9-sensitivity-binding/0.1.0", "scope": "DIAGNOSTIC_ONLY",
            "identity": deepcopy(issuance["identity"]), "policy_version": POLICY,
            "issuance_sha256": hash_record(issuance), "diagnostic_sha256": sha256(canonical_bytes(diagnostic)).hexdigest(),
            "diagnostic_ref": diagnostic_ref}


def sensitivity_schema():
    string = {"type": "string"}
    integer = {"type": "integer", "minimum": 0}
    boolean = {"type": "boolean"}
    null = {"type": "null"}
    decimal = {"type": "string", "pattern": r"0|-?(?:[1-9][0-9]*|0)(?:\.[0-9]*[1-9])?"}
    sha = {"type": "string", "pattern": "[0-9a-f]{64}"}
    def obj(fields):
        return {"type": "object", "properties": fields, "required": list(fields), "additionalProperties": False}
    def array(item):
        return {"type": "array", "items": item}
    def nullable(item):
        return {"anyOf": [item, null]}
    rational = obj({"numerator": {"type": "integer", "minimum": -9007199254740991, "maximum": 9007199254740991},
                    "denominator": {"type": "integer", "minimum": 1, "maximum": 9007199254740991}})
    identity = {f: string for f in FIELDS["identity"].split()}
    for f in ("origin_lap", "target_lap", "horizon"):
        identity[f] = {"type": "integer", "minimum": 1}
    identity["R"] = {"enum": ["R0", "R1", "R2", "R3"]}
    contracts = {f: sha if f.endswith("sha256") else string for f in FIELDS["contracts"].split()}
    run = obj({"run_id": string, "ordered_residual_keys": array(string), "first_origin_lap": integer,
               "last_origin_lap": integer, "residual_count": integer})
    tie = obj({"tau": rational, **{f: integer for f in ("k", "below_count", "equal_count", "above_count", "first_tie_rank", "last_tie_rank")}})
    change = obj({"tau": rational, **{f: decimal for f in ("residual_quantile_decimal_s", "prediction_quantile_decimal_s", "signed_change_decimal_s", "absolute_change_decimal_s")}})
    block = obj({"run_id": string, "b": {"type": "integer", "minimum": 1}, "start_position": {"type": "integer", "minimum": 1},
                 "removed_residual_keys": array(string), "origin_lap_span": {"type": "array", "items": integer, "minItems": 2, "maxItems": 2},
                 "target_lap_span": {"type": "array", "items": integer, "minItems": 2, "maxItems": 2},
                 "remaining_residual_keys": array(string), "remaining_m": integer,
                 "status": {"enum": ["COMPUTABLE_DIAGNOSTIC", "EMPTY_REMAINDER"]}, "anchor_decimal_s": decimal,
                 "ranks": nullable({"type": "array", "items": integer, "minItems": 3, "maxItems": 3}), "rank_spacing": nullable(rational),
                 "tail_geometry": array(tie), "quantile_changes": nullable({"type": "array", "items": change, "minItems": 3, "maxItems": 3}),
                 "counterfactual_screen": obj({"numeric_status": {"enum": ["COMPUTABLE", "EMPTY"]}, "rank_screen_status": {"enum": ["PASSED", "FAILED", "NOT_EVALUATED"]},
                                               "would_admit": boolean, "reasons": array(string)})})
    summary = obj({"b": integer, "tau": rational, "attempted": integer, "defined": integer, "undefined": integer,
                   **{f: nullable(decimal) for f in ("minimum_signed_change_decimal_s", "maximum_signed_change_decimal_s", "maximum_absolute_change_decimal_s")}})
    schema = obj({"schema_version": {"const": SCHEMA}, "policy_version": {"const": POLICY}, "scope": {"const": "DIAGNOSTIC_ONLY"},
                  "identity": obj(identity), "contracts": obj(contracts), "original_issuance_sha256": sha,
                  "original_anchor_decimal_s": nullable(decimal), "original_quantiles_decimal_s": {"type": "array", "items": nullable(decimal), "minItems": 3, "maxItems": 3},
                  "original_m": integer, "sequence_runs": array(run), "status": {"enum": ["COMPLETE", "NOT_RUN_ABSTAINED"]},
                  "blocks": nullable(array(block)), "summaries": nullable(array(summary)),
                  "interpretation": obj({"validation_status": {"const": "NOT_VALIDATED"}, "transport_assumption": {"const": "FULL_SUFFIX_EXPERIMENTAL_UNVERIFIED"},
                                         **{f: {"const": False} for f in ("confidence_interval", "effective_sample_size", "independence_correction", "calibration_claim")},
                                         "selection_threshold": null})})
    schema["$schema"] = "https://json-schema.org/draft/2020-12/schema"
    schema["$id"] = "urn:green-means-go:task9-sensitivity:0.1.0"
    return schema
