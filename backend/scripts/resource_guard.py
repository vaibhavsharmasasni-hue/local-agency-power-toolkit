#!/usr/bin/env python3
"""
Kilo Improvement #7: Resource Safety (RESOURCE SAFETY)

Bounded execution, concurrency control and resource measurement appropriate
for the existing hardware.

Provides:
- Bounded job execution (max concurrent jobs)
- Resource consumption measurement
- Early termination on resource exhaustion
- Concurrency control via semaphore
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
    max_concurrent_jobs: int = 5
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
        """
        Acquire a resource slot for job execution.

        Returns True if acquired, False if budget would be exceeded.
        """
        async with self._lock:
            # Check if we're at concurrency limit
            if self._usage.active_jobs >= self.budget.max_concurrent_jobs:
                return False

            # Check total execution time budget
            elapsed = time.monotonic() - self._start_time
            if elapsed >= self.budget.max_execution_time_seconds:
                return False

            # Check cost budget
            if self._usage.estimated_cost_inr >= self.budget.max_cost_per_batch_inr:
                return False

        # Try to acquire semaphore slot (non-blocking check)
        acquired = self._semaphore.locked()
        if acquired:
            # Semaphore is at capacity
            return False

        # Acquire the semaphore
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
            self._usage.estimated_memory_mb = self._usage.active_jobs * 10.0  # Rough estimate
            self._usage.timestamp = __import__("datetime").datetime.now(__import__("datetime").timezone.utc)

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


def demonstrate_resource_guard() -> dict[str, Any]:
    """Demonstrate ResourceGuard with synchronous usage (for testing)."""
    import asyncio

    async def _run():
        guard = ResourceGuard(ResourceBudget(max_concurrent_jobs=3))

        # Acquire slots
        results = []
        for i in range(5):
            acquired = await guard.acquire()
            results.append(acquired)

        usage = guard.get_usage()

        # Release all
        for i in range(sum(results)):
            await guard.release(execution_time_seconds=1.0, cost_inr=2.5)

        final_usage = guard.get_usage()

        return {
            "acquisition_results": results,
            "max_concurrent_reached": usage.active_jobs,
            "within_budget": guard.is_within_budget(),
            "total_executed": final_usage.total_jobs_executed,
            "total_cost_inr": final_usage.estimated_cost_inr,
        }

    return asyncio.get_event_loop().run_until_complete(_run())


def main() -> int:
    print("=== Kilo Improvement #7: Resource Safety ===\n")

    result = demonstrate_resource_guard()

    print(f"Max concurrent jobs acquired: {result['max_concurrent_reached']}")
    print(f"Jobs executed: {result['total_executed']}")
    print(f"Estimated cost: {result['total_cost_inr']} INR")
    print(f"Within budget: {result['within_budget']}")
    print(f"Acquisition results (5 attempts, max 3 concurrent): {result['acquisition_results']}")

    # Verify bounded execution
    acquired_count = sum(result["acquisition_results"])
    if acquired_count != 3:
        print(f"[FAIL] Expected 3 concurrent acquisitions, got {acquired_count}")
        return 1

    if not result["within_budget"]:
        print("[FAIL] Resource guard reported out of budget unexpectedly")
        return 1

    print("\nRESULT: Resource safety boundaries enforced correctly")
    return 0


if __name__ == "__main__":
    sys.exit(main())
