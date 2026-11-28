#!/usr/bin/env python3
"""
Kilo Improvement #6: Automatic Detection of Contradictory Acceptance Counts (SELF-VERIFICATION)

Compares reported acceptance counts against actual pytest execution results.
Detects discrepancies between:
- Reported stage counts (from documentation/comments)
- Actual collected test counts
- Actual passed/failed counts

Flags any mismatch as a potential fabrication or reporting error.

Usage:
    python scripts/acceptance_count_verification.py
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
from pathlib import Path

BACKEND_DIR = os.path.join(os.path.dirname(__file__), "..", "backend")
TESTS_DIR = os.path.join(BACKEND_DIR, "tests")

# Reported counts from Command 021-R6/R7 documentation
REPORTED_COUNTS = {
    "security_acceptance": 69,
    "telephony_t01": 22,
    "telephony_t02": 30,
    "telephony_t03": 26,
    "telephony_t04": 22,
    "telephony_t05": 14,
    "telephony_t06": 8,
    "telephony_t07": 12,
    "telephony_t08": 11,
    "telephony_t09": 40,
    "telephony_t10": 8,
    "telephony_t11": 16,
    "telephony_t12": 5,
}


def collect_actual_counts() -> dict[str, int]:
    """Collect actual test counts per test file."""
    counts = {}

    file_mapping = {
        "test_security_acceptance.py": "security_acceptance",
        "test_telephony_provider.py": "telephony_t01",
        "test_consent_authorization.py": "telephony_t02",
        "test_campaign_configuration.py": "telephony_t03",
        "test_scheduler_queue.py": "telephony_t04",
        "test_inbound_call_intelligence.py": "telephony_t05",
        "test_outbound_call_intelligence.py": "telephony_t06",
        "test_audio_pipeline.py": "telephony_t07",
        "test_escalation_handler.py": "telephony_t08",
        "test_followup_intelligence.py": "telephony_t09",
        "test_call_history.py": "telephony_t10",
        "test_reliability.py": "telephony_t11",
        "test_connected_acceptance.py": "telephony_t12",
    }

    for fname, stage_key in file_mapping.items():
        fpath = os.path.join(TESTS_DIR, fname)
        try:
            result = subprocess.run(
                [sys.executable, "-m", "pytest", fpath, "--collect-only", "-q"],
                capture_output=True, text=True, timeout=30,
                cwd=BACKEND_DIR,
            )
            output = result.stdout
            test_lines = [l for l in output.split("\n") if "::" in l and "test_" in l]
            counts[stage_key] = len(test_lines)
        except subprocess.TimeoutExpired:
            counts[stage_key] = -1
        except Exception:
            counts[stage_key] = -2

    return counts


def main() -> int:
    print("=== Kilo Improvement #6: Acceptance Count Verification ===\n")

    actual = collect_actual_counts()
    discrepancies = []

    for stage_key, reported in REPORTED_COUNTS.items():
        actual_count = actual.get(stage_key, -999)
        if actual_count == reported:
            print(f"[PASS] {stage_key}: {actual_count} (matches reported {reported})")
        elif actual_count < 0:
            print(f"[WARN] {stage_key}: collection failed ({actual_count})")
            discrepancies.append((stage_key, reported, actual_count))
        else:
            print(f"[FAIL] {stage_key}: {actual_count} != reported {reported}")
            discrepancies.append((stage_key, reported, actual_count))

    total_reported = sum(REPORTED_COUNTS.values())
    total_actual = sum(c for c in actual.values() if c > 0)

    print(f"\nTotal reported: {total_reported}")
    print(f"Total actual: {total_actual}")

    if discrepancies:
        print(f"\nRESULT: {len(discrepancy)} discrepancy(ies) detected")
        for stage, reported, actual_count in discrepancies:
            print(f"  {stage}: reported={reported}, actual={actual_count}")
        return 1

    print("\nRESULT: All acceptance counts verified")
    return 0


if __name__ == "__main__":
    sys.exit(main())
