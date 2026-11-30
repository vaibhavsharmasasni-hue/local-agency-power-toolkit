#!/usr/bin/env python3
"""
Kilo Improvement #9 (022-R1): Performance Benchmarking Suite

Automated performance regression detection for critical paths.
Measures: DB query latency, API response time, memory usage, throughput.
"""

from __future__ import annotations

import asyncio
import json
import statistics
import time
from contextlib import asynccontextmanager
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional
from datetime import datetime, timezone

from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.database_async import get_db_session
from app.models.client_company import ClientCompany
from app.models.prospect_company import ProspectCompany
from app.models.contact import Contact
from app.models.campaign import Campaign
from app.models.call_history import CallRecord
from app.models.scheduler import ScheduledCallJob


@dataclass
class BenchmarkResult:
    """Result of a single benchmark run."""
    name: str
    iterations: int
    durations_ms: List[float]
    min_ms: float
    max_ms: float
    mean_ms: float
    median_ms: float
    p95_ms: float
    p99_ms: float
    stdev_ms: float
    timestamp: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "name": self.name,
            "iterations": self.iterations,
            "min_ms": round(self.min_ms, 2),
            "max_ms": round(self.max_ms, 2),
            "mean_ms": round(self.mean_ms, 2),
            "median_ms": round(self.median_ms, 2),
            "p95_ms": round(self.p95_ms, 2),
            "p99_ms": round(self.p99_ms, 2),
            "stdev_ms": round(self.stdev_ms, 2),
            "timestamp": self.timestamp,
        }


@dataclass
class BenchmarkSuite:
    """Collection of benchmark results with comparison capabilities."""
    results: List[BenchmarkResult] = field(default_factory=list)
    baseline: Dict[str, BenchmarkResult] = field(default_factory=dict)
    
    def add_result(self, result: BenchmarkResult) -> None:
        self.results.append(result)
    
    def set_baseline(self, name: str, result: BenchmarkResult) -> None:
        self.baseline[name] = result
    
    def compare_to_baseline(self, name: str, current: BenchmarkResult) -> Dict[str, Any]:
        """Compare current result to baseline."""
        if name not in self.baseline:
            return {"error": f"No baseline for {name}"}
        
        base = self.baseline[name]
        mean_delta_pct = ((current.mean_ms - base.mean_ms) / base.mean_ms) * 100
        p95_delta_pct = ((current.p95_ms - base.p95_ms) / base.p95_ms) * 100
        
        return {
            "benchmark": name,
            "baseline_mean_ms": round(base.mean_ms, 2),
            "current_mean_ms": round(current.mean_ms, 2),
            "mean_delta_pct": round(mean_delta_pct, 2),
            "baseline_p95_ms": round(base.p95_ms, 2),
            "current_p95_ms": round(current.p95_ms, 2),
            "p95_delta_pct": round(p95_delta_pct, 2),
            "regression": mean_delta_pct > 10 or p95_delta_pct > 15,  # 10% mean, 15% p95 threshold
        }
    
    def save(self, path: Path) -> None:
        """Save results to JSON file."""
        data = {
            "results": [r.to_dict() for r in self.results],
            "baseline": {k: v.to_dict() for k, v in self.baseline.items()},
        }
        path.write_text(json.dumps(data, indent=2))
    
    @classmethod
    def load(cls, path: Path) -> "BenchmarkSuite":
        """Load results from JSON file."""
        data = json.loads(path.read_text())
        suite = cls()
        for r in data.get("results", []):
            suite.results.append(BenchmarkResult(**r))
        for k, v in data.get("baseline", {}).items():
            suite.baseline[k] = BenchmarkResult(**v)
        return suite


class BenchmarkRunner:
    """Runs benchmarks with configurable iterations and warmup."""
    
    def __init__(self, iterations: int = 100, warmup: int = 10):
        self.iterations = iterations
        self.warmup = warmup
        self.suite = BenchmarkSuite()
    
    @asynccontextmanager
    async def _timer(self):
        """Context manager for timing operations."""
        start = time.perf_counter()
        yield
        end = time.perf_counter()
        self._last_duration = (end - start) * 1000  # ms
    
    async def run_async(
        self,
        name: str,
        func: Callable,
        *args,
        **kwargs,
    ) -> BenchmarkResult:
        """Run async function benchmark."""
        durations = []
        
        # Warmup
        for _ in range(self.warmup):
            try:
                await func(*args, **kwargs)
            except Exception:
                pass
        
        # Timed runs
        for _ in range(self.iterations):
            start = time.perf_counter()
            try:
                await func(*args, **kwargs)
            except Exception as e:
                print(f"Benchmark {name} error: {e}")
            end = time.perf_counter()
            durations.append((end - start) * 1000)
        
        return self._compute_result(name, durations)
    
    def run_sync(
        self,
        name: str,
        func: Callable,
        *args,
        **kwargs,
    ) -> BenchmarkResult:
        """Run synchronous function benchmark."""
        durations = []
        
        # Warmup
        for _ in range(self.warmup):
            try:
                func(*args, **kwargs)
            except Exception:
                pass
        
        # Timed runs
        for _ in range(self.iterations):
            start = time.perf_counter()
            try:
                func(*args, **kwargs)
            except Exception as e:
                print(f"Benchmark {name} error: {e}")
            end = time.perf_counter()
            durations.append((end - start) * 1000)
        
        return self._compute_result(name, durations)
    
    def _compute_result(self, name: str, durations: List[float]) -> BenchmarkResult:
        """Compute statistics from durations."""
        if not durations:
            return BenchmarkResult(
                name=name,
                iterations=0,
                durations_ms=[],
                min_ms=0, max_ms=0, mean_ms=0, median_ms=0,
                p95_ms=0, p99_ms=0, stdev_ms=0,
            )
        
        sorted_d = sorted(durations)
        n = len(sorted_d)
        
        return BenchmarkResult(
            name=name,
            iterations=n,
            durations_ms=durations,
            min_ms=sorted_d[0],
            max_ms=sorted_d[-1],
            mean_ms=statistics.mean(sorted_d),
            median_ms=statistics.median(sorted_d),
            p95_ms=sorted_d[int(n * 0.95)] if n > 1 else sorted_d[0],
            p99_ms=sorted_d[int(n * 0.99)] if n > 1 else sorted_d[0],
            stdev_ms=statistics.stdev(sorted_d) if n > 1 else 0,
        )


# Pre-defined benchmarks for critical paths
class DatabaseBenchmarks:
    """Database operation benchmarks."""
    
    def __init__(self, runner: BenchmarkRunner):
        self.runner = runner
    
    async def benchmark_client_company_list(self, db: AsyncSession, tenant_id: str) -> BenchmarkResult:
        """Benchmark listing client companies."""
        async def query():
            result = await db.execute(
                select(ClientCompany).where(ClientCompany.id == tenant_id).limit(50)
            )
            return result.scalars().all()
        
        return await self.runner.run_async("db_client_company_list", query)
    
    async def benchmark_prospect_search(self, db: AsyncSession, tenant_id: str) -> BenchmarkResult:
        """Benchmark prospect company search."""
        async def query():
            result = await db.execute(
                select(ProspectCompany).where(
                    ProspectCompany.tenant_id == tenant_id
                ).limit(100)
            )
            return result.scalars().all()
        
        return await self.runner.run_async("db_prospect_search", query)
    
    async def benchmark_contact_lookup(self, db: AsyncSession, prospect_id: str) -> BenchmarkResult:
        """Benchmark contact lookup by prospect."""
        async def query():
            result = await db.execute(
                select(Contact).where(Contact.prospect_company_id == prospect_id)
            )
            return result.scalars().all()
        
        return await self.runner.run_async("db_contact_lookup", query)
    
    async def benchmark_campaign_with_jobs(self, db: AsyncSession, tenant_id: str) -> BenchmarkResult:
        """Benchmark campaign with scheduler jobs join."""
        async def query():
            result = await db.execute(
                select(Campaign, ScheduledCallJob)
                .join(ScheduledCallJob, Campaign.id == ScheduledCallJob.campaign_id)
                .where(Campaign.tenant_id == tenant_id)
                .limit(50)
            )
            return result.all()
        
        return await self.runner.run_async("db_campaign_with_jobs", query)
    
    async def benchmark_call_record_aggregation(self, db: AsyncSession, tenant_id: str) -> BenchmarkResult:
        """Benchmark call record aggregation query."""
        async def query():
            result = await db.execute(
                text("""
                    SELECT outcome, COUNT(*) as count, AVG(duration_seconds) as avg_duration
                    FROM call_records
                    WHERE tenant_id = :tenant_id
                    GROUP BY outcome
                """),
                {"tenant_id": tenant_id}
            )
            return result.all()
        
        return await self.runner.run_async("db_call_aggregation", query)


class ApiBenchmarks:
    """API endpoint benchmarks using TestClient."""
    
    def __init__(self, runner: BenchmarkRunner, client):
        self.runner = runner
        self.client = client
    
    def benchmark_health_check(self) -> BenchmarkResult:
        """Benchmark health endpoint."""
        return self.runner.run_sync("api_health_check", lambda: self.client.get("/health"))
    
    def benchmark_openapi_spec(self) -> BenchmarkResult:
        """Benchmark OpenAPI spec generation."""
        return self.runner.run_sync("api_openapi_spec", lambda: self.client.get("/openapi.json"))
    
    def benchmark_payments_list(self, auth_headers: Dict[str, str]) -> BenchmarkResult:
        """Benchmark payments list endpoint."""
        return self.runner.run_sync(
            "api_payments_list",
            lambda: self.client.get("/api/v1/payments/", headers=auth_headers)
        )
    
    def benchmark_revenue_summary(self, auth_headers: Dict[str, str]) -> BenchmarkResult:
        """Benchmark revenue ledger summary."""
        return self.runner.run_sync(
            "api_revenue_summary",
            lambda: self.client.get("/api/v1/revenue/ledger/summary", headers=auth_headers)
        )


async def run_full_benchmark_suite() -> BenchmarkSuite:
    """Run complete benchmark suite and return results."""
    runner = BenchmarkRunner(iterations=50, warmup=5)
    suite = BenchmarkSuite()
    
    print("Running database benchmarks...")
    async for db in get_db_session():
        db_benchmarks = DatabaseBenchmarks(runner)
        
        # Run DB benchmarks
        result = await db_benchmarks.benchmark_client_company_list(db, "test_tenant")
        suite.add_result(result)
        print(f"  client_company_list: {result.mean_ms:.2f}ms mean, {result.p95_ms:.2f}ms p95")
        
        result = await db_benchmarks.benchmark_prospect_search(db, "test_tenant")
        suite.add_result(result)
        print(f"  prospect_search: {result.mean_ms:.2f}ms mean, {result.p95_ms:.2f}ms p95")
        
        result = await db_benchmarks.benchmark_campaign_with_jobs(db, "test_tenant")
        suite.add_result(result)
        print(f"  campaign_with_jobs: {result.mean_ms:.2f}ms mean, {result.p95_ms:.2f}ms p95")
        
        result = await db_benchmarks.benchmark_call_record_aggregation(db, "test_tenant")
        suite.add_result(result)
        print(f"  call_aggregation: {result.mean_ms:.2f}ms mean, {result.p95_ms:.2f}ms p95")
        
        break  # Just first session
    
    print("\nRunning API benchmarks...")
    from fastapi.testclient import TestClient
    from app.main import app
    
    client = TestClient(app)
    api_benchmarks = ApiBenchmarks(runner, client)
    
    result = api_benchmarks.benchmark_health_check()
    suite.add_result(result)
    print(f"  health_check: {result.mean_ms:.2f}ms mean, {result.p95_ms:.2f}ms p95")
    
    result = api_benchmarks.benchmark_openapi_spec()
    suite.add_result(result)
    print(f"  openapi_spec: {result.mean_ms:.2f}ms mean, {result.p95_ms:.2f}ms p95")
    
    return suite


if __name__ == "__main__":
    import asyncio
    
    print("=== Kilo Performance Benchmark Suite ===\n")
    suite = asyncio.run(run_full_benchmark_suite())
    
    # Save results
    output_path = Path("benchmark_results.json")
    suite.save(output_path)
    print(f"\nResults saved to {output_path}")
    
    # Print summary
    print("\n=== Benchmark Summary ===")
    for result in suite.results:
        print(f"{result.name}: {result.mean_ms:.2f}ms mean, {result.p95_ms:.2f}ms p95")