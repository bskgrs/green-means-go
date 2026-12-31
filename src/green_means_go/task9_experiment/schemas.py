"""Closed forecast schema, semantic integrity checks and canonical transport."""

import json
import math
import re
from fractions import Fraction
from hashlib import sha256
from pathlib import Path

from .decimal_numeric import (IntegrityStop, LEVELS, SAFE_INTEGER, binary_audit,
                              canonical_decimal, parse_json_token, rational_to_record,
                              type1_ranks)

FIELDS = {
    "identity": "experiment_id session_id driver_number origin_lap target_lap horizon R method_id",
    "contracts": "design_version numeric_policy forecast_schema information_time transition_support baseline_policy recovery_policy admission_policy sensitivity_policy evaluation_manifest_sha256 code_manifest_sha256",
    "source": "snapshot_path snapshot_sha256 completed_path completed_sha256 origin_source_row_index origin_lap_time_token origin_lap_time_decimal_s source_run_id historical_issuance_sha256 historical_scoring_sha256",
    "origin": "origin_time_s max_admitted_time_s information_mode before_count at_cutoff_count retrospective_eligible source_stint compound tyre_age episode_id track_status rainfall weather_time_s weather_freshness_s context_status field_provenance",
    "support": "direct_status strict_issuance strict_reasons transport_scope transport_assumption",
    "residual_history": "suffix_lap_keys residual_keys residuals m distinct_decimal_values age_min age_max age_span extrapolation_distance sequence_runs history_stop_reason rejection_reason_counts",
    "numeric": "status quantile_definition levels ranks rank_spacing tail_geometry historical_binary_preserved upstream_measurement_resolution",
    "prediction": "b0_anchor_decimal_s q10_decimal_s q50_decimal_s q90_decimal_s lower_decimal_s upper_decimal_s interval_level",
    "decision": "structural_status exploratory_admission issued issuance_status abstention_reasons numeric_computable rank_screen_status pipeline_status failure_categories",
    "interpretation": "forecast_kind extrapolation_status validation_status evaluation_role uncertainty_claim live_validated upstream_accuracy_known fresh_validation",
    "sensitivity": "policy_version status diagnostic_ref diagnostic_sha256",
}
RESIDUAL = "residual_key session_id driver_number origin_lap target_lap R source_stint compound episode_id rainfall origin_age historical_origin_time_s target_end_s cutoff_relation origin_source_row_index target_source_row_index origin_lap_time_token target_lap_time_token origin_lap_time_decimal_s target_lap_time_decimal_s error_decimal_s historical_binary_forecast_token historical_binary_error_token binary_reconstruction_difference_s source_run_id model_policy_version issuance_record_ref scoring_record_ref snapshot_sha256"
TIE = "tau k below_count equal_count above_count first_tie_rank last_tie_rank"
RUN = "run_id ordered_residual_keys first_origin_lap last_origin_lap residual_count"
ASOF = "field_name source_ref source_event_time source_lap_end origin_time cutoff_relation availability_class permission_reason value revision_history_known information_mode contract_version"


def exact_keys(value, fields):
    if type(value) is not dict or set(value) != set(fields.split()):
        raise IntegrityStop("SCHEMA_KEYS")


def integer(value, minimum=0):
    if type(value) is not int or value < minimum:
        raise IntegrityStop("SCHEMA_INTEGER")


def validate_rational(value, audit=False):
    exact_keys(value, "numerator denominator")
    n, d = value["numerator"], value["denominator"]
    if audit:
        if type(n) is not str or type(d) is not str or re.fullmatch(r"0|-?[1-9][0-9]*", n, re.ASCII) is None or re.fullmatch(r"[1-9][0-9]*", d, re.ASCII) is None:
            raise IntegrityStop("AUDIT_RATIONAL_STRING_SCHEMA")
        n, d = int(n), int(d)
    elif type(n) is not int or type(d) is not int or abs(n) > SAFE_INTEGER or not 1 <= d <= SAFE_INTEGER:
        raise IntegrityStop("SAFE_INTEGER_RATIONAL_SCHEMA")
    if d <= 0 or math.gcd(n, d) != 1:
        raise IntegrityStop("NONCANONICAL_RATIONAL")
    return Fraction(n, d)


def decimal(value, nullable=False):
    if value is None and nullable:
        return None
    if type(value) is not str:
        raise IntegrityStop("DECIMAL_STRING_SCHEMA")
    parsed = parse_json_token(value)
    if canonical_decimal(parsed) != value:
        raise IntegrityStop("NONCANONICAL_DECIMAL")
    return parsed


def hash_string(value):
    if type(value) is not str or re.fullmatch(r"[0-9a-f]{64}", value) is None:
        raise IntegrityStop("SHA256_SCHEMA")


def validate_record(record):
    schema_path = Path(__file__).resolve().parents[3] / "docs/task9_schemas/forecast.schema.json"
    validate_json_schema(record, json.loads(schema_path.read_text(encoding="utf-8")))
    exact_keys(record, " ".join(FIELDS))
    for group, fields in FIELDS.items():
        exact_keys(record[group], fields)
    identity, origin, history, numeric, prediction, decision = (record[k] for k in ("identity", "origin", "residual_history", "numeric", "prediction", "decision"))
    for f in ("experiment_id", "session_id", "driver_number"):
        if type(identity[f]) is not str or not identity[f]:
            raise IntegrityStop("IDENTITY_SCHEMA")
    integer(identity["origin_lap"], 1)
    if identity["target_lap"] != identity["origin_lap"] + 1 or type(identity["target_lap"]) is not int or identity["horizon"] != 1 or type(identity["horizon"]) is not int:
        raise IntegrityStop("TARGET_IDENTITY")
    if identity["R"] not in ("R0", "R1", "R2", "R3") or identity["method_id"] != "B0_LOCATION_LEVEL0_TYPE1_DECIMAL":
        raise IntegrityStop("METHOD_IDENTITY")
    for group in ("source", "contracts"):
        for key, value in record[group].items():
            if key.endswith("sha256"):
                hash_string(value)
    t = decimal(origin["origin_time_s"], True)
    maximum = decimal(origin["max_admitted_time_s"], True)
    if maximum is not None and (t is None or maximum > t):
        raise IntegrityStop("MAXIMUM_CUTOFF_LEAKAGE")
    for f in ("weather_time_s", "weather_freshness_s"):
        decimal(origin[f], True)
    for f in ("retrospective_eligible", "rainfall"):
        if origin[f] is not None and type(origin[f]) is not bool:
            raise IntegrityStop("NULLABLE_BOOLEAN_SCHEMA")
    if type(origin["field_provenance"]) is not list:
        raise IntegrityStop("FIELD_PROVENANCE_SCHEMA")
    fields_seen = set()
    for field in origin["field_provenance"]:
        exact_keys(field, ASOF)
        if field["field_name"] in fields_seen:
            raise IntegrityStop("DUPLICATE_FIELD_PROVENANCE")
        fields_seen.add(field["field_name"])
        if field["availability_class"] not in ("A", "B", "C", "D") or field["revision_history_known"] is not False:
            raise IntegrityStop("ASOF_CLASS_SCHEMA")
        if field["availability_class"] == "D":
            raise IntegrityStop("PROHIBITED_ASOF_FIELD")
        if field["availability_class"] == "A":
            times = [decimal(field[f], True) for f in ("source_event_time", "source_lap_end")]
            times = [v for v in times if v is not None]
            if not times or t is None or max(times) > t:
                raise IntegrityStop("ASOF_CUTOFF_LEAKAGE")
        if field["information_mode"] != "RETROSPECTIVE_PSEUDO_REAL_TIME" or field["contract_version"] != "information-time/pseudo-realtime/1.0.0":
            raise IntegrityStop("ASOF_POLICY")
    m = history["m"]
    integer(m)
    if type(history["residuals"]) is not list or len(history["residuals"]) != m or len(history["residual_keys"]) != m or len(set(history["residual_keys"])) != m:
        raise IntegrityStop("RESIDUAL_MEMBERSHIP")
    if len(set(history["suffix_lap_keys"])) != len(history["suffix_lap_keys"]):
        raise IntegrityStop("SUFFIX_DUPLICATES")
    before = equal = 0
    values, seen = [], set()
    previous_lap = 0
    for r in history["residuals"]:
        exact_keys(r, RESIDUAL)
        for f in ("session_id", "driver_number", "R"):
            if r[f] != identity[f]:
                raise IntegrityStop("CROSS_CONTEXT_RESIDUAL")
        for f in ("source_stint", "compound", "episode_id", "rainfall"):
            if r[f] != origin[f] or r[f] is None:
                raise IntegrityStop("FORBIDDEN_TRANSPORT")
        j = r["origin_lap"]
        integer(j, 1)
        if j <= previous_lap or j >= identity["origin_lap"] or r["target_lap"] != j + 1:
            raise IntegrityStop("RESIDUAL_CHRONOLOGY")
        previous_lap = j
        key = f"{identity['session_id']}|{identity['driver_number']}|{j}|{identity['R']}"
        if r["residual_key"] != key or key in seen:
            raise IntegrityStop("RESIDUAL_KEY_IDENTITY")
        seen.add(key)
        endpoints = [f"{identity['session_id']}|{identity['driver_number']}|{lap}" for lap in (j, j + 1)]
        if any(k not in history["suffix_lap_keys"] for k in endpoints):
            raise IntegrityStop("ENDPOINT_OUTSIDE_SUFFIX")
        end = decimal(r["target_end_s"])
        start = decimal(r["historical_origin_time_s"])
        if t is None or end > t or start > end:
            raise IntegrityStop("RESIDUAL_CUTOFF_LEAKAGE")
        relation = "EQUAL" if end == t else "BEFORE"
        if r["cutoff_relation"] != relation:
            raise IntegrityStop("CUTOFF_RELATION")
        equal += relation == "EQUAL"
        before += relation == "BEFORE"
        a, b = parse_json_token(r["origin_lap_time_token"]), parse_json_token(r["target_lap_time_token"])
        if a <= 0 or b <= 0 or decimal(r["origin_lap_time_decimal_s"]) != a or decimal(r["target_lap_time_decimal_s"]) != b:
            raise IntegrityStop("SOURCE_DECIMAL_MISMATCH")
        e = decimal(r["error_decimal_s"])
        if e != b - a:
            raise IntegrityStop("RESIDUAL_DECIMAL_MISMATCH")
        validate_rational(r["binary_reconstruction_difference_s"], audit=True)
        if r["binary_reconstruction_difference_s"] != binary_audit(r["historical_binary_error_token"], e):
            raise IntegrityStop("AUDIT_VALUE_MISMATCH")
        hash_string(r["snapshot_sha256"])
        values.append(e)
    if history["residual_keys"] != [r["residual_key"] for r in history["residuals"]] or history["distinct_decimal_values"] != len(set(values)):
        raise IntegrityStop("RESIDUAL_COUNT_MISMATCH")
    if origin["before_count"] != before or origin["at_cutoff_count"] != equal:
        raise IntegrityStop("TIME_COUNTS_MISMATCH")
    covered = []
    for run in history["sequence_runs"]:
        exact_keys(run, RUN)
        if run["residual_count"] != len(run["ordered_residual_keys"]) or run["last_origin_lap"] - run["first_origin_lap"] + 1 != run["residual_count"]:
            raise IntegrityStop("SEQUENCE_RUN_MEMBERSHIP")
        covered.extend(run["ordered_residual_keys"])
    if covered != history["residual_keys"]:
        raise IntegrityStop("SEQUENCE_RUN_COVERAGE")
    if numeric["levels"] != [rational_to_record(p) for p in LEVELS] or numeric["quantile_definition"] != "TYPE_1" or numeric["historical_binary_preserved"] is not True or numeric["upstream_measurement_resolution"] != "UNKNOWN":
        raise IntegrityStop("NUMERIC_POLICY")
    for p in numeric["levels"]:
        validate_rational(p)
    if m:
        if validate_rational(numeric["rank_spacing"]) != Fraction(1, m) or numeric["ranks"] != list(type1_ranks(m)):
            raise IntegrityStop("RANK_SCHEMA")
        if len(numeric["tail_geometry"]) != 3:
            raise IntegrityStop("TIE_GEOMETRY_COUNT")
        for tau, k, tie in zip(LEVELS, numeric["ranks"], numeric["tail_geometry"]):
            exact_keys(tie, TIE)
            for f in TIE.split()[1:]:
                integer(tie[f])
            v = sorted(values)[k - 1]
            b, e, a = (sum(x < v for x in values), sum(x == v for x in values), sum(x > v for x in values))
            if validate_rational(tie["tau"]) != tau or tie["k"] != k or (tie["below_count"], tie["equal_count"], tie["above_count"], tie["first_tie_rank"], tie["last_tie_rank"]) != (b, e, a, b + 1, b + e):
                raise IntegrityStop("TIE_GEOMETRY_MISMATCH")
    elif numeric["ranks"] is not None or numeric["rank_spacing"] is not None or numeric["tail_geometry"]:
        raise IntegrityStop("EMPTY_RANK_SCHEMA")
    anchor = decimal(prediction["b0_anchor_decimal_s"], True)
    if validate_rational(prediction["interval_level"]) != Fraction(4, 5):
        raise IntegrityStop("INTERVAL_LEVEL")
    published = [decimal(prediction[f], True) for f in ("q10_decimal_s", "q50_decimal_s", "q90_decimal_s", "lower_decimal_s", "upper_decimal_s")]
    if type(decision["issued"]) is not bool:
        raise IntegrityStop("ISSUED_BOOLEAN")
    from .issuance import assess_origin
    expected = assess_origin(decision["structural_status"], anchor, values)
    if decision["issued"] != expected["issued"] or decision["abstention_reasons"] != expected["reasons"] or numeric["status"] != expected["numeric_status"] or decision["rank_screen_status"] != expected["rank_screen_status"]:
        raise IntegrityStop("ISSUANCE_DECISION_MISMATCH")
    computable = True if expected["numeric_status"] == "COMPUTABLE" else False if expected["numeric_status"] == "EMPTY" else None
    if decision["numeric_computable"] is not computable or decision["pipeline_status"] != "SUCCESS" or decision["failure_categories"]:
        raise IntegrityStop("PIPELINE_STATE_MISMATCH")
    if decision["issued"]:
        if published[:3] != list(expected["quantiles"]) or published[3:] != [published[0], published[2]]:
            raise IntegrityStop("PREDICTION_VALUE_MISMATCH")
        if decision["issuance_status"] != "ISSUED_EXPERIMENTAL" or decision["exploratory_admission"] != "ADMITTED":
            raise IntegrityStop("ISSUANCE_LABEL")
    elif any(v is not None for v in published) or decision["issuance_status"] != "ABSTAINED" or decision["exploratory_admission"] != "ABSTAINED":
        raise IntegrityStop("ABSTENTION_NULL_SCHEMA")
    if record["support"]["direct_status"] not in ("SUPPORTED", "UNSUPPORTED", "UNKNOWN") or record["support"]["strict_issuance"] not in ("ABSTAINED", "UNAVAILABLE_NOT_VALIDATED") or record["support"]["transport_scope"] != "LEVEL_0" or record["support"]["transport_assumption"] != "FULL_SUFFIX_EXPERIMENTAL":
        raise IntegrityStop("STRICT_SUPPORT_PROMOTION")
    interpretation = record["interpretation"]
    if interpretation["validation_status"] != "NOT_VALIDATED" or interpretation["forecast_kind"] != "MODEL_BASED_EXPERIMENT" or interpretation["live_validated"] is not False or interpretation["upstream_accuracy_known"] is not False or interpretation["fresh_validation"] != "DEFERRED_NOT_AUTHORIZED" or interpretation["evaluation_role"] != "RETROSPECTIVE_INTERNAL_RESEARCH" or interpretation["uncertainty_claim"] != "EXPLORATORY_EMPIRICAL_QUANTILES_NO_CALIBRATION_CLAIM":
        raise IntegrityStop("EXPERIMENTAL_STATUS_PROMOTION")
    if record["sensitivity"]["diagnostic_ref"] is not None or record["sensitivity"]["diagnostic_sha256"] is not None or record["sensitivity"]["status"] != ("PENDING_AT_ISSUANCE" if decision["issued"] else "NOT_RUN_ABSTAINED"):
        raise IntegrityStop("PHASE_B_NOT_AUTHORIZED")
    if interpretation["extrapolation_status"] != ("EXTRAPOLATED_AGE" if decision["issued"] else "NOT_EVALUATED"):
        raise IntegrityStop("EXTRAPOLATION_LABEL")
    return record


def canonical_bytes(record):
    validate_record(record)
    try:
        return json.dumps(record, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False).encode("utf-8")
    except (ValueError, TypeError, UnicodeError) as exc:
        raise IntegrityStop("CANONICAL_SERIALIZATION") from exc


def hash_record(record):
    return sha256(canonical_bytes(record)).hexdigest()


def validate_manifest_binding(root, bindings):
    root = Path(root).resolve()
    for relative, expected in bindings.items():
        path = (root / relative).resolve()
        if not path.is_relative_to(root) or not path.is_file() or sha256(path.read_bytes()).hexdigest() != expected:
            raise IntegrityStop("CONTRACT_BINDING_MISMATCH")


def validate_json_schema(value, schema):
    """Validate the closed schema's explicitly supported JSON Schema subset."""
    if "anyOf" in schema:
        for option in schema["anyOf"]:
            try:
                validate_json_schema(value, option)
                return
            except IntegrityStop:
                pass
        raise IntegrityStop("JSON_SCHEMA_UNION")
    kind = schema.get("type")
    valid = {"null": value is None, "boolean": type(value) is bool,
             "integer": type(value) is int, "number": type(value) in (int, float) and math.isfinite(value),
             "string": type(value) is str, "object": type(value) is dict, "array": type(value) is list}
    if kind is not None and not valid[kind]:
        raise IntegrityStop("JSON_SCHEMA_TYPE")
    if "const" in schema and (type(value) is not type(schema["const"]) or value != schema["const"]):
        raise IntegrityStop("JSON_SCHEMA_CONST")
    if "enum" in schema and not any(type(value) is type(v) and value == v for v in schema["enum"]):
        raise IntegrityStop("JSON_SCHEMA_ENUM")
    if "pattern" in schema and re.fullmatch(schema["pattern"], value, re.ASCII) is None:
        raise IntegrityStop("JSON_SCHEMA_PATTERN")
    if "minimum" in schema and value < schema["minimum"] or "maximum" in schema and value > schema["maximum"]:
        raise IntegrityStop("JSON_SCHEMA_RANGE")
    if kind == "object":
        if any(k not in value for k in schema.get("required", [])):
            raise IntegrityStop("JSON_SCHEMA_REQUIRED")
        properties = schema.get("properties", {})
        if schema.get("additionalProperties") is False and any(k not in properties for k in value):
            raise IntegrityStop("JSON_SCHEMA_ADDITIONAL")
        for k, v in value.items():
            if k in properties:
                validate_json_schema(v, properties[k])
    if kind == "array":
        if "minItems" in schema and len(value) < schema["minItems"] or "maxItems" in schema and len(value) > schema["maxItems"]:
            raise IntegrityStop("JSON_SCHEMA_ARRAY_LENGTH")
        for item in value:
            validate_json_schema(item, schema.get("items", {}))


def forecast_schema():
    """Build the static, closed structural schema; semantic checks remain above."""
    string = {"type": "string"}
    count = {"type": "integer", "minimum": 0}
    boolean = {"type": "boolean"}
    null = {"type": "null"}
    decimal_string = {"type": "string", "pattern": r"0|-?(?:[1-9][0-9]*|0)(?:\.[0-9]*[1-9])?"}
    sha = {"type": "string", "pattern": "[0-9a-f]{64}"}
    def nullable(s):
        return {"anyOf": [s, null]}
    def array(s):
        return {"type": "array", "items": s}
    def obj(properties):
        return {"type": "object", "properties": properties, "required": list(properties), "additionalProperties": False}
    rational = obj({"numerator": {"type": "integer", "minimum": -SAFE_INTEGER, "maximum": SAFE_INTEGER},
                    "denominator": {"type": "integer", "minimum": 1, "maximum": SAFE_INTEGER}})
    audit = obj({"numerator": {"type": "string", "pattern": "0|-?[1-9][0-9]*"},
                 "denominator": {"type": "string", "pattern": "[1-9][0-9]*"}})
    props = {g: {f: string for f in names.split()} for g, names in FIELDS.items()}
    for f in ("origin_lap", "target_lap", "horizon"):
        props["identity"][f] = {"type": "integer", "minimum": 1}
    props["identity"]["R"] = {"enum": ["R0", "R1", "R2", "R3"]}
    for f in props["contracts"]:
        if f.endswith("sha256"):
            props["contracts"][f] = sha
    for f in props["source"]:
        if f.endswith("sha256"):
            props["source"][f] = sha
    props["source"]["origin_source_row_index"] = count
    props["source"]["origin_lap_time_decimal_s"] = decimal_string
    for f in ("origin_time_s", "max_admitted_time_s", "weather_time_s", "weather_freshness_s"):
        props["origin"][f] = nullable(decimal_string)
    for f in ("before_count", "at_cutoff_count"):
        props["origin"][f] = count
    for f in ("retrospective_eligible", "rainfall"):
        props["origin"][f] = nullable(boolean)
    for f in ("source_stint", "tyre_age"):
        props["origin"][f] = nullable({"type": "number"})
    for f in ("compound", "episode_id", "track_status"):
        props["origin"][f] = nullable(string)
    asof = {f: string for f in ASOF.split()}
    for f in ("source_event_time", "source_lap_end", "origin_time"):
        asof[f] = nullable(decimal_string)
    asof["revision_history_known"] = {"const": False}
    asof["value"] = {}
    props["origin"]["field_provenance"] = array(obj(asof))
    props["support"]["strict_reasons"] = array(string)
    for f in ("suffix_lap_keys", "residual_keys"):
        props["residual_history"][f] = array(string)
    for f in ("m", "distinct_decimal_values"):
        props["residual_history"][f] = count
    for f in ("age_min", "age_max", "age_span", "extrapolation_distance"):
        props["residual_history"][f] = nullable({"type": "number"})
    props["residual_history"]["rejection_reason_counts"] = {"type": "object"}
    residual = {f: string for f in RESIDUAL.split()}
    for f in ("origin_lap", "target_lap", "origin_source_row_index", "target_source_row_index"):
        residual[f] = count
    for f in ("source_stint", "origin_age"):
        residual[f] = {"type": "number"}
    residual["rainfall"] = boolean
    for f in ("historical_origin_time_s", "target_end_s", "origin_lap_time_decimal_s", "target_lap_time_decimal_s", "error_decimal_s"):
        residual[f] = decimal_string
    residual["snapshot_sha256"] = sha
    residual["binary_reconstruction_difference_s"] = audit
    props["residual_history"]["residuals"] = array(obj(residual))
    run = {f: count for f in RUN.split()}
    run["run_id"], run["ordered_residual_keys"] = string, array(string)
    props["residual_history"]["sequence_runs"] = array(obj(run))
    props["numeric"].update({"levels": array(rational), "ranks": nullable(array(count)),
                              "rank_spacing": nullable(rational), "historical_binary_preserved": {"const": True}})
    tie = {f: count for f in TIE.split()}
    tie["tau"] = rational
    props["numeric"]["tail_geometry"] = array(obj(tie))
    for f in props["prediction"]:
        props["prediction"][f] = rational if f == "interval_level" else nullable(decimal_string)
    props["decision"]["issued"] = boolean
    props["decision"]["numeric_computable"] = nullable(boolean)
    for f in ("abstention_reasons", "failure_categories"):
        props["decision"][f] = array(string)
    for f in ("live_validated", "upstream_accuracy_known"):
        props["interpretation"][f] = {"const": False}
    for f in ("diagnostic_ref", "diagnostic_sha256"):
        props["sensitivity"][f] = null
    schema = obj({g: obj(p) for g, p in props.items()})
    schema["$schema"] = "https://json-schema.org/draft/2020-12/schema"
    schema["$id"] = "urn:green-means-go:task9-experimental-forecast:0.1.0:amendment-v3"
    schema["description"] = "Phase A structural schema; mandatory exact semantic checks in schemas.validate_record."
    return schema
