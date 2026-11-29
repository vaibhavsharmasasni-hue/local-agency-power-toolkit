#!/usr/bin/env python3
"""
Kilo Improvement #3: Dependency-Blocked Gate Detection (SELF-VERIFICATION)

Scans all collected test files and identifies which tests are blocked by
missing optional dependencies. Generates a consolidated authorization
request with exact package names, versions, purpose, storage impact,
and installation commands.

Exit code 0 = no blocked tests, exit code 1 = blocked tests found.
"""

from __future__ import annotations

import ast
import importlib
import os
import subprocess
import sys
from pathlib import Path
from typing import Any

BACKEND_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TESTS_DIR = os.path.join(BACKEND_DIR, "tests")

# Optional dependencies commonly missing in test environments
OPTIONAL_DEPS = {
    "faster_whisper": {
        "version": "0.4.2",
        "purpose": "Speech-to-Text transcription for voice tests",
        "storage_mb": 200,
        "mandatory": False,
        "install_cmd": "pip install faster-whisper==0.4.2",
    },
    "piper": {
        "version": "0.1.0",
        "purpose": "Text-to-Speech synthesis for voice tests",
        "storage_mb": 150,
        "mandatory": False,
        "install_cmd": "pip install piper-tts==0.1.0",
    },
    "soundfile": {
        "version": "0.12.1",
        "purpose": "Audio file I/O for voice performance tests",
        "storage_mb": 10,
        "mandatory": False,
        "install_cmd": "pip install soundfile==0.12.1",
    },
    "cryptography": {
        "version": "42.0.0",
        "purpose": "TLS encryption for security tests",
        "storage_mb": 5,
        "mandatory": False,
        "install_cmd": "pip install cryptography==42.0.0",
    },
    "psutil": {
        "version": "5.9.0",
        "purpose": "System monitoring for performance benchmarks",
        "storage_mb": 2,
        "mandatory": False,
        "install_cmd": "pip install psutil==5.9.0",
    },
}


def find_missing_imports(test_file: str) -> list[dict[str, Any]]:
    """Find missing optional imports in a test file."""
    try:
        with open(test_file, "r", encoding="utf-8", errors="replace") as f:
            source = f.read()
    except (OSError, UnicodeDecodeError):
        return []

    try:
        tree = ast.parse(source, filename=test_file)
    except SyntaxError:
        return []

    missing = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                pkg = alias.name.split(".")[0]
                if pkg in OPTIONAL_DEPS:
                    try:
                        importlib.import_module(pkg)
                    except ImportError:
                        missing.append({
                            "package": pkg,
                            **OPTIONAL_DEPS[pkg],
                        })
        elif isinstance(node, ast.ImportFrom):
            if node.module:
                pkg = node.module.split(".")[0]
                if pkg in OPTIONAL_DEPS:
                    try:
                        importlib.import_module(pkg)
                    except ImportError:
                        missing.append({
                            "package": pkg,
                            **OPTIONAL_DEPS[pkg],
                        })

    # Deduplicate by package name
    seen = set()
    unique = []
    for m in missing:
        if m["package"] not in seen:
            seen.add(m["package"])
            unique.append(m)

    return unique


def main() -> int:
    print("=" * 60)
    print("Kilo Improvement #3: Dependency-Blocked Gate Detection")
    print("=" * 60)
    print()

    all_missing: dict[str, dict[str, Any]] = {}
    blocked_files: list[str] = []

    for fname in sorted(os.listdir(TESTS_DIR)):
        if not fname.startswith("test_") or not fname.endswith(".py"):
            continue
        fpath = os.path.join(TESTS_DIR, fname)
        missing = find_missing_imports(fpath)
        if missing:
            blocked_files.append(fname)
            for m in missing:
                pkg = m["package"]
                if pkg not in all_missing:
                    all_missing[pkg] = m
                    all_missing[pkg]["files"] = []
                all_missing[pkg]["files"].append(fname)

    if not blocked_files:
        print("RESULT: No dependency-blocked test files found")
        return 0

    print(f"Blocked test files: {len(blocked_files)}")
    for f in sorted(blocked_files):
        print(f"  {f}")

    print()
    print("Consolidated Authorization Request:")
    print("=" * 60)
    for pkg, info in sorted(all_missing.items()):
        print(f"Package: {pkg}")
        print(f"  Version: {info['version']}")
        print(f"  Purpose: {info['purpose']}")
        print(f"  Storage: {info['storage_mb']} MB")
        print(f"  Mandatory: {info['mandatory']}")
        print(f"  Install: {info['install_cmd']}")
        print(f"  Blocked files: {', '.join(info['files'])}")
        print()

    total_storage = sum(m["storage_mb"] for m in all_missing.values())
    print(f"Total storage required: {total_storage} MB")
    print(f"Total packages: {len(all_missing)}")
    print(f"Total blocked files: {len(blocked_files)}")

    return 1


if __name__ == "__main__":
    sys.exit(main())
