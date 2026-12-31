"""Run public synthetic and contract checks; never use private replay inputs."""
from pathlib import Path
import sys
import unittest
root = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(root / part) for part in ("src", "tests", "scripts", "desktop")]
modules = [
    "test_public_demo", "test_task9_decimal_numeric", "test_task9_issuance",
    "test_task9_provenance", "test_task9_schemas", "test_task9_sensitivity",
    "test_completed_laps", "test_eligibility", "test_recovery", "test_comparison_support",
]
if __name__ == "__main__":
    suite = unittest.defaultTestLoader.loadTestsFromNames(modules)
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    sys.exit(0 if result.wasSuccessful() else 1)
