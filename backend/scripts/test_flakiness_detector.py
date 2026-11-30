#!/usr/bin/env python3
"""
Kilo Upgrade #26: Test Flakiness Detector
Identifies flaky tests by running them multiple times.
"""

from __future__ import annotations

import json
import subprocess
import sys
import time
from pathlib import Path
from typing import List, Dict
from collections import defaultdict

BACKEND_DIR = Path(__file__).parent.parent


def get_test_files() -> List[str]:
    """Get list of test files to analyze."""
    test_files = []
    for test_file in (BACKEND_DIR / "tests").rglob("test_*.py"):
        # Only include unit tests, not integration/browser tests
        rel = test_file.relative_to(BACKEND_DIR)
        if "browser" not in str(rel) and "integration" not in str(rel):
            test_files.append(str(rel))
    return test_files


def run_test_multiple_times(test_file: str, runs: int = 3) -> Dict:
    """Run a test file multiple times and track pass/fail consistency."""
    results = []
    
    for i in range(runs):
        try:
            result = subprocess.run(
                [sys.executable, "-m", "pytest", test_file, "-v", "--tb=no", "-q"],
                capture_output=True, text=True, timeout=120, cwd=BACKEND_DIR
            )
            # Parse output for pass/fail
            passed = result.returncode == 0
            results.append({
                "run": i + 1,
                "passed": passed,
                "returncode": result.returncode,
                "stdout_tail": result.stdout[-500:] if result.stdout else "",
                "stderr_tail": result.stderr[-500:] if result.stderr else "",
            })
        except subprocess.TimeoutExpired:
            results.append({
                "run": i + 1,
                "passed": False,
                "returncode": -1,
                "error": "timeout"
            })
        except Exception as e:
            results.append({
                "run": i + 1,
                "passed": False,
                "returncode": -1,
                "error": str(e)
            })
        
        time.sleep(1)  # Brief pause between runs
    
    return {
        "test_file": test_file,
        "runs": results,
        "consistent": all(r["passed"] == results[0]["passed"] for r in results) if results else True,
        "flaky": not all(r["passed"] == results[0]["passed"] for r in results) if results else False,
    }


def main() -> int:
    print("Running Test Flakiness Detector...")
    print("This may take several minutes...")
    
    test_files = get_test_files()[:10]  # Limit to first 10 for demo
    print(f"Analyzing {len(test_files)} test files...")
    
    flaky_tests = []
    all_results = []
    
    for test_file in test_files:
        print(f"  Testing: {test_file}")
        result = run_test_multiple_times(test_file, runs=3)
        all_results.append(result)
        
        if result["flaky"]:
            flaky_tests.append(result)
            print(f"    FLAKY!")
        else:
            status = "PASS" if result["runs"][0]["passed"] else "FAIL"
            print(f"    Consistent: {status}")
    
    report = {
        "timestamp": datetime.now().isoformat(),
        "test_files_analyzed": len(test_files),
        "flaky_test_count": len(flaky_tests),
        "flaky_tests": flaky_tests,
        "all_results": all_results
    }
    
    # Save report
    report_path = BACKEND_DIR / "test_flakiness_report.json"
    with open(report_path, "w") as f:
        json.dump(report, f, indent=2)
    
    print(f"Test flakiness report saved to: {report_path}")
    print(f"Flaky tests found: {len(flaky_tests)}")
    print(json.dumps(report))
    
    return 0


if __name__ == "__main__":
    from datetime import datetime
    sys.exit(main())