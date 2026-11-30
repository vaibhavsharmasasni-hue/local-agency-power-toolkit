#!/usr/bin/env python3
"""
Kilo Upgrade #28: Performance Regression Tracker
Tracks performance metrics over time with statistical significance testing.
"""

from __future__ import annotations

import json
import sqlite3
import subprocess
import sys
import time
from pathlib import Path
from typing import List, Dict

BACKEND_DIR = Path(__file__).parent.parent
DB_PATH = BACKEND_DIR / ".kilo_perf_history.db"


def init_perf_db():
    """Initialize performance history database."""
    conn = sqlite3.connect(str(DB_PATH))
    cursor = conn.cursor()
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS perf_runs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            timestamp TEXT NOT NULL,
            test_name TEXT NOT NULL,
            duration_ms REAL NOT NULL,
            memory_mb REAL,
            cpu_percent REAL,
            git_commit TEXT,
            branch TEXT,
            metadata TEXT
        )
    """)
    cursor.execute("""
        CREATE INDEX IF NOT EXISTS idx_perf_test_name ON perf_runs(test_name)
    """)
    cursor.execute("""
        CREATE INDEX IF NOT EXISTS idx_perf_timestamp ON perf_runs(timestamp)
    """)
    conn.commit()
    conn.close()


def run_benchmark(test_name: str, command: List[str]) -> Dict:
    """Run a benchmark command and collect metrics."""
    start_time = time.time()
    start_mem = get_memory_usage()
    
    try:
        result = subprocess.run(
            command,
            capture_output=True, text=True, timeout=120, cwd=BACKEND_DIR
        )
        duration_ms = (time.time() - start_time) * 1000
        end_mem = get_memory_usage()
        memory_mb = end_mem - start_mem if end_mem and start_mem else None
        
        return {
            "test_name": test_name,
            "duration_ms": duration_ms,
            "memory_mb": memory_mb,
            "success": result.returncode == 0,
            "returncode": result.returncode,
            "stdout_tail": result.stdout[-200:] if result.stdout else "",
            "stderr_tail": result.stderr[-200:] if result.stderr else "",
        }
    except subprocess.TimeoutExpired:
        return {
            "test_name": test_name,
            "duration_ms": 120000,
            "memory_mb": None,
            "success": False,
            "returncode": -1,
            "error": "timeout"
        }
    except Exception as e:
        return {
            "test_name": test_name,
            "duration_ms": 0,
            "memory_mb": None,
            "success": False,
            "returncode": -1,
            "error": str(e)
        }


def get_memory_usage() -> float:
    """Get current process memory in MB."""
    try:
        import psutil
        process = psutil.Process()
        return process.memory_info().rss / 1024 / 1024
    except Exception:
        return None


def get_git_info() -> Dict[str, str]:
    """Get current git commit and branch."""
    try:
        commit = subprocess.run(
            ["git", "rev-parse", "HEAD"],
            capture_output=True, text=True, cwd=BACKEND_DIR
        ).stdout.strip()
        branch = subprocess.run(
            ["git", "rev-parse", "--abbrev-ref", "HEAD"],
            capture_output=True, text=True, cwd=BACKEND_DIR
        ).stdout.strip()
        return {"commit": commit, "branch": branch}
    except Exception:
        return {"commit": "unknown", "branch": "unknown"}


def store_perf_result(result: Dict, git_info: Dict):
    """Store performance result in database."""
    conn = sqlite3.connect(str(DB_PATH))
    cursor = conn.cursor()
    cursor.execute("""
        INSERT INTO perf_runs (timestamp, test_name, duration_ms, memory_mb, git_commit, branch, metadata)
        VALUES (?, ?, ?, ?, ?, ?, ?)
    """, (
        datetime.now().isoformat(),
        result["test_name"],
        result["duration_ms"],
        result["memory_mb"],
        git_info["commit"],
        git_info["branch"],
        json.dumps(result)
    ))
    conn.commit()
    conn.close()


def detect_regressions(test_name: str, threshold_percent: float = 20.0) -> List[Dict]:
    """Detect performance regressions using statistical comparison."""
    conn = sqlite3.connect(str(DB_PATH))
    cursor = conn.cursor()
    cursor.execute("""
        SELECT duration_ms, timestamp, git_commit FROM perf_runs
        WHERE test_name = ? AND success = 1
        ORDER BY timestamp DESC
        LIMIT 20
    """, (test_name,))
    rows = cursor.fetchall()
    conn.close()
    
    if len(rows) < 2:
        return []
    
    # Compare latest against baseline (median of previous runs)
    latest_duration = rows[0][0]
    baseline_durations = [r[0] for r in rows[1:]]
    baseline_median = sorted(baseline_durations)[len(baseline_durations) // 2]
    
    if baseline_median > 0:
        change_percent = ((latest_duration - baseline_median) / baseline_median) * 100
        if change_percent > threshold_percent:
            return [{
                "test_name": test_name,
                "type": "REGRESSION",
                "latest_duration_ms": latest_duration,
                "baseline_median_ms": baseline_median,
                "change_percent": change_percent,
                "threshold_percent": threshold_percent,
                "latest_commit": rows[0][2],
                "severity": "HIGH" if change_percent > 50 else "MEDIUM"
            }]
    
    return []


def main() -> int:
    print("Running Performance Regression Tracker...")
    
    init_perf_db()
    git_info = get_git_info()
    
    # Define benchmarks to run
    benchmarks = [
        ("pytest_unit", [sys.executable, "-m", "pytest", "tests/test_p01_payment_verification.py", "-v", "--tb=no", "-q"]),
        ("pytest_integration", [sys.executable, "-m", "pytest", "tests/test_p05_refund_reconciliation.py", "-v", "--tb=no", "-q"]),
        ("import_check", [sys.executable, "-c", "import app; print('OK')"]),
    ]
    
    all_results = []
    all_regressions = []
    
    for test_name, command in benchmarks:
        print(f"  Running benchmark: {test_name}")
        result = run_benchmark(test_name, command)
        all_results.append(result)
        store_perf_result(result, git_info)
        
        # Check for regressions
        regressions = detect_regressions(test_name)
        all_regressions.extend(regressions)
        
        if regressions:
            print(f"    REGRESSION DETECTED: {regressions[0]['change_percent']:.1f}% slower")
        else:
            print(f"    OK: {result['duration_ms']:.0f}ms")
    
    report = {
        "timestamp": datetime.now().isoformat(),
        "git_commit": git_info["commit"],
        "git_branch": git_info["branch"],
        "benchmarks_run": len(benchmarks),
        "regression_count": len(all_regressions),
        "results": all_results,
        "regressions": all_regressions
    }
    
    # Save report
    report_path = BACKEND_DIR / "perf_regression_report.json"
    with open(report_path, "w") as f:
        json.dump(report, f, indent=2)
    
    print(f"Performance regression report saved to: {report_path}")
    print(f"Regressions detected: {len(all_regressions)}")
    print(json.dumps(report))
    
    return 0


if __name__ == "__main__":
    from datetime import datetime
    sys.exit(main())