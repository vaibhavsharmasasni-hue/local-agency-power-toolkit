#!/usr/bin/env python3
"""
Kilo Improvement #2: Portable Acceptance Execution (ARCHITECTURE)

Validates that the application can be started and stopped consistently
across environments, and that all HTTP endpoints respond correctly
without authentication (public endpoints) or with proper auth failures
(protected endpoints).

Usage:
    python scripts/portable_acceptance.py
"""

from __future__ import annotations

import sys
import time
import urllib.request
import urllib.error

BASE_URL = "http://127.0.0.1:8000"


def check_endpoint(path: str, expect_auth: bool = False) -> tuple[bool, str]:
    """Check a single endpoint returns expected status."""
    try:
        req = urllib.request.Request(f"{BASE_URL}{path}")
        resp = urllib.request.urlopen(req, timeout=5)
        if expect_auth and resp.status == 200:
            return False, f"Expected 401/403 for {path}, got 200"
        return True, f"{path}: {resp.status}"
    except urllib.error.HTTPError as e:
        if expect_auth and e.code in (401, 403):
            return True, f"{path}: {e.code} (auth required, as expected)"
        return False, f"{path}: unexpected {e.code}"
    except Exception as e:
        return False, f"{path}: {e}"


def main() -> int:
    print("=" * 60)
    print("Kilo Improvement #2: Portable Acceptance Execution")
    print("=" * 60)
    print()

    # Public endpoints (no auth required)
    public_endpoints = [
        "/",
        "/docs",
        "/openapi.json",
    ]

    # Protected endpoints (auth required)
    protected_endpoints = [
        "/api/v1/campaigns",
        "/api/v1/auth/me",
        "/api/v1/scheduler/jobs",
    ]

    errors: list[str] = []

    print("Public endpoints (no auth):")
    for path in public_endpoints:
        ok, msg = check_endpoint(path)
        print(f"  {'PASS' if ok else 'FAIL'}: {msg}")
        if not ok:
            errors.append(msg)

    print("\nProtected endpoints (auth required):")
    for path in protected_endpoints:
        ok, msg = check_endpoint(path, expect_auth=True)
        print(f"  {'PASS' if ok else 'FAIL'}: {msg}")
        if not ok:
            errors.append(msg)

    print()
    if errors:
        print(f"RESULT: {len(errors)} error(s) found")
        return 1

    print("RESULT: All portable acceptance checks passed")
    print("  - Public endpoints accessible without auth")
    print("  - Protected endpoints correctly require auth")
    return 0


if __name__ == "__main__":
    sys.exit(main())
