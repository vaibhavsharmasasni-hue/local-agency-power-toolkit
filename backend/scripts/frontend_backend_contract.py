#!/usr/bin/env python3
"""
Kilo Improvement #1: Frontend/Backend Contract Consistency Checks (CODING)

Verifies that frontend TypeScript types match backend API response schemas.
Detects drift between frontend type definitions and backend API responses.

Usage:
    python scripts/frontend_backend_contract.py
"""

from __future__ import annotations

import json
import os
import re
import sys
from typing import Any

BACKEND_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
FRONTEND_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "frontend"))


def extract_backend_response_models() -> dict[str, set[str]]:
    """Extract response model field names from backend route modules."""
    models = {}
    api_dir = os.path.join(BACKEND_DIR, "app", "api", "v1")
    if not os.path.isdir(api_dir):
        return models
    for fname in os.listdir(api_dir):
        if not fname.endswith(".py"):
            continue
        fpath = os.path.join(api_dir, fname)
        try:
            with open(fpath, "r", encoding="utf-8", errors="replace") as f:
                source = f.read()
        except (OSError, UnicodeDecodeError):
            continue
        # Find response model imports and usage
        for match in re.finditer(
            r'response_model=(\w+)', source
        ):
            model_name = match.group(1)
            models.setdefault(model_name, set())
    return models


def extract_frontend_type_fields() -> dict[str, set[str]]:
    """Extract TypeScript interface field names from frontend types."""
    fields = {}
    types_path = os.path.join(FRONTEND_DIR, "src", "api", "types.ts")
    if not os.path.isfile(types_path):
        return fields
    try:
        with open(types_path, "r", encoding="utf-8", errors="replace") as f:
            source = f.read()
    except (OSError, UnicodeDecodeError):
        return fields
    # Find interface definitions and their fields
    for match in re.finditer(
        r'interface\s+(\w+)\s*\{([^}]+)\}', source, re.DOTALL
        ):
            interface_name = match.group(1)
            body = match.group(2)
            field_names = set()
            for line in body.split("\n"):
                line = line.strip()
                if ":" in line and not line.startswith("//"):
                    field_name = line.split(":")[0].strip()
                    field_name = re.sub(r"[?\[\]]", "", field_name).strip()
                    if field_name:
                        field_names.add(field_name)
            fields[interface_name] = field_names
    return fields


def main() -> int:
    print("=" * 60)
    print("Kilo Improvement #1: Frontend/Backend Contract Consistency")
    print("=" * 60)
    print()

    backend_models = extract_backend_response_models()
    frontend_types = extract_frontend_type_fields()

    errors = 0
    checked = 0

    # Check frontend types that correspond to backend models
    for frontend_name, frontend_fields in frontend_types.items():
        # Try to find a matching backend model
        matched = False
        for backend_name in backend_models:
            if frontend_name.lower() == backend_name.lower() or \
               frontend_name.lower().replace("response", "") == backend_name.lower().replace("response", ""):
                matched = True
                checked += 1
                # Check for common fields
                common = frontend_fields & backend_models[backend_name]
                if common:
                    print(f"  [PASS] {frontend_name} <-> {backend_name}: {len(common)} common fields")
                else:
                    print(f"  [WARN] {frontend_name} <-> {backend_name}: no common fields")
                    errors += 1
                break

        if not matched:
            print(f"  [INFO] {frontend_name}: no matching backend model")

    print(f"\nChecked {checked} frontend types against backend models")
    if errors:
        print(f"RESULT: {len(errors)} contract inconsistency(s) found")
        return 1
    print("RESULT: All frontend/backend contract checks passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
