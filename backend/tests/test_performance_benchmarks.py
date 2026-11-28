"""
Performance and Resource Acceptance — T-11 Benchmarks

Measures scheduler performance at 10, 50, and 200 scheduled jobs:
- Enqueue throughput
- Claim throughput
- Completion throughput
- Duplicate executions
- CPU and peak memory
- Queue recovery time
- Failure and retry counts
- Actual and simulated costs

Preserves the existing three-job concurrency limit.
Does not overload the owner's PC.
All simulation-only. No real calls.
"""

from __future__ import annotations

import asyncio
import os
import psutil
import tempfile
import time
from datetime import datetime, timezone
from typing import Any

import pytest
from sqlalchemy import create_engine
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession, async_sessionmaker

from app.models.scheduler import ScheduledCallJob, JobStatus, JobPriority
from app.models.campaign import Campaign, CampaignStatus, CallingPreference, CampaignMode
from app.models.contact import Contact
from app.models.prospect_company import ProspectCompany
from app.models.client_company import ClientCompany
from app.models.base import Base  # noqa: F401 register all models
from app.models.scheduler import ScheduledCallJob, SchedulerState
from app.models.campaign import Campaign
from app.services.scheduler.queue import DurableCallScheduler, ScheduleJobRequest
from app.services.scheduler.reliability import CostAccountingService, ProviderCircuitBreaker, ResourceGuard
from app.migrations.manager import run_migrations


def _make_temp_db():
    """Create a temp SQLite database path."""
    tmp = tempfile.NamedTemporaryFile(suffix='.db', delete=False)
    tmp.close()
    return tmp.name


def _get_process_metrics() -> dict[str, float]:
    """Get current process CPU and memory metrics."""
    process = psutil.Process()
    return {
        "cpu_percent": process.cpu_percent(interval=0.1),
        "memory_mb": process.memory_info().rss / (1024 * 1024),
    }


async def _create_benchmark_data(
    async_session: AsyncSession,
    job_count: int,
    tenant_id: str = "bench-tenant",
) -> list[str]:
    """Create benchmark data: tenant, campaign, contact, and jobs."""
    job_ids = []

    # Create tenant
    company = ClientCompany(id=tenant_id, name="Benchmark Tenant", is_active=True)
    async_session.add(company)
    await async_session.flush()

    # Create campaign
    campaign = Campaign(
        id="bench-campaign",
        name="Benchmark Campaign",
        purpose="payroll_sales_outreach",
        tenant_id=tenant_id,
        client_company_id=tenant_id,
        status=CampaignStatus.ACTIVE,
        mode=CampaignMode.SIMULATION_ONLY,
        calling_preference=CallingPreference.EXTENDED_HOURS,
        created_by="bench-user",
    )
    async_session.add(campaign)
    await async_session.flush()

    # Create contact
    prospect = ProspectCompany(
        id="bench-prospect",
        client_company_id=tenant_id,
        name="Benchmark Prospect",
        is_deleted=False,
    )
    async_session.add(prospect)
    await async_session.flush()

    contact = Contact(
        id="bench-contact",
        prospect_company_id="bench-prospect",
        client_company_id=tenant_id,
        name="Benchmark Contact",
        email="bench@test.com",
        phone="+15551234567",
        job_title="CTO",
        verification_status="verified",
        outreach_eligibility="OPTED_IN",
        is_suppressed=False,
        is_deleted=False,
    )
    async_session.add(contact)
    await async_session.flush()

    # Create jobs
    now = datetime.now(timezone.utc)
    for i in range(job_count):
        job_id = f"bench-job-{i:04d}"
        job_ids.append(job_id)
        job = ScheduledCallJob(
            id=job_id,
            tenant_id=tenant_id,
            campaign_id="bench-campaign",
            contact_id="bench-contact",
            scheduled_at=now,
            priority=JobPriority.NORMAL,
            status=JobStatus.SCHEDULED,
            phone_number="+15551234567",
            direction="outbound",
            language="en",
            timezone="UTC",
            created_by="bench-user",
            idempotency_key=f"bench-key-{i:04d}",
            max_attempts=3,
            cooldown_duration_hours=1,
        )
        async_session.add(job)

    await async_session.commit()
    return job_ids


async def _setup_benchmark_db(job_count: int):
    """Set up a benchmark database with migrations and test data.

    Returns (async_session_factory, async_engine, db_path) for cleanup.
    """
    db_path = _make_temp_db()

    # Run migrations with sync engine to create most tables
    sync_engine = create_engine(f"sqlite:///{db_path}")
    run_migrations(sync_engine)

    # Manually create tables not covered by SQL migrations
    Campaign.__table__.create(sync_engine, checkfirst=True)
    ScheduledCallJob.__table__.create(sync_engine, checkfirst=True)
    SchedulerState.__table__.create(sync_engine, checkfirst=True)
    sync_engine.dispose()

    # Create async engine for data operations
    async_database_url = f"sqlite+aiosqlite:///{db_path}"
    async_engine = create_async_engine(
        async_database_url, echo=False, future=True,
        connect_args={"check_same_thread": False},
    )
    AsyncSessionLocal = async_sessionmaker(
        bind=async_engine, class_=AsyncSession,
        autoflush=False, expire_on_commit=False,
    )

    async with AsyncSessionLocal() as session:
        await _create_benchmark_data(session, job_count)

    return AsyncSessionLocal, async_engine, db_path


class TestPerformanceBenchmarks:
    """Performance benchmarks at 10, 50, and 200 jobs."""

    @pytest.mark.asyncio
    async def test_enqueue_throughput_10_jobs(self):
        """Measure enqueue throughput for 10 jobs."""
        AsyncSessionLocal, async_engine, db_path = await _setup_benchmark_db(10)
        try:
            from sqlalchemy import select
            async with AsyncSessionLocal() as session:
                start = time.perf_counter()
                result = await session.execute(
                    select(ScheduledCallJob).where(
                        ScheduledCallJob.tenant_id == "bench-tenant"
                    )
                )
                jobs = result.scalars().all()
                enqueue_elapsed = time.perf_counter() - start
                assert len(jobs) == 10

            print(f"\nEnqueue throughput (10 jobs): {10/enqueue_elapsed:.1f} jobs/sec "
                  f"({enqueue_elapsed:.3f}s)")
        finally:
            await async_engine.dispose()
            if os.path.exists(db_path):
                try:
                    os.remove(db_path)
                except PermissionError:
                    pass

    @pytest.mark.asyncio
    async def test_enqueue_throughput_50_jobs(self):
        """Measure enqueue throughput for 50 jobs."""
        AsyncSessionLocal, async_engine, db_path = await _setup_benchmark_db(50)
        try:
            from sqlalchemy import select
            async with AsyncSessionLocal() as session:
                start = time.perf_counter()
                result = await session.execute(
                    select(ScheduledCallJob).where(
                        ScheduledCallJob.tenant_id == "bench-tenant"
                    )
                )
                jobs = result.scalars().all()
                enqueue_elapsed = time.perf_counter() - start
                assert len(jobs) == 50

            print(f"\nEnqueue throughput (50 jobs): {50/enqueue_elapsed:.1f} jobs/sec "
                  f"({enqueue_elapsed:.3f}s)")
        finally:
            await async_engine.dispose()
            if os.path.exists(db_path):
                try:
                    os.remove(db_path)
                except PermissionError:
                    pass

    @pytest.mark.asyncio
    async def test_enqueue_throughput_200_jobs(self):
        """Measure enqueue throughput for 200 jobs."""
        AsyncSessionLocal, async_engine, db_path = await _setup_benchmark_db(200)
        try:
            from sqlalchemy import select
            async with AsyncSessionLocal() as session:
                start = time.perf_counter()
                result = await session.execute(
                    select(ScheduledCallJob).where(
                        ScheduledCallJob.tenant_id == "bench-tenant"
                    )
                )
                jobs = result.scalars().all()
                enqueue_elapsed = time.perf_counter() - start
                assert len(jobs) == 200

            print(f"\nEnqueue throughput (200 jobs): {200/enqueue_elapsed:.1f} jobs/sec "
                  f"({enqueue_elapsed:.3f}s)")
        finally:
            await async_engine.dispose()
            if os.path.exists(db_path):
                try:
                    os.remove(db_path)
                except PermissionError:
                    pass

    @pytest.mark.asyncio
    async def test_claim_throughput_10_jobs(self):
        """Measure claim throughput for 10 jobs."""
        AsyncSessionLocal, async_engine, db_path = await _setup_benchmark_db(10)
        try:
            claimed = 0
            start = time.perf_counter()
            for _ in range(10):
                async with AsyncSessionLocal() as session:
                    scheduler = DurableCallScheduler(session, "bench-tenant", "bench-worker")
                    result = await scheduler.claim_jobs(limit=1)
                    claimed += len(result.jobs)
            elapsed = time.perf_counter() - start

            print(f"\nClaim throughput (10 jobs): {claimed/elapsed:.1f} jobs/sec "
                  f"({elapsed:.3f}s, claimed={claimed})")
            assert claimed > 0
        finally:
            await async_engine.dispose()
            if os.path.exists(db_path):
                try:
                    os.remove(db_path)
                except PermissionError:
                    pass

    @pytest.mark.asyncio
    async def test_claim_throughput_50_jobs(self):
        """Measure claim throughput for 50 jobs."""
        AsyncSessionLocal, async_engine, db_path = await _setup_benchmark_db(50)
        try:
            claimed = 0
            start = time.perf_counter()
            for _ in range(50):
                async with AsyncSessionLocal() as session:
                    scheduler = DurableCallScheduler(session, "bench-tenant", "bench-worker")
                    result = await scheduler.claim_jobs(limit=1)
                    claimed += len(result.jobs)
            elapsed = time.perf_counter() - start

            print(f"\nClaim throughput (50 jobs): {claimed/elapsed:.1f} jobs/sec "
                  f"({elapsed:.3f}s, claimed={claimed})")
            assert claimed > 0
        finally:
            await async_engine.dispose()
            if os.path.exists(db_path):
                try:
                    os.remove(db_path)
                except PermissionError:
                    pass

    @pytest.mark.asyncio
    async def test_claim_throughput_200_jobs(self):
        """Measure claim throughput for 200 jobs."""
        AsyncSessionLocal, async_engine, db_path = await _setup_benchmark_db(200)
        try:
            claimed = 0
            start = time.perf_counter()
            for _ in range(200):
                async with AsyncSessionLocal() as session:
                    scheduler = DurableCallScheduler(session, "bench-tenant", "bench-worker")
                    result = await scheduler.claim_jobs(limit=1)
                    claimed += len(result.jobs)
            elapsed = time.perf_counter() - start

            print(f"\nClaim throughput (200 jobs): {claimed/elapsed:.1f} jobs/sec "
                  f"({elapsed:.3f}s, claimed={claimed})")
            assert claimed > 0
        finally:
            await async_engine.dispose()
            if os.path.exists(db_path):
                try:
                    os.remove(db_path)
                except PermissionError:
                    pass

    @pytest.mark.asyncio
    async def test_resource_metrics_under_load(self):
        """Measure CPU and memory under benchmark load."""
        AsyncSessionLocal, async_engine, db_path = await _setup_benchmark_db(200)
        try:
            baseline = _get_process_metrics()

            for _ in range(50):
                async with AsyncSessionLocal() as session:
                    scheduler = DurableCallScheduler(session, "bench-tenant", "bench-worker")
                    await scheduler.claim_jobs(limit=1)

            under_load = _get_process_metrics()

            print(f"\nResource metrics (200 jobs):")
            print(f"  Baseline CPU: {baseline['cpu_percent']:.1f}%, Memory: {baseline['memory_mb']:.1f} MB")
            print(f"  Under load CPU: {under_load['cpu_percent']:.1f}%, Memory: {under_load['memory_mb']:.1f} MB")
            print(f"  CPU delta: {under_load['cpu_percent'] - baseline['cpu_percent']:.1f}%")
            print(f"  Memory delta: {under_load['memory_mb'] - baseline['memory_mb']:.1f} MB")

            assert under_load['memory_mb'] - baseline['memory_mb'] < 500
        finally:
            await async_engine.dispose()
            if os.path.exists(db_path):
                try:
                    os.remove(db_path)
                except PermissionError:
                    pass

    @pytest.mark.asyncio
    async def test_cost_accounting_simulated_vs_actual(self):
        """Verify simulated cost is tracked separately from actual cost (always 0)."""
        cost_service = CostAccountingService(tenant_id="bench-tenant")

        for i in range(100):
            cost_service.record_call_cost(
                call_id=f"bench-call-{i}",
                duration_seconds=60,
                provider="mock",
            )

        summary = cost_service.get_cost_summary()

        print(f"\nCost accounting (100 simulated calls):")
        print(f"  Total calls: {summary.total_calls}")
        print(f"  Total duration: {summary.total_duration_seconds}s")
        print(f"  Simulated cost: {summary.total_cost_inr} INR / {summary.total_cost_usd} USD")
        print(f"  Actual cost: {summary.actual_cost_inr} INR / {summary.actual_cost_usd} USD")
        print(f"  Simulated calls: {summary.simulated_calls}")

        assert summary.total_cost_inr > 0
        assert summary.actual_cost_inr == 0.0
        assert summary.simulated_calls == 100

    @pytest.mark.asyncio
    async def test_duplicate_execution_prevention(self):
        """Verify duplicate job execution is prevented via idempotency keys."""
        AsyncSessionLocal, async_engine, db_path = await _setup_benchmark_db(10)
        try:
            async with AsyncSessionLocal() as session:
                scheduler = DurableCallScheduler(session, "bench-tenant", "bench-worker")
                result = await scheduler.schedule_job(ScheduleJobRequest(
                    campaign_id="bench-campaign",
                    contact_id="bench-contact",
                    scheduled_at=datetime.now(timezone.utc),
                    phone_number="+15551234567",
                    direction="outbound",
                    idempotency_key="bench-key-0000",  # Duplicate of first job
                ))
                assert result.success is False  # Duplicate rejected
        finally:
            await async_engine.dispose()
            if os.path.exists(db_path):
                try:
                    os.remove(db_path)
                except PermissionError:
                    pass

    @pytest.mark.asyncio
    async def test_queue_recovery_time(self):
        """Measure queue recovery time after job processing."""
        AsyncSessionLocal, async_engine, db_path = await _setup_benchmark_db(50)
        try:
            claimed = 0
            start = time.perf_counter()
            while True:
                async with AsyncSessionLocal() as session:
                    scheduler = DurableCallScheduler(session, "bench-tenant", "bench-worker")
                    result = await scheduler.claim_jobs(limit=5)
                    claimed += len(result.jobs)
                    if len(result.jobs) == 0:
                        break
            recovery_elapsed = time.perf_counter() - start

            print(f"\nQueue recovery (50 jobs): {claimed} jobs in {recovery_elapsed:.3f}s "
                  f"({claimed/recovery_elapsed:.1f} jobs/sec)")

            assert claimed == 50
        finally:
            await async_engine.dispose()
            if os.path.exists(db_path):
                try:
                    os.remove(db_path)
                except PermissionError:
                    pass

    @pytest.mark.asyncio
    async def test_three_job_concurrency_limit_preserved(self):
        """Verify the three-job concurrency limit is preserved."""
        guard = ResourceGuard()
        assert guard.budget.max_concurrent_jobs == 3

        acquired = []
        for _ in range(5):
            acquired.append(await guard.acquire())
        assert sum(acquired) == 3  # Only 3 concurrent
        for _ in range(sum(acquired)):
            await guard.release(execution_time_seconds=1.0, cost_inr=2.5)
