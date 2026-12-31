"""Offline Task 3.2 acceptance: full tests, preserved inputs, two hash seeds."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    root = Path(__file__).resolve().parents[1]
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, default=root / "outputs/runs/20260927T181654726439Z/original")
    args = parser.parse_args()
    source = args.source.resolve()
    run_id = "task3_" + datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    report_dir = root / "reports/runs" / run_id
    report_dir.mkdir(parents=True, exist_ok=False)
    output = root / "outputs/runs" / run_id
    status = {"task3_2_status": "INCOMPLETE", "execution_checks_passed": False,
              "manual_selection_review": "pending", "steps": {}, "python": sys.version,
              "source_directory": str(source), "run_id": run_id}
    inputs = [source / name for name in ("completed_laps.json", "completed_laps.csv", "source_snapshot.json", "unconfirmed_laps.json", "validation.json")]
    before = {}
    env = dict(os.environ, PYTHONPATH=str(root / "src"), PYTHONDONTWRITEBYTECODE="1")

    def step(name, arguments, seed="1"):
        command = [sys.executable, "-B", *map(str, arguments)]
        result = subprocess.run(command, cwd=root, env=dict(env, PYTHONHASHSEED=seed),
                                capture_output=True, text=True, errors="replace")
        for stream in ("stdout", "stderr"):
            (report_dir / f"{name}.{stream}.log").write_text(getattr(result, stream), encoding="utf-8")
        status["steps"][name] = {"command": command, "returncode": result.returncode}
        if result.returncode:
            raise RuntimeError(f"{name} failed; see logs")

    try:
        if Path(sys.prefix).resolve() != (root / ".venv").resolve():
            raise RuntimeError("Use this repository's .venv interpreter")
        before = {p.name: sha(p) for p in inputs}
        status["input_hashes_before"] = before
        step("full_tests", ["-m", "unittest", "discover", "-s", "tests", "-v"])
        for name, seed in (("original", "1"), ("rebuilt", "2")):
            step(name, ["-m", "green_means_go.eligibility", "--completed", source / "completed_laps.json",
                        "--snapshot", source / "source_snapshot.json", "--output", output / name], seed)
        names = ("eligibility.json", "episodes.json", "validation.json", "policy.json", "manifest.json")
        hashes = {name: {part: sha(output / part / name) for part in ("original", "rebuilt")} for name in names}
        status["reproducibility"] = hashes
        if any(h["original"] != h["rebuilt"] for h in hashes.values()):
            raise RuntimeError("Rebuild hash mismatch")
        validation = json.loads((output / "original/validation.json").read_text(encoding="utf-8"))
        if not all(validation["checks"].values()):
            raise RuntimeError("Validation checks failed")
        after = {p.name: sha(p) for p in inputs}
        status["input_hashes_after"] = after
        if after != before:
            raise RuntimeError("Task 2 input files changed")
        status.update(execution_checks_passed=True, task3_2_status="AWAITING_REVIEW",
                      dataset_directory=str(output / "original"), policy_version=validation["policy_version"])
        print("Execution checks passed; statistical selection review is still required.")
    except Exception as error:
        status["error"] = str(error)
        print(str(error), file=sys.stderr)
    finally:
        if before:
            status["inputs_unchanged"] = all(p.exists() and sha(p) == before[p.name] for p in inputs)
            if not status["inputs_unchanged"]:
                status.update(execution_checks_passed=False, task3_2_status="INCOMPLETE")
        (report_dir / "status.json").write_text(json.dumps(status, indent=2), encoding="utf-8")
        print(f"Evidence: {report_dir}")
    return 0 if status["execution_checks_passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
