#!/usr/bin/env python3
"""
Kilo Improvement #7: Resource Safety - Bounded Execution & Resource Control (RESOURCE SAFETY)

Provides bounded execution, concurrency control, and resource measurement
for telephony job execution. Reuses existing infrastructure patterns.

Usage:
    python scripts/resource_safety_guard.py
"""

from __future__ import annotations

import asyncio
import sys
import time
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Optional


@dataclass
class ResourceBudget:
    """Resource budget for bounded execution."""
    max_concurrent_jobs: int = 3
    max_execution_time_seconds: float = 300.0
    max_memory_estimate_mb: float = 512.0
    max_cost_per_batch_inr: float = 100.0


@dataclass
class ResourceUsage:
    """Current resource usage snapshot."""
    active_jobs: int = 0
    total_jobs_executed: int = 0
    total_execution_time_seconds: float = 0.0
    estimated_memory_mb: float = 0.0
    estimated_cost_inr: float = 0.0
    timestamp: datetime = field(default_factory=lambda: datetime.now(timezone.utc))


class ResourceGuard:
    """
    Enforces resource safety boundaries for telephony job execution.
    
    Uses asyncio.Semaphore for concurrency control and tracks
    execution time, memory, and cost budgets.
    """

    def __init__(self, budget: Optional[ResourceBudget] = None):
        self.budget = budget or ResourceBudget()
        self._semaphore = asyncio.Semaphore(self.budget.max_concurrent_jobs)
        self._usage = ResourceUsage()
        self._lock = asyncio.Lock()
        self._start_time = time.monotonic()

    async def acquire(self) -> bool:
        """Acquire a resource slot for job execution."""
        async with self._lock:
            if self._usage.active_jobs >= self.budget.max_concurrent_jobs:
                return False
            elapsed = time.monotonic() - self._start_time
            if elapsed >= self.budget.max_execution_time_seconds:
                return False
            if self._usage.estimated_cost_inr >= self.budget.max_cost_per_batch_inr:
                return False

        acquired = self._semaphore.locked()
        if acquired:
            return False

        await self._semaphore.acquire()

        async with self._lock:
            self._usage.active_jobs += 1
            self._usage.total_jobs_executed += 1

        return True

    async def release(self, execution_time_seconds: float, cost_inr: float = 0.0) -> None:
        """Release a resource slot and update usage."""
        self._semaphore.release()

        async with self._lock:
            self._usage.active_jobs = max(0, self._usage.active_jobs - 1)
            self._usage.total_execution_time_seconds += execution_time_seconds
            self._usage.estimated_cost_inr += cost_inr
            self._usage.estimated_memory_mb = self._usage.active_jobs * 10.0
            self._usage.timestamp = datetime.now(timezone.utc)

    def get_usage(self) -> ResourceUsage:
        """Get current resource usage snapshot."""
        return ResourceUsage(
            active_jobs=self._usage.active_jobs,
            total_jobs_executed=self._usage.total_jobs_executed,
            total_execution_time_seconds=self._usage.total_execution_time_seconds,
            estimated_memory_mb=self._usage.estimated_memory_mb,
            estimated_cost_inr=self._usage.estimated_cost_inr,
            timestamp=self._usage.timestamp,
        )

    def is_within_budget(self) -> bool:
        """Check if current usage is within budget."""
        usage = self.get_usage()
        return (
            usage.active_jobs <= self.budget.max_concurrent_jobs
            and usage.estimated_cost_inr < self.budget.max_cost_per_batch_inr
        )


def main() -> int:
    print("=" * 60)
    print("Kilo Improvement #7: Resource Safety - Bounded Execution")
    print("=" * 60)
    print()

    import asyncio as _asyncio

    async def _run():
        guard = ResourceGuard()

        # Acquire slots up to the limit
        acquired = []
        for _ in range(5):
            acquired.append(await guard.acquire())

        acquired_count = sum(acquired)
        print(f"  Concurrent jobs acquired: {acquired_count} (limit: 3)")
        if acquired_count != 3:
            print(f"  [FAIL] Expected 3 concurrent acquisitions, got {acquired_count}")
            return 1

        # Release all acquired slots
        for _ in range(sum(acquired)):
            await guard.release(execution_time_seconds=1.0, cost_inr=2.5)

        usage = guard.get_usage()
        print(f"  Total jobs executed: {usage.total_jobs_executed}")
        print(f"  Estimated cost: {usage.estimated_cost_inr} INR")
        print(f"  Within budget: {guard.is_within_budget()}")

        if not guard.is_within_budget():
            print(f"  [FAIL] Resource guard reported out of budget unexpectedly")
            return 1

        print("RESULT: Resource safety boundaries enforced correctly")
        return 0

    return _asyncio.get_event_loop().run_until_complete(_run())


if __name__ == "__main__":
    sys.exit(main())
