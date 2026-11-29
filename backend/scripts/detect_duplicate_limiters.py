#!/usr/bin/env python3
"""
Duplicate Stateful Service Constructor Detection (Kilo Improvement #1).

Scans backend/app/ for duplicate Limiter constructor calls and verifies
all rate-limited modules import from the canonical backend/app/core/rate_limit.py.

Usage:
    python scripts/detect_duplicate_limiters.py
"""

import ast
import os
import sys

BACKEND_DIR = os.path.join(os.path.dirname(__file__), "..", "backend", "app")
CANONICAL_MODULE = "app.core.rate_limit"
CANONICAL_IMPORT = f"from {CANONICAL_MODULE} import limiter"


def find_limiter_constructors(root: str) -> list[dict]:
    """Find all `Limiter(...)` constructor calls in Python files."""
    findings = []
    for dirpath, _, filenames in os.walk(root):
        for fname in filenames:
            if not fname.endswith(".py"):
                continue
            path = os.path.join(dirpath, fname)
            try:
                with open(path, "r", encoding="utf-8") as f:
                    source = f.read()
            except (OSError, UnicodeDecodeError):
                continue
            try:
                tree = ast.parse(source, filename=path)
            except SyntaxError:
                continue
            for node in ast.walk(tree):
                if isinstance(node, ast.Call):
                    # Check for Limiter(...) constructor call
                    func = node.func
                    if isinstance(func, ast.Name) and func.id == "Limiter":
                        findings.append({
                            "file": path,
                            "line": node.lineno,
                            "col": node.col_offset,
                        })
    return findings


def check_canonical_imports(root: str) -> list[dict]:
    """Check that modules using Limiter import from canonical module."""
    findings = []
    for dirpath, _, filenames in os.walk(root):
        for fname in filenames:
            if not fname.endswith(".py"):
                continue
            path = os.path.join(dirpath, fname)
            try:
                with open(path, "r", encoding="utf-8") as f:
                    source = f.read()
            except (OSError, UnicodeDecodeError):
                continue
            try:
                tree = ast.parse(source, filename=path)
            except SyntaxError:
                continue
            has_limiter_usage = False
            has_canonical_import = False
            for node in ast.walk(tree):
                # Check for Limiter constructor usage
                if isinstance(node, ast.Call):
                    func = node.func
                    if isinstance(func, ast.Name) and func.id == "Limiter":
                        has_limiter_usage = True
                # Check for import from canonical module
                if isinstance(node, ast.ImportFrom):
                    if node.module == CANONICAL_MODULE:
                        for alias in node.names:
                            if alias.name == "limiter":
                                has_canonical_import = True
            if has_limiter_usage and not has_canonical_import:
                findings.append({
                    "file": path,
                    "issue": "Uses Limiter but does not import from canonical module",
                })
    return findings


def main() -> int:
    print("=== Duplicate Stateful Service Constructor Detection ===")
    print(f"Scanning: {BACKEND_DIR}\n")

    constructors = find_limiter_constructors(BACKEND_DIR)
    import_issues = check_canonical_imports(BACKEND_DIR)

    errors = 0

    if constructors:
        print(f"[FAIL] Found {len(constructors)} Limiter constructor calls (should be 0 - all should import from canonical module):")
        for c in constructors:
            print(f"  {c['file']}:{c['line']}:{c['col']}")
        errors += len(constructors)
    else:
        print("[PASS] No Limiter constructor calls found - all modules use canonical import")

    if import_issues:
        print(f"\n[FAIL] Found {len(import_issues)} module(s) using Limiter without canonical import:")
        for i in import_issues:
            print(f"  {i['file']}: {i['issue']}")
        errors += len(import_issues)
    else:
        print("\n[PASS] All modules using Limiter import from canonical module")

    if errors:
        print(f"\nRESULT: {errors} issue(s) found - duplicate limiter ownership detected")
        return 1

    print("\nRESULT: All checks passed - single canonical Limiter ownership verified")
    return 0


if __name__ == "__main__":
    sys.exit(main())
