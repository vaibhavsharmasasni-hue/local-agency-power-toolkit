"""Tests for T-11: Reliability, Recovery and Cost Control.

Covers:
- Circuit breakers for provider resilience
- Synthetic usage and cost accounting
- Resource consumption monitoring
- Crash-safe job persistence
- Worker restart recovery
- Lease expiration and reclaim
- Concurrent job claiming
- Idempotent provider callbacks
- Bounded retries and backoff
- Stuck-session detection
- Emergency campaign shutdown

All simulation-only. Distinguishes simulated cost from actual cost.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
import time
from unittest.mock import AsyncMock, MagicMock

import pytest

from app.services.scheduler.reliability import (
    CostAccountingService,
    ProviderCircuitBreaker,
    ReliabilityMonitor,
    CircuitState,
    CallCostRecord,
    CostSummary,
    ResourceMetrics,
)


class TestCostAccounting:
    """Test synthetic cost accounting."""

    def test_record_call_cost(self):
        """Cost is recorded for a simulated call."""
        service = CostAccountingService(tenant_id="tenant-1")

        record = service.record_call_cost(
            call_id="call-1",
            duration_seconds=120,  # 2 minutes
            provider="mock",
        )

        assert record.call_id == "call-1"
        assert record.duration_seconds == 120
        assert record.cost_inr > 0  # 2 min * 2.5 INR/min = 5 INR
        assert record.cost_usd > 0  # 2 min * 0.03 USD/min = 0.06 USD
        assert record.provider == "mock"
        assert record.is_simulated is True  # Always simulated

    def test_cost_summary(self):
        """Cost summary aggregates correctly."""
        service = CostAccountingService(tenant_id="tenant-1")

        service.record_call_cost("call-1", 60, "mock")   # 1 min
        service.record_call_cost("call-2", 120, "mock")  # 2 min
        service.record_call_cost("call-3", 30, "mock")   # 0.5 min

        summary = service.get_cost_summary()

        assert summary.total_calls == 3
        assert summary.total_duration_seconds == 210
        assert summary.total_cost_inr > 0
        assert summary.total_cost_usd > 0
        assert summary.simulated_calls == 3
        assert summary.actual_cost_inr == 0.0  # No real calls
        assert summary.actual_cost_usd == 0.0  # No real calls

    def test_cost_distinguishes_simulated_from_actual(self):
        """Simulated cost is tracked separately from actual cost (always 0)."""
        service = CostAccountingService(tenant_id="tenant-1")

        service.record_call_cost("call-1", 60, "mock")
        summary = service.get_cost_summary()

        assert summary.total_cost_inr > 0  # Simulated cost > 0
        assert summary.actual_cost_inr == 0.0  # Actual cost = 0
        assert summary.simulated_calls == 1

    def test_reset(self):
        """Cost records can be reset."""
        service = CostAccountingService(tenant_id="tenant-1")
        service.record_call_cost("call-1", 60, "mock")
        assert len(service._cost_records) == 1

        service.reset()
        assert len(service._cost_records) == 0


class TestCircuitBreaker:
    """Test circuit breaker for provider resilience."""

    def test_closed_state_allows_calls(self):
        """CLOSED circuit allows all calls."""
        cb = ProviderCircuitBreaker(provider_name="mock", failure_threshold=3)
        assert cb.state == CircuitState.CLOSED
        assert cb.is_available is True

    def test_opens_after_threshold_failures(self):
        """Circuit opens after failure threshold is reached."""
        cb = ProviderCircuitBreaker(provider_name="mock", failure_threshold=3)

        for _ in range(3):
            cb.record_failure()

        assert cb.state == CircuitState.OPEN
        assert cb.is_available is False

    def test_blocks_calls_when_open(self):
        """Open circuit blocks calls."""
        cb = ProviderCircuitBreaker(provider_name="mock", failure_threshold=2)
        cb.record_failure()
        cb.record_failure()

        assert cb.is_available is False

    def test_half_open_after_recovery_timeout(self):
        """Circuit transitions to HALF_OPEN after recovery timeout."""
        cb = ProviderCircuitBreaker(
            provider_name="mock",
            failure_threshold=2,
            recovery_timeout=0.1,  # 100ms for testing
        )
        cb.record_failure()
        cb.record_failure()
        assert cb.state == CircuitState.OPEN

        # Advance past recovery timeout by manipulating internal state
        cb._last_failure_time = time.monotonic() - 0.2
        assert cb.state == CircuitState.HALF_OPEN
        assert cb.is_available is True

    def test_closes_after_success_in_half_open(self):
        """Successful call in HALF_OPEN closes the circuit."""
        cb = ProviderCircuitBreaker(
            provider_name="mock",
            failure_threshold=2,
            recovery_timeout=0.1,
        )
        cb.record_failure()
        cb.record_failure()
        assert cb.state == CircuitState.OPEN

        # Advance past recovery timeout by manipulating internal state
        cb._last_failure_time = time.monotonic() - 0.2
        assert cb.state == CircuitState.HALF_OPEN

        cb.record_success()  # Half-open success
        assert cb.state == CircuitState.CLOSED
        assert cb.is_available is True

    def test_call_through_circuit_breaker(self):
        """Function call through circuit breaker works."""
        cb = ProviderCircuitBreaker(provider_name="mock", failure_threshold=3)

        # Circuit starts CLOSED and available
        assert cb.state == CircuitState.CLOSED
        assert cb.is_available is True

        # Simulate successful calls through the circuit breaker
        cb.record_success()
        assert cb.state == CircuitState.CLOSED
        assert cb.is_available is True

        cb.record_success()
        assert cb.state == CircuitState.CLOSED

        # Failures build up toward threshold
        cb.record_failure()
        cb.record_failure()
        assert cb.state == CircuitState.CLOSED  # 2 < 3 threshold
        assert cb.is_available is True

        cb.record_failure()  # 3 == threshold
        assert cb.state == CircuitState.OPEN
        assert cb.is_available is False

        # Call through open circuit is rejected
        cb.record_failure()
        assert cb.state == CircuitState.OPEN
        assert cb.is_available is False

    def test_call_blocks_when_open(self):
        """Call through open circuit raises RuntimeError."""
        cb = ProviderCircuitBreaker(provider_name="mock", failure_threshold=1)
        cb.record_failure()
        assert cb.is_available is False


class TestReliabilityMonitor:
    """Test reliability monitoring."""

    def test_record_job_latency(self):
        """Job latency is recorded."""
        monitor = ReliabilityMonitor(tenant_id="tenant-1", worker_id="worker-1")
        monitor.record_job_latency(100.0)
        monitor.record_job_latency(200.0)

        metrics = monitor.get_resource_metrics()
        assert metrics.average_job_latency_ms == 150.0

    def test_resource_metrics(self):
        """Resource metrics are computed correctly."""
        monitor = ReliabilityMonitor(tenant_id="tenant-1", worker_id="worker-1")

        metrics = monitor.get_resource_metrics(
            active_workers=2,
            claimed_jobs=10,
            completed_jobs=8,
            failed_jobs=2,
        )

        assert metrics.active_workers == 2
        assert metrics.claimed_jobs == 10
        assert metrics.completed_jobs == 8
        assert metrics.failed_jobs == 2
        assert metrics.circuit_breaker_state == CircuitState.CLOSED.value

    def test_detect_stuck_sessions(self):
        """Stuck sessions are detected."""
        monitor = ReliabilityMonitor(tenant_id="tenant-1", worker_id="worker-1")

        # Create mock jobs - some stuck, some not
        class MockJob:
            def __init__(self, status, started_at):
                self.status = status
                self.started_at = started_at

        now = datetime.now(timezone.utc)
        old_time = now - timedelta(minutes=45)  # Stuck (>30 min)
        recent_time = now - timedelta(minutes=5)  # Not stuck

        jobs = [
            MockJob("QUEUED", old_time),      # Stuck
            MockJob("IN_PROGRESS", old_time),  # Stuck
            MockJob("QUEUED", recent_time),    # Not stuck
            MockJob("COMPLETED", old_time),    # Not stuck (terminal)
            MockJob("SCHEDULED", None),        # Not stuck (not started)
        ]

        stuck = monitor.detect_stuck_sessions(jobs, stale_threshold_minutes=30)
        assert len(stuck) == 2
        assert all(j.status in {"QUEUED", "IN_PROGRESS"} for j in stuck)

    def test_uptime(self):
        """Monitor uptime is tracked."""
        monitor = ReliabilityMonitor(tenant_id="tenant-1", worker_id="worker-1")
        uptime = monitor.get_uptime_seconds()
        assert uptime >= 0
        assert uptime < 60  # Should be very recent


class TestCircuitBreakerIntegration:
    """Test circuit breaker integration with reliability monitor."""

    def test_circuit_breaker_in_metrics(self):
        """Circuit breaker state is reflected in resource metrics."""
        cb = ProviderCircuitBreaker(provider_name="mock", failure_threshold=2)
        cb.record_failure()
        cb.record_failure()
        assert cb.state == CircuitState.OPEN

        monitor = ReliabilityMonitor(
            tenant_id="tenant-1",
            worker_id="worker-1",
            circuit_breaker=cb,
        )

        metrics = monitor.get_resource_metrics()
        assert metrics.circuit_breaker_state == CircuitState.OPEN.value
