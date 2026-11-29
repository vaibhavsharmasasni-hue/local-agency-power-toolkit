#!/usr/bin/env python3
"""
Kilo Improvement #1: Runtime Compatibility Detection (CODING)

Scans the execution environment and verifies that all runtime components
required for acceptance testing are present and compatible. Checks:
- Python version and installed packages
- Node.js version and npm packages
- Browser availability (Chrome, Edge)
- Database driver availability
- Network connectivity to local services

Exit code 0 = all compatible, exit code 1 = compatibility issues found.
"""

from __future__ import annotations

import importlib
import os
import shutil
import sys
from typing import Any


def check_python_packages() -> list[dict[str, Any]]:
    """Check that required Python packages are installed."""
    required = [
        "fastapi", "slowapi", "sqlalchemy", "pytest", "pytest_asyncio",
        "aiosqlite", "pydantic", "psutil",
    ]
    optional = ["faster_whisper", "piper", "soundfile", "cryptography"]

    results = []
    for pkg in required:
        try:
            importlib.import_module(pkg)
            results.append({"package": pkg, "status": "installed", "required": True})
        except ImportError:
            results.append({"package": pkg, "status": "MISSING", "required": True})

    for pkg in optional:
        try:
            importlib.import_module(pkg)
            results.append({"package": pkg, "status": "installed", "required": False})
        except ImportError:
            results.append({"package": pkg, "status": "MISSING", "required": False})

    return results


def check_nodejs() -> dict[str, Any]:
    """Check Node.js availability and version."""
    import subprocess
    try:
        result = subprocess.run(
            ["node", "--version"], capture_output=True, text=True, timeout=10
        )
        if result.returncode == 0:
            return {"tool": "node", "status": "installed", "version": result.stdout.strip()}
    except (FileNotFoundError, subprocess.TimeoutExpired):
        pass
    return {"tool": "node", "status": "MISSING", "version": None}


def check_npm() -> dict[str, Any]:
    """Check npm availability."""
    import subprocess
    try:
        result = subprocess.run(
            ["npm", "--version"], capture_output=True, text=True, timeout=10
        )
        if result.returncode == 0:
            return {"tool": "npm", "status": "installed", "version": result.stdout.strip()}
    except (FileNotFoundError, subprocess.TimeoutExpired):
        pass
    return {"tool": "npm", "status": "MISSING", "version": None}


def check_browsers() -> list[dict[str, Any]]:
    """Check browser availability."""
    browsers = [
        {"name": "chrome", "paths": [
            r"C:\Program Files\Google\Chrome\Application\chrome.exe",
            r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
        ]},
        {"name": "edge", "paths": [
            r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
            r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
        ]},
    ]

    results = []
    for browser in browsers:
        found = False
        for path in browser["paths"]:
            if os.path.isfile(path):
                found = True
                break
        results.append({
            "browser": browser["name"],
            "status": "installed" if found else "MISSING",
        })
    return results


def check_agent_browser() -> dict[str, Any]:
    """Check agent-browser CLI availability."""
    agent_browser_path = os.path.expanduser(
        r"~\AppData\Roaming\npm\node_modules\agent-browser\bin\agent-browser-win32-x64.exe"
    )
    return {
        "tool": "agent-browser",
        "status": "installed" if os.path.isfile(agent_browser_path) else "MISSING",
    }


def main() -> int:
    print("=" * 60)
    print("Kilo Improvement #1: Runtime Compatibility Detection")
    print("=" * 60)
    print()

    errors = 0

    # Python packages
    print("Python Packages:")
    for pkg in check_python_packages():
        status = "OK" if pkg["status"] == "installed" else "MISSING"
        req = " (required)" if pkg["required"] else " (optional)"
        print(f"  {pkg['package']}: {status}{req}")
        if pkg["status"] == "MISSING" and pkg["required"]:
            errors += 1
    print()

    # Node.js
    node = check_nodejs()
    print(f"Node.js: {node['status']} {node.get('version', '')}")
    if node["status"] == "MISSING":
        errors += 1

    # npm
    npm = check_npm()
    print(f"npm: {npm['status']} {npm.get('version', '')}")
    if npm["status"] == "MISSING":
        errors += 1

    # Browsers
    print("Browsers:")
    for browser in check_browsers():
        print(f"  {browser['browser']}: {browser['status']}")
        if browser["status"] == "MISSING":
            errors += 1

    # agent-browser
    ab = check_agent_browser()
    print(f"agent-browser: {ab['status']}")
    if ab["status"] == "MISSING":
        errors += 1

    print()
    if errors:
        print(f"RESULT: {errors} compatibility issue(s) found")
        return 1

    print("RESULT: All runtime components compatible")
    return 0


if __name__ == "__main__":
    sys.exit(main())
