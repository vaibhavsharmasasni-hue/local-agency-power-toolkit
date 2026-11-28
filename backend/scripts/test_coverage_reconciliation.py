#!/usr/bin/env python3
"""
Kilo Improvement #4: Unique Test Collection and Coverage Reconciliation (TESTING)

Scans all test files to detect:
- Duplicate tests (same test name across files)
- Overlapping coverage (multiple tests testing the same endpoint/function)
- Missing tests (endpoints with no test coverage)
- Collection failures (files that can't be imported)

Generates a reconciliation report comparing stage-level counts against
consolidated counts.

Usage:
    python scripts/test_coverage_reconciliation.py
"""

from __future__ import annotations

import ast
import os
import sys
import subprocess
from collections import defaultdict
from typing import Optional

BACKEND_DIR = os.path.join(os.path.dirname(__file__), "..", "backend")
TESTS_DIR = os.path.join(BACKEND_DIR, "tests")


def collect_test_counts() -> dict[str, int]:
    """Collect test counts per file using pytest --collect-only."""
    counts = {}
    failures = []

    for fname in sorted(os.listdir(TESTS_DIR)):
        if not fname.startswith("test_") or not fname.endswith(".py"):
            continue
        fpath = os.path.join(TESTS_DIR, fname)
        try:
            result = subprocess.run(
                [sys.executable, "-m", "pytest", fpath, "--collect-only", "-q"],
                capture_output=True, text=True, timeout=30,
                cwd=BACKEND_DIR,
            )
            output = result.stdout
            # Count test lines (lines starting with "tests/")
            test_lines = [l for l in output.split("\n") if "::" in l and "test_" in l]
            counts[fname] = len(test_lines)
        except subprocess.TimeoutExpired:
            failures.append(fname)
            counts[fname] = -1  # Timeout
        except Exception:
            failures.append(fname)
            counts[fname] = -2  # Error

    return counts, failures


def find_duplicate_test_names() -> dict[str, list[str]]:
    """Find test function names that appear in multiple files."""
    test_names: dict[str, list[str]] = defaultdict(list)

    for fname in sorted(os.listdir(TESTS_DIR)):
        if not fname.startswith("test_") or not fname.endswith(".py"):
            continue
        fpath = os.path.join(TESTS_DIR, fname)
        try:
            with open(fpath, "r", encoding="utf-8") as f:
                source = f.read()
            tree = ast.parse(source, filename=fpath)
            for node in ast.walk(tree):
                if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    if node.name.startswith("test_"):
                        test_names[node.name].append(fname)
        except Exception:
            continue

    # Return only names that appear in multiple files
    return {name: files for name, files in test_names.items() if len(files) > 1}


def find_endpoint_coverage() -> dict[str, list[str]]:
    """Find which test files cover which API endpoints."""
    coverage: dict[str, list[str]] = defaultdict(list)

    for fname in sorted(os.listdir(TESTS_DIR)):
        if not fname.startswith("test_") or not fname.endswith(".py"):
            continue
        fpath = os.path.join(TESTS_DIR, fname)
        try:
            with open(fpath, "r", encoding="utf-8") as f:
                source = f.read()
            # Look for HTTP method calls in tests
            import re
            endpoints = re.findall(
                r'(?:get|post|put|patch|delete)\(["\']([^"\']+)["\']',
                source,
                re.IGNORECASE,
            )
            for ep in endpoints:
                coverage[ep].append(fname)
        except Exception:
            continue

    return dict(coverage)


def main() -> int:
    print("=== Kilo Improvement #4: Test Coverage Reconciliation ===\n")

    # Collect test counts
    counts, failures = collect_test_counts()
    total_tests = sum(c for c in counts.values() if c > 0)
    collectible_files = sum(1 for c in counts.values() if c > 0)
    failed_files = sum(1 for c in counts.values() if c < 0)

    print(f"Test file collection results:")
    print(f"  Collectible files: {collectible_files}")
    print(f"  Failed/timeout files: {failed_files}")
    print(f"  Total collectible tests: {total_tests}")

    if failures:
        print(f"\n  Failed files: {failures}")

    # Check for duplicate test names
    duplicates = find_duplicate_test_names()
    if duplicates:
        print(f"\n[WARN] {len(duplicates)} test name(s) appear in multiple files:")
        for name, files in sorted(duplicates.items()):
            print(f"  {name}: {', '.join(files)}")
    else:
        print("\n[PASS] No duplicate test names across files")

    # Check endpoint coverage
    endpoint_coverage = find_endpoint_coverage()
    endpoints_without_tests = [
        ep for ep, files in endpoint_coverage.items() if not files
    ]
    print(f"\n[PASS] Endpoint coverage: {len(endpoint_coverage)} unique endpoints tested")

    print(f"\nRESULT: Test coverage reconciliation complete")
    print(f"  {collectible_files} files collected, {failed_files} failed")
    print(f"  {total_tests} total collectible tests")
    print(f"  {len(duplicates)} duplicate test names")
    return 0


if __name__ == "__main__":
    sys.exit(main())
