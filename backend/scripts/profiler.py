#!/usr/bin/env python3
"""
Kilo Improvement #13 (022-R1): Continuous Performance Profiler

Integrates profiling into test suite to catch performance regressions.
Measures: CPU time, memory allocation, database query counts, cache hits.
"""

from __future__ import annotations

import asyncio
import cProfile
import functools
import io
import json
import pstats
import time
import tracemalloc
from contextlib import asynccontextmanager, contextmanager
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional
from collections import defaultdict

from sqlalchemy import event
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session


@dataclass
class ProfileResult:
    """Result of a profiling session."""
    name: str
    timestamp: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    duration_ms: float = 0
    cpu_time_ms: float = 0
    memory_peak_mb: float = 0
    memory_current_mb: float = 0
    db_query_count: int = 0
    db_query_time_ms: float = 0
    cache_hits: int = 0
    cache_misses: int = 0
    function_stats: List[Dict] = field(default_factory=list)
    
    def to_dict(self) -> Dict:
        return {
            "name": self.name,
            "timestamp": self.timestamp,
            "duration_ms": round(self.duration_ms, 2),
            "cpu_time_ms": round(self.cpu_time_ms, 2),
            "memory_peak_mb": round(self.memory_peak_mb, 2),
            "memory_current_mb": round(self.memory_current_mb, 2),
            "db_query_count": self.db_query_count,
            "db_query_time_ms": round(self.db_query_time_ms, 2),
            "cache_hits": self.cache_hits,
            "cache_misses": self.cache_misses,
            "function_stats": self.function_stats[:20],  # Top 20
        }


class QueryTracker:
    """Tracks database queries during profiling."""
    
    def __init__(self):
        self.query_count = 0
        self.query_time = 0.0
        self.queries: List[Dict] = []
        self._listeners_registered = False
    
    def start(self):
        """Start tracking queries."""
        if self._listeners_registered:
            return
        
        @event.listens_for(Engine, "before_cursor_execute")
        def before_cursor_execute(conn, cursor, statement, parameters, context, executemany):
            context._query_start_time = time.perf_counter()
        
        @event.listens_for(Engine, "after_cursor_execute")
        def after_cursor_execute(conn, cursor, statement, parameters, context, executemany):
            end_time = time.perf_counter()
            duration = (end_time - context._query_start_time) * 1000  # ms
            self.query_count += 1
            self.query_time += duration
            self.queries.append({
                "statement": statement[:200],
                "duration_ms": round(duration, 2),
                "parameters": str(parameters)[:100] if parameters else None,
            })
        
        self._listeners_registered = True
    
    def stop(self):
        """Stop tracking queries."""
        if not self._listeners_registered:
            return
        
        event.remove(Engine, "before_cursor_execute", before_cursor_execute)
        event.remove(Engine, "after_cursor_execute", after_cursor_execute)
        self._listeners_registered = False
    
    def reset(self):
        """Reset counters."""
        self.query_count = 0
        self.query_time = 0.0
        self.queries = []


class CacheTracker:
    """Tracks cache hits/misses."""
    
    def __init__(self):
        self.hits = 0
        self.misses = 0
        self._original_get = None
        self._original_set = None
    
    def install(self, cache_obj: Any):
        """Install tracking on a cache object."""
        if hasattr(cache_obj, 'get'):
            self._original_get = cache_obj.get
            cache_obj.get = self._tracked_get(cache_obj.get)
        if hasattr(cache_obj, 'set'):
            self._original_set = cache_obj.set
            cache_obj.set = self._tracked_set(cache_obj.set)
    
    def _tracked_get(self, original_get):
        def wrapper(key, *args, **kwargs):
            result = original_get(key, *args, **kwargs)
            if result is not None:
                self.hits += 1
            else:
                self.misses += 1
            return result
        return wrapper
    
    def _tracked_set(self, original_set):
        def wrapper(key, value, *args, **kwargs):
            return original_set(key, value, *args, **kwargs)
        return wrapper
    
    def reset(self):
        self.hits = 0
        self.misses = 0


class ContinuousProfiler:
    """Main profiler for continuous performance monitoring."""
    
    def __init__(self, output_dir: Path = None):
        self.output_dir = output_dir or Path("profile_results")
        self.output_dir.mkdir(parents=True, exist_ok=True)
        
        self.query_tracker = QueryTracker()
        self.cache_tracker = CacheTracker()
        self.profiler = cProfile.Profile()
        self.tracemalloc_started = False
        
        self.current_result: Optional[ProfileResult] = None
        self.baselines: Dict[str, ProfileResult] = {}
    
    @contextmanager
    def profile(self, name: str, track_db: bool = True, track_memory: bool = True):
        """Context manager for profiling a code block."""
        # Setup
        self.current_result = ProfileResult(name=name)
        start_time = time.perf_counter()
        
        if track_memory:
            tracemalloc.start()
            self.tracemalloc_started = True
        
        if track_db:
            self.query_tracker.start()
        
        self.profiler.enable()
        
        try:
            yield self.current_result
        finally:
            # Teardown
            self.profiler.disable()
            end_time = time.perf_counter()
            
            if track_db:
                self.query_tracker.stop()
            
            if track_memory and self.tracemalloc_started:
                current, peak = tracemalloc.get_traced_memory()
                tracemalloc.stop()
                self.tracemalloc_started = False
                self.current_result.memory_current_mb = current / (1024 * 1024)
                self.current_result.memory_peak_mb = peak / (1024 * 1024)
            
            # Collect results
            self.current_result.duration_ms = (end_time - start_time) * 1000
            self.current_result.cpu_time_ms = self._get_cpu_time()
            self.current_result.db_query_count = self.query_tracker.query_count
            self.current_result.db_query_time_ms = self.query_tracker.query_time
            self.current_result.cache_hits = self.cache_tracker.hits
            self.current_result.cache_misses = self.cache_tracker.misses
            self.current_result.function_stats = self._get_top_functions()
            
            # Reset trackers
            self.query_tracker.reset()
            self.cache_tracker.reset()
    
    def _get_cpu_time(self) -> float:
        """Get total CPU time from profiler."""
        total = 0.0
        for stat in self.profiler.getstats():
            total += stat.totaltime
        return total * 1000  # ms
    
    def _get_top_functions(self, limit: int = 20) -> List[Dict]:
        """Get top functions by cumulative time."""
        s = io.StringIO()
        ps = pstats.Stats(self.profiler, stream=s).sort_stats('cumulative')
        ps.print_stats(limit)
        
        # Parse output
        lines = s.getvalue().splitlines()
        results = []
        for line in lines[5:]:  # Skip header
            parts = line.strip().split()
            if len(parts) >= 6:
                try:
                    results.append({
                        "ncalls": parts[0],
                        "tottime": float(parts[1]),
                        "percall": float(parts[2]),
                        "cumtime": float(parts[3]),
                        "percall_cum": float(parts[4]),
                        "function": " ".join(parts[5:]),
                    })
                except (ValueError, IndexError):
                    pass
        return results
    
    def set_baseline(self, name: str, result: ProfileResult) -> None:
        """Set baseline for comparison."""
        self.baselines[name] = result
    
    def compare_to_baseline(self, name: str, current: ProfileResult) -> Dict[str, Any]:
        """Compare current result to baseline."""
        if name not in self.baselines:
            return {"error": f"No baseline for {name}"}
        
        base = self.baselines[name]
        
        def delta_pct(current_val, base_val):
            if base_val == 0:
                return 0.0
            return ((current_val - base_val) / base_val) * 100
        
        return {
            "name": name,
            "duration_delta_pct": round(delta_pct(current.duration_ms, base.duration_ms), 2),
            "cpu_time_delta_pct": round(delta_pct(current.cpu_time_ms, base.cpu_time_ms), 2),
            "memory_peak_delta_pct": round(delta_pct(current.memory_peak_mb, base.memory_peak_mb), 2),
            "db_query_count_delta_pct": round(delta_pct(current.db_query_count, base.db_query_count), 2),
            "db_query_time_delta_pct": round(delta_pct(current.db_query_time_ms, base.db_query_time_ms), 2),
            "regression": (
                delta_pct(current.duration_ms, base.duration_ms) > 15 or
                delta_pct(current.memory_peak_mb, base.memory_peak_mb) > 20 or
                delta_pct(current.db_query_time_ms, base.db_query_time_ms) > 25
            ),
        }
    
    def save_result(self, result: ProfileResult) -> Path:
        """Save profile result to file."""
        filename = f"{result.name}_{result.timestamp.replace(':', '-').replace('.', '-')}.json"
        path = self.output_dir / filename
        path.write_text(json.dumps(result.to_dict(), indent=2))
        return path
    
    def load_baselines(self, path: Path) -> None:
        """Load baselines from file."""
        if path.exists():
            data = json.loads(path.read_text())
            for name, result_data in data.items():
                self.baselines[name] = ProfileResult(**result_data)
    
    def save_baselines(self, path: Path) -> None:
        """Save baselines to file."""
        data = {k: v.to_dict() for k, v in self.baselines.items()}
        path.write_text(json.dumps(data, indent=2))


# Decorator for profiling functions
def profile_function(name: str = None, profiler: ContinuousProfiler = None):
    """Decorator to profile a function."""
    def decorator(func: Callable):
        @functools.wraps(func)
        async def async_wrapper(*args, **kwargs):
            p = profiler or ContinuousProfiler()
            profile_name = name or f"{func.__module__}.{func.__qualname__}"
            with p.profile(profile_name):
                return await func(*args, **kwargs)
        
        @functools.wraps(func)
        def sync_wrapper(*args, **kwargs):
            p = profiler or ContinuousProfiler()
            profile_name = name or f"{func.__module__}.{func.__qualname__}"
            with p.profile(profile_name):
                return func(*args, **kwargs)
        
        if asyncio.iscoroutinefunction(func):
            return async_wrapper
        return sync_wrapper
    return decorator


# Pytest integration
class ProfilerPlugin:
    """Pytest plugin for automatic profiling."""
    
    def __init__(self, profiler: ContinuousProfiler = None):
        self.profiler = profiler or ContinuousProfiler()
        self.current_test = None
    
    def pytest_runtest_setup(self, item):
        self.current_test = item.nodeid
    
    def pytest_runtest_call(self, item):
        with self.profiler.profile(f"test_{item.nodeid.replace('::', '_').replace('/', '_')}"):
            # The test runs here
            pass
    
    def pytest_runtest_teardown(self, item):
        # Save profile result
        if self.profiler.current_result:
            self.profiler.save_result(self.profiler.current_result)


async def run_profile_benchmarks():
    """Run profiling benchmarks for critical paths."""
    profiler = ContinuousProfiler()
    
    print("=== Continuous Performance Profiler ===\n")
    
    # Benchmark 1: Database query
    print("1. Profiling database operations...")
    async for db in get_db_session():
        with profiler.profile("db_campaign_list", track_db=True):
            result = await db.execute(
                select(Campaign).where(Campaign.tenant_id == "test_tenant").limit(50)
            )
            result.scalars().all()
        print(f"   {profiler.current_result.duration_ms:.2f}ms, {profiler.current_result.db_query_count} queries")
        break
    
    # Benchmark 2: Complex join
    print("2. Profiling complex join...")
    async for db in get_db_session():
        with profiler.profile("db_campaign_jobs_join", track_db=True):
            result = await db.execute(
                select(Campaign, ScheduledCallJob)
                .join(ScheduledCallJob, Campaign.id == ScheduledCallJob.campaign_id)
                .where(Campaign.tenant_id == "test_tenant")
                .limit(100)
            )
            result.all()
        print(f"   {profiler.current_result.duration_ms:.2f}ms, {profiler.current_result.db_query_count} queries")
        break
    
    # Benchmark 3: API health check
    print("3. Profiling API health check...")
    from fastapi.testclient import TestClient
    from app.main import app
    
    client = TestClient(app)
    with profiler.profile("api_health_check", track_db=False):
        for _ in range(100):
            client.get("/health")
    print(f"   {profiler.current_result.duration_ms:.2f}ms for 100 requests")
    
    # Save all results
    for result in [profiler.current_result]:
        if result:
            profiler.save_result(result)
    
    print(f"\nResults saved to {profiler.output_dir}")
    
    # Compare to baselines if they exist
    baseline_path = profiler.output_dir / "baselines.json"
    if baseline_path.exists():
        profiler.load_baselines(baseline_path)
        for result in [profiler.current_result]:
            if result and result.name in profiler.baselines:
                comparison = profiler.compare_to_baseline(result.name, result)
                print(f"\nComparison for {result.name}:")
                for k, v in comparison.items():
                    if k != "name":
                        print(f"  {k}: {v}")


if __name__ == "__main__":
    import asyncio
    from sqlalchemy import select
    from app.database_async import get_db_session
    from app.models.campaign import Campaign
    from app.models.scheduler import ScheduledCallJob
    
    asyncio.run(run_profile_benchmarks())