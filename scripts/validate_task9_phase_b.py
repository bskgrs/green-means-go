"""Synthetic-only Phase B acceptance with an independent sensitivity reference."""

from copy import deepcopy
from decimal import Decimal
from fractions import Fraction
from hashlib import sha256
from itertools import combinations
import argparse
import io
import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "tests"))

from validate_task9_phase_a import fixture_record, synthetic_fixture
from green_means_go.task9_experiment.decimal_numeric import IntegrityStop
from green_means_go.task9_experiment.schemas import canonical_bytes as issuance_bytes
from green_means_go.task9_experiment.sensitivity import diagnose, canonical_bytes, bind_diagnostics


def independent_reference(issuance, diagnostic):
    """No production numeric, admission or sensitivity calculations in reference."""
    residuals = issuance["residual_history"]["residuals"]
    if not issuance["decision"]["issued"]:
        if diagnostic["status"] != "NOT_RUN_ABSTAINED" or diagnostic["blocks"] is not None or diagnostic["summaries"] is not None:
            raise AssertionError("Abstained diagnostics published")
        return {"status": "PASS", "blocks_verified": 0, "summaries_verified": 0, "abstained": True}
    # Reconstruct exact residuals from source tokens instead of consuming stored errors.
    values = [Fraction(Decimal(r["target_lap_time_token"])) - Fraction(Decimal(r["origin_lap_time_token"])) for r in residuals]
    anchor = Fraction(Decimal(issuance["prediction"]["b0_anchor_decimal_s"]))
    def select(v):
        chosen = []
        for num, den in ((1, 10), (1, 2), (9, 10)):
            k = (num * len(v) + den - 1) // den
            witnesses = {x for x in v if sum(y < x for y in v) < k <= sum(y <= x for y in v)}
            if len(witnesses) != 1:
                raise AssertionError("Independent order statistic")
            chosen.append(witnesses.pop())
        return chosen
    original = select(values)
    context_fields = ("session_id", "driver_number", "R", "source_stint", "compound", "episode_id", "rainfall")
    # All intervals in the original index space, independently filtered for true
    # adjacency/context. No production run partition or block enumerator is used.
    expected = {}
    for start, stop in combinations(range(len(residuals) + 1), 2):
        selected_rows = residuals[start:stop]
        context = tuple(selected_rows[0][f] for f in context_fields)
        if any(tuple(r[f] for f in context_fields) != context for r in selected_rows):
            continue
        if any(b["origin_lap"] != a["origin_lap"] + 1 for a, b in zip(selected_rows, selected_rows[1:])):
            continue
        keys = tuple(r["residual_key"] for r in selected_rows)
        expected[keys] = (start, stop)
    actual = {tuple(block["removed_residual_keys"]): block for block in diagnostic["blocks"]}
    if len(actual) != len(diagnostic["blocks"]) or set(actual) != set(expected):
        raise AssertionError("Exhaustive block membership mismatch")
    summary_values = {}
    for keys, (start, stop) in expected.items():
        block = actual[keys]
        retained = [v for i, v in enumerate(values) if not start <= i < stop]
        retained_keys = [r["residual_key"] for i, r in enumerate(residuals) if not start <= i < stop]
        if block["remaining_residual_keys"] != retained_keys or block["remaining_m"] != len(retained) or block["b"] != stop - start:
            raise AssertionError("Remainder accounting mismatch")
        if block["origin_lap_span"] != [residuals[start]["origin_lap"], residuals[stop - 1]["origin_lap"]] or block["target_lap_span"] != [residuals[start]["target_lap"], residuals[stop - 1]["target_lap"]]:
            raise AssertionError("Block span mismatch")
        run_start = start
        while run_start > 0 and residuals[run_start]["origin_lap"] == residuals[run_start - 1]["origin_lap"] + 1 and all(residuals[run_start][f] == residuals[run_start - 1][f] for f in context_fields):
            run_start -= 1
        if block["start_position"] != start - run_start + 1 or block["run_id"] != "run:" + residuals[run_start]["residual_key"]:
            raise AssertionError("Run identity/start mismatch")
        if block["anchor_decimal_s"] != issuance["prediction"]["b0_anchor_decimal_s"]:
            raise AssertionError("Anchor changed")
        if not retained:
            if block["status"] != "EMPTY_REMAINDER" or block["quantile_changes"] is not None or block["ranks"] is not None or block["rank_spacing"] is not None or block["tail_geometry"]:
                raise AssertionError("Empty remainder not null")
            for i in range(3):
                summary_values.setdefault((block["b"], i), [])
            continue
        chosen = select(retained)
        ranks = [(len(retained) + 9) // 10, (len(retained) + 1) // 2, (9 * len(retained) + 9) // 10]
        if block["ranks"] != ranks or Fraction(block["rank_spacing"]["numerator"], block["rank_spacing"]["denominator"]) != Fraction(1, len(retained)):
            raise AssertionError("Diagnostic rank mismatch")
        for i, (current, old) in enumerate(zip(chosen, original)):
            delta = current - old
            c = block["quantile_changes"][i]
            if Fraction(Decimal(c["signed_change_decimal_s"])) != delta or Fraction(Decimal(c["absolute_change_decimal_s"])) != abs(delta) or Fraction(Decimal(c["residual_quantile_decimal_s"])) != current or Fraction(Decimal(c["prediction_quantile_decimal_s"])) != anchor + current:
                raise AssertionError("Exact recomputation mismatch")
            summary_values.setdefault((block["b"], i), []).append(delta)
            below, equal, above = (sum(x < current for x in retained), sum(x == current for x in retained), sum(x > current for x in retained))
            tie = block["tail_geometry"][i]
            if (tie["below_count"], tie["equal_count"], tie["above_count"], tie["first_tie_rank"], tie["last_tie_rank"]) != (below, equal, above, below + 1, below + equal):
                raise AssertionError("Tie metadata mismatch")
        reasons = []
        if len(retained) == 1:
            reasons.append("SINGLE_RESIDUAL_NO_TAIL_RESOLUTION")
        if not any(v < chosen[0] for v in retained) or not any(v > chosen[2] for v in retained):
            reasons.append("TAIL_AT_EXTREMUM")
        if chosen[0] == chosen[2]:
            reasons.append("COLLAPSED_TAIL_RANGE")
        if any(anchor + q <= 0 for q in chosen):
            reasons.append("NONPOSITIVE_PREDICTIVE_QUANTILE")
        screen = block["counterfactual_screen"]
        if screen["would_admit"] != (not reasons) or screen["reasons"] != reasons:
            raise AssertionError("Counterfactual screen mismatch")
    if len(diagnostic["summaries"]) != len(summary_values):
        raise AssertionError("Summary cardinality mismatch")
    for summary in diagnostic["summaries"]:
        tau = Fraction(summary["tau"]["numerator"], summary["tau"]["denominator"])
        i = (Fraction(1, 10), Fraction(1, 2), Fraction(9, 10)).index(tau)
        values_for_b = summary_values[(summary["b"], i)]
        attempts = sum(block["b"] == summary["b"] for block in actual.values())
        if (summary["attempted"], summary["defined"], summary["undefined"]) != (attempts, len(values_for_b), attempts - len(values_for_b)):
            raise AssertionError("Summary denominators mismatch")
        expected_stats = (min(values_for_b), max(values_for_b), max(abs(v) for v in values_for_b)) if values_for_b else (None, None, None)
        for f, expected_stat in zip(("minimum_signed_change_decimal_s", "maximum_signed_change_decimal_s", "maximum_absolute_change_decimal_s"), expected_stats):
            observed = Fraction(Decimal(summary[f])) if summary[f] is not None else None
            if observed != expected_stat:
                raise AssertionError("Summary exact extrema mismatch")
    return {"status": "PASS", "blocks_verified": len(actual), "summaries_verified": len(diagnostic["summaries"]), "abstained": False}


def reconciliation_matrix():
    cases = []
    for scenario in ("R0", "R1", "R2", "R3"):
        for m in (0, 1, 10, 11, 12, 15, 20):
            for pattern in ("distinct", "ties", "gaps"):
                errors = list(range(m)) if pattern != "ties" else ([-1] + [i // 2 for i in range(m - 2)] + [100] if m >= 2 else [0] * m)
                fixture = synthetic_fixture(errors, scenario=scenario, future=False)
                if pattern == "gaps":
                    fixture["b0"] = [r for r in fixture["b0"] if r["origin_lap"] not in (3, 7)]
                original = fixture_record(fixture)
                before = issuance_bytes(original)
                d = diagnose(original)
                result = independent_reference(original, d)
                if before != issuance_bytes(original):
                    raise IntegrityStop("REFERENCE_RUN_MUTATED_ISSUANCE")
                cases.append({"R": scenario, "m_fixture": m, "pattern": pattern, **result})
    return {"status": "PASS", "cases": cases, "case_count": len(cases),
            "total_blocks_verified": sum(c["blocks_verified"] for c in cases),
            "reference_method": "INDEPENDENT_RAW_TOKEN_FRACTIONS_INTERVAL_MEMBERSHIP_ORDER_COUNTS"}


def run_acceptance(output):
    if output.exists():
        raise IntegrityStop("OUTPUT_EXISTS")
    output.mkdir(parents=True)
    gates = {g: "NOT_RUN" for g in ("synthetic_tests", "independent_reconciliation", "immutability_binding", "determinism")}
    def save(name, value):
        (output / name).write_text(json.dumps(value, sort_keys=True, indent=2, allow_nan=False), encoding="utf-8")
    gate = "synthetic_tests"
    try:
        for gate in gates:
            if gate == "synthetic_tests":
                stream = io.StringIO()
                suite = unittest.defaultTestLoader.loadTestsFromName("test_task9_sensitivity")
                result = unittest.TextTestRunner(stream=stream, verbosity=2, failfast=True).run(suite)
                (output / "tests.log").write_text(stream.getvalue(), encoding="utf-8")
                save("test_results.json", {"tests_executed": result.testsRun, "failures": len(result.failures), "errors": len(result.errors), "skips": len(result.skipped)})
                if not result.wasSuccessful() or result.testsRun == 0 or result.skipped:
                    raise IntegrityStop("PHASE_B_SYNTHETIC_TEST_FAILURE")
            elif gate == "independent_reconciliation":
                save("independent_reconciliation.json", reconciliation_matrix())
            elif gate == "immutability_binding":
                source = fixture_record()
                before = issuance_bytes(source)
                diagnostic = diagnose(source)
                after = issuance_bytes(source)
                if before != after:
                    raise IntegrityStop("ISSUANCE_CHANGED")
                (output / "synthetic_phase_a_issuance.json").write_bytes(before)
                data = canonical_bytes(diagnostic)
                (output / "sensitivity_summary.json").write_bytes(data)
                (output / "sensitivity_blocks.jsonl").write_bytes(b"".join(json.dumps(block, sort_keys=True, separators=(",", ":")).encode("utf-8") + b"\n" for block in diagnostic["blocks"]))
                binding = bind_diagnostics(source, diagnostic, "sensitivity_summary.json")
                save("sensitivity_binding_index.json", binding)
                if binding["issuance_sha256"] != sha256(before).hexdigest() or binding["diagnostic_sha256"] != sha256(data).hexdigest():
                    raise IntegrityStop("ARTIFACT_BINDING_MISMATCH")
            else:
                source = fixture_record()
                first, second = canonical_bytes(diagnose(source)), canonical_bytes(diagnose(deepcopy(source)))
                if first != second:
                    raise IntegrityStop("DIAGNOSTIC_NONDETERMINISM")
                save("determinism.json", {"status": "PASS", "sha256": sha256(first).hexdigest()})
            gates[gate] = "PASS"
            save("gate_state.json", gates)
        save("acceptance.json", {"status": "SYNTHETIC_GATES_PASS_PENDING_PRESERVATION", "scope": "SYNTHETIC_ONLY", "scientific_execution": False, "empirical_validation": "NOT_VALIDATED"})
    except Exception as exc:
        gates[gate] = "FAIL_STOP"
        save("gate_state.json", gates)
        save("STOP.json", {"status": "FAIL_STOP", "gate": gate, "error_type": type(exc).__name__, "reason": str(exc)})
        raise


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--synthetic-only", action="store_true", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    run_acceptance(args.output.resolve())
