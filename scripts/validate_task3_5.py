"""Offline Task 3.5 acceptance. Evidence generation never auto-accepts the task."""
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def save(path, value):
    path.write_text(json.dumps(value, sort_keys=True, indent=2), encoding="utf-8")


def compare_source_audit(reports, decisions, reference):
    differences = []
    if len(reports) != 36 or len(reference["results"]) != 36:
        differences.append({"reason": "comparison_count_mismatch"})
    for expected in reference["results"]:
        candidates = [r for r in reports if r["recovery_definition"] == expected["definition"]
                      and r["comparison_mode"] == expected["mode"] and r["groups"] == expected["groups"]]
        if len(candidates) != 1:
            differences.append({"expected": expected, "reason": "missing_or_duplicate_comparison"})
            continue
        report = candidates[0]
        subset = [r for r in decisions if r["estimand_id"] == report["estimand_id"]]
        def keys(status):
            return sorted(f'{r["observation_key"][1]}:{r["observation_key"][2]}' for r in subset if r["support_status"] == status)
        actual = {"eligible_source": report["eligible_source_population"],
                  "group_counts": [report["group_diagnostics"][g]["observation_count"] for g in report["groups"]],
                  "support_status": report["support_status"], "supported": report["supported_observations"],
                  "unsupported": report["unsupported_observations"], "unknown": report["unknown_observations"],
                  "supported_keys": keys("SUPPORTED"), "unknown_keys": keys("UNKNOWN")}
        mismatch = {}
        for field, value in actual.items():
            reference_value = expected[field]
            if field in ("supported_keys", "unknown_keys"):
                # Membership order is non-semantic; multiplicity remains invalid.
                value, reference_value = sorted(value), sorted(reference_value)
                duplicate_sides = [side for side, members in (
                    ("production", value), ("independent_audit", reference_value))
                    if any(a == b for a, b in zip(members, members[1:]))]
                if duplicate_sides:
                    mismatch[field] = {"production": value, "independent_audit": reference_value,
                                       "reason": "duplicate_membership_keys", "duplicate_sides": duplicate_sides}
                    continue
            if value != reference_value:
                mismatch[field] = {"production": value, "independent_audit": reference_value}
        if mismatch:
            differences.append({"estimand_id": report["estimand_id"], "differences": mismatch})
    return {"matches": not differences, "differences": differences,
            "interpretation": "Regression against an independent source calculation under the explicit contract; not a scientific correctness test"}


def main():
    root = Path(__file__).resolve().parents[1]
    source = root / "outputs/runs/20260927T181654726439Z/original"
    base = root / "outputs/runs/task3_20260927T185344509506Z/original"
    recovery = root / "outputs/runs/task3_4_20260929T192458769773Z/original"
    run_id = "task3_5_" + datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    report_dir, output = root / "reports/runs" / run_id, root / "outputs/runs" / run_id
    report_dir.mkdir(parents=True, exist_ok=False)
    status = {"task3_5_status": "INCOMPLETE", "execution_checks_passed": False,
              "manual_statistical_review": "pending", "run_id": run_id,
              "python": sys.version, "steps": {}, "policy_version": "comparison-support/1.0.0"}
    files = [p for directory in (source, base, recovery, root / "reports/task3_3_recovery") for p in directory.glob("*") if p.is_file()]
    files += [root / p for p in ("src/green_means_go/completed_laps.py", "src/green_means_go/eligibility.py", "src/green_means_go/recovery.py",
              "tests/test_completed_laps.py", "tests/test_eligibility.py", "tests/test_recovery.py",
              "reports/task3_5_source_audit.json", "reports/task3_5_source_audit_manifest.json", "reports/task3_5_source_audit.ps1")]
    before = {}
    env = dict(os.environ, PYTHONPATH=str(root / "src"), PYTHONDONTWRITEBYTECODE="1")

    def step(name, arguments, seed="1"):
        command = [sys.executable, "-B", *map(str, arguments)]
        result = subprocess.run(command, cwd=root, env=dict(env, PYTHONHASHSEED=seed), capture_output=True, text=True, errors="replace")
        for stream in ("stdout", "stderr"):
            (report_dir / f"{name}.{stream}.log").write_text(getattr(result, stream), encoding="utf-8")
        status["steps"][name] = {"command": command, "PYTHONHASHSEED": seed, "returncode": result.returncode}
        if result.returncode:
            raise RuntimeError(f"{name} failed; inspect saved logs")

    try:
        if Path(sys.prefix).resolve() != (root / ".venv").resolve():
            raise RuntimeError("Use the canonical repository's .venv interpreter")
        before = {str(p.relative_to(root)): sha(p) for p in files}
        status["protected_hashes_before"] = before
        status["implementation_sha256"] = {p: sha(root / p) for p in ("src/green_means_go/comparison_support.py", "tests/test_comparison_support.py", "scripts/validate_task3_5.py")}
        # Authenticate against the previously accepted run's recorded hashes.
        prior = read(root / "reports/runs/task3_4_20260929T192458769773Z/status.json")
        if not prior["execution_checks_passed"]:
            raise RuntimeError("Historical Task 3.4 execution was not accepted for review")
        for relative, expected in {**prior["protected_hashes_after"], **prior["implementation_sha256"]}.items():
            if sha(root / relative) != expected:
                raise RuntimeError(f"Historical evidence/code changed: {relative}")
        for name, hashes in prior["reproducibility"].items():
            if sha(recovery / name) != hashes["original"]:
                raise RuntimeError(f"Historical recovery output changed: {name}")
        reference_manifest = read(root / "reports/task3_5_source_audit_manifest.json")
        for relative, expected in reference_manifest["input_sha256"].items():
            if sha(root / relative) != expected:
                raise RuntimeError("Independent source audit refers to changed inputs")
        if sha(root / "reports/task3_5_source_audit.json") != reference_manifest["audit_sha256"]:
            raise RuntimeError("Independent source audit file changed")
        if sha(root / "reports/task3_5_source_audit.ps1") != reference_manifest["audit_script_sha256"]:
            raise RuntimeError("Independent source audit script changed")
        step("full_tests", [root / "scripts/validate_task3_4.py", "--test-report", report_dir / "tests.json"])
        tests = read(report_dir / "tests.json")
        status["tests"] = tests
        if not set(prior["tests"]["discovered_test_ids"]) <= set(tests["discovered_test_ids"]):
            raise RuntimeError("Not all 94 prior test IDs were preserved")
        if tests["module_counts"].get("test_comparison_support", 0) < 39:
            raise RuntimeError("Comparison-support tests are missing")
        for name, seed in (("original", "1"), ("rebuilt", "2")):
            step(name, ["-m", "green_means_go.comparison_support", "--compound-case-study",
                        "--source", source, "--eligibility", base, "--recovery", recovery, "--output", output / name], seed)
        names = ("estimands.json", "populations.json", "support.json", "policy.json", "validation.json", "manifest.json")
        status["reproducibility"] = {n: {part: sha(output / part / n) for part in ("original", "rebuilt")} for n in names}
        if any(h["original"] != h["rebuilt"] for h in status["reproducibility"].values()):
            raise RuntimeError("Different hash seeds changed serialized comparison artifacts")
        validation = read(output / "original/validation.json")
        if not all(validation["checks"].values()):
            raise RuntimeError("Structural comparison validation failed")
        reports, decisions = read(output / "original/support.json"), read(output / "original/populations.json")
        comparison = compare_source_audit(reports, decisions, read(root / "reports/task3_5_source_audit.json"))
        save(report_dir / "independent_comparison.json", comparison)
        if not comparison["matches"]:
            raise RuntimeError("Independent/production support discrepancy; investigate, do not tune rules to match")
        summary = [{"estimand_id": r["estimand_id"], "recovery_definition": r["recovery_definition"],
                    "mode": r["comparison_mode"], "groups": r["groups"], "status": r["support_status"],
                    "eligible_source_population": r["eligible_source_population"],
                    "group_sizes": {g: r["group_diagnostics"][g]["observation_count"] for g in r["groups"]},
                    "supported": r["supported_observations"], "unsupported": r["unsupported_observations"],
                    "unknown": r["unknown_observations"], "precision_adequacy": r["precision_adequacy"],
                    "warnings": r["warnings"]} for r in reports]
        save(report_dir / "support_summary.json", summary)
        status.update(execution_checks_passed=True, task3_5_status="AWAITING_REVIEW",
                      dataset_directory=str(output / "original"), comparison_count=len(reports),
                      decision_count=len(decisions), confirmed_count=validation["confirmed_count"])
    except Exception as error:
        status["error"] = str(error)
        print(str(error), file=sys.stderr)
    finally:
        if before:
            after = {str(p.relative_to(root)): sha(p) if p.exists() else None for p in files}
            status["protected_hashes_after"] = after
            status["historical_evidence_unchanged"] = after == before
            if after != before:
                status.update(execution_checks_passed=False, task3_5_status="INCOMPLETE")
        save(report_dir / "status.json", status)
        print(f"Evidence: {report_dir}")
    if status["execution_checks_passed"]:
        print("Execution checks passed. Review target populations, support loss, unknowns and dependence before marking Task 3.5 COMPLETE.")
    return 0 if status["execution_checks_passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
