"""Synthetic-only Phase A acceptance. No historical or external execution path."""

import argparse
from copy import deepcopy
from decimal import Decimal
from fractions import Fraction
from hashlib import sha256
import io
import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "scripts"))

from green_means_go.task9_experiment.decimal_numeric import IntegrityStop, NumberToken
from green_means_go.task9_experiment.issuance import issue_experimental
from green_means_go.task9_experiment.provenance import bind_sources, construct_origin_view, link_key
from green_means_go.task9_experiment.schemas import canonical_bytes, hash_record

H = "a" * 64


def synthetic_fixture(errors=tuple(range(11)), scenario="R0", future=True):
    """Original-token synthetic source and immutable historical B0 witnesses."""
    durations = [Fraction(100)]
    for error in errors:
        durations.append(durations[-1] + Fraction(error))
    # Fixture arithmetic is exact; no quantile selection in fixture construction.
    def token(v):
        if v.denominator == 1:
            return str(v.numerator)
        return format(Decimal(v.numerator) / Decimal(v.denominator), "f")
    n = len(durations)
    if future:
        durations += [durations[-1] + 1, durations[-1] + 2]
    laps, origins, links, b0 = [], [], [], []
    for lap, duration in enumerate(durations, 1):
        end = str(lap * 200)
        laps.append({"session_id": "SYNTHETIC", "driver_number": "1", "lap_number": lap,
                     "lap_time_token": NumberToken(token(duration)), "lap_end_session_s": end,
                     "source_row_index": lap - 1, "confirmed": True, "source_stint": 1,
                     "compound": "MEDIUM", "tyre_age": lap})
        for r in ("R0", "R1", "R2", "R3"):
            origin = {"session_id": "SYNTHETIC", "driver_number": "1", "origin_lap": lap, "R": r,
                      "origin_time_s": end, "retrospective_eligible": True, "source_stint": 1,
                      "compound": "MEDIUM", "tyre_age": lap, "episode_id": "green:1", "track_status": "1",
                      "rainfall": False, "weather_time_s": end, "context_status": "KNOWN",
                      "field_provenance": [], "direct_status": "UNSUPPORTED"}
            for field in ("source_stint", "compound", "tyre_age", "episode_id", "track_status", "rainfall"):
                origin["field_provenance"].append({"field_name": field, "source_ref": f"synthetic:lap:{lap}",
                    "source_event_time": end, "source_lap_end": end, "origin_time": end,
                    "cutoff_relation": "equal", "availability_class": "A", "permission_reason": "PERMITTED_COMPLETED_ORIGIN",
                    "value": origin[field], "revision_history_known": False, "information_mode": "RETROSPECTIVE_PSEUDO_REAL_TIME",
                    "contract_version": "information-time/pseudo-realtime/1.0.0"})
            origins.append(origin)
            if lap < len(durations):
                key = link_key("SYNTHETIC", "1", lap, r)
                links.append({"session_id": "SYNTHETIC", "driver_number": "1", "origin_lap": lap, "target_lap": lap + 1, "R": r,
                              "origin_time_s": end, "target_end_s": str((lap + 1) * 200), "origin_eligible": True,
                              "realized_status": "SUPPORTED", "source_stint": 1, "compound": "MEDIUM", "episode_id": "green:1",
                              "rainfall": False, "origin_age": lap, "track_status": "1", "context_status": "KNOWN", "weather_time_s": end})
                b0.append({"session_id": "SYNTHETIC", "driver_number": "1", "origin_lap": lap, "target_lap": lap + 1,
                           "R": r, "model": "B0", "issued": True, "max_admitted_time_s": end,
                           "history_keys": [f"SYNTHETIC|1|{lap}"], "source_row_indices": [lap - 1],
                           "historical_binary_forecast_token": repr(float(duration)),
                           "historical_binary_error_token": repr(float(durations[lap]) - float(duration)),
                           "issuance_record_ref": f"synthetic:b0:{key}", "scoring_record_ref": f"synthetic:error:{key}"})
    source = {"snapshot_path": "synthetic:source", "snapshot_sha256": H, "completed_path": "synthetic:completed",
              "completed_sha256": H, "source_run_id": "SYNTHETIC_ONLY", "historical_issuance_sha256": H, "historical_scoring_sha256": H}
    return {"laps": laps, "origins": origins, "links": links, "b0": b0, "source": source,
            "key": link_key("SYNTHETIC", "1", n, scenario)}


def fixture_view(fixture):
    return construct_origin_view(bind_sources(*(fixture[k] for k in ("laps", "origins", "links", "b0", "source"))), fixture["key"])


def fixture_record(fixture=None):
    return issue_experimental(fixture_view(fixture or synthetic_fixture()), "SYNTHETIC_PHASE_A", H, H)


def independent_reference(tokens):
    """Separate raw-token reference: no production arithmetic/rank functions."""
    values = [Fraction(Decimal(b)) - Fraction(Decimal(a)) for a, b in zip(tokens, tokens[1:])]
    m = len(values)
    if not m:
        return {"ranks": None, "selected": None, "admitted": False}
    # Select by exact order-count inequalities, not production sorted indexing.
    ranks = [(m + 9) // 10, (m + 1) // 2, (9 * m + 9) // 10]
    selected = []
    for k in ranks:
        matches = {v for v in values if sum(x < v for x in values) < k <= sum(x <= v for x in values)}
        if len(matches) != 1:
            raise AssertionError("Independent rank membership failure")
        selected.append(matches.pop())
    admitted = (m > 1 and any(v < selected[0] for v in values) and any(v > selected[2] for v in values)
                and selected[0] < selected[2] and all(Fraction(Decimal(tokens[-1])) + v > 0 for v in selected))
    return {"ranks": ranks, "selected": selected, "admitted": admitted}


def independent_reconciliation():
    cases = []
    for m in range(36):
        for pattern in ("distinct", "ties", "collapsed"):
            errors = list(range(m)) if pattern == "distinct" else [i // 3 for i in range(m)] if pattern == "ties" else [0] * m
            f = synthetic_fixture(errors, future=False)
            record = fixture_record(f)
            reference = independent_reference([str(row["lap_time_token"]) for row in f["laps"]])
            if record["numeric"]["ranks"] != reference["ranks"] or record["decision"]["issued"] != reference["admitted"]:
                raise IntegrityStop("INDEPENDENT_RANK_ADMISSION_MISMATCH")
            if reference["admitted"]:
                for field, residual in zip(("q10_decimal_s", "q50_decimal_s", "q90_decimal_s"), reference["selected"]):
                    expected = Fraction(Decimal(str(f["laps"][-1]["lap_time_token"]))) + residual
                    if Fraction(Decimal(record["prediction"][field])) != expected:
                        raise IntegrityStop("INDEPENDENT_QUANTILE_MISMATCH")
            # Independently verify source membership and exact residual differences.
            expected_keys = [link_key("SYNTHETIC", "1", j, "R0") for j in range(1, m + 1)]
            if record["residual_history"]["residual_keys"] != expected_keys:
                raise IntegrityStop("INDEPENDENT_MEMBERSHIP_MISMATCH")
            cases.append({"m": m, "pattern": pattern, "issued": reference["admitted"], "status": "PASS"})
    return {"status": "PASS", "cases": cases, "case_count": len(cases), "method": "DECIMAL_RAW_TOKENS_FRACTION_ORDER_COUNTS"}


def run_acceptance(output):
    if output.exists():
        raise IntegrityStop("OUTPUT_ROOT_EXISTS")
    output.mkdir(parents=True)
    gates = ["decimal_numeric", "provenance", "issuance", "schemas", "independent_reconciliation", "future_mutation", "serialization"]
    state = {g: "NOT_RUN" for g in gates}
    results = []
    def write(name, value):
        (output / name).write_text(json.dumps(value, sort_keys=True, indent=2, allow_nan=False), encoding="utf-8")
    try:
        for gate in gates:
            if gate in ("decimal_numeric", "provenance", "issuance", "schemas"):
                suite = unittest.defaultTestLoader.loadTestsFromName("test_task9_" + gate)
                stream = io.StringIO()
                result = unittest.TextTestRunner(stream=stream, verbosity=2, failfast=True).run(suite)
                (output / (gate + ".log")).write_text(stream.getvalue(), encoding="utf-8")
                row = {"gate": gate, "tests_executed": result.testsRun, "failures": len(result.failures), "errors": len(result.errors), "skipped": len(result.skipped)}
                results.append(row)
                write("test_results.json", results)
                if not result.wasSuccessful() or result.testsRun == 0 or result.skipped:
                    raise IntegrityStop("SYNTHETIC_TEST_GATE_FAILED:" + gate)
            elif gate == "independent_reconciliation":
                write("independent_reconciliation.json", independent_reconciliation())
            elif gate == "future_mutation":
                f = synthetic_fixture()
                before = canonical_bytes(fixture_record(f))
                changed = deepcopy(f)
                n = int(f["key"].split("|")[2])
                for lap in changed["laps"]:
                    if lap["lap_number"] > n:
                        lap["lap_time_token"] = NumberToken("9000")
                        lap["source_stint"] = 999
                for link in changed["links"]:
                    if link["origin_lap"] >= n:
                        link["realized_status"] = "UNSUPPORTED"
                        link["rainfall"] = True
                if before != canonical_bytes(fixture_record(changed)):
                    raise IntegrityStop("FUTURE_MUTATION_CHANGED_ISSUANCE")
                write("provenance_cases.json", {"status": "PASS", "future_mutation_invariant": True, "origin_only": True})
            else:
                record = fixture_record()
                payload = canonical_bytes(record)
                if payload != canonical_bytes(json.loads(payload)):
                    raise IntegrityStop("ROUNDTRIP_MISMATCH")
                (output / "synthetic_issuance.jsonl").write_bytes(payload + b"\n")
                write("synthetic_issuance_index.json", {"scope": "SYNTHETIC_ONLY", "record_sha256": hash_record(record), "file_sha256": sha256(payload + b"\n").hexdigest()})
            state[gate] = "PASS"
            write("gate_state.json", state)
        write("acceptance.json", {"status": "SYNTHETIC_GATES_PASS_PENDING_PRESERVATION", "scientific_execution": False,
                                  "empirical_validation": "NOT_VALIDATED", "tests_executed": sum(r["tests_executed"] for r in results)})
    except Exception as exc:
        state[gate] = "FAIL_STOP"
        write("gate_state.json", state)
        write("STOP.json", {"gate": gate, "exception": type(exc).__name__, "reason": str(exc), "status": "FAIL_STOP"})
        raise


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--synthetic-only", action="store_true", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    run_acceptance(args.output.resolve())
