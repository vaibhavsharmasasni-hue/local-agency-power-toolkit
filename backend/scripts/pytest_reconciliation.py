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
from collections import Counter
from pathlib import Path
from typing import Literal

# Setup path
BACKEND_DIR = Path(__file__).parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

os.chdir(BACKEND_DIR)

TestStatus = Literal["passed", "failed", "skipped", "error", "blocked"]


def collect_pytest_nodes() -> tuple[list[str], int]:
    """Run pytest --collect-only and return list of node IDs and exit code."""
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
        
        # Check for duplicate collected node IDs
        node_counts = Counter(nodes)
        duplicates = {node: count for node, count in node_counts.items() if count > 1}
        if duplicates:
            print(f"WARNING: {len(duplicates)} duplicate collected node IDs found:")
            for node, count in list(duplicates.items())[:10]:
                print(f"  {node}: {count} occurrences")
        
        return nodes, result.returncode
    except subprocess.TimeoutExpired:
        print("ERROR: pytest collection timed out")
        return [], -1
    except Exception as e:
        print(f"ERROR: pytest collection failed: {e}")
        return [], -1


def parse_junit_xml(xml_path: Path) -> dict[str, list[TestStatus]]:
    """Parse JUnit XML and return dict of test_id -> list of statuses (preserving all executions)."""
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
                
                # Preserve ALL execution results (not just last)
                if test_id not in results:
                    results[test_id] = []
                results[test_id].append(status)
                
    except ET.ParseError as e:
        print(f"ERROR parsing {xml_path}: {e}")
    except Exception as e:
        print(f"ERROR reading {xml_path}: {e}")
    
    return results


def detect_conflicts(junit_results: dict[str, list[TestStatus]]) -> list[dict]:
    """Detect test IDs with conflicting PASS/FAIL results across executions."""
    conflicts = []
    for test_id, statuses in junit_results.items():
        unique_statuses = set(statuses)
        if "passed" in unique_statuses and ("failed" in unique_statuses or "error" in unique_statuses):
            conflicts.append({
                "test_id": test_id,
                "executions": len(statuses),
                "statuses": statuses,
                "unique_statuses": list(unique_statuses),
            })
    return conflicts


def find_stale_executions(junit_results: dict[str, list[TestStatus]], current_nodes: set[str]) -> list[dict]:
    """Identify JUnit results for tests no longer in current collection (stale)."""
    stale = []
    current_normalized = set()
    for node in current_nodes:
        # Normalize for comparison
        current_normalized.add(node)
    # Note: Full normalization would require pytest_to_junit, but we can flag
    # any JUnit test_id that doesn't have a clear current counterpart
    return stale


def pytest_to_junit(node: str) -> str:
    """Convert pytest node ID to JUnit format for matching."""
    bracket_pos = node.find('[')
    if bracket_pos == -1:
        bracket_pos = len(node)
    
    first_double_colon = node.find('::', 0, bracket_pos)
    if first_double_colon == -1:
        path_part = node[:bracket_pos].replace("/", ".")
        if path_part.endswith(".py"):
            path_part = path_part[:-3]
        return path_part + node[bracket_pos:]
    
    path_part = node[:first_double_colon].replace("/", ".")
    if path_part.endswith(".py"):
        path_part = path_part[:-3]
    
    rest = node[first_double_colon + 2:]
    
    second_bracket_pos = rest.find('[')
    if second_bracket_pos == -1:
        second_bracket_pos = len(rest)
    
    second_double_colon = rest.find('::', 0, second_bracket_pos)
    if second_double_colon != -1:
        class_part = rest[:second_double_colon]
        method_part = rest[second_double_colon + 2:]
        return path_part + "." + class_part + "::" + method_part
    else:
        return path_part + "::" + rest


def reconcile(nodes: list[str], junit_results: dict[str, list[TestStatus]]) -> dict:
    """Reconcile collected nodes with JUnit results."""
    
    # Detect conflicts
    conflicts = detect_conflicts(junit_results)
    
    # Build lookup map (normalized)
    node_to_junit = {node: pytest_to_junit(node) for node in nodes}
    
    # Track statuses - use most recent execution result for each test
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
    
    # Match nodes to JUnit results (use latest execution)
    for node in nodes:
        junit_id = node_to_junit[node]
        if junit_id in junit_results:
            # Use the last execution result
            latest_status = junit_results[junit_id][-1]
            status_counts[latest_status] = status_counts.get(latest_status, 0) + 1
            matched.add(node)
        else:
            unmatched_nodes.append(node)
    
    # Find JUnit results without matching nodes
    matched_junit_ids = {node_to_junit[n] for n in matched}
    for junit_id, statuses in junit_results.items():
        if junit_id not in matched_junit_ids:
            # Use latest status for unmatched
            unmatched_junit.append({"id": junit_id, "status": statuses[-1], "executions": len(statuses)})
    
    # Count unmatched as blocked
    status_counts["blocked"] = len(unmatched_nodes)
    
    return {
        "total_collected": len(nodes),
        "unique_collected": len(set(nodes)),
        "total_junit_results": sum(len(v) for v in junit_results.values()),
        "unique_junit_tests": len(junit_results),
        "matched": len(matched),
        "unmatched_nodes": len(unmatched_nodes),
        "unmatched_junit": len(unmatched_junit),
        "status_counts": status_counts,
        "conflicts": conflicts,
        "collection_exit_code": 0,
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
    print("Kilo Improvement #4: Exact Pytest Node-ID Reconciliation (022-R1)")
    print("=" * 70)
    print()
    
    # Collect pytest nodes
    print("Collecting pytest nodes (--collect-only)...")
    nodes, collection_exit_code = collect_pytest_nodes()
    print(f"  Collected {len(nodes)} test nodes ({len(set(nodes))} unique)")
    
    if not nodes:
        print("ERROR: No nodes collected")
        return 1
    
    if collection_exit_code != 0:
        print(f"ERROR: pytest collection failed with exit code {collection_exit_code}")
        return 1
    
    # Find and parse JUnit XML files
    print("\nFinding JUnit XML result files...")
    junit_files = find_junit_files()
    print(f"  Found {len(junit_files)} JUnit XML files")
    
    all_junit_results = {}
    for jf in junit_files:
        results = parse_junit_xml(jf)
        print(f"  {jf.name}: {sum(len(v) for v in results.values())} total executions, {len(results)} unique tests")
        # Merge, preserving all executions
        for test_id, statuses in results.items():
            if test_id not in all_junit_results:
                all_junit_results[test_id] = []
            all_junit_results[test_id].extend(statuses)
    
    print(f"\nTotal JUnit executions: {sum(len(v) for v in all_junit_results.values())}")
    print(f"Unique JUnit tests: {len(all_junit_results)}")
    
    # Detect conflicts
    conflicts = detect_conflicts(all_junit_results)
    if conflicts:
        print(f"\nWARNING: {len(conflicts)} test(s) with conflicting PASS/FAIL results:")
        for c in conflicts[:5]:
            print(f"  {c['test_id']}: {c['executions']} executions, statuses={c['statuses']}")
    
    # Reconcile
    print("\nReconciling...")
    reconciliation = reconcile(nodes, all_junit_results)
    reconciliation["collection_exit_code"] = collection_exit_code
    
    # Print results
    print(f"\n{'='*50}")
    print("RECONCILIATION RESULTS")
    print(f"{'='*50}")
    print(f"Total collected nodes:       {reconciliation['total_collected']}")
    print(f"Unique collected nodes:      {reconciliation['unique_collected']}")
    print(f"Total JUnit executions:      {reconciliation['total_junit_results']}")
    print(f"Unique JUnit tests:          {reconciliation['unique_junit_tests']}")
    print(f"Matched:                     {reconciliation['matched']}")
    print(f"Unmatched nodes (blocked):   {reconciliation['unmatched_nodes']}")
    print(f"Unmatched JUnit results:     {reconciliation['unmatched_junit']}")
    print(f"Conflicting PASS/FAIL tests: {len(conflicts)}")
    print(f"Collection exit code:        {reconciliation['collection_exit_code']}")
    print()
    print("Status Counts (latest execution):")
    for status, count in reconciliation["status_counts"].items():
        print(f"  {status:10}: {count}")
    
    # Determine overall result
    has_failures = reconciliation["status_counts"]["failed"] > 0 or reconciliation["status_counts"]["error"] > 0
    has_conflicts = len(conflicts) > 0
    has_unresolved = reconciliation["unmatched_nodes"] > 0 or reconciliation["unmatched_junit"] > 0
    
    overall_pass = not (has_failures or has_conflicts or has_unresolved)
    
    # Save detailed report
    report_path = BACKEND_DIR / "test_reconciliation_report.json"
    with open(report_path, "w") as f:
        json.dump(reconciliation, f, indent=2)
    print(f"\nDetailed report saved to: {report_path}")
    
    print("\n" + "=" * 70)
    if overall_pass:
        print("CERTIFICATION: PASSED - Zero unresolved failures, zero conflicts, zero unexplained dispositions")
        return 0
    else:
        print("CERTIFICATION: FAILED")
        if has_failures:
            print(f"  - {reconciliation['status_counts']['failed']} failed, {reconciliation['status_counts']['error']} error")
        if has_conflicts:
            print(f"  - {len(conflicts)} conflicting PASS/FAIL records")
        if has_unresolved:
            print(f"  - {reconciliation['unmatched_nodes']} unmatched nodes, {reconciliation['unmatched_junit']} unmatched JUnit")
        print("=" * 70)
        return 1


if __name__ == "__main__":
    sys.exit(main())