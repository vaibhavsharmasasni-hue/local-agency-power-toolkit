"""
Async Profiling - Kilo Area 3
Provides async-specific profiling including event loop analysis.
"""

import asyncio
import time
import uuid
from typing import Dict, Any, List, Optional, Callable
from dataclasses import dataclass, field
from datetime import datetime, timezone
from contextlib import asynccontextmanager
from functools import wraps
import logging

logger = logging.getLogger(__name__)


@dataclass
class AsyncProfileResult:
    """Result of async profiling."""
    profile_id: str
    name: str
    start_time: datetime
    end_time: Optional[datetime] = None
    duration_seconds: float = 0.0
    tasks_created: int = 0
    tasks_completed: int = 0
    tasks_pending: int = 0
    total_await_time: float = 0.0
    max_await_time: float = 0.0
    await_counts: Dict[str, int] = field(default_factory=dict)
    slow_awaits: List[Dict[str, Any]] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "profile_id": self.profile_id,
            "name": self.name,
            "start_time": self.start_time.isoformat(),
            "end_time": self.end_time.isoformat() if self.end_time else None,
            "duration_seconds": self.duration_seconds,
            "tasks_created": self.tasks_created,
            "tasks_completed": self.tasks_completed,
            "tasks_pending": self.tasks_pending,
            "total_await_time": self.total_await_time,
            "max_await_time": self.max_await_time,
            "await_counts": self.await_counts,
            "slow_awaits": self.slow_awaits,
        }


class AsyncProfiler:
    """
    Profiler for async code - tracks task creation, await times, and event loop behavior.
    """

    def __init__(self, slow_threshold: float = 0.1):
        self.slow_threshold = slow_threshold
        self._profiles: Dict[str, AsyncProfileResult] = {}
        self._active_profile: Optional[AsyncProfileResult] = None
        self._task_factory_original = None
        self._await_hooks: List[Callable] = []

    @asynccontextmanager
    async def profile(self, name: str = "async_profile"):
        """Context manager for profiling async code."""
        profile_id = str(uuid.uuid4())

        result = AsyncProfileResult(
            profile_id=profile_id,
            name=name,
            start_time=datetime.now(timezone.utc),
        )

        self._active_profile = result
        self._profiles[profile_id] = result

        # Install task factory to track task creation
        loop = asyncio.get_event_loop()
        self._task_factory_original = loop.get_task_factory()
        loop.set_task_factory(self._tracking_task_factory)

        try:
            yield result
        finally:
            # Restore original task factory
            loop.set_task_factory(self._task_factory_original)

            result.end_time = datetime.now(timezone.utc)
            result.duration_seconds = (result.end_time - result.start_time).total_seconds()

            # Calculate pending tasks
            all_tasks = asyncio.all_tasks(loop)
            result.tasks_pending = sum(1 for t in all_tasks if not t.done())

            # Sort slow awaits
            result.slow_awaits.sort(key=lambda x: x["duration"], reverse=True)
            result.slow_awaits = result.slow_awaits[:20]

            self._active_profile = None
            logger.info(f"Async profile completed: {name} ({result.duration_seconds:.3f}s)")

    def _tracking_task_factory(self, loop: asyncio.AbstractEventLoop, coro) -> asyncio.Task:
        """Track task creation."""
        if self._active_profile:
            self._active_profile.tasks_created += 1

        task = asyncio.Task(coro, loop=loop)

        # Wrap to track completion
        original_done = task.add_done_callback

        def track_done(fut):
            if self._active_profile:
                self._active_profile.tasks_completed += 1

        task.add_done_callback(track_done)

        return task

    def track_await(self, awaitable_name: str):
        """Decorator/context manager to track await times."""
        @asynccontextmanager
        async def tracker():
            start = time.perf_counter()
            try:
                yield
            finally:
                duration = time.perf_counter() - start
                if self._active_profile:
                    self._active_profile.total_await_time += duration
                    self._active_profile.max_await_time = max(
                        self._active_profile.max_await_time, duration
                    )
                    self._active_profile.await_counts[awaitable_name] = (
                        self._active_profile.await_counts.get(awaitable_name, 0) + 1
                    )

                    if duration > self.slow_threshold:
                        self._active_profile.slow_awaits.append({
                            "awaitable": awaitable_name,
                            "duration": duration,
                            "timestamp": datetime.now(timezone.utc).isoformat(),
                        })

        return tracker()

    def profile_coro(self, name: str = None):
        """Decorator to profile a coroutine."""
        def decorator(func: Callable) -> Callable:
            profile_name = name or f"{func.__module__}.{func.__qualname__}"

            @wraps(func)
            async def wrapper(*args, **kwargs):
                async with self.profile(profile_name):
                    async with self.track_await(profile_name):
                        return await func(*args, **kwargs)

            return wrapper
        return decorator


class EventLoopProfiler:
    """
    Profiles event loop metrics - latency, callback counts, etc.
    """

    def __init__(self):
        self._running = False
        self._metrics: Dict[str, Any] = {}
        self._task: Optional[asyncio.Task] = None

    async def start(self, interval: float = 1.0) -> None:
        """Start event loop profiling."""
        self._running = True
        self._metrics = {
            "start_time": datetime.now(timezone.utc),
            "samples": [],
            "interval": interval,
        }
        self._task = asyncio.create_task(self._profile_loop(interval))

    async def stop(self) -> Dict[str, Any]:
        """Stop profiling and return metrics."""
        self._running = False
        if self._task:
            await self._task

        self._metrics["end_time"] = datetime.now(timezone.utc)
        self._metrics["duration"] = (
            self._metrics["end_time"] - self._metrics["start_time"]
        ).total_seconds()

        return self._compute_summary()

    async def _profile_loop(self, interval: float) -> None:
        """Profile the event loop at regular intervals."""
        loop = asyncio.get_event_loop()

        while self._running:
            # Get event loop metrics
            pending = len(asyncio.all_tasks(loop))

            # Get loop's internal metrics if available
            try:
                # Python 3.11+
                loop_metrics = {
                    "time": time.time(),
                    "pending_tasks": pending,
                    "running_tasks": sum(1 for t in asyncio.all_tasks(loop) if not t.done()),
                }

                if hasattr(loop, "_ready"):
                    loop_metrics["ready_callbacks"] = len(loop._ready)

                if hasattr(loop, "_scheduled"):
                    loop_metrics["scheduled_callbacks"] = len(loop._scheduled)

            except Exception:
                loop_metrics = {
                    "time": time.time(),
                    "pending_tasks": pending,
                }

            self._metrics["samples"].append(loop_metrics)
            await asyncio.sleep(interval)

    def _compute_summary(self) -> Dict[str, Any]:
        """Compute summary statistics."""
        samples = self._metrics.get("samples", [])
        if not samples:
            return {"error": "No samples collected"}

        return {
            "duration_seconds": self._metrics.get("duration", 0),
            "sample_count": len(samples),
            "avg_pending_tasks": sum(s.get("pending_tasks", 0) for s in samples) / len(samples),
            "max_pending_tasks": max(s.get("pending_tasks", 0) for s in samples),
            "avg_ready_callbacks": sum(s.get("ready_callbacks", 0) for s in samples) / len(samples),
            "max_ready_callbacks": max(s.get("ready_callbacks", 0) for s in samples),
            "samples": samples[-100:],  # Last 100 samples
        }


# Global async profiler
_async_profiler: Optional[AsyncProfiler] = None
_event_loop_profiler: Optional[EventLoopProfiler] = None


def get_async_profiler() -> AsyncProfiler:
    """Get the global async profiler."""
    global _async_profiler
    if _async_profiler is None:
        _async_profiler = AsyncProfiler()
    return _async_profiler


def get_event_loop_profiler() -> EventLoopProfiler:
    """Get the global event loop profiler."""
    global _event_loop_profiler
    if _event_loop_profiler is None:
        _event_loop_profiler = EventLoopProfiler()
    return _event_loop_profiler


def set_async_profiler(profiler: AsyncProfiler) -> None:
    """Set the global async profiler."""
    global _async_profiler
    _async_profiler = profiler