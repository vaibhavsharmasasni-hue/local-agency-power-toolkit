#!/usr/bin/env python3
"""
Kilo Improvement #4 (021-R18): Exact Incremental Pytest Node-ID Reconciliation

Compares pytest --collect-only node IDs with JUnit XML test results
to produce exact unique passing/failing/skipped/blocked counts.

This replaces approximate test counts with precise reconciliation.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Literal

# Setup path
BACKEND_DIR = Path(__file__).parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

os.chdir(BACKEND_DIR)

TestStatus = Literal["passed", "failed", "skipped", "error", "blocked"]


def collect_pytest_nodes() -> list[str]:
    """Run pytest --collect-only and return list of node IDs."""
    try:
        result = subprocess.run(
            [sys.executable, "-m", "pytest", "--collect-only", "-q"],
            capture_output=True,
            text=True,
            timeout=300,
            cwd=BACKEND_DIR,
        )
        
        nodes = []
        for line in result.stdout.splitlines():
            line = line.strip()
            # pytest --collect-only -q outputs: <nodeid>
            if line and not line.startswith("=") and not line.startswith("_"):
                # Filter out non-test lines
                if "::" in line or line.endswith(".py"):
                    nodes.append(line)
        
        return nodes
    except subprocess.TimeoutExpired:
        print("ERROR: pytest collection timed out")
        return []
    except Exception as e:
        print(f"ERROR: pytest collection failed: {e}")
        return []


def parse_junit_xml(xml_path: Path) -> dict[str, TestStatus]:
    """Parse JUnit XML and return dict of test_id -> status."""
    results = {}
    
    try:
        tree = ET.parse(xml_path)
        root = tree.getroot()
        
        # Handle both testsuite and testsuites root
        testsuites = root.findall(".//testsuite") if root.tag == "testsuites" else [root]
        
        for testsuite in testsuites:
            for testcase in testsuite.findall("testcase"):
                # Build test identifier
                classname = testcase.get("classname", "")
                name = testcase.get("name", "")
                test_id = f"{classname}::{name}" if classname else name
                
                # Determine status
                if testcase.find("failure") is not None:
                    status = "failed"
                elif testcase.find("error") is not None:
                    status = "error"
                elif testcase.find("skipped") is not None:
                    status = "skipped"
                else:
                    status = "passed"
                
                results[test_id] = status
                
    except ET.ParseError as e:
        print(f"ERROR parsing {xml_path}: {e}")
    except Exception as e:
        print(f"ERROR reading {xml_path}: {e}")
    
    return results


def reconcile(nodes: list[str], junit_results: dict[str, TestStatus]) -> dict:
    """Reconcile collected nodes with JUnit results."""
    
    # Convert pytest node IDs to JUnit format for matching
    # pytest: tests/test_telephony_provider.py::TestMockTelephonyProvider::test_initialize_call
    # JUnit:  tests.test_telephony_provider.TestMockTelephonyProvider::test_initialize_call
    def pytest_to_junit(node: str) -> str:
        # Replace / with .
        node = node.replace("/", ".")
        # Remove .py extension (before :: parts)
        if ".py::" in node:
            node = node.replace(".py::", "::")
        elif node.endswith(".py"):
            node = node[:-3]
        # Replace first :: with . (module::Class -> module.Class)
        if "::" in node:
            parts = node.split("::", 1)
            node = parts[0] + "." + parts[1]
        return node
    
    # Build lookup map
    node_to_junit = {node: pytest_to_junit(node) for node in nodes}
    
    # Track statuses
    status_counts = {
        "passed": 0,
        "failed": 0,
        "skipped": 0,
        "error": 0,
        "blocked": 0,
    }
    
    matched = set()
    unmatched_nodes = []
    unmatched_junit = []
    
    # Match nodes to JUnit results
    for node in nodes:
        junit_id = node_to_junit[node]
        if junit_id in junit_results:
            status = junit_results[junit_id]
            status_counts[status] = status_counts.get(status, 0) + 1
            matched.add(node)
        else:
            unmatched_nodes.append(node)
    
    # Find JUnit results without matching nodes
    for junit_id, status in junit_results.items():
        if junit_id not in [node_to_junit[n] for n in matched]:
            unmatched_junit.append({"id": junit_id, "status": status})
    
    # Count unmatched as blocked
    status_counts["blocked"] = len(unmatched_nodes)
    
    return {
        "total_collected": len(nodes),
        "total_junit_results": len(junit_results),
        "matched": len(matched),
        "unmatched_nodes": len(unmatched_nodes),
        "unmatched_junit": len(unmatched_junit),
        "status_counts": status_counts,
        "details": {
            "unmatched_nodes_sample": unmatched_nodes[:20],
            "unmatched_junit_sample": unmatched_junit[:20],
        },
    }


def find_junit_files() -> list[Path]:
    """Find all JUnit XML files from test runs."""
    junit_files = []
    
    # Check common locations
    patterns = [
        "pytest_*.xml",
        "test-results/*.xml",
        "backend/tests/pytest_*.xml",
        "tests/pytest_*.xml",
        "*.xml",
    ]
    
    for pattern in patterns:
        for f in BACKEND_DIR.rglob(pattern):
            if f.is_file() and f.suffix == ".xml":
                junit_files.append(f)
    
    # Deduplicate
    return list(set(junit_files))


def main() -> int:
    print("=" * 70)
    print("Kilo Improvement #4: Exact Pytest Node-ID Reconciliation")
    print("=" * 70)
    print()
    
    # Collect pytest nodes
    print("Collecting pytest nodes (--collect-only)...")
    nodes = collect_pytest_nodes()
    print(f"  Collected {len(nodes)} test nodes")
    
    if not nodes:
        print("ERROR: No nodes collected")
        return 1
    
    # Find and parse JUnit XML files
    print("\nFinding JUnit XML result files...")
    junit_files = find_junit_files()
    print(f"  Found {len(junit_files)} JUnit XML files")
    
    all_junit_results = {}
    for jf in junit_files:
        results = parse_junit_xml(jf)
        print(f"  {jf.name}: {len(results)} test results")
        all_junit_results.update(results)
    
    print(f"\nTotal JUnit results: {len(all_junit_results)}")
    
    # Reconcile
    print("\nReconciling...")
    reconciliation = reconcile(nodes, all_junit_results)
    
    # Print results
    print(f"\n{'='*50}")
    print("RECONCILIATION RESULTS")
    print(f"{'='*50}")
    print(f"Total collected nodes:     {reconciliation['total_collected']}")
    print(f"Total JUnit results:       {reconciliation['total_junit_results']}")
    print(f"Matched:                   {reconciliation['matched']}")
    print(f"Unmatched nodes (blocked): {reconciliation['unmatched_nodes']}")
    print(f"Unmatched JUnit results:   {reconciliation['unmatched_junit']}")
    print()
    print("Status Counts:")
    for status, count in reconciliation["status_counts"].items():
        print(f"  {status:10}: {count}")
    
    # Save detailed report
    report_path = BACKEND_DIR / "test_reconciliation_report.json"
    with open(report_path, "w") as f:
        json.dump(reconciliation, f, indent=2)
    print(f"\nDetailed report saved to: {report_path}")
    
    print("\n" + "=" * 70)
    print("Kilo Improvement #4 COMPLETE")
    print("=" * 70)
    return 0


if __name__ == "__main__":
    sys.exit(main())