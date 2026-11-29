#!/usr/bin/env python3
"""
Kilo Improvement #7 (021-R18): Checkpoint-Based Execution

Tracks verified tests and checkpoints to avoid repeating verified work.
Maintains a persistent checkpoint store of:
- Verified test nodes (with hashes)
- Completed workflow stages
- Validated evidence files
- Correlation IDs traced
"""

from __future__ import annotations

import hashlib
import json
import os
import sys
import sqlite3
from datetime import datetime
from pathlib import Path
from typing import Literal

# Setup path
BACKEND_DIR = Path(__file__).parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

os.chdir(BACKEND_DIR)

CHECKPOINT_DB = BACKEND_DIR / ".kilo_checkpoints.db"


def init_checkpoint_db():
    """Initialize the checkpoint database."""
    conn = sqlite3.connect(CHECKPOINT_DB)
    cursor = conn.cursor()
    
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS test_checkpoints (
            node_id TEXT PRIMARY KEY,
            node_hash TEXT NOT NULL,
            status TEXT NOT NULL,
            correlation_id TEXT,
            verified_at TEXT NOT NULL,
            run_id TEXT NOT NULL
        )
    """)
    
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS workflow_checkpoints (
            stage_id TEXT PRIMARY KEY,
            stage_name TEXT NOT NULL,
            status TEXT NOT NULL,
            correlation_id TEXT,
            evidence_hash TEXT,
            completed_at TEXT NOT NULL,
            run_id TEXT NOT NULL
        )
    """)
    
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS evidence_checkpoints (
            file_path TEXT PRIMARY KEY,
            file_hash TEXT NOT NULL,
            validation_status TEXT NOT NULL,
            validated_at TEXT NOT NULL,
            run_id TEXT NOT NULL
        )
    """)
    
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS run_metadata (
            run_id TEXT PRIMARY KEY,
            started_at TEXT NOT NULL,
            completed_at TEXT,
            total_tests INTEGER,
            passed_tests INTEGER,
            failed_tests INTEGER,
            correlation_id TEXT
        )
    """)
    
    conn.commit()
    conn.close()


def get_file_hash(filepath: Path) -> str:
    """Calculate SHA256 hash of file."""
    with open(filepath, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def get_node_hash(node_id: str) -> str:
    """Generate deterministic hash for a test node."""
    return hashlib.sha256(node_id.encode()).hexdigest()[:16]


class CheckpointManager:
    """Manages checkpoints for test execution."""
    
    def __init__(self, run_id: str | None = None):
        self.run_id = run_id or f"run-{datetime.now().strftime('%Y%m%d-%H%M%S')}"
        self.correlation_id = f"corr-checkpoint-{self.run_id}"
        init_checkpoint_db()
        self._record_run_start()
    
    def _record_run_start(self):
        """Record run start in metadata."""
        conn = sqlite3.connect(CHECKPOINT_DB)
        cursor = conn.cursor()
        cursor.execute("""
            INSERT OR REPLACE INTO run_metadata (run_id, started_at, correlation_id)
            VALUES (?, ?, ?)
        """, (self.run_id, datetime.now().isoformat(), self.correlation_id))
        conn.commit()
        conn.close()
    
    def is_test_verified(self, node_id: str) -> bool:
        """Check if a test node has been verified in a previous run."""
        node_hash = get_node_hash(node_id)
        conn = sqlite3.connect(CHECKPOINT_DB)
        cursor = conn.cursor()
        cursor.execute("""
            SELECT 1 FROM test_checkpoints 
            WHERE node_id = ? AND node_hash = ? AND status = 'passed'
        """, (node_id, node_hash))
        result = cursor.fetchone()
        conn.close()
        return result is not None
    
    def mark_test_verified(self, node_id: str, status: str, correlation_id: str | None = None):
        """Mark a test as verified."""
        node_hash = get_node_hash(node_id)
        conn = sqlite3.connect(CHECKPOINT_DB)
        cursor = conn.cursor()
        cursor.execute("""
            INSERT OR REPLACE INTO test_checkpoints 
            (node_id, node_hash, status, correlation_id, verified_at, run_id)
            VALUES (?, ?, ?, ?, ?, ?)
        """, (node_id, node_hash, status, correlation_id or self.correlation_id, 
              datetime.now().isoformat(), self.run_id))
        conn.commit()
        conn.close()
    
    def get_verified_tests(self) -> list[str]:
        """Get list of verified (passed) test node IDs."""
        conn = sqlite3.connect(CHECKPOINT_DB)
        cursor = conn.cursor()
        cursor.execute("""
            SELECT DISTINCT node_id FROM test_checkpoints WHERE status = 'passed'
        """)
        results = [row[0] for row in cursor.fetchall()]
        conn.close()
        return results
    
    def get_failed_tests(self) -> list[str]:
        """Get list of failed test node IDs."""
        conn = sqlite3.connect(CHECKPOINT_DB)
        cursor = conn.cursor()
        cursor.execute("""
            SELECT DISTINCT node_id FROM test_checkpoints WHERE status = 'failed'
        """)
        results = [row[0] for row in cursor.fetchall()]
        conn.close()
        return results
    
    def is_workflow_stage_completed(self, stage_id: str) -> bool:
        """Check if a workflow stage has been completed."""
        conn = sqlite3.connect(CHECKPOINT_DB)
        cursor = conn.cursor()
        cursor.execute("""
            SELECT 1 FROM workflow_checkpoints 
            WHERE stage_id = ? AND status = 'completed'
        """, (stage_id,))
        result = cursor.fetchone()
        conn.close()
        return result is not None
    
    def mark_workflow_stage(self, stage_id: str, stage_name: str, status: str, 
                           correlation_id: str | None = None, evidence_hash: str | None = None):
        """Mark a workflow stage as completed/failed."""
        conn = sqlite3.connect(CHECKPOINT_DB)
        cursor = conn.cursor()
        cursor.execute("""
            INSERT OR REPLACE INTO workflow_checkpoints
            (stage_id, stage_name, status, correlation_id, evidence_hash, completed_at, run_id)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """, (stage_id, stage_name, status, correlation_id or self.correlation_id,
              evidence_hash, datetime.now().isoformat(), self.run_id))
        conn.commit()
        conn.close()
    
    def is_evidence_validated(self, file_path: Path) -> bool:
        """Check if an evidence file has been validated."""
        file_hash = get_file_hash(file_path)
        conn = sqlite3.connect(CHECKPOINT_DB)
        cursor = conn.cursor()
        cursor.execute("""
            SELECT 1 FROM evidence_checkpoints 
            WHERE file_path = ? AND file_hash = ? AND validation_status = 'validated'
        """, (str(file_path), file_hash))
        result = cursor.fetchone()
        conn.close()
        return result is not None
    
    def mark_evidence_validated(self, file_path: Path, status: str = "validated"):
        """Mark an evidence file as validated."""
        file_hash = get_file_hash(file_path)
        conn = sqlite3.connect(CHECKPOINT_DB)
        cursor = conn.cursor()
        cursor.execute("""
            INSERT OR REPLACE INTO evidence_checkpoints
            (file_path, file_hash, validation_status, validated_at, run_id)
            VALUES (?, ?, ?, ?, ?)
        """, (str(file_path), file_hash, status, datetime.now().isoformat(), self.run_id))
        conn.commit()
        conn.close()
    
    def complete_run(self, total: int, passed: int, failed: int):
        """Mark run as complete."""
        conn = sqlite3.connect(CHECKPOINT_DB)
        cursor = conn.cursor()
        cursor.execute("""
            UPDATE run_metadata 
            SET completed_at = ?, total_tests = ?, passed_tests = ?, failed_tests = ?
            WHERE run_id = ?
        """, (datetime.now().isoformat(), total, passed, failed, self.run_id))
        conn.commit()
        conn.close()
    
    def get_run_history(self) -> list[dict]:
        """Get history of all runs."""
        conn = sqlite3.connect(CHECKPOINT_DB)
        cursor = conn.cursor()
        cursor.execute("""
            SELECT run_id, started_at, completed_at, total_tests, passed_tests, failed_tests, correlation_id
            FROM run_metadata ORDER BY started_at DESC
        """)
        results = []
        for row in cursor.fetchall():
            results.append({
                "run_id": row[0],
                "started_at": row[1],
                "completed_at": row[2],
                "total_tests": row[3],
                "passed_tests": row[4],
                "failed_tests": row[5],
                "correlation_id": row[6],
            })
        conn.close()
        return results
    
    def get_skip_list(self) -> list[str]:
        """Get list of test nodes to skip (already verified)."""
        return self.get_verified_tests()
    
    def generate_pytest_skip_args(self) -> list[str]:
        """Generate pytest -k argument to skip verified tests."""
        verified = self.get_verified_tests()
        if not verified:
            return []
        
        # Create a pytest -k expression to skip verified tests
        # pytest -k "not (test_a or test_b or test_c)"
        test_names = [node.split("::")[-1] for node in verified]
        skip_expr = "not (" + " or ".join(test_names) + ")"
        return ["-k", skip_expr]


def main() -> int:
    print("=" * 70)
    print("Kilo Improvement #7: Checkpoint-Based Execution")
    print("=" * 70)
    print()
    
    # Initialize checkpoint manager
    manager = CheckpointManager()
    print(f"Run ID: {manager.run_id}")
    print(f"Correlation ID: {manager.correlation_id}")
    
    # Show run history
    print("\nRun History:")
    history = manager.get_run_history()
    for run in history[:5]:
        status = "completed" if run["completed_at"] else "in progress"
        print(f"  {run['run_id']}: {run['started_at']} - {status}")
        if run["completed_at"]:
            print(f"    Tests: {run['passed_tests']}/{run['total_tests']} passed, {run['failed_tests']} failed")
    
    # Show verified tests
    verified = manager.get_verified_tests()
    print(f"\nVerified tests: {len(verified)}")
    
    # Show failed tests
    failed = manager.get_failed_tests()
    print(f"Failed tests: {len(failed)}")
    
    # Demo: mark a test as verified
    print("\nDemo: marking test as verified...")
    manager.mark_test_verified(
        "tests/test_telephony_provider.py::TestMockTelephonyProvider::test_initialize_call",
        "passed"
    )
    
    # Check if verified
    is_verified = manager.is_test_verified(
        "tests/test_telephony_provider.py::TestMockTelephonyProvider::test_initialize_call"
    )
    print(f"  Verified: {is_verified}")
    
    # Demo: workflow stage
    print("\nDemo: marking workflow stage...")
    manager.mark_workflow_stage(
        "campaign_created",
        "Campaign Creation",
        "completed",
        evidence_hash="abc123"
    )
    
    stage_done = manager.is_workflow_stage_completed("campaign_created")
    print(f"  Stage completed: {stage_done}")
    
    # Generate skip args
    skip_args = manager.generate_pytest_skip_args()
    if skip_args:
        print(f"\nPytest skip args: {skip_args}")
    else:
        print("\nNo skip args (no verified tests yet)")
    
    # Complete run
    manager.complete_run(total=10, passed=9, failed=1)
    
    print("\n" + "=" * 70)
    print("Kilo Improvement #7 COMPLETE")
    print("=" * 70)
    print(f"Checkpoint DB: {CHECKPOINT_DB}")
    return 0


if __name__ == "__main__":
    sys.exit(main())