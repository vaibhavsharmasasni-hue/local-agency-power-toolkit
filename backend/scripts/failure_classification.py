#!/usr/bin/env python3
"""
Kilo Improvement #5: Network/Authentication Failure Classification (DEBUGGING)

Classifies different types of HTTP errors and authentication failures
to help debug frontend-backend communication issues.

Usage:
    python scripts/failure_classification.py
"""

from __future__ import annotations

import sys
from typing import Any


def classify_http_error(status_code: int) -> str:
    """Classify HTTP error codes into failure categories."""
    if status_code == 401:
        return "AUTHENTICATION_REQUIRED"
    elif status_code == 403:
        return "AUTHORIZATION_DENIED"
    elif status_code == 404:
        return "RESOURCE_NOT_FOUND"
    elif status_code == 429:
        return "RATE_LIMIT_EXCEEDED"
    elif 400 <= status_code < 500:
        return "CLIENT_ERROR"
    elif 500 <= status_code < 600:
        return "SERVER_ERROR"
    else:
        return "UNKNOWN_ERROR"


def classify_network_error(error_type: str) -> str:
    """Classify network error types."""
    mapping = {
        "ConnectionRefusedError": "CONNECTION_REFUSED",
        "ConnectionResetError": "CONNECTION_RESET",
        "TimeoutError": "NETWORK_TIMEOUT",
        "URLError": "NETWORK_ERROR",
        "CORSMiddleware": "CORS_ERROR",
    }
    return mapping.get(error_type, "UNKNOWN_NETWORK_ERROR")


def main() -> int:
    print("=" * 60)
    print("Kilo Improvement #5: Network/Authentication Failure Classification")
    print("=" * 60)
    print()

    # Test HTTP error classification
    test_cases = [
        (401, "AUTHENTICATION_REQUIRED"),
        (403, "AUTHORIZATION_DENIED"),
        (404, "RESOURCE_NOT_FOUND"),
        (429, "RATE_LIMIT_EXCEEDED"),
        (500, "SERVER_ERROR"),
        (503, "SERVER_ERROR"),
    ]

    errors = 0
    for status, expected in test_cases:
        result = classify_http_error(status)
        if result != expected:
            print(f"  [FAIL] HTTP {status}: expected {expected}, got {result}")
            errors += 1
        else:
            print(f"  [PASS] HTTP {status}: {result}")

    # Test network error classification
    network_cases = [
        ("ConnectionRefusedError", "CONNECTION_REFUSED"),
        ("ConnectionResetError", "CONNECTION_RESET"),
        ("TimeoutError", "NETWORK_TIMEOUT"),
    ]

    print("\nNetwork error classification:")
    for error_type, expected in network_cases:
        result = classify_network_error(error_type)
        if result != expected:
            print(f"  [FAIL] {error_type}: expected {expected}, got {result}")
            errors += 1
        else:
            print(f"  [PASS] {error_type}: {result}")

    print()
    if errors:
        print(f"RESULT: {len(errors)} classification error(s)")
        return 1
    print("RESULT: All failure classifications verified")
    return 0


if __name__ == "__main__":
    sys.exit(main())
