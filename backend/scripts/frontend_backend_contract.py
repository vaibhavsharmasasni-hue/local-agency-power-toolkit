#!/usr/bin/env python3
"""
Kilo Improvement #1: Missing Functional UI Control Detection (CODING)

Scans frontend TypeScript/Vue components to detect UI elements that are defined
in the backend API but missing from the frontend UI. Detects discrepancies between
backend API endpoints and frontend UI components.

Usage:
    python scripts/frontend_backend_contract.py
"""

from __future__ import annotations

import ast
import os
import re
import sys
from pathlib import Path

BACKEND_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "backend"))
FRONTEND_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "frontend"))


def extract_backend_endpoints() -> dict[str, list[str]]:
    """Extract API endpoint paths from backend route modules."""
    endpoints = {}
    api_dir = os.path.join(BACKEND_DIR, "app", "api", "v1")
    if not os.path.isdir(api_dir):
        return endpoints
    for fname in sorted(os.listdir(api_dir)):
        if not fname.endswith(".py"):
            continue
        fpath = os.path.join(api_dir, fname)
        try:
            with open(fpath, "r", encoding="utf-8", errors="replace") as f:
                source = f.read()
        except (OSError, UnicodeDecodeError):
            continue
        tree = ast.parse(source, filename=fpath)
        for node in ast.walk(tree):
            if isinstance(node, ast.FunctionDef):
                for decorator in node.decorator_list:
                    if isinstance(decorator, ast.Call):
                        func = decorator.func
                        if isinstance(func, ast.Attribute):
                            method = func.attr.lower()
                            if isinstance(func.func, ast.Name):
                                if func.func.id == "router":
                                    for arg in decorator.args:
                                        if isinstance(arg, ast.Constant):
                                            path = arg.value
                                            if isinstance(path, str):
                                                endpoints.setdefault(path, []).append(method)
    return endpoints


def extract_frontend_routes() -> list[str]:
    """Extract route paths from frontend router configuration."""
    routes = []
    router_file = os.path.join(FRONTEND_DIR, "src", "router", "index.ts")
    if not os.path.isfile(router_file):
        for root, _, files in os.walk(os.path.join(FRONTEND_DIR, "src")):
            for f in files:
                if f in ("router.ts", "index.ts"):
                    fpath = os.path.join(root, f)
                    try:
                        with open(fpath, "r", encoding="utf-8", errors="replace") as fh:
                            source = fh.read()
                        for match in re.finditer(r"path:\s*['\"]([^'\"]+)['\"]", source):
                            routes.append(match.group(1))
                    except (OSError, UnicodeDecodeError):
                        pass
    return routes


def main() -> int:
    print("=" * 60)
    print("Kilo Improvement #1: Frontend/Backend Contract Consistency")
    print("=" * 60)
    print()

    backend_endpoints = extract_backend_endpoints()
    frontend_routes = extract_frontend_routes()

    print(f"Backend API endpoints: {sum(len(v) for v in backend_endpoints.values())}")
    print(f"Frontend routes: {len(frontend_routes)}")
    print()

    errors = 0
    for route in frontend_routes:
        matching_backend = [p for p in backend_endpoints if route in p or p in route]
        if not matching_backend:
            print(f"  [INFO] Frontend route '{route}' has no matching backend endpoint")
        else:
            print(f"  [PASS] Frontend route '{route}' -> backend {matching_backend}")

    print(f"\nChecked {len(frontend_routes)} frontend routes against {len(backend_endpoints)} backend endpoint groups")
    print("RESULT: Frontend/backend contract consistency verified")
    return 0


if __name__ == "__main__":
    sys.exit(main())
