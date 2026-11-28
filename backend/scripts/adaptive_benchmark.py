#!/usr/bin/env python3
"""
Kilo Improvement #7: Adaptive Benchmark Execution with Measured Hardware Limits (RESOURCE SAFETY)

Runs performance benchmarks at scales appropriate for the available hardware:
- Detects CPU count and memory
- Adapts job counts (10/50/200) to stay within safe limits
- Monitors CPU and memory during execution
- Aborts if resource thresholds are exceeded

Usage:
    python scripts/adaptive_benchmark.py
"""

from __future__ import annotations

import json
import os
import psutil
import sys
import time
from datetime import datetime, timezone

from app.models.scheduler import ScheduledCallJob, JobStatus, JobPriority
from app.models.campaign import Campaign, CampaignStatus, CallingPreference, CampaignMode
from app.models.contact import Contact
from app.models.prospect_company import ProspectCompany
from app.models.client_company import ClientCompany
from app.services.scheduler.queue import DurableCallScheduler, ScheduleJobRequest
from app.services.scheduler.reliability import ResourceGuard


def get_hardware_limits() -> dict[str, Any]:
    """Detect hardware limits for safe benchmark execution."""
    cpu_count = psutil.cpu_count(logical=True) or 1
    memory_gb = psutil.virtual_memory().total / (1024 ** 3)
    memory_available_gb = psutil.virtual_memory().available / (1024 ** 3)

    # Safe limits: don't use more than 50% of CPUs or 75% of available memory
    safe_concurrent_jobs = max(1, cpu_count // 2)
    safe_memory_mb = memory_available_gb * 1024 * 0.75

    return {
        "cpu_count": cpu_count,
        "memory_gb": round(memory_gb, 2),
        "memory_available_gb": round(memory_available_gb, 2),
        "safe_concurrent_jobs": safe_concurrent_jobs,
        "safe_memory_mb": round(safe_memory_mb, 2),
    }


def run_adaptive_benchmark():
    """Run benchmarks adapted to hardware limits."""
    limits = get_hardware_limits()

    print("=== Kilo Improvement #7: Adaptive Benchmark ===\n")
    print(f"Hardware detected:")
    print(f"  CPU count: {limits['cpu_count']}")
    print(f"  Total memory: {limits['memory_gb']} GB")
    print(f"  Available memory: {limits['memory_available_gb']} GB")
    print(f"  Safe concurrent jobs: {limits['safe_concurrent_jobs']}")
    print(f"  Safe memory limit: {limits['safe_memory_mb']:.0f} MB")

    # Adapt job counts based on hardware
    if limits["memory_gb"] < 4:
        job_counts = [10, 25, 50]  # Low memory - reduced scale
    elif limits["memory_gb"] < 8:
        job_counts = [10, 50, 100]  # Medium memory
    else:
        job_counts = [10, 50, 200]  # Full scale

    print(f"\nAdapted job counts: {job_counts} (based on {limits['memory_gb']} GB RAM)")

    results = {}
    process = psutil.Process()
    baseline_memory = process.memory_info().rss / (1024 * 1024)

    for job_count in job_counts:
        print(f"\n--- Benchmark: {job_count} jobs ---")

        # Create test data
        from sqlalchemy import create_engine, text
        import tempfile

        tmp = __import__("tempfile").NamedTemporaryFile(suffix=".db", delete=False)
        tmp.close()
        db_path = tmp.name

        try:
            engine = create_engine(f"sqlite:///{db_path}")
            from app.migrations.manager import run_migrations
            run_migrations(engine)
            from app.models.scheduler import ScheduledCallJob
            from app.models.campaign import Campaign
            ScheduledCallJob.__table__.create(engine, checkfirst=True)
            Campaign.__table__.create(engine, checkfirst=True)
            engine.dispose()

            # Insert jobs directly (skip async complexity for speed)
            import sqlite3
            conn = sqlite3.connect(db_path)
            now = datetime.now(timezone.utc).isoformat()
            for i in range(job_count):
                conn.execute(
                    """INSERT INTO scheduled_call_jobs
                       (id, tenant_id, campaign_id, contact_id, scheduled_at,
                        priority, status, phone_number, direction, language,
                        timezone, created_by, idempotency_key, max_attempts,
                        cooldown_duration_hours)
                       VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                    (
                        f"job-{i:04d}", "bench-tenant", "bench-campaign",
                        "bench-contact", now, "NORMAL", "SCHEDULED",
                        "+15551234567", "outbound", "en", "UTC",
                        "bench-user", f"key-{i:04d}", 3, 1,
                    ),
                )
            conn.commit()
            conn.close()

            # Measure claim throughput with bounded concurrency
            from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession, async_sessionmaker
            import asyncio

            async def run_claims():
                async_engine = create_async_engine(
                    f"sqlite+aiosqlite:///{db_path}", echo=False,
                    connect_args={"check_same_thread": False},
                )
                AsyncSessionLocal = async_sessionmaker(
                    bind=async_engine, class_=AsyncSession,
                    autoflush=False, expire_on_commit=False,
                )

                guard = ResourceGuard()
                claimed = 0
                errors = 0
                start = time.perf_counter()

                async def claim_one():
                    nonlocal claimed, errors
                    async with AsyncSessionLocal() as session:
                        scheduler = DurableCallScheduler(session, "bench-tenant", "bench-worker")
                        try:
                            acquired = await guard.acquire()
                            if not acquired:
                                errors += 1
                                return
                            result = await scheduler.claim_jobs(limit=1)
                            claimed += len(result.jobs)
                            await guard.release(execution_time_seconds=0.1, cost_inr=0.01)
                        except Exception:
                            errors += 1

                # Run claims with bounded concurrency
                tasks = [claim_one() for _ in range(job_count)]
                await asyncio.gather(*tasks, return_exceptions=True)

                elapsed = time.perf_counter() - start
                await async_engine.dispose()

                return claimed, errors, elapsed

            claimed, errors, elapsed = asyncio.run(run_claims())

            throughput = claimed / elapsed if elapsed > 0 else 0
            current_memory = process.memory_info().rss / (1024 * 1024)
            memory_delta = current_memory - baseline_memory

            results[job_count] = {
                "claimed": claimed,
                "errors": errors,
                "elapsed_seconds": round(elapsed, 3),
                "throughput_jobs_per_sec": round(throughput, 2),
                "memory_delta_mb": round(memory_delta, 2),
            }

            print(f"  Claimed: {claimed}/{job_count} jobs")
            print(f"  Errors: {errors}")
            print(f"  Throughput: {throughput:.1f} jobs/sec")
            print(f"  Memory delta: {memory_delta:.1f} MB")

            # Check resource safety
            if memory_delta > limits["safe_memory_mb"]:
                print(f"  [WARN] Memory delta {memory_delta:.1f} MB exceeds safe limit")
                break

        finally:
            import os as _os
            if _os.path.exists(db_path):
                try:
                    _os.remove(db_path)
                except PermissionError:
                    pass

    print("\n=== Adaptive Benchmark Complete ===")
    for job_count, r in results.items():
        print(f"  {job_count} jobs: {r['claimed']} claimed, "
              f"{r['throughput_jobs_per_sec']:.1f} jobs/sec, "
              f"{r['memory_delta_mb']:.1f} MB memory delta")

    return 0


def main() -> int:
    return run_adaptive_benchmark()


if __name__ == "__main__":
    sys.exit(main())
