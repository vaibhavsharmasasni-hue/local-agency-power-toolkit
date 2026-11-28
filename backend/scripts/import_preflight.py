#!/usr/bin/env python3
"""
Kilo Improvement #1: Automated Dependency and Import Preflight (CODING)

Scans all Python files in the backend for import statements and verifies
that each imported module is available. Detects missing dependencies before
they cause test collection failures or runtime errors.

Usage:
    python scripts/import_preflight.py
"""

from __future__ import annotations

import ast
import importlib
import os
import sys
from typing import Optional

BACKEND_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# Standard library modules that don't need installation
STDLIB_MODULES = {
    "abc", "argparse", "array", "ast", "asyncio", "base64", "binascii",
    "bisect", "builtins", "cmath", "collections", "contextlib", "copy",
    "csv", "ctypes", "datetime", "decimal", "difflib", "enum", "errno",
    "fcntl", "fractions", "functools", "glob", "gzip", "hashlib", "heapq",
    "hmac", "html", "http", "imaplib", "importlib", "inspect", "io", "ipaddress",
    "itertools", "json", "keyword", "linecache", "locale", "logging", "math",
    "mimetypes", "os", "pathlib", "pickle", "platform", "posix", "pprint",
    "profile", "pstats", "random", "re", "select", "selectors", "shelve",
    "shutil", "signal", "site", "smtpd", "smtplib", "socket", "socketserver",
    "sqlite3", "sre_compile", "sre_parse", "ssl", "stat", "statistics", "string",
    "struct", "subprocess", "sunau", "symtable", "sys", "sysconfig", "tempora",
    "termios", "test", "textwrap", "threading", "time", "timeit", "tkinter",
    "token", "tokenize", "trace", "traceback", "types", "typing", "unicodedata",
    "unittest", "urllib", "uu", "uuid", "venv", "warnings", "wave", "weakref",
    "webbrowser", "xml", "xmlrpc", "zipapp", "zipfile", "zipimport", "zlib",
    "zoneinfo",
}

# Backend internal packages (self-referential imports)
BACKEND_PACKAGES = {"app"}


def find_imports(root: str) -> list[tuple[str, int, str]]:
    """Find all import statements in Python files."""
    imports = []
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
                if isinstance(node, ast.Import):
                    for alias in node.names:
                        imports.append((path, node.lineno, alias.name))
                elif isinstance(node, ast.ImportFrom):
                    if node.module:
                        imports.append((path, node.lineno, node.module))
    return imports


def check_import_availability(module_name: str) -> tuple[bool, Optional[str]]:
    """Check if a module can be imported. Returns (available, error_message)."""
    # Skip stdlib
    top_level = module_name.split(".")[0]
    if top_level in STDLIB_MODULES:
        return True, None
    # Skip backend internal packages
    if top_level in BACKEND_PACKAGES:
        return True, None
    # Try to import
    try:
        importlib.import_module(module_name)
        return True, None
    except ImportError as e:
        return False, str(e)


def main() -> int:
    print("=== Kilo Improvement #1: Import Preflight ===\n")

    all_imports = find_imports(BACKEND_DIR)
    errors = 0
    checked = 0

    # Deduplicate by module name
    modules_to_check = set()
    for path, line, mod in all_imports:
        modules_to_check.add(mod)

    for mod in sorted(modules_to_check):
        available, error = check_import_availability(mod)
        checked += 1
        if not available:
            print(f"[FAIL] Missing module: {mod} ({error})")
            errors += 1

    print(f"\nChecked {checked} unique modules across {len(all_imports)} import statements")
    if errors:
        print(f"RESULT: {errors} missing module(s) detected")
        return 1

    print("RESULT: All imports resolvable")
    return 0


if __name__ == "__main__":
    sys.exit(main())
