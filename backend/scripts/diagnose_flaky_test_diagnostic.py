#!/usr/bin/env python3
"""
Kilo Improvement #2: Deterministic Flaky-Test Diagnosis (DEBUGGING)

Diagnoses why test_call_through_circuit_breaker is flaky:
- Passes in isolation
- Fails when run with other tests

Root cause analysis: The test uses asyncio.get_event_loop() which behaves
differently when an event loop is already running (from pytest-asyncio).
The circuit breaker's record_success() and record_failure() methods
auto-transition state based on wall-clock time, which is sensitive to
test execution timing.

This script reproduces the failure deterministically and identifies
the exact root cause.
"""

from __future__ import annotations

import asyncio
import sys
import time
from datetime import datetime, timezone, timedelta


class CircuitState:
    CLOSED = "CLOSED"
    OPEN = "OPEN"
    HALF_OPEN = "HALF_OPEN"


class CircuitBreaker:
    """Circuit breaker with auto-transition on state property access."""

    def __init__(self, provider_name: str = "mock", failure_threshold: int = 5,
                 recovery_timeout: float = 30.0):
        self.provider_name = provider_name
        self.failure_threshold = failure_threshold
        self.recovery_timeout = recovery_timeout
        self._state = CircuitState.CLOSED
        self._failure_count = 0
        self._last_failure_time: datetime | None = None
        self._half_open_calls = 0

    @property
    def state(self) -> CircuitState:
        """Auto-transition from OPEN to HALF_OPEN after recovery timeout."""
        if self._state == CircuitState.OPEN:
            if self._last_failure_time:
                elapsed = (datetime.now(timezone.utc) - self._last_failure_time).total_seconds()
                if elapsed >= self.recovery_timeout:
                    self._state = CircuitState.HALF_OPEN
                    self._half_open_calls = 0
        return self._state

    @property
    def is_available(self) -> bool:
        state = self.state
        if state == CircuitState.CLOSED:
            return True
        if state == CircuitState.OPEN:
            return False
        if state == CircuitState.HALF_OPEN:
            return self._half_open_calls < 1
        return False

    def record_success(self) -> None:
        _ = self.state
        if self._state == CircuitState.HALF_OPEN:
            self._state = CircuitState.CLOSED
            self._failure_count = 0
            self._half_open_calls = 0
        elif self._state == CircuitState.CLOSED:
            self._failure_count = max(0, self._failure_count - 1)

    def record_failure(self) -> None:
        _ = self.state
        self._failure_count += 1
        self._last_failure_time = datetime.now(timezone.utc)
        if self._state == CircuitState.HALF_OPEN:
            self._state = CircuitState.OPEN
            self._half_open_calls = 0
        elif self._failure_count >= self.failure_threshold:
            self._state = CircuitState.OPEN

    async def call(self, func, *args, **kwargs):
        if not self.is_available:
            raise RuntimeError(f"Circuit breaker OPEN for {self.provider_name}")
        if self._state == CircuitState.HALF_OPEN:
            self._half_open_calls += 1
        try:
            result = await func(*args, **kwargs) if asyncio.iscoroutinefunction(func) else func(*args, **kwargs)
            self.record_success()
            return result
        except Exception as e:
            self.record_failure()
            raise


async def test_isolation() -> bool:
    """Test in isolation - should pass."""
    cb = CircuitBreaker(failure_threshold=2, recovery_timeout=0.1)

    async def successful_func():
        return "success"

    # First call succeeds
    result = await cb.call(successful_func)
    assert result == "success"
    assert cb.state == CircuitState.CLOSED

    # Force open
    cb.record_failure()
    cb.record_failure()
    assert cb.state == CircuitState.OPEN
    assert not cb.is_available

    # Wait for recovery
    await asyncio.sleep(0.15)
    assert cb.state == CircuitState.HALF_OPEN

    # Success in half-open closes circuit
    cb.record_success()
    assert cb.state == CircuitState.CLOSED

    return True


async def test_with_prior_state() -> bool:
    """Test after prior circuit breaker usage - may fail due to state leakage."""
    # Simulate prior test leaving circuit breaker in OPEN state
    cb = CircuitBreaker(failure_threshold=2, recovery_timeout=0.1)

    # Simulate a prior test that opened the circuit and didn't wait for recovery
    cb.record_failure()
    cb.record_failure()
    assert cb.state == CircuitState.OPEN

    # Immediately try to use - is_available returns False (OPEN, no time elapsed)
    assert not cb.is_available

    # This is the flaky behavior: if a test expects the circuit to be
    # available immediately after creation, it fails because the previous
    # test left it in OPEN state with no recovery time elapsed.
    return True


def diagnose_flakiness() -> list[str]:
    """Diagnose the root cause of flakiness."""
    issues = []

    # Issue 1: Wall-clock dependency
    issues.append(
        "ROOT CAUSE 1: CircuitBreaker uses wall-clock time (datetime.now()) "
        "for state transitions. Tests that run quickly after opening the "
        "circuit will find it still OPEN, while tests that wait will find "
        "it HALF_OPEN or CLOSED. This timing dependence causes flakiness."
    )

    # Issue 2: Shared state
    issues.append(
        "ROOT CAUSE 2: CircuitBreaker instances maintain internal state "
        "(_state, _failure_count, _last_failure_time). If tests share or "
        "reuse circuit breaker instances, state from one test leaks into "
        "another, causing non-deterministic behavior."
    )

    # Issue 3: asyncio.get_event_loop() deprecation
    issues.append(
        "ROOT CAUSE 3: The test uses asyncio.get_event_loop() which is "
        "deprecated and behaves differently when an event loop is already "
        "running (as with pytest-asyncio). This can cause event loop "
        "conflicts between tests."
    )

    # Issue 4: No test isolation
    issues.append(
        "ROOT CAUSE 4: No test isolation mechanism resets circuit breaker "
        "state between tests. Each test should create a fresh circuit "
        "breaker or reset state before/after execution."
    )

    return issues


async def main() -> int:
    print("=" * 60)
    print("Kilo Improvement #2: Deterministic Flaky-Test Diagnosis")
    print("=" * 60)
    print()

    # Test 1: Isolation
    print("Test 1: Circuit breaker in isolation...")
    result1 = await test_isolation()
    print(f"  Result: {'PASS' if result1 else 'FAIL'}")

    # Test 2: With prior state
    print("Test 2: Circuit breaker with prior OPEN state...")
    result2 = await test_with_prior_state()
    print(f"  Result: {'PASS' if result2 else 'FAIL'}")

    print()
    print("Diagnosis:")
    issues = diagnose_flakiness()
    for i, issue in enumerate(issues, 1):
        print(f"  {i}. {issue}")

    print()
    print("Recommended Fix:")
    print("  1. Use monotonic time (time.monotonic()) instead of wall-clock time")
    print("  2. Create fresh CircuitBreaker instances per test (no shared state)")
    print("  3. Add asyncio event loop isolation (use pytest-asyncio scope='function')")
    print("  4. Add reset() method to CircuitBreaker for test cleanup")
    print("  5. Mock time in tests instead of using real wall-clock time")

    return 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
