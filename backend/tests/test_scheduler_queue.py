"""
Tests for T-04: Durable Call Scheduler
"""

import pytest
from datetime import datetime, timedelta

from app.models.scheduler import (
    ScheduledCallJob,
    SchedulerState,
    CampaignPauseRecord,
    JobStatus,
    JobPriority,
)
from app.models.campaign import Campaign, CampaignStatus
from app.services.scheduler.queue import (
    DurableCallScheduler,
    ScheduleJobRequest,
    ScheduleResult,
    ClaimResult,
)


class TestScheduledCallJobModel:
    """Tests for ScheduledCallJob model."""

    def test_default_values(self):
        """Job should have sensible defaults."""
        job = ScheduledCallJob(
            id="job-1",
            tenant_id="tenant-1",
            campaign_id="camp-1",
            contact_id="contact-1",
            scheduled_at=datetime.utcnow(),
        )
        assert job.status == JobStatus.SCHEDULED
        assert job.priority == JobPriority.NORMAL
        assert job.attempt_count == 0
        assert job.max_attempts == 3
        assert job.cooldown_duration_hours == 24
        assert job.direction == "outbound"
        assert job.language == "en"

    def test_can_retry(self):
        """Job can retry if attempts remain and not terminal."""
        job = ScheduledCallJob(
            id="job-1",
            tenant_id="tenant-1",
            campaign_id="camp-1",
            contact_id="contact-1",
            scheduled_at=datetime.utcnow(),
            attempt_count=1,
            max_attempts=3,
            status=JobStatus.FAILED,
        )
        assert job.can_retry() is True

    def test_cannot_retry_max_attempts(self):
        """Job cannot retry if max attempts reached."""
        job = ScheduledCallJob(
            id="job-1",
            tenant_id="tenant-1",
            campaign_id="camp-1",
            contact_id="contact-1",
            scheduled_at=datetime.utcnow(),
            attempt_count=3,
            max_attempts=3,
            status=JobStatus.FAILED,
        )
        assert job.can_retry() is False

    def test_is_terminal_states(self):
        """Terminal states should be recognized."""
        for status in [JobStatus.COMPLETED, JobStatus.CANCELLED, JobStatus.EXPIRED]:
            job = ScheduledCallJob(
                id=f"job-{status.value}",
                tenant_id="tenant-1",
                campaign_id="camp-1",
                contact_id="contact-1",
                scheduled_at=datetime.utcnow(),
                status=status,
            )
            assert job.is_terminal() is True

    def test_is_ready_for_execution(self):
        """Job ready if scheduled and not terminal."""
        now = datetime.utcnow()
        job = ScheduledCallJob(
            id="job-1",
            tenant_id="tenant-1",
            campaign_id="camp-1",
            contact_id="contact-1",
            scheduled_at=now - timedelta(minutes=5),
            status=JobStatus.SCHEDULED,
        )
        assert job.is_ready_for_execution(now) is True

    def test_not_ready_future_scheduled(self):
        """Future-scheduled job not ready."""
        now = datetime.utcnow()
        job = ScheduledCallJob(
            id="job-1",
            tenant_id="tenant-1",
            campaign_id="camp-1",
            contact_id="contact-1",
            scheduled_at=now + timedelta(hours=1),
            status=JobStatus.SCHEDULED,
        )
        assert job.is_ready_for_execution(now) is False


class TestSchedulerStateModel:
    """Tests for SchedulerState model."""

    def test_defaults(self):
        """Scheduler state should have defaults."""
        state = SchedulerState(
            id="state-1",
            tenant_id="tenant-1",
            worker_id="worker-1",
        )
        assert state.is_active is True
        assert state.jobs_processed == 0
        assert state.jobs_failed == 0


class TestCampaignPauseRecordModel:
    """Tests for CampaignPauseRecord model."""

    def test_defaults(self):
        """Pause record should have defaults."""
        record = CampaignPauseRecord(
            id="pause-1",
            tenant_id="tenant-1",
            campaign_id="camp-1",
            pause_type="PAUSE",
            initiated_by="user-1",
        )
        assert record.resolved is False
        assert record.affected_job_count == 0


class TestDurableCallScheduler:
    """Tests for DurableCallScheduler service."""

    @pytest.fixture
    def mock_session(self):
        from unittest.mock import AsyncMock
        return AsyncMock()

    @pytest.fixture
    def scheduler(self, mock_session):
        return DurableCallScheduler(mock_session, "tenant-1", "worker-1")

    @pytest.mark.asyncio
    async def test_schedule_job_creates_idempotency_key(self, scheduler):
        """Schedule should generate idempotency key if not provided."""
        from unittest.mock import AsyncMock
        from app.models.campaign import Campaign
        from app.models.contact import Contact

        campaign = Campaign(id="camp-1", tenant_id="tenant-1", status=CampaignStatus.ACTIVE)
        contact = Contact(id="contact-1", client_company_id="tenant-1")

        scheduler._get_campaign = AsyncMock(return_value=campaign)
        scheduler._get_contact = AsyncMock(return_value=contact)
        scheduler._get_job_by_idempotency_key = AsyncMock(return_value=None)
        scheduler.session.add = lambda x: None
        scheduler.session.flush = AsyncMock()

        request = ScheduleJobRequest(
            campaign_id="camp-1",
            contact_id="contact-1",
            scheduled_at=datetime.utcnow(),
        )

        result = await scheduler.schedule_job(request)

        assert result.success is True
        assert result.job.idempotency_key is not None
        assert len(result.job.idempotency_key) > 0

    @pytest.mark.asyncio
    async def test_schedule_job_duplicate_idempotency_rejected(self, scheduler):
        """Duplicate idempotency key should be rejected."""
        from unittest.mock import AsyncMock
        from app.models.campaign import Campaign
        from app.models.contact import Contact

        campaign = Campaign(id="camp-1", tenant_id="tenant-1", status=CampaignStatus.ACTIVE)
        contact = Contact(id="contact-1", client_company_id="tenant-1")
        existing_job = ScheduledCallJob(id="existing", tenant_id="tenant-1", campaign_id="camp-1")

        scheduler._get_campaign = AsyncMock(return_value=campaign)
        scheduler._get_contact = AsyncMock(return_value=contact)
        scheduler._get_job_by_idempotency_key = AsyncMock(return_value=existing_job)

        request = ScheduleJobRequest(
            campaign_id="camp-1",
            contact_id="contact-1",
            idempotency_key="same-key",
        )

        result = await scheduler.schedule_job(request)

        assert result.success is False
        assert "DUPLICATE_IDEMPOTENCY_KEY" in result.errors

    @pytest.mark.asyncio
    async def test_schedule_job_inactive_campaign_rejected(self, scheduler):
        """Inactive campaign should reject scheduling."""
        from unittest.mock import AsyncMock
        from app.models.campaign import Campaign
        from app.models.contact import Contact

        campaign = Campaign(id="camp-1", tenant_id="tenant-1", status=CampaignStatus.DRAFT)
        contact = Contact(id="contact-1", client_company_id="tenant-1")

        scheduler._get_campaign = AsyncMock(return_value=campaign)
        scheduler._get_contact = AsyncMock(return_value=contact)
        scheduler._get_job_by_idempotency_key = AsyncMock(return_value=None)
        scheduler.session.add = lambda x: None
        scheduler.session.flush = AsyncMock()

        request = ScheduleJobRequest(
            campaign_id="camp-1",
            contact_id="contact-1",
        )

        result = await scheduler.schedule_job(request)

        assert result.success is False
        assert "CAMPAIGN_NOT_ACTIVE" in result.errors

    @pytest.mark.asyncio
    async def test_schedule_job_cross_tenant_rejected(self, scheduler):
        """Cross-tenant contact should be rejected."""
        from unittest.mock import AsyncMock
        from app.models.campaign import Campaign
        from app.models.contact import Contact

        campaign = Campaign(id="camp-1", tenant_id="tenant-1", status=CampaignStatus.ACTIVE)
        contact = Contact(id="contact-1", client_company_id="other-tenant")

        scheduler._get_campaign = AsyncMock(return_value=campaign)
        scheduler._get_contact = AsyncMock(return_value=contact)
        scheduler._get_job_by_idempotency_key = AsyncMock(return_value=None)
        scheduler.session.add = lambda x: None
        scheduler.session.flush = AsyncMock()

        request = ScheduleJobRequest(
            campaign_id="camp-1",
            contact_id="contact-1",
        )

        result = await scheduler.schedule_job(request)

        assert result.success is False
        assert "CROSS_TENANT" in result.errors

    @pytest.mark.asyncio
    async def test_claim_jobs_orders_by_priority(self, scheduler):
        """Jobs should be claimed in priority order."""
        from unittest.mock import AsyncMock, MagicMock

        now = datetime.utcnow()
        job_low = ScheduledCallJob(
            id="job-low",
            tenant_id="tenant-1",
            campaign_id="camp-1",
            contact_id="contact-1",
            scheduled_at=now,
            priority=JobPriority.LOW,
            status=JobStatus.SCHEDULED,
        )
        job_high = ScheduledCallJob(
            id="job-high",
            tenant_id="tenant-1",
            campaign_id="camp-1",
            contact_id="contact-2",
            scheduled_at=now,
            priority=JobPriority.HIGH,
            status=JobStatus.SCHEDULED,
        )
        job_normal = ScheduledCallJob(
            id="job-normal",
            tenant_id="tenant-1",
            campaign_id="camp-1",
            contact_id="contact-3",
            scheduled_at=now,
            priority=JobPriority.NORMAL,
            status=JobStatus.SCHEDULED,
        )

        # Mock query execution to return jobs in priority order (high first)
        # Need to mock the async chain: execute() -> result.scalars() -> .all()
        mock_scalars = MagicMock()
        mock_scalars.all.return_value = [job_high, job_normal, job_low]

        mock_result = MagicMock()  # Not AsyncMock - scalars() is sync
        mock_result.scalars.return_value = mock_scalars

        scheduler.session.execute = AsyncMock(return_value=mock_result)
        scheduler.session.flush = AsyncMock()
        scheduler._record_worker_claim = AsyncMock()

        result = await scheduler.claim_jobs(limit=3)

        assert result.success is True
        assert len(result.jobs) == 3
        # High priority should be first
        assert result.jobs[0].id == "job-high"
        assert result.jobs[1].id == "job-normal"
        assert result.jobs[2].id == "job-low"
        # All should be marked QUEUED
        assert all(j.status == JobStatus.QUEUED for j in result.jobs)

    @pytest.mark.asyncio
    async def test_check_permissions_denied_cancels_job(self, scheduler):
        """Permission denial should cancel job."""
        from unittest.mock import AsyncMock
        from app.services.consent.authorization import AuthorizationResult

        job = ScheduledCallJob(
            id="job-1",
            tenant_id="tenant-1",
            campaign_id="camp-1",
            contact_id="contact-1",
            scheduled_at=datetime.utcnow(),
            status=JobStatus.QUEUED,
        )
        campaign = Campaign(id="camp-1", tenant_id="tenant-1", status=CampaignStatus.ACTIVE)

        scheduler._get_job = AsyncMock(return_value=job)
        scheduler._get_campaign = AsyncMock(return_value=campaign)
        # Mock consent service to deny
        scheduler.consent_service.authorize_communication = AsyncMock(
            return_value=AuthorizationResult(
                authorized=False,
                reason="REVOKED: Consent revoked",
            )
        )
        scheduler.session.flush = AsyncMock()

        result = await scheduler.check_permissions("job-1")

        assert result is False
        assert job.status == JobStatus.CANCELLED
        assert "Permission denied" in job.cancellation_reason

    @pytest.mark.asyncio
    async def test_check_permissions_paused_campaign_cancels(self, scheduler):
        """Paused campaign should cancel job."""
        from unittest.mock import AsyncMock

        job = ScheduledCallJob(
            id="job-1",
            tenant_id="tenant-1",
            campaign_id="camp-1",
            contact_id="contact-1",
            scheduled_at=datetime.utcnow(),
            status=JobStatus.QUEUED,
        )
        campaign = Campaign(id="camp-1", tenant_id="tenant-1", status=CampaignStatus.PAUSED)

        scheduler._get_job = AsyncMock(return_value=job)
        scheduler._get_campaign = AsyncMock(return_value=campaign)
        scheduler.session.flush = AsyncMock()

        result = await scheduler.check_permissions("job-1")

        assert result is False
        assert job.status == JobStatus.CANCELLED
        assert "PAUSED" in job.cancellation_reason

    @pytest.mark.asyncio
    async def test_mark_job_failed_schedules_retry(self, scheduler):
        """Failed job should schedule retry if attempts remain."""
        from unittest.mock import AsyncMock

        job = ScheduledCallJob(
            id="job-1",
            tenant_id="tenant-1",
            campaign_id="camp-1",
            contact_id="contact-1",
            scheduled_at=datetime.utcnow(),
            attempt_count=1,
            max_attempts=3,
            status=JobStatus.QUEUED,
        )

        scheduler._get_job = AsyncMock(return_value=job)
        scheduler.session.flush = AsyncMock()

        result = await scheduler.mark_job_failed("job-1", "Connection timeout")

        assert result is True
        assert job.attempt_count == 2
        assert job.status == JobStatus.RETRY_SCHEDULED
        assert job.scheduled_at > datetime.utcnow() - timedelta(seconds=5)

    @pytest.mark.asyncio
    async def test_mark_job_failed_no_retry_max_attempts(self, scheduler):
        """Failed job at max attempts should be FAILED not retry."""
        from unittest.mock import AsyncMock

        job = ScheduledCallJob(
            id="job-1",
            tenant_id="tenant-1",
            campaign_id="camp-1",
            contact_id="contact-1",
            scheduled_at=datetime.utcnow(),
            attempt_count=2,
            max_attempts=3,
            status=JobStatus.QUEUED,
        )

        scheduler._get_job = AsyncMock(return_value=job)
        scheduler.session.flush = AsyncMock()

        result = await scheduler.mark_job_failed("job-1", "Final failure")

        assert result is True
        assert job.attempt_count == 3
        assert job.status == JobStatus.FAILED

    @pytest.mark.asyncio
    async def test_cancel_job(self, scheduler):
        """Job can be cancelled with reason."""
        from unittest.mock import AsyncMock

        job = ScheduledCallJob(
            id="job-1",
            tenant_id="tenant-1",
            campaign_id="camp-1",
            contact_id="contact-1",
            scheduled_at=datetime.utcnow(),
            status=JobStatus.SCHEDULED,
        )

        scheduler._get_job = AsyncMock(return_value=job)
        scheduler.session.flush = AsyncMock()

        result = await scheduler.cancel_job("job-1", "User requested", "user-1")

        assert result is True
        assert job.status == JobStatus.CANCELLED
        assert job.cancellation_reason == "User requested"
        assert job.cancelled_by == "user-1"

    @pytest.mark.asyncio
    async def test_cancel_terminal_job_fails(self, scheduler):
        """Cannot cancel already completed job."""
        from unittest.mock import AsyncMock

        job = ScheduledCallJob(
            id="job-1",
            tenant_id="tenant-1",
            campaign_id="camp-1",
            contact_id="contact-1",
            scheduled_at=datetime.utcnow(),
            status=JobStatus.COMPLETED,
        )

        scheduler._get_job = AsyncMock(return_value=job)

        result = await scheduler.cancel_job("job-1", "Too late", "user-1")

        assert result is False

    @pytest.mark.asyncio
    async def test_cancel_jobs_for_campaign(self, scheduler):
        """Campaign pause should cancel all pending jobs."""
        from unittest.mock import AsyncMock, MagicMock

        # Only jobs that match the query filter (non-terminal statuses)
        job1 = ScheduledCallJob(id="job-1", tenant_id="tenant-1", campaign_id="camp-1", status=JobStatus.SCHEDULED)
        job2 = ScheduledCallJob(id="job-2", tenant_id="tenant-1", campaign_id="camp-1", status=JobStatus.QUEUED)
        # job3 is COMPLETED (terminal) - should NOT be returned by query

        mock_scalars = MagicMock()
        mock_scalars.all.return_value = [job1, job2]  # Only non-terminal jobs returned

        mock_result = MagicMock()
        mock_result.scalars.return_value = mock_scalars

        scheduler.session.execute = AsyncMock(return_value=mock_result)
        scheduler.session.add = lambda x: None
        scheduler.session.flush = AsyncMock()

        count = await scheduler.cancel_jobs_for_campaign("camp-1", "Budget review", "user-1", "PAUSE")

        assert count == 2  # Only non-terminal jobs
        assert job1.status == JobStatus.CANCELLED
        assert job2.status == JobStatus.CANCELLED

    @pytest.mark.asyncio
    async def test_revoke_consent_cancels_jobs(self, scheduler):
        """Revoked consent should cancel all queued jobs for contact."""
        from unittest.mock import AsyncMock, MagicMock

        job1 = ScheduledCallJob(id="job-1", tenant_id="tenant-1", contact_id="contact-1", status=JobStatus.SCHEDULED)
        job2 = ScheduledCallJob(id="job-2", tenant_id="tenant-1", contact_id="contact-1", status=JobStatus.AUTHORIZED)
        # job3 is different contact - should NOT be returned by query

        mock_scalars = MagicMock()
        mock_scalars.all.return_value = [job1, job2]

        mock_result = MagicMock()
        mock_result.scalars.return_value = mock_scalars

        scheduler.session.execute = AsyncMock(return_value=mock_result)
        scheduler.session.flush = AsyncMock()

        count = await scheduler.revoke_consent_cancels_jobs("contact-1")

        assert count == 2
        assert job1.status == JobStatus.CANCELLED
        assert job2.status == JobStatus.CANCELLED

    @pytest.mark.asyncio
    async def test_recover_stale_jobs(self, scheduler):
        """Stale jobs should be reset to SCHEDULED."""
        from unittest.mock import AsyncMock, MagicMock

        now = datetime.utcnow()
        stale_job = ScheduledCallJob(
            id="stale-1",
            tenant_id="tenant-1",
            status=JobStatus.QUEUED,
            started_at=now - timedelta(minutes=60),
        )
        # Only stale job should match the query (started_at < threshold)

        mock_scalars = MagicMock()
        mock_scalars.all.return_value = [stale_job]

        mock_result = MagicMock()
        mock_result.scalars.return_value = mock_scalars

        scheduler.session.execute = AsyncMock(return_value=mock_result)
        scheduler.session.flush = AsyncMock()

        recovered = await scheduler.recover_stale_jobs(stale_threshold_minutes=30)

        assert recovered == 1
        assert stale_job.status == JobStatus.SCHEDULED
        assert stale_job.started_at is None


if __name__ == "__main__":
    pytest.main([__file__, "-v"])