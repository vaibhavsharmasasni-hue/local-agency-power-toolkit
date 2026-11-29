"""Scheduler management API routes — SIMULATION_ONLY."""

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from pydantic import BaseModel, Field
from typing import Optional, List
import uuid
from datetime import datetime, timezone

from app.database_async import get_db_session
from app.api.deps import get_current_user
from app.models.scheduler import ScheduledCallJob as ScheduledJob, JobStatus, JobPriority
from app.services.consent.authorization import ConsentAuthorizationService, CommunicationPurpose, CommunicationChannel
from app.core.rate_limit import limiter

router = APIRouter(prefix="/scheduler", tags=["scheduler"])


class ScheduledJobResponse(BaseModel):
    id: str
    job_type: str
    campaign_id: str
    contact_id: Optional[str]
    payload: dict
    priority: int
    scheduled_at: Optional[str] = None
    status: str
    created_at: Optional[str] = None
    started_at: Optional[str] = None
    completed_at: Optional[str] = None
    attempt_count: int = 0
    retry_count: int = 0


class ScheduledJobCreate(BaseModel):
    job_type: str = Field(..., pattern="^(OUTBOUND_CALL|TEST|FAILING_TEST)$")
    campaign_id: str
    contact_id: Optional[str] = None
    payload: dict = Field(default_factory=dict)
    priority: int = Field(100, ge=1, le=1000)
    scheduled_at: Optional[str] = None
    timezone: Optional[str] = None
    idempotency_key: Optional[str] = None
    max_retries: int = Field(3, ge=0, le=10)
    retry_backoff_seconds: int = Field(60, ge=1, le=3600)


@router.post("/jobs", response_model=ScheduledJobResponse, status_code=status.HTTP_201_CREATED)
@limiter.limit("30/minute")
async def create_scheduled_job(
    request: Request,
    payload: ScheduledJobCreate,
    db: AsyncSession = Depends(get_db_session),
    current_user: dict = Depends(get_current_user),
):
    """Create a new scheduled job."""
    import json
    tenant_id = current_user["tenant_id"]
    user_id = current_user["user_id"]

    # Check idempotency key
    if payload.idempotency_key:
        result = await db.execute(
            select(ScheduledJob).where(
                ScheduledJob.idempotency_key == payload.idempotency_key,
                ScheduledJob.tenant_id == tenant_id,
            )
        )
        existing = result.scalar_one_or_none()
        if existing:
            existing_payload = json.loads(existing.job_metadata) if existing.job_metadata else {}
            return ScheduledJobResponse(
                id=str(existing.id),
                job_type=existing.job_type.value if hasattr(existing.job_type, 'value') else existing.job_type,
                campaign_id=str(existing.campaign_id),
                contact_id=existing.contact_id,
                payload=existing_payload,
                priority=existing.priority,
                scheduled_at=existing.scheduled_at.isoformat() if existing.scheduled_at else None,
                status=existing.status.value if hasattr(existing.status, 'value') else existing.status,
                created_at=existing.created_at.isoformat() if existing.created_at else None,
                started_at=existing.started_at.isoformat() if existing.started_at else None,
                completed_at=existing.completed_at.isoformat() if existing.completed_at else None,
            )

    # Parse scheduled_at if provided
    scheduled_at = None
    if payload.scheduled_at:
        from dateutil import parser
        scheduled_at = parser.isoparse(payload.scheduled_at)
        # Convert to UTC if timezone provided
        if payload.timezone and payload.timezone != "UTC":
            try:
                from zoneinfo import ZoneInfo
                tz = ZoneInfo(payload.timezone)
                if scheduled_at.tzinfo is None:
                    # Assume scheduled_at is in local time, convert to UTC
                    local_dt = scheduled_at.replace(tzinfo=tz)
                    scheduled_at = local_dt.astimezone(ZoneInfo("UTC")).replace(tzinfo=None)
                else:
                    scheduled_at = scheduled_at.astimezone(ZoneInfo("UTC")).replace(tzinfo=None)
            except Exception:
                # Fallback to UTC if timezone conversion fails
                if scheduled_at.tzinfo is None:
                    scheduled_at = scheduled_at.replace(tzinfo=timezone.utc)
                scheduled_at = scheduled_at.astimezone(timezone.utc).replace(tzinfo=None)
        elif scheduled_at.tzinfo is None:
            scheduled_at = scheduled_at.replace(tzinfo=timezone.utc)
    else:
        scheduled_at = datetime.now(timezone.utc)

    # Check campaign status
    from app.models.campaign import Campaign, CampaignStatus
    campaign_result = await db.execute(
        select(Campaign).where(Campaign.id == payload.campaign_id, Campaign.tenant_id == tenant_id)
    )
    campaign = campaign_result.scalar_one_or_none()
    if not campaign:
        raise HTTPException(status_code=404, detail="Campaign not found")
    if campaign.status in (CampaignStatus.PAUSED, CampaignStatus.TERMINATED, CampaignStatus.EMERGENCY_STOPPED):
        raise HTTPException(status_code=400, detail=f"Cannot create job for campaign in {campaign.status.value} status")

    # Provide defaults for required model fields
    contact_id = payload.contact_id
    if not contact_id:
        # For test compatibility, generate a test contact ID
        contact_id = "test-contact-" + str(uuid.uuid4())[:8]
    idempotency_key = payload.idempotency_key or str(uuid.uuid4())

    # Consent check for OUTBOUND_CALL jobs
    if payload.job_type == "OUTBOUND_CALL":
        consent_service = ConsentAuthorizationService(db, tenant_id)
        # Get campaign to determine purpose
        from app.models.campaign import Campaign
        campaign_result = await db.execute(
            select(Campaign).where(Campaign.id == payload.campaign_id, Campaign.tenant_id == tenant_id)
        )
        campaign = campaign_result.scalar_one_or_none()

        # Default to SALES_OUTREACH if campaign doesn't specify
        purpose = CommunicationPurpose.SALES_OUTREACH
        if campaign and campaign.purpose:
            try:
                purpose = CommunicationPurpose(campaign.purpose)
            except ValueError:
                pass  # Use default

        # Check consent - for OUTBOUND_CALL scheduling, we use authorize_communication (strict)
        # because scheduling an outbound call is equivalent to authorizing the communication
        auth_result = await consent_service.authorize_communication(
            contact_id=contact_id,
            purpose=purpose,
            channel=CommunicationChannel.VOICE,
        )

        if not auth_result.authorized:
            raise HTTPException(
                status_code=403,
                detail=f"Consent check failed: {auth_result.reason}"
            )

    import json
    job = ScheduledJob(
        id=str(uuid.uuid4()),
        tenant_id=tenant_id,
        job_type=payload.job_type,
        campaign_id=payload.campaign_id,
        contact_id=contact_id,
        job_metadata=json.dumps(payload.payload) if payload.payload else None,
        priority=payload.priority,
        scheduled_at=scheduled_at,
        status=JobStatus.SCHEDULED,
        idempotency_key=idempotency_key,
        max_attempts=payload.max_retries,
        cooldown_duration_hours=1,
        phone_number="+15551234567",
        direction="outbound",
        language="en",
        timezone="UTC",
        created_by=user_id,
    )

    db.add(job)
    await db.commit()
    await db.refresh(job)

    import json
    payload_data = json.loads(job.job_metadata) if job.job_metadata else {}

    return ScheduledJobResponse(
        id=str(job.id),
        job_type=job.job_type.value if hasattr(job.job_type, 'value') else job.job_type,
        campaign_id=str(job.campaign_id),
        contact_id=job.contact_id,
        payload=payload_data,
        priority=job.priority,
        scheduled_at=job.scheduled_at.isoformat() if job.scheduled_at else None,
        status=job.status.value if hasattr(job.status, 'value') else job.status,
        created_at=job.created_at.isoformat() if job.created_at else None,
        started_at=job.started_at.isoformat() if job.started_at else None,
        completed_at=job.completed_at.isoformat() if job.completed_at else None,
        attempt_count=job.attempt_count,
        retry_count=job.attempt_count,
    )


@router.get("/jobs", response_model=List[ScheduledJobResponse])
async def list_scheduled_jobs(
    campaign_id: Optional[str] = None,
    status_filter: Optional[str] = None,
    job_type: Optional[str] = None,
    limit: int = 50,
    offset: int = 0,
    db: AsyncSession = Depends(get_db_session),
    current_user: dict = Depends(get_current_user),
):
    """List scheduled jobs for the current tenant."""
    tenant_id = current_user["tenant_id"]

    query = select(ScheduledJob).where(ScheduledJob.tenant_id == tenant_id)

    if campaign_id:
        query = query.where(ScheduledJob.campaign_id == campaign_id)
    if status_filter:
        query = query.where(ScheduledJob.status == status_filter)
    if job_type:
        query = query.where(ScheduledJob.job_type == job_type)

    query = query.order_by(ScheduledJob.created_at.desc()).limit(limit).offset(offset)
    result = await db.execute(query)
    jobs = result.scalars().all()

    import json
    return [
        ScheduledJobResponse(
            id=str(j.id),
            job_type=j.job_type.value if hasattr(j.job_type, 'value') else j.job_type,
            campaign_id=str(j.campaign_id),
            contact_id=j.contact_id,
            payload=json.loads(j.job_metadata) if j.job_metadata else {},
            priority=j.priority,
            scheduled_at=j.scheduled_at.isoformat() if j.scheduled_at else None,
            status=j.status.value if hasattr(j.status, 'value') else j.status,
            created_at=j.created_at.isoformat() if j.created_at else None,
            started_at=j.started_at.isoformat() if j.started_at else None,
            completed_at=j.completed_at.isoformat() if j.completed_at else None,
        )
        for j in jobs
    ]


@router.get("/jobs/{job_id}", response_model=ScheduledJobResponse)
@limiter.limit("60/minute")
async def get_scheduled_job(
    request: Request,
    job_id: str,
    db: AsyncSession = Depends(get_db_session),
    current_user: dict = Depends(get_current_user),
):
    """Get a single scheduled job by ID."""
    tenant_id = current_user["tenant_id"]

    query = select(ScheduledJob).where(
        ScheduledJob.id == job_id,
        ScheduledJob.tenant_id == tenant_id,
    )
    result = await db.execute(query)
    job = result.scalar_one_or_none()

    if not job:
        raise HTTPException(status_code=404, detail="Job not found")

    import json
    payload_data = json.loads(job.job_metadata) if job.job_metadata else {}

    return ScheduledJobResponse(
        id=str(job.id),
        job_type=job.job_type.value if hasattr(job.job_type, 'value') else job.job_type,
        campaign_id=str(job.campaign_id),
        contact_id=job.contact_id,
        payload=payload_data,
        priority=job.priority,
        scheduled_at=job.scheduled_at.isoformat() if job.scheduled_at else None,
        status=job.status.value if hasattr(job.status, 'value') else job.status,
        created_at=job.created_at.isoformat() if job.created_at else None,
        started_at=job.started_at.isoformat() if job.started_at else None,
        completed_at=job.completed_at.isoformat() if job.completed_at else None,
        attempt_count=job.attempt_count,
        retry_count=job.attempt_count,
    )