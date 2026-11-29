"""
Durable Call Scheduler Service — T-04

Service for managing persistent scheduled call jobs with:
- Timezone-aware execution
- Priority ordering
- Permission checks at execution time
- Expired approval handling
- Duplicate prevention
- Controlled retries
- Idempotency
- Job cancellation
- Restart recovery
- Campaign pause/emergency stop
"""

import json
import uuid
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Optional, List
from zoneinfo import ZoneInfo

from sqlalchemy import select, func, and_, or_
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.scheduler import (
    ScheduledCallJob,
    JobStatus,
    JobPriority,
    SchedulerState,
    CampaignPauseRecord,
)
from app.models.campaign import Campaign, CampaignStatus
from app.models.contact import Contact
from app.models.consent import ConsentRecord, ConsentStatus
from app.services.consent.authorization import ConsentAuthorizationService


@dataclass
class ScheduleJobRequest:
    """Request to schedule a call job."""
    campaign_id: str
    contact_id: str
    opportunity_id: Optional[str] = None
    scheduled_at: datetime = None  # Will be set to now if not provided
    timezone: str = "UTC"
    priority: int = JobPriority.NORMAL
    sequence_number: int = 0
    direction: str = "outbound"
    phone_number: str = ""
    language: str = "en"
    max_attempts: int = 3
    cooldown_duration_hours: int = 24
    idempotency_key: Optional[str] = None
    metadata: Optional[dict] = None


@dataclass
class ScheduleResult:
    """Result of a scheduling operation."""
    success: bool
    job: Optional[ScheduledCallJob] = None
    message: str = ""
    errors: list[str] = None

    def __post_init__(self):
        if self.errors is None:
            self.errors = []


@dataclass
class ClaimResult:
    """Result of claiming jobs for execution."""
    success: bool
    jobs: List[ScheduledCallJob] = None
    message: str = ""

    def __post_init__(self):
        if self.jobs is None:
            self.jobs = []


class DurableCallScheduler:
    """
    Durable call scheduler with persistent job queue.
    All operations are simulation-only.
    """

    def __init__(self, session: AsyncSession, tenant_id: str, worker_id: str):
        self.session = session
        self.tenant_id = tenant_id
        self.worker_id = worker_id
        self.consent_service = ConsentAuthorizationService(session, tenant_id)

    async def schedule_job(self, request: ScheduleJobRequest) -> ScheduleResult:
        """
        Schedule a new call job.
        - Generates idempotency key if not provided
        - Validates campaign is active
        - Prevents duplicate scheduling
        """
        # Generate idempotency key
        if not request.idempotency_key:
            request.idempotency_key = self._generate_idempotency_key(
                request.campaign_id, request.contact_id, request.scheduled_at
            )

        # Check for existing job with same idempotency key
        existing = await self._get_job_by_idempotency_key(request.idempotency_key)
        if existing:
            return ScheduleResult(
                success=False,
                message="Duplicate job detected (idempotency key exists)",
                errors=["DUPLICATE_IDEMPOTENCY_KEY"],
            )

        # Verify campaign exists and is active
        campaign = await self._get_campaign(request.campaign_id)
        if not campaign:
            return ScheduleResult(success=False, message="Campaign not found", errors=["CAMPAIGN_NOT_FOUND"])

        if campaign.status != CampaignStatus.ACTIVE:
            return ScheduleResult(
                success=False,
                message=f"Campaign not active (status: {campaign.status.value})",
                errors=["CAMPAIGN_NOT_ACTIVE"],
            )

        # Verify contact exists and belongs to tenant
        contact = await self._get_contact(request.contact_id)
        if not contact:
            return ScheduleResult(success=False, message="Contact not found", errors=["CONTACT_NOT_FOUND"])
        if contact.client_company_id != self.tenant_id:
            return ScheduleResult(success=False, message="Cross-tenant contact", errors=["CROSS_TENANT"])

        # Set default scheduled_at to now if not provided
        scheduled_at = request.scheduled_at or datetime.utcnow()

        # Convert to UTC if timezone provided
        if request.timezone != "UTC":
            try:
                tz = ZoneInfo(request.timezone)
                # Assume scheduled_at is in local time, convert to UTC
                local_dt = scheduled_at.replace(tzinfo=tz)
                scheduled_at = local_dt.astimezone(ZoneInfo("UTC")).replace(tzinfo=None)
            except Exception:
                pass  # Use as-is if timezone conversion fails

        job = ScheduledCallJob(
            tenant_id=self.tenant_id,
            campaign_id=request.campaign_id,
            contact_id=request.contact_id,
            opportunity_id=request.opportunity_id,
            scheduled_at=scheduled_at,
            timezone=request.timezone,
            priority=request.priority,
            sequence_number=request.sequence_number,
            direction=request.direction,
            phone_number=request.phone_number,
            language=request.language,
            max_attempts=request.max_attempts,
            cooldown_duration_hours=request.cooldown_duration_hours,
            idempotency_key=request.idempotency_key,
            job_metadata=json.dumps(request.metadata) if request.metadata else None,
            created_by="scheduler",
        )

        self.session.add(job)
        await self.session.flush()

        return ScheduleResult(success=True, job=job, message="Job scheduled")

    async def claim_jobs(
        self,
        limit: int = 10,
        max_priority: int = JobPriority.EMERGENCY,
    ) -> ClaimResult:
        """
        Atomically claim jobs for execution.
        - Orders by priority (desc), then scheduled_at (asc), then sequence_number (asc)
        - Updates status to QUEUED
        - Records worker claim in scheduler state
        - Prevents duplicate execution by other workers
        """
        now = datetime.utcnow()

        # Find claimable jobs
        query = select(ScheduledCallJob).where(
            ScheduledCallJob.tenant_id == self.tenant_id,
            ScheduledCallJob.status == JobStatus.SCHEDULED,
            ScheduledCallJob.scheduled_at <= now,
            ScheduledCallJob.priority <= max_priority,
        ).order_by(
            ScheduledCallJob.priority.desc(),
            ScheduledCallJob.scheduled_at.asc(),
            ScheduledCallJob.sequence_number.asc(),
        ).limit(limit).with_for_update(skip_locked=True)

        result = await self.session.execute(query)
        jobs = list(result.scalars().all())

        if not jobs:
            return ClaimResult(success=True, jobs=[], message="No jobs available")

        # Update job statuses
        claimed_job_ids = []
        for job in jobs:
            job.status = JobStatus.QUEUED
            job.started_at = now
            claimed_job_ids.append(job.id)

        # Flush job status updates first
        await self.session.flush()

        # Record in scheduler state (after flush to avoid nested flush)
        await self._record_worker_claim(claimed_job_ids)

        await self.session.flush()

        return ClaimResult(success=True, jobs=jobs, message=f"Claimed {len(jobs)} jobs")

    async def check_permissions(self, job_id: str) -> bool:
        """
        Check permissions for a job at execution time.
        Rechecks consent immediately before simulated call execution.
        """
        job = await self._get_job(job_id)
        if not job:
            return False

        # Check if campaign was paused/stopped
        campaign = await self._get_campaign(job.campaign_id)
        if not campaign or campaign.status in {
            CampaignStatus.PAUSED,
            CampaignStatus.TERMINATED,
            CampaignStatus.EMERGENCY_STOPPED,
        }:
            job.status = JobStatus.CANCELLED
            job.cancellation_reason = f"Campaign {campaign.status.value if campaign else 'not found'}"
            job.cancelled_at = datetime.utcnow()
            await self.session.flush()
            return False

        # Check consent authorization
        auth_result = await self.consent_service.authorize_communication(
            contact_id=job.contact_id,
            purpose="SALES_OUTREACH",  # Default, could be from campaign
            channel="VOICE",
            opportunity_id=job.opportunity_id,
            campaign_id=job.campaign_id,
        )

        job.permission_checked_at = datetime.utcnow()
        job.permission_result = json.dumps({
            "authorized": auth_result.authorized,
            "reason": auth_result.reason,
        })
        job.consent_record_id = auth_result.consent_record.id if auth_result.consent_record else None

        if auth_result.authorized:
            job.status = JobStatus.AUTHORIZED
            await self.session.flush()
            return True
        else:
            job.status = JobStatus.CANCELLED
            job.cancellation_reason = f"Permission denied: {auth_result.reason}"
            job.cancelled_at = datetime.utcnow()
            await self.session.flush()
            return False

    async def mark_job_completed(self, job_id: str, call_id: str) -> bool:
        """Mark job as completed successfully."""
        job = await self._get_job(job_id)
        if not job:
            return False

        job.status = JobStatus.COMPLETED
        job.completed_at = datetime.utcnow()
        job.call_id = call_id
        await self.session.flush()
        return True

    async def mark_job_failed(self, job_id: str, error: str) -> bool:
        """Mark job as failed, schedule retry if attempts remain."""
        job = await self._get_job(job_id)
        if not job:
            return False

        job.attempt_count += 1
        job.last_attempt_at = datetime.utcnow()
        job.last_error = error

        # Check if job can retry based on attempt count (not current status)
        if job.attempt_count < job.max_attempts:
            # Schedule retry after cooldown
            job.status = JobStatus.RETRY_SCHEDULED
            job.scheduled_at = datetime.utcnow() + timedelta(hours=job.cooldown_duration_hours)
        else:
            job.status = JobStatus.FAILED
            job.completed_at = datetime.utcnow()

        await self.session.flush()
        return True

    async def cancel_job(self, job_id: str, reason: str, cancelled_by: str) -> bool:
        """Cancel a scheduled job."""
        job = await self._get_job(job_id)
        if not job:
            return False

        if job.is_terminal():
            return False

        job.status = JobStatus.CANCELLED
        job.cancellation_reason = reason
        job.cancelled_at = datetime.utcnow()
        job.cancelled_by = cancelled_by
        await self.session.flush()
        return True

    async def cancel_jobs_for_campaign(
        self,
        campaign_id: str,
        reason: str,
        initiated_by: str,
        pause_type: str = "PAUSE",
    ) -> int:
        """
        Cancel all pending jobs for a campaign (pause or emergency stop).
        Returns count of cancelled jobs.
        """
        # Find all non-terminal jobs for this campaign
        query = select(ScheduledCallJob).where(
            ScheduledCallJob.tenant_id == self.tenant_id,
            ScheduledCallJob.campaign_id == campaign_id,
            ScheduledCallJob.status.in_({
                JobStatus.SCHEDULED,
                JobStatus.PENDING_PERMISSION,
                JobStatus.AUTHORIZED,
                JobStatus.QUEUED,
                JobStatus.RETRY_SCHEDULED,
            }),
        )

        result = await self.session.execute(query)
        jobs = list(result.scalars().all())

        cancelled_ids = []
        for job in jobs:
            job.status = JobStatus.CANCELLED
            job.cancellation_reason = f"Campaign {pause_type}: {reason}"
            job.cancelled_at = datetime.utcnow()
            job.cancelled_by = initiated_by
            cancelled_ids.append(job.id)

        # Record pause event
        pause_record = CampaignPauseRecord(
            tenant_id=self.tenant_id,
            campaign_id=campaign_id,
            pause_type=pause_type,
            reason=reason,
            affected_job_count=len(jobs),
            cancelled_job_ids=json.dumps(cancelled_ids),
            initiated_by=initiated_by,
        )
        self.session.add(pause_record)

        await self.session.flush()
        return len(jobs)

    async def revoke_consent_cancels_jobs(self, contact_id: str) -> int:
        """Cancel all queued jobs for a contact when consent is revoked."""
        query = select(ScheduledCallJob).where(
            ScheduledCallJob.tenant_id == self.tenant_id,
            ScheduledCallJob.contact_id == contact_id,
            ScheduledCallJob.status.in_({
                JobStatus.SCHEDULED,
                JobStatus.PENDING_PERMISSION,
                JobStatus.AUTHORIZED,
                JobStatus.QUEUED,
                JobStatus.RETRY_SCHEDULED,
            }),
        )

        result = await self.session.execute(query)
        jobs = list(result.scalars().all())

        for job in jobs:
            job.status = JobStatus.CANCELLED
            job.cancellation_reason = "Consent revoked"
            job.cancelled_at = datetime.utcnow()

        await self.session.flush()
        return len(jobs)

    async def recover_stale_jobs(self, stale_threshold_minutes: int = 30) -> int:
        """
        Recover jobs stuck in QUEUED or IN_PROGRESS (worker crashed).
        Called on scheduler restart.
        """
        threshold = datetime.utcnow() - timedelta(minutes=stale_threshold_minutes)

        query = select(ScheduledCallJob).where(
            ScheduledCallJob.tenant_id == self.tenant_id,
            ScheduledCallJob.status.in_({JobStatus.QUEUED, JobStatus.IN_PROGRESS}),
            ScheduledCallJob.started_at < threshold,
        )

        result = await self.session.execute(query)
        jobs = list(result.scalars().all())

        recovered = 0
        for job in jobs:
            # Reset to SCHEDULED for re-claiming
            job.status = JobStatus.SCHEDULED
            job.started_at = None
            recovered += 1

        await self.session.flush()
        return recovered

    async def get_job_stats(self) -> dict:
        """Get job statistics for monitoring."""
        query = select(
            ScheduledCallJob.status,
            func.count(ScheduledCallJob.id)
        ).where(
            ScheduledCallJob.tenant_id == self.tenant_id,
        ).group_by(ScheduledCallJob.status)

        result = await self.session.execute(query)
        stats = {status.value: count for status, count in result.all()}

        return {
            "tenant_id": self.tenant_id,
            "worker_id": self.worker_id,
            "job_counts": stats,
            "total": sum(stats.values()),
            "timestamp": datetime.utcnow().isoformat(),
        }

    # Private helpers

    def _generate_idempotency_key(
        self,
        campaign_id: str,
        contact_id: str,
        scheduled_at: Optional[datetime],
    ) -> str:
        """Generate deterministic idempotency key."""
        if scheduled_at is None:
            scheduled_at = datetime.utcnow()
        base = f"{campaign_id}:{contact_id}:{scheduled_at.isoformat()}"
        return str(uuid.uuid5(uuid.NAMESPACE_DNS, base))

    async def _get_job(self, job_id: str) -> Optional[ScheduledCallJob]:
        result = await self.session.execute(
            select(ScheduledCallJob).where(
                ScheduledCallJob.id == job_id,
                ScheduledCallJob.tenant_id == self.tenant_id,
            )
        )
        return result.scalar_one_or_none()

    async def _get_job_by_idempotency_key(self, idempotency_key: str) -> Optional[ScheduledCallJob]:
        result = await self.session.execute(
            select(ScheduledCallJob).where(
                ScheduledCallJob.tenant_id == self.tenant_id,
                ScheduledCallJob.idempotency_key == idempotency_key,
            )
        )
        return result.scalar_one_or_none()

    async def _get_campaign(self, campaign_id: str) -> Optional[Campaign]:
        result = await self.session.execute(
            select(Campaign).where(
                Campaign.id == campaign_id,
                Campaign.tenant_id == self.tenant_id,
            )
        )
        return result.scalar_one_or_none()

    async def _get_contact(self, contact_id: str) -> Optional[Contact]:
        result = await self.session.execute(
            select(Contact).where(Contact.id == contact_id)
        )
        return result.scalar_one_or_none()

    async def _record_worker_claim(self, job_ids: List[str]) -> None:
        """Record worker claim in scheduler state."""
        import json
        result = await self.session.execute(
            select(SchedulerState).where(
                SchedulerState.tenant_id == self.tenant_id,
                SchedulerState.worker_id == self.worker_id,
            )
        )
        state = result.scalar_one_or_none()

        if not state:
            state = SchedulerState(
                tenant_id=self.tenant_id,
                worker_id=self.worker_id,
                claimed_job_ids=json.dumps(job_ids),
                last_heartbeat=datetime.utcnow(),
                is_active=True,
                jobs_processed=len(job_ids),
                jobs_failed=0,
            )
            self.session.add(state)
        else:
            state.claimed_job_ids = json.dumps(job_ids)
            state.last_heartbeat = datetime.utcnow()
            state.jobs_processed += len(job_ids)