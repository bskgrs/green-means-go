"""Execute the Task 2 acceptance workflow and preserve successful/failed evidence."""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--year", type=int, default=2025)
    parser.add_argument("--round", dest="round_number", type=int, default=1)
    parser.add_argument("--session", choices=("R", "S"), default="R")
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    run_id = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    report_dir = root / "reports" / "runs" / run_id
    dataset_root = root / "outputs" / "runs" / run_id
    report_dir.mkdir(parents=True, exist_ok=False)
    status = {
        "run_id": run_id,
        "session": {"year": args.year, "round": args.round_number, "type": args.session},
        "python": sys.version,
        "python_executable": sys.executable,
        "steps": {},
        "execution_checks_passed": False,
        "manual_consistency_review": "pending",
        "task2_status": "INCOMPLETE",
    }
    env = dict(os.environ, PYTHONPATH=str(root / "src"), PYTHONDONTWRITEBYTECODE="1")

    def run_step(name, arguments, hash_seed="1"):
        command = [sys.executable, "-B", *map(str, arguments)]
        process = subprocess.run(command, cwd=root, env=dict(env, PYTHONHASHSEED=hash_seed),
                                 capture_output=True, text=True, errors="replace")
        (report_dir / f"{name}.stdout.log").write_text(process.stdout, encoding="utf-8")
        (report_dir / f"{name}.stderr.log").write_text(process.stderr, encoding="utf-8")
        status["steps"][name] = {"command": command, "returncode": process.returncode}
        if process.returncode:
            raise RuntimeError(f"{name} failed; inspect its logs")

    try:
        if Path(sys.prefix).resolve() != (root / ".venv").resolve():
            raise RuntimeError("Run this workflow with this repository's .venv Python")
        if sys.version_info[:2] != (3, 11):
            raise RuntimeError("The declared project environment uses CPython 3.11")
        status["steps"]["project_environment"] = {"passed": True}
        run_step("dependency_check", ["-m", "pip", "check"])
        run_step("resolved_dependencies", ["-m", "pip", "freeze", "--exclude-editable"])
        run_step("synthetic_tests", ["-m", "unittest", "discover", "-s", "tests", "-v"])
        original = dataset_root / "original"
        rebuilt = dataset_root / "rebuilt"
        run_step("real_session", ["-m", "green_means_go", "--year", args.year,
                                  "--round", args.round_number, "--session", args.session,
                                  "--cache", root / ".cache" / "fastf1", "--output", original])
        run_step("offline_rebuild", ["-m", "green_means_go", "--snapshot",
                                     original / "source_snapshot.json", "--output", rebuilt], "2")
        files = ("source_snapshot.json", "completed_laps.json", "completed_laps.csv",
                 "unconfirmed_laps.json", "validation.json")
        comparisons = {name: {"original_sha256": sha256(original / name),
                              "rebuilt_sha256": sha256(rebuilt / name)} for name in files}
        status["reproducibility"] = comparisons
        if not all(item["original_sha256"] == item["rebuilt_sha256"] for item in comparisons.values()):
            raise RuntimeError("Offline reproduction differed from the original dataset")
        validation = json.loads((original / "validation.json").read_text(encoding="utf-8"))
        if not all(validation["checks"].values()):
            raise RuntimeError("Dataset checks did not all pass")
        status["confirmed_count"] = validation["confirmed_count"]
        status["unconfirmed_count"] = validation["unconfirmed_count"]
        status["dataset_directory"] = str(original.relative_to(root))
        status["execution_checks_passed"] = True
        status["task2_status"] = "AWAITING_REVIEW"
        print("Execution checks passed. Review missingness, special laps, and consistency before marking Task 2 complete.")
    except Exception as error:
        status["error"] = str(error)
        print(str(error), file=sys.stderr)
    finally:
        (report_dir / "status.json").write_text(json.dumps(status, indent=2), encoding="utf-8")
        print(f"Evidence: {report_dir}")
    return 0 if status["execution_checks_passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
