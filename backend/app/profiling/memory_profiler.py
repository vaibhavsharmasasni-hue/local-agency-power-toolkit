"""
Memory Profiling - Kilo Area 3
Provides memory profiling with leak detection and allocation tracking.
"""

import tracemalloc
import gc
import asyncio
import uuid
import time
from typing import Dict, Any, List, Optional, Tuple
from dataclasses import dataclass, field
from datetime import datetime, timezone
from contextlib import asynccontextmanager
import logging

logger = logging.getLogger(__name__)


@dataclass
class MemorySnapshot:
    """A memory snapshot with allocation details."""
    timestamp: datetime
    current_mb: float
    peak_mb: float
    allocations: int
    top_allocations: List[Dict[str, Any]]


@dataclass
class MemoryProfileResult:
    """Result of memory profiling."""
    profile_id: str
    name: str
    start_time: datetime
    end_time: Optional[datetime] = None
    duration_seconds: float = 0.0
    start_memory_mb: float = 0.0
    end_memory_mb: float = 0.0
    peak_memory_mb: float = 0.0
    memory_growth_mb: float = 0.0
    snapshots: List[MemorySnapshot] = field(default_factory=list)
    top_leaks: List[Dict[str, Any]] = field(default_factory=list)
    gc_stats: Dict[str, int] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "profile_id": self.profile_id,
            "name": self.name,
            "start_time": self.start_time.isoformat(),
            "end_time": self.end_time.isoformat() if self.end_time else None,
            "duration_seconds": self.duration_seconds,
            "start_memory_mb": self.start_memory_mb,
            "end_memory_mb": self.end_memory_mb,
            "peak_memory_mb": self.peak_memory_mb,
            "memory_growth_mb": self.memory_growth_mb,
            "snapshots_count": len(self.snapshots),
            "top_leaks": self.top_leaks,
            "gc_stats": self.gc_stats,
        }


class MemoryProfiler:
    """
    Memory profiler using tracemalloc for allocation tracking.
    """

    def __init__(self, snapshot_interval: float = 1.0, top_n: int = 20):
        self.snapshot_interval = snapshot_interval
        self.top_n = top_n
        self._profiles: Dict[str, MemoryProfileResult] = {}
        self._active_profile: Optional[MemoryProfileResult] = None
        self._tracing = False
        self._snapshot_task: Optional[asyncio.Task] = None

    @asynccontextmanager
    async def profile(self, name: str = "memory_profile"):
        """Context manager for memory profiling."""
        profile_id = str(uuid.uuid4())

        # Start tracemalloc
        tracemalloc.start()
        self._tracing = True

        # Force GC for clean baseline
        gc.collect()

        start_snapshot = tracemalloc.take_snapshot()
        start_mem = self._get_memory_mb()

        result = MemoryProfileResult(
            profile_id=profile_id,
            name=name,
            start_time=datetime.now(timezone.utc),
            start_memory_mb=start_mem,
        )

        self._active_profile = result
        self._profiles[profile_id] = result

        # Start periodic snapshots
        self._snapshot_task = asyncio.create_task(self._snapshot_loop())

        try:
            yield result
        finally:
            # Stop snapshots
            self._tracing = False
            if self._snapshot_task:
                self._snapshot_task.cancel()
                try:
                    await self._snapshot_task
                except asyncio.CancelledError:
                    pass

            # Final snapshot
            gc.collect()
            end_snapshot = tracemalloc.take_snapshot()
            end_mem = self._get_memory_mb()

            # Compare snapshots for leaks
            result.end_time = datetime.now(timezone.utc)
            result.duration_seconds = (result.end_time - result.start_time).total_seconds()
            result.end_memory_mb = end_mem
            result.peak_memory_mb = tracemalloc.get_traced_memory()[1] / (1024 * 1024)
            result.memory_growth_mb = end_mem - start_mem

            # Analyze leaks
            result.top_leaks = self._analyze_leaks(start_snapshot, end_snapshot)

            # GC stats
            result.gc_stats = {
                "collections": gc.get_count(),
                "threshold": gc.get_threshold(),
            }

            tracemalloc.stop()
            self._tracing = False
            self._active_profile = None

            logger.info(
                f"Memory profile completed: {name} "
                f"(growth: {result.memory_growth_mb:.2f}MB, peak: {result.peak_memory_mb:.2f}MB)"
            )

    async def _snapshot_loop(self) -> None:
        """Take periodic memory snapshots."""
        while self._tracing:
            try:
                await asyncio.sleep(self.snapshot_interval)

                if not self._tracing or not self._active_profile:
                    break

                snapshot = tracemalloc.take_snapshot()
                current_mem = self._get_memory_mb()
                peak_mem = tracemalloc.get_traced_memory()[1] / (1024 * 1024)

                # Get top allocations
                top_stats = snapshot.statistics("lineno")[:self.top_n]
                top_allocations = [
                    {
                        "file": str(stat.traceback),
                        "size_mb": stat.size / (1024 * 1024),
                        "count": stat.count,
                    }
                    for stat in top_stats
                ]

                self._active_profile.snapshots.append(MemorySnapshot(
                    timestamp=datetime.now(timezone.utc),
                    current_mb=current_mem,
                    peak_mb=peak_mem,
                    allocations=sum(s.count for s in top_stats),
                    top_allocations=top_allocations,
                ))

            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error(f"Memory snapshot error: {e}")

    def _get_memory_mb(self) -> float:
        """Get current process memory in MB."""
        import psutil
        process = psutil.Process()
        return process.memory_info().rss / (1024 * 1024)

    def _analyze_leaks(
        self,
        start_snapshot: tracemalloc.Snapshot,
        end_snapshot: tracemalloc.Snapshot,
    ) -> List[Dict[str, Any]]:
        """Analyze memory growth between snapshots."""
        # Compare snapshots
        top_stats = end_snapshot.compare_to(start_snapshot, "lineno")

        leaks = []
        for stat in top_stats[:self.top_n]:
            if stat.size_diff > 0:  # Only growth
                leaks.append({
                    "file": str(stat.traceback),
                    "size_diff_mb": stat.size_diff / (1024 * 1024),
                    "count_diff": stat.count_diff,
                    "size_mb": stat.size / (1024 * 1024),
                    "count": stat.count,
                })

        return leaks

    def take_snapshot(self) -> MemorySnapshot:
        """Take a manual memory snapshot."""
        if not self._tracing:
            tracemalloc.start()

        gc.collect()
        snapshot = tracemalloc.take_snapshot()
        current_mem = self._get_memory_mb()
        peak_mem = tracemalloc.get_traced_memory()[1] / (1024 * 1024)

        top_stats = snapshot.statistics("lineno")[:self.top_n]
        top_allocations = [
            {
                "file": str(stat.traceback),
                "size_mb": stat.size / (1024 * 1024),
                "count": stat.count,
            }
            for stat in top_stats
        ]

        return MemorySnapshot(
            timestamp=datetime.now(timezone.utc),
            current_mb=current_mem,
            peak_mb=peak_mem,
            allocations=sum(s.count for s in top_stats),
            top_allocations=top_allocations,
        )

    def get_profile(self, profile_id: str) -> Optional[MemoryProfileResult]:
        """Get a profile result by ID."""
        return self._profiles.get(profile_id)

    def list_profiles(self) -> List[MemoryProfileResult]:
        """List all profiles."""
        return list(self._profiles.values())

    def clear_profiles(self) -> None:
        """Clear all profiles."""
        self._profiles.clear()


class AllocationTracker:
    """
    Tracks allocations for specific object types.
    """

    def __init__(self):
        self._tracked_types: Dict[str, List[Any]] = {}
        self._weakrefs = {}

    def track_type(self, type_name: str, obj: Any) -> None:
        """Track an object instance."""
        import weakref
        if type_name not in self._tracked_types:
            self._tracked_types[type_name] = []

        ref = weakref.ref(obj)
        self._tracked_types[type_name].append(ref)

    def get_live_count(self, type_name: str) -> int:
        """Get count of live tracked objects."""
        if type_name not in self._tracked_types:
            return 0

        live = 0
        for ref in self._tracked_types[type_name]:
            if ref() is not None:
                live += 1

        return live

    def get_all_counts(self) -> Dict[str, int]:
        """Get counts for all tracked types."""
        return {k: self.get_live_count(k) for k in self._tracked_types}

    def clear(self) -> None:
        """Clear all tracking."""
        self._tracked_types.clear()


# Global memory profiler
_memory_profiler: Optional[MemoryProfiler] = None
_allocation_tracker: Optional[AllocationTracker] = None


def get_memory_profiler() -> MemoryProfiler:
    """Get the global memory profiler."""
    global _memory_profiler
    if _memory_profiler is None:
        _memory_profiler = MemoryProfiler()
    return _memory_profiler


def get_allocation_tracker() -> AllocationTracker:
    """Get the global allocation tracker."""
    global _allocation_tracker
    if _allocation_tracker is None:
        _allocation_tracker = AllocationTracker()
    return _allocation_tracker


def set_memory_profiler(profiler: MemoryProfiler) -> None:
    """Set the global memory profiler."""
    global _memory_profiler
    _memory_profiler = profiler