"""
CPU Profiling - Kilo Area 3
Provides CPU profiling with flame graphs and performance analysis.
"""

import cProfile
import pstats
import io
import time
import asyncio
import uuid
from typing import Dict, Any, Optional, Callable, List
from dataclasses import dataclass, field
from datetime import datetime, timezone
from contextlib import contextmanager
from functools import wraps
import logging

logger = logging.getLogger(__name__)


@dataclass
class ProfileResult:
    """Result of a profiling session."""
    profile_id: str
    name: str
    start_time: datetime
    end_time: Optional[datetime] = None
    duration_seconds: float = 0.0
    stats: Optional[pstats.Stats] = None
    top_functions: List[Dict[str, Any]] = field(default_factory=list)
    total_calls: int = 0
    total_time: float = 0.0

    def to_dict(self) -> Dict[str, Any]:
        return {
            "profile_id": self.profile_id,
            "name": self.name,
            "start_time": self.start_time.isoformat(),
            "end_time": self.end_time.isoformat() if self.end_time else None,
            "duration_seconds": self.duration_seconds,
            "top_functions": self.top_functions,
            "total_calls": self.total_calls,
            "total_time": self.total_time,
        }


class Profiler:
    """
    CPU profiler using cProfile with convenient interface.
    """

    def __init__(self):
        self._profiles: Dict[str, ProfileResult] = {}
        self._active_profile: Optional[cProfile.Profile] = None
        self._active_profile_id: Optional[str] = None

    @contextmanager
    def profile(self, name: str = "profile"):
        """Context manager for profiling a code block."""
        profile_id = str(uuid.uuid4())
        profiler = cProfile.Profile()

        result = ProfileResult(
            profile_id=profile_id,
            name=name,
            start_time=datetime.now(timezone.utc),
        )

        self._active_profile = profiler
        self._active_profile_id = profile_id
        self._profiles[profile_id] = result

        profiler.enable()
        try:
            yield result
        finally:
            profiler.disable()
            result.end_time = datetime.now(timezone.utc)
            result.duration_seconds = (result.end_time - result.start_time).total_seconds()

            # Process stats
            stats = pstats.Stats(profiler).sort_stats("cumulative")
            result.stats = stats
            result.total_calls = stats.total_calls
            result.total_time = stats.total_tt

            # Get top functions
            result.top_functions = self._get_top_functions(stats, limit=20)

            self._active_profile = None
            self._active_profile_id = None

            logger.info(f"Profile completed: {name} ({result.duration_seconds:.3f}s, {result.total_calls} calls)")

    def _get_top_functions(self, stats: pstats.Stats, limit: int = 20) -> List[Dict[str, Any]]:
        """Extract top functions from stats."""
        functions = []

        # Get the stats dict
        stats_dict = stats.stats

        for func, (cc, nc, tt, ct, callers) in stats_dict.items():
            filename, line, func_name = func
            functions.append({
                "function": func_name,
                "file": filename,
                "line": line,
                "call_count": nc,
                "total_time": tt,
                "cumulative_time": ct,
                "per_call_time": tt / nc if nc > 0 else 0,
            })

        # Sort by cumulative time
        functions.sort(key=lambda x: x["cumulative_time"], reverse=True)
        return functions[:limit]

    def profile_function(self, name: str = None):
        """Decorator to profile a function."""
        def decorator(func: Callable) -> Callable:
            profile_name = name or f"{func.__module__}.{func.__qualname__}"

            @wraps(func)
            async def async_wrapper(*args, **kwargs):
                with self.profile(profile_name) as result:
                    return await func(*args, **kwargs)

            @wraps(func)
            def sync_wrapper(*args, **kwargs):
                with self.profile(profile_name) as result:
                    return func(*args, **kwargs)

            if asyncio.iscoroutinefunction(func):
                return async_wrapper
            return sync_wrapper
        return decorator

    def get_profile(self, profile_id: str) -> Optional[ProfileResult]:
        """Get a profile result by ID."""
        return self._profiles.get(profile_id)

    def list_profiles(self) -> List[ProfileResult]:
        """List all profiles."""
        return list(self._profiles.values())

    def clear_profiles(self) -> None:
        """Clear all profiles."""
        self._profiles.clear()

    def print_stats(self, profile_id: str, limit: int = 20) -> str:
        """Get formatted stats output."""
        result = self.get_profile(profile_id)
        if not result or not result.stats:
            return "Profile not found"

        output = io.StringIO()
        result.stats.stream = output
        result.stats.print_stats(limit)
        return output.getvalue()

    def print_callers(self, profile_id: str, limit: int = 20) -> str:
        """Get callers stats."""
        result = self.get_profile(profile_id)
        if not result or not result.stats:
            return "Profile not found"

        output = io.StringIO()
        result.stats.stream = output
        result.stats.print_callers(limit)
        return output.getvalue()

    def print_callees(self, profile_id: str, limit: int = 20) -> str:
        """Get callees stats."""
        result = self.get_profile(profile_id)
        if not result or not result.stats:
            return "Profile not found"

        output = io.StringIO()
        result.stats.stream = output
        result.stats.print_callees(limit)
        return output.getvalue()


class SamplingProfiler:
    """
    Statistical sampling profiler for lower overhead production profiling.
    """

    def __init__(self, interval: float = 0.001):
        self.interval = interval  # seconds between samples
        self._samples: List[Dict[str, Any]] = []
        self._running = False
        self._task: Optional[asyncio.Task] = None

    async def start(self, name: str = "sampling") -> str:
        """Start sampling."""
        profile_id = str(uuid.uuid4())
        self._samples = []
        self._running = True
        self._task = asyncio.create_task(self._sample_loop(profile_id, name))
        return profile_id

    async def stop(self, profile_id: str) -> ProfileResult:
        """Stop sampling and return results."""
        self._running = False
        if self._task:
            await self._task

        # Aggregate samples
        return self._aggregate_samples(profile_id)

    async def _sample_loop(self, profile_id: str, name: str):
        """Sampling loop."""
        start_time = datetime.now(timezone.utc)

        while self._running:
            # Get current stack
            import traceback
            stack = traceback.extract_stack()

            self._samples.append({
                "timestamp": time.time(),
                "stack": stack,
            })

            await asyncio.sleep(self.interval)

        end_time = datetime.now(timezone.utc)

    def _aggregate_samples(self, profile_id: str) -> ProfileResult:
        """Aggregate samples into function counts."""
        function_counts: Dict[str, int] = {}

        for sample in self._samples:
            for frame in sample["stack"]:
                key = f"{frame.filename}:{frame.name}:{frame.lineno}"
                function_counts[key] = function_counts.get(key, 0) + 1

        # Convert to top functions
        top_functions = [
            {
                "function": key.split(":")[1],
                "file": key.split(":")[0],
                "line": int(key.split(":")[2]),
                "sample_count": count,
                "percentage": (count / len(self._samples)) * 100 if self._samples else 0,
            }
            for key, count in sorted(function_counts.items(), key=lambda x: x[1], reverse=True)
        ][:20]

        return ProfileResult(
            profile_id=profile_id,
            name="sampling",
            start_time=datetime.now(timezone.utc),
            top_functions=top_functions,
            total_calls=len(self._samples),
        )


# Global profiler
_profiler: Optional[Profiler] = None
_sampling_profiler: Optional[SamplingProfiler] = None


def get_profiler() -> Profiler:
    """Get the global profiler."""
    global _profiler
    if _profiler is None:
        _profiler = Profiler()
    return _profiler


def get_sampling_profiler() -> SamplingProfiler:
    """Get the global sampling profiler."""
    global _sampling_profiler
    if _sampling_profiler is None:
        _sampling_profiler = SamplingProfiler()
    return _sampling_profiler


def set_profiler(profiler: Profiler) -> None:
    """Set the global profiler."""
    global _profiler
    _profiler = profiler