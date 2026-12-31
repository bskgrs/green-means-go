"""Offline recovery acceptance; successful execution still requires manual review."""
import argparse
from collections import Counter, defaultdict
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import unittest


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def save(path, value):
    path.write_text(json.dumps(value, indent=2, sort_keys=True), encoding="utf-8")


def test_worker(path, root):
    suite = unittest.defaultTestLoader.discover(str(root / "tests"))
    def identifiers(node):
        if isinstance(node, unittest.TestSuite):
            return [identity for child in node for identity in identifiers(child)]
        return [node.id()]
    ids = identifiers(suite)
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    report = {"discovered_test_ids": ids, "tests_run": result.testsRun,
              "successful": result.wasSuccessful(), "failures": len(result.failures),
              "errors": len(result.errors), "skipped": len(result.skipped),
              "expected_failures": len(result.expectedFailures),
              "unexpected_successes": len(result.unexpectedSuccesses),
              "module_counts": dict(Counter(i.split(".")[0] for i in ids))}
    save(path, report)
    return 0 if result.wasSuccessful() and not result.skipped and not result.expectedFailures else 1


def compare_research(production, research_rows, research_summary, research_distributions):
    def identity(row, research=False):
        return (row["session_id"], row["driver_number"], row["lap_number"],
                row["policy" if research else "sensitivity_definition"])
    expected = {identity(r, True): r for r in research_rows}
    actual = {identity(r): r for r in production}
    checks = {"unique_research_keys": len(expected) == len(research_rows),
              "unique_production_keys": len(actual) == len(production),
              "same_keys": set(expected) == set(actual)}
    differences = []
    for k in sorted(set(expected) & set(actual)):
        a, e = actual[k], expected[k]
        values = {"eligibility_status": a["eligibility_status"], "recovery_result": a["recovery_result"],
                  "preceding_episode": a["recovery"]["episode_id"] or "none"}
        mismatch = {field: {"production": value, "research": e[field]}
                    for field, value in values.items() if value != e[field]}
        if mismatch:
            differences.append({"key": k, "differences": mismatch})
    checks["row_level_agreement"] = not differences and checks["same_keys"]
    counts, distributions = {}, {}
    sets = {}
    for definition in ("R0", "R1", "R2", "R3"):
        subset = [r for r in production if r["sensitivity_definition"] == definition]
        counts[definition] = {state: sum(r["eligibility_status"] == state for r in subset)
                              for state in ("eligible", "ineligible", "unknown")}
        target = next(r for r in research_summary if r["policy"] == definition)
        checks[f"{definition}_counts"] = len(subset) == target["evaluated"] and all(counts[definition][s] == target[s] for s in counts[definition])
        distributions[definition] = {}
        for dimension, target_groups in research_distributions[definition].items():
            groups = defaultdict(Counter)
            for r in subset:
                if dimension == "driver_stint":
                    value = f'{r["driver_number"]}, {r["source_stint"]}'
                elif dimension == "preceding_episode":
                    value = r["recovery"]["episode_id"] or "none"
                else:
                    value = str(r[dimension]) if r[dimension] is not None else ""
                groups[value][r["eligibility_status"]] += 1
            observed = {g: dict(c) for g, c in groups.items()}
            target_values = {g["group"]: {c["Name"]: c["Count"] for c in g["counts"]} for g in target_groups}
            distributions[definition][dimension] = observed
            checks[f"{definition}_{dimension}_distribution"] = observed == target_values
        sets[definition] = {(r["session_id"], r["driver_number"], r["lap_number"]) for r in subset if r["eligibility_status"] == "eligible"}
    checks["actual_nesting"] = all(sets[f"R{k}"] <= sets[f"R{k-1}"] for k in (1, 2, 3))
    r3 = [r for r in production if r["sensitivity_definition"] == "R3" and r["eligibility_status"] == "eligible"]
    checks["R3_no_hard_medium"] = not any(r["compound"] in ("HARD", "MEDIUM") for r in r3)
    checks["R3_no_second_sc_block"] = not any(r["recovery"]["episode_id"] == "2025-01-R:sc:13" for r in r3)
    return {"checks": checks, "row_differences": differences, "production_counts": counts,
            "production_distributions": distributions,
            "interpretation": "Agreement with an independent calculation, not identification of physical recovery"}


def main():
    root = Path(__file__).resolve().parents[1]
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--test-report", type=Path, help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.test_report:
        return test_worker(args.test_report, root)
    source = root / "outputs/runs/20260927T181654726439Z/original"
    historical = root / "outputs/runs/task3_20260927T185344509506Z/original"
    research = root / "reports/task3_3_recovery"
    run_id = "task3_4_" + datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    report_dir, output = root / "reports/runs" / run_id, root / "outputs/runs" / run_id
    report_dir.mkdir(parents=True, exist_ok=False)
    status = {"task3_4_status": "INCOMPLETE", "execution_checks_passed": False,
              "manual_statistical_review": "pending", "steps": {}, "run_id": run_id,
              "python": sys.version, "python_executable": sys.executable}
    status["implementation_sha256"] = {p: sha(root / p) for p in (
        "src/green_means_go/recovery.py", "tests/test_recovery.py", "scripts/validate_task3_4.py")}
    before = {}
    protected = list(source.glob("*")) + list(historical.glob("*")) + list(research.glob("*"))
    protected += [root / p for p in ("src/green_means_go/completed_laps.py", "src/green_means_go/eligibility.py",
                                    "tests/test_completed_laps.py", "tests/test_eligibility.py")]
    protected = [p for p in protected if p.is_file()]
    env = dict(os.environ, PYTHONPATH=str(root / "src"), PYTHONDONTWRITEBYTECODE="1")

    def step(name, arguments, seed="1"):
        command = [sys.executable, "-B", *map(str, arguments)]
        result = subprocess.run(command, cwd=root, env=dict(env, PYTHONHASHSEED=seed),
                                capture_output=True, text=True, errors="replace")
        for stream in ("stdout", "stderr"):
            (report_dir / f"{name}.{stream}.log").write_text(getattr(result, stream), encoding="utf-8")
        status["steps"][name] = {"command": command, "returncode": result.returncode}
        if result.returncode:
            raise RuntimeError(f"{name} failed; inspect logs; do not adjust rules to match counts")

    try:
        if Path(sys.prefix).resolve() != (root / ".venv").resolve():
            raise RuntimeError("Use the canonical repository's .venv interpreter")
        before = {str(p.relative_to(root)): sha(p) for p in protected}
        status["protected_hashes_before"] = before
        # Authenticate the research inputs/code and audit files before comparison.
        manifest = read(research / "recovery_audit_manifest.json")
        expected_hashes = {}
        for entry in manifest["input_and_code_hashes"]:
            expected_hashes[Path(entry["Path"])] = entry["Hash"].lower()
        for entry in manifest["research_file_hashes"]:
            expected_hashes[research / Path(entry["Path"]).name] = entry["Hash"].lower()
        status["research_evidence_verified"] = all(sha(p) == h for p, h in expected_hashes.items())
        if not status["research_evidence_verified"]:
            raise RuntimeError("Task 3.3 evidence hash mismatch")
        step("full_tests", [Path(__file__), "--test-report", report_dir / "tests.json"])
        test_report = read(report_dir / "tests.json")
        status["tests"] = test_report
        if test_report["module_counts"].get("test_completed_laps") != 26 or test_report["module_counts"].get("test_eligibility") != 24:
            raise RuntimeError("The preserved 26 + 24 historical tests were not all discovered")
        if test_report["module_counts"].get("test_recovery", 0) < 44:
            raise RuntimeError("Recovery suite missing tests")
        # Rebuild the old policy independently; its complete five-file evidence must match.
        step("legacy_rebuild", ["-m", "green_means_go.eligibility", "--completed", source / "completed_laps.json",
                               "--snapshot", source / "source_snapshot.json", "--output", output / "legacy"])
        legacy_names = ("eligibility.json", "episodes.json", "validation.json", "policy.json", "manifest.json")
        status["legacy_reproduction"] = {n: {"historical": sha(historical / n), "rebuilt": sha(output / "legacy" / n)} for n in legacy_names}
        if any(v["historical"] != v["rebuilt"] for v in status["legacy_reproduction"].values()):
            raise RuntimeError("Historical Task 3.2 evidence no longer reproduces")
        for name, seed in (("original", "1"), ("rebuilt", "2")):
            step(name, ["-m", "green_means_go.recovery", "--all-definitions", "--completed", source / "completed_laps.json",
                        "--snapshot", source / "source_snapshot.json", "--output", output / name], seed)
        names = ("recovery.json", "episodes.json", "validation.json", "policy.json", "manifest.json")
        status["reproducibility"] = {n: {part: sha(output / part / n) for part in ("original", "rebuilt")} for n in names}
        if any(h["original"] != h["rebuilt"] for h in status["reproducibility"].values()):
            raise RuntimeError("Recovery rebuild SHA-256 mismatch")
        validation = read(output / "original/validation.json")
        comparison = compare_research(read(output / "original/recovery.json"),
                                      read(research / "recovery_sensitivity_rows.json"),
                                      read(research / "recovery_summary.json"),
                                      read(research / "recovery_distributions.json"))
        save(report_dir / "research_comparison.json", comparison)
        if not all(validation["checks"].values()) or not all(comparison["checks"].values()):
            raise RuntimeError("Production/research discrepancy: inspect research_comparison.json")
        status.update(execution_checks_passed=True, task3_4_status="AWAITING_REVIEW",
                      production_counts=comparison["production_counts"], dataset_directory=str(output / "original"),
                      recovery_policy_version=validation["recovery_policy_version"])
    except Exception as error:
        status["error"] = str(error)
        print(str(error), file=sys.stderr)
    finally:
        if before:
            status["protected_hashes_after"] = {str(p.relative_to(root)): sha(p) if p.exists() else None for p in protected}
            status["inputs_and_history_unchanged"] = status["protected_hashes_after"] == before
            if not status["inputs_and_history_unchanged"]:
                status.update(execution_checks_passed=False, task3_4_status="INCOMPLETE")
        save(report_dir / "status.json", status)
        print(f"Evidence: {report_dir}")
    if status["execution_checks_passed"]:
        print("Execution checks passed. Review recovery populations before marking Task 3.4 COMPLETE.")
    return 0 if status["execution_checks_passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
