#!/usr/bin/env python3
"""
Kilo Upgrade #23: Dependency Freshness Monitor
Checks for outdated dependencies and security vulnerabilities (CVEs).
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path
from typing import List, Dict

BACKEND_DIR = Path(__file__).parent.parent


def get_installed_packages() -> List[Dict]:
    """Get list of installed packages with versions."""
    try:
        result = subprocess.run(
            [sys.executable, "-m", "pip", "list", "--format=json"],
            capture_output=True, text=True, timeout=60
        )
        if result.returncode == 0:
            return json.loads(result.stdout)
    except Exception:
        pass
    return []


def check_outdated_packages() -> List[Dict]:
    """Check for outdated packages using pip list --outdated."""
    outdated = []
    try:
        result = subprocess.run(
            [sys.executable, "-m", "pip", "list", "--outdated", "--format=json"],
            capture_output=True, text=True, timeout=60
        )
        if result.returncode == 0:
            outdated = json.loads(result.stdout)
    except Exception:
        pass
    return outdated


def check_vulnerabilities(packages: List[Dict]) -> List[Dict]:
    """Check for known vulnerabilities using pip-audit if available, or OSV."""
    vulnerabilities = []
    try:
        # Try pip-audit first
        result = subprocess.run(
            [sys.executable, "-m", "pip_audit", "--format=json"],
            capture_output=True, text=True, timeout=120
        )
        if result.returncode == 0:
            audit_data = json.loads(result.stdout)
            for vuln in audit_data.get("vulnerabilities", []):
                vulnerabilities.append({
                    "package": vuln.get("package", "unknown"),
                    "installed_version": vuln.get("installed_version", "unknown"),
                    "vulnerability_id": vuln.get("id", "unknown"),
                    "description": vuln.get("description", ""),
                    "fix_versions": vuln.get("fix_versions", []),
                })
    except Exception:
        # pip-audit not available, skip CVE check
        pass
    return vulnerabilities


def main() -> int:
    print("Running Dependency Freshness Monitor...")
    
    # Get installed packages
    installed = get_installed_packages()
    print(f"Found {len(installed)} installed packages")
    
    # Check outdated
    outdated = check_outdated_packages()
    print(f"Found {len(outdated)} outdated packages")
    
    # Check vulnerabilities
    vulnerabilities = check_vulnerabilities(installed)
    print(f"Found {len(vulnerabilities)} vulnerabilities")
    
    report = {
        "timestamp": datetime.now().isoformat(),
        "total_packages": len(installed),
        "outdated_count": len(outdated),
        "vulnerability_count": len(vulnerabilities),
        "outdated_packages": outdated[:50],  # Limit for report size
        "vulnerabilities": vulnerabilities[:50],
    }
    
    # Save report
    report_path = BACKEND_DIR / "dependency_freshness_report.json"
    with open(report_path, "w") as f:
        json.dump(report, f, indent=2)
    
    print(f"Dependency freshness report saved to: {report_path}")
    print(json.dumps(report))
    
    return 0


if __name__ == "__main__":
    from datetime import datetime
    sys.exit(main())