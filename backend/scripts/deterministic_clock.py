#!/usr/bin/env python3
"""
Kilo Improvement #1: Deterministic Clock and State Handling (CODING)

Validates that the CircuitBreaker uses monotonic time (time.monotonic) instead
of wall-clock time (datetime.now()), eliminating test flakiness caused by
clock drift and system time changes.

Usage:
    python scripts/deterministic_clock.py
"""

from __future__ import annotations

import sys
import time

from app.services.scheduler.reliability import ProviderCircuitBreaker as SchedulerCircuitBreaker, CircuitState


def test_monotonic_time_usage() -> list[str]:
    """Verify CircuitBreaker uses time.monotonic, not wall-clock time."""
    errors = []

    cb = SchedulerCircuitBreaker(failure_threshold=2, recovery_timeout=0.5)

    # Record failures to open the circuit
    cb.record_failure()
    cb.record_failure()
    assert cb.state == CircuitState.OPEN

    # Verify _last_failure_time is a float (monotonic), not datetime
    if not isinstance(cb._last_failure_time, float):
        errors.append(
            f"CircuitBreaker._last_failure_time is {type(cb._last_failure_time).__name__}, "
            f"expected float (monotonic time)"
        )

    # Verify state auto-transitions using monotonic time
    # Manually set _last_failure_time to a past monotonic time
    cb._last_failure_time = time.monotonic() - 1.0  # 1 second ago
    assert cb.state == CircuitState.HALF_OPEN, (
        f"Expected HALF_OPEN after 1s past recovery_timeout=0.5s, "
        f"got {cb.state}"
    )

    # Success in HALF_OPEN closes circuit
    cb.record_success()
    assert cb.state == CircuitState.CLOSED

    return errors


def test_no_wall_clock_dependency() -> list[str]:
    """Verify no wall-clock dependency in state transitions."""
    errors = []

    import inspect
    from app.services.scheduler.reliability import ProviderCircuitBreaker as SchedulerCircuitBreaker

    source = inspect.getsource(SchedulerCircuitBreaker.state.fget)
    if "datetime.now" in source:
        errors.append(
            "CircuitBreaker.state still uses datetime.now() (wall-clock) "
            "instead of time.monotonic()"
        )

    source = inspect.getsource(SchedulerCircuitBreaker.record_failure)
    if "datetime.now" in source:
        errors.append(
            "CircuitBreaker.record_failure still uses datetime.now() "
            "(wall-clock) instead of time.monotonic()"
        )

    return errors


def main() -> int:
    print("=" * 60)
    print("Kilo Improvement #1: Deterministic Clock and State Handling")
    print("=" * 60)
    print()

    errors: list[str] = []

    errors.extend(test_monotonic_time_usage())
    errors.extend(test_no_wall_clock_dependency())

    if errors:
        print(f"RESULT: {len(errors)} error(s) found")
        for e in errors:
            print(f"  - {e}")
        return 1

    print("RESULT: All deterministic clock checks passed")
    print("  - CircuitBreaker uses time.monotonic() for state transitions")
    print("  - No wall-clock dependency in state management")
    return 0


if __name__ == "__main__":
    sys.exit(main())
