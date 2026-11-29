"""
Reliability, Recovery and Cost Control — T-11

Enhances the DurableCallScheduler with:
- Circuit breakers for provider resilience
- Synthetic usage and cost accounting
- Resource consumption monitoring
- Crash-safe job persistence (existing)
- Worker restart recovery (existing)
- Lease expiration and reclaim (existing)
- Concurrent job claiming (existing)
- Idempotent provider callbacks (existing)
- Bounded retries and backoff (existing)
- Stuck-session detection (existing)
- Emergency campaign shutdown (existing)

All simulation-only. Distinguishes simulated cost from actual incurred cost.
"""

from __future__ import annotations

import asyncio
import json
import time
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from typing import Any, Optional
from enum import Enum

from app.services.voice.kilo_improvements import CircuitBreaker


class CircuitState(str, Enum):
    """Circuit breaker states."""
    CLOSED = "CLOSED"
    OPEN = "OPEN"
    HALF_OPEN = "HALF_OPEN"


@dataclass
class CallCostRecord:
    """Synthetic cost record for a simulated call."""
    call_id: str
    tenant_id: str
    duration_seconds: int
    cost_inr: float  # Simulated cost in INR
    cost_usd: float  # Simulated cost in USD
    provider: str = "mock"
    is_simulated: bool = True  # Always True - no real costs incurred
    timestamp: datetime = field(default_factory=lambda: datetime.now(timezone.utc))


@dataclass
class CostSummary:
    """Cost accounting summary."""
    total_calls: int
    total_duration_seconds: int
    total_cost_inr: float
    total_cost_usd: float
    simulated_calls: int
    actual_cost_inr: float  # Always 0 - no real calls
    actual_cost_usd: float  # Always 0
    period_start: datetime
    period_end: datetime


@dataclass
class ResourceMetrics:
    """Resource consumption monitoring."""
    active_workers: int
    claimed_jobs: int
    completed_jobs: int
    failed_jobs: int
    circuit_breaker_state: str
    average_job_latency_ms: float
    memory_estimate_mb: float
    timestamp: datetime = field(default_factory=lambda: datetime.now(timezone.utc))


class CostAccountingService:
    """
    Tracks synthetic usage and cost accounting for simulated calls.
    Distinguishes simulated cost from actual incurred cost (always 0).
    """

    def __init__(self, tenant_id: str):
        self.tenant_id = tenant_id
        self._cost_records: list[CallCostRecord] = []
        self._cost_per_minute_inr = 2.5  # Simulated rate: 2.5 INR per minute
        self._cost_per_minute_usd = 0.03  # Simulated rate: $0.03 per minute

    def record_call_cost(
        self,
        call_id: str,
        duration_seconds: int,
        provider: str = "mock",
    ) -> CallCostRecord:
        """Record a synthetic cost for a completed call."""
        cost_inr = (duration_seconds / 60.0) * self._cost_per_minute_inr
        cost_usd = (duration_seconds / 60.0) * self._cost_per_minute_usd

        record = CallCostRecord(
            call_id=call_id,
            tenant_id=self.tenant_id,
            duration_seconds=duration_seconds,
            cost_inr=round(cost_inr, 4),
            cost_usd=round(cost_usd, 4),
            provider=provider,
            is_simulated=True,
        )
        self._cost_records.append(record)
        return record

    def get_cost_summary(
        self,
        period_start: Optional[datetime] = None,
        period_end: Optional[datetime] = None,
    ) -> CostSummary:
        """Get cost summary for a period."""
        if period_start is None:
            period_start = datetime.now(timezone.utc) - timedelta(days=30)
        if period_end is None:
            period_end = datetime.now(timezone.utc)

        records = [
            r for r in self._cost_records
            if period_start <= r.timestamp <= period_end
        ]

        total_calls = len(records)
        total_duration = sum(r.duration_seconds for r in records)
        total_cost_inr = sum(r.cost_inr for r in records)
        total_cost_usd = sum(r.cost_usd for r in records)
        simulated_calls = sum(1 for r in records if r.is_simulated)

        return CostSummary(
            total_calls=total_calls,
            total_duration_seconds=total_duration,
            total_cost_inr=round(total_cost_inr, 4),
            total_cost_usd=round(total_cost_usd, 4),
            simulated_calls=simulated_calls,
            actual_cost_inr=0.0,  # No real calls - always 0
            actual_cost_usd=0.0,  # No real calls - always 0
            period_start=period_start,
            period_end=period_end,
        )

    def reset(self) -> None:
        """Reset cost records (for testing)."""
        self._cost_records.clear()


class ProviderCircuitBreaker:
    """
    Circuit breaker for telephony provider resilience.
    Wraps provider calls to prevent cascading failures.
    """

    def __init__(
        self,
        provider_name: str = "mock",
        failure_threshold: int = 5,
        recovery_timeout: float = 30.0,
    ):
        self.provider_name = provider_name
        self.failure_threshold = failure_threshold
        self.recovery_timeout = recovery_timeout
        self._state = CircuitState.CLOSED
        self._failure_count = 0
        self._last_failure_time: Optional[datetime] = None
        self._half_open_calls = 0

    @property
    def state(self) -> CircuitState:
        """Current circuit state, with auto-transition from OPEN to HALF_OPEN."""
        if self._state == CircuitState.OPEN:
            if self._last_failure_time:
                elapsed = (datetime.now(timezone.utc) - self._last_failure_time).total_seconds()
                if elapsed >= self.recovery_timeout:
                    self._state = CircuitState.HALF_OPEN
                    self._half_open_calls = 0
        return self._state

    @property
    def is_available(self) -> bool:
        """Check if the circuit breaker allows calls."""
        state = self.state  # Triggers auto-transition if needed
        if state == CircuitState.CLOSED:
            return True
        if state == CircuitState.OPEN:
            return False
        if state == CircuitState.HALF_OPEN:
            return self._half_open_calls < 1  # Allow one test call
        return False

    def record_success(self) -> None:
        """Record a successful call."""
        # Trigger auto-transition if needed
        _ = self.state
        if self._state == CircuitState.HALF_OPEN:
            self._state = CircuitState.CLOSED
            self._failure_count = 0
            self._half_open_calls = 0
        elif self._state == CircuitState.CLOSED:
            self._failure_count = max(0, self._failure_count - 1)

    def record_failure(self) -> None:
        """Record a failed call."""
        # Trigger auto-transition if needed
        _ = self.state
        self._failure_count += 1
        self._last_failure_time = datetime.now(timezone.utc)

        if self._state == CircuitState.HALF_OPEN:
            self._state = CircuitState.OPEN
            self._half_open_calls = 0
        elif self._failure_count >= self.failure_threshold:
            self._state = CircuitState.OPEN

    async def call(self, func, *args, **kwargs):
        """
        Execute a function through the circuit breaker.
        Raises if circuit is OPEN.
        """
        if not self.is_available:
            raise RuntimeError(
                f"Circuit breaker OPEN for provider {self.provider_name}. "
                f"Service unavailable."
            )

        if self._state == CircuitState.HALF_OPEN:
            self._half_open_calls += 1

        try:
            result = await func(*args, **kwargs) if asyncio.iscoroutinefunction(func) else func(*args, **kwargs)
            self.record_success()
            return result
        except Exception as e:
            self.record_failure()
            raise


import asyncio  # noqa: E402


class ReliabilityMonitor:
    """
    Monitors system reliability and resource consumption.
    Provides metrics for stuck-session detection, worker health, and resource usage.
    """

    def __init__(
        self,
        tenant_id: str,
        worker_id: str,
        circuit_breaker: Optional[ProviderCircuitBreaker] = None,
    ):
        self.tenant_id = tenant_id
        self.worker_id = worker_id
        self.circuit_breaker = circuit_breaker or ProviderCircuitBreaker()
        self._job_latencies: list[float] = []
        self._start_time = datetime.now(timezone.utc)

    def record_job_latency(self, latency_ms: float) -> None:
        """Record job execution latency."""
        self._job_latencies.append(latency_ms)
        # Keep only last 1000 entries
        if len(self._job_latencies) > 1000:
            self._job_latencies = self._job_latencies[-1000:]

    def get_resource_metrics(
        self,
        active_workers: int = 1,
        claimed_jobs: int = 0,
        completed_jobs: int = 0,
        failed_jobs: int = 0,
    ) -> ResourceMetrics:
        """Get current resource consumption metrics."""
        avg_latency = (
            sum(self._job_latencies) / len(self._job_latencies)
            if self._job_latencies
            else 0.0
        )

        return ResourceMetrics(
            active_workers=active_workers,
            claimed_jobs=claimed_jobs,
            completed_jobs=completed_jobs,
            failed_jobs=failed_jobs,
            circuit_breaker_state=self.circuit_breaker.state.value,
            average_job_latency_ms=round(avg_latency, 2),
            memory_estimate_mb=round(len(self._job_latencies) * 0.001, 2),  # Rough estimate
        )

    def detect_stuck_sessions(
        self,
        jobs: list[Any],
        stale_threshold_minutes: int = 30,
    ) -> list[Any]:
        """
        Detect jobs that are stuck in QUEUED or IN_PROGRESS state.
        Returns list of stuck jobs for recovery.
        """
        threshold = datetime.now(timezone.utc) - timedelta(minutes=stale_threshold_minutes)
        stuck = []

        for job in jobs:
            if job.status in {"QUEUED", "IN_PROGRESS"}:
                started_at = job.started_at
                if started_at and started_at.replace(tzinfo=timezone.utc) < threshold:
                    stuck.append(job)

        return stuck

    def get_uptime_seconds(self) -> float:
        """Get monitor uptime in seconds."""
        return (datetime.now(timezone.utc) - self._start_time).total_seconds()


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
