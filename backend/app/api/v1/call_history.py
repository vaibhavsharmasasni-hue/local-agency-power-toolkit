"""Call History API routes — T-10 Call History and Audit Intelligence.

Provides searchable and filterable CRM views of persistent call records.
Tenant-scoped. Protects sensitive information.
"""

from __future__ import annotations

from typing import Any, Optional
import uuid
from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from pydantic import BaseModel, Field
from sqlalchemy import select, func, or_
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.core.rate_limit import limiter
from app.database_async import get_db_session
from app.models.call_history import CallRecord, CallDirection, CallOutcome

router = APIRouter(prefix="/call-history", tags=["call-history"])


class CallRecordResponse(BaseModel):
    id: str
    tenant_id: str
    direction: str
    call_id: str
    provider_event_id: Optional[str] = None
    contact_id: Optional[str] = None
    campaign_id: Optional[str] = None
    opportunity_id: Optional[str] = None
    consent_record_id: Optional[str] = None
    escalation_id: Optional[str] = None
    follow_up_id: Optional[str] = None
    initiated_at: Optional[str] = None
    connected_at: Optional[str] = None
    ended_at: Optional[str] = None
    duration_seconds: Optional[int] = None
    outcome: str
    disposition_notes: Optional[str] = None
    transcript_authorized: bool = False
    dnc_checked: bool
    consent_verified: bool
    business_hours_verified: bool
    created_at: str


class CallRecordListResponse(BaseModel):
    items: list[CallRecordResponse]
    total: int
    limit: int
    offset: int


class CallRecordCreate(BaseModel):
    direction: CallDirection
    call_id: str
    provider_event_id: Optional[str] = None
    contact_id: Optional[str] = None
    campaign_id: Optional[str] = None
    opportunity_id: Optional[str] = None
    consent_record_id: Optional[str] = None
    escalation_id: Optional[str] = None
    follow_up_id: Optional[str] = None
    initiated_at: Optional[str] = None
    connected_at: Optional[str] = None
    ended_at: Optional[str] = None
    duration_seconds: Optional[int] = None
    outcome: CallOutcome = CallOutcome.UNKNOWN
    disposition_notes: Optional[str] = None
    transcript: Optional[str] = None
    transcript_authorized: bool = False
    dnc_checked: bool = False
    consent_verified: bool = False
    business_hours_verified: bool = False


@router.post(
    "",
    response_model=CallRecordResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a call record",
)
@limiter.limit("30/minute")
async def create_call_record(
    request: Request,
    payload: CallRecordCreate,
    db: AsyncSession = Depends(get_db_session),
    current_user: dict = Depends(get_current_user),
) -> Any:
    """Create a persistent call record."""
    tenant_id = current_user["tenant_id"]
    user_id = current_user["user_id"]

    # Check for duplicate call_id
    existing = await db.execute(
        select(CallRecord).where(
            CallRecord.call_id == payload.call_id,
            CallRecord.tenant_id == tenant_id,
        )
    )
    if existing.scalar_one_or_none():
        raise HTTPException(
            status_code=409,
            detail=f"Call record {payload.call_id} already exists",
        )

    import json
    record = CallRecord(
        id=str(uuid.uuid4()),
        tenant_id=tenant_id,
        direction=payload.direction,
        call_id=payload.call_id,
        provider_event_id=payload.provider_event_id,
        contact_id=payload.contact_id,
        campaign_id=payload.campaign_id,
        opportunity_id=payload.opportunity_id,
        consent_record_id=payload.consent_record_id,
        escalation_id=payload.escalation_id,
        follow_up_id=payload.follow_up_id,
        initiated_at=payload.initiated_at,
        connected_at=payload.connected_at,
        ended_at=payload.ended_at,
        duration_seconds=payload.duration_seconds,
        outcome=payload.outcome,
        disposition_notes=payload.disposition_notes,
        transcript=payload.transcript,
        transcript_authorized=payload.transcript_authorized,
        dnc_checked=payload.dnc_checked,
        consent_verified=payload.consent_verified,
        business_hours_verified=payload.business_hours_verified,
        created_by=user_id,
    )

    db.add(record)
    await db.commit()
    await db.refresh(record)

    return _record_to_response(record)


@router.get(
    "",
    response_model=CallRecordListResponse,
    summary="List call records with filtering",
)
@limiter.limit("60/minute")
async def list_call_records(
    request: Request,
    direction: Optional[CallDirection] = Query(None),
    outcome: Optional[CallOutcome] = Query(None),
    contact_id: Optional[str] = Query(None),
    campaign_id: Optional[str] = Query(None),
    limit: int = Query(50, ge=1, le=100),
    offset: int = Query(0, ge=0),
    db: AsyncSession = Depends(get_db_session),
    current_user: dict = Depends(get_current_user),
) -> Any:
    """List call records with tenant-scoped filtering."""
    tenant_id = current_user["tenant_id"]

    query = select(CallRecord).where(CallRecord.tenant_id == tenant_id)

    if direction:
        query = query.where(CallRecord.direction == direction)
    if outcome:
        query = query.where(CallRecord.outcome == outcome)
    if contact_id:
        query = query.where(CallRecord.contact_id == contact_id)
    if campaign_id:
        query = query.where(CallRecord.campaign_id == campaign_id)

    # Count total
    count_query = select(func.count()).select_from(query.subquery())
    total = (await db.execute(count_query)).scalar_one()

    # Apply pagination
    query = query.order_by(CallRecord.created_at.desc()).limit(limit).offset(offset)
    result = await db.execute(query)
    records = result.scalars().all()

    return CallRecordListResponse(
        items=[_record_to_response(r) for r in records],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.get(
    "/{call_id}",
    response_model=CallRecordResponse,
    summary="Get a call record by ID",
)
@limiter.limit("60/minute")
async def get_call_record(
    request: Request,
    call_id: str,
    db: AsyncSession = Depends(get_db_session),
    current_user: dict = Depends(get_current_user),
) -> Any:
    """Get a single call record."""
    tenant_id = current_user["tenant_id"]

    result = await db.execute(
        select(CallRecord).where(
            CallRecord.call_id == call_id,
            CallRecord.tenant_id == tenant_id,
        )
    )
    record = result.scalar_one_or_none()

    if not record:
        raise HTTPException(status_code=404, detail="Call record not found")

    return _record_to_response(record)


@router.get(
    "/stats",
    summary="Call history statistics",
)
@limiter.limit("30/minute")
async def get_call_stats(
    request: Request,
    db: AsyncSession = Depends(get_db_session),
    current_user: dict = Depends(get_current_user),
) -> Any:
    """Get call statistics for the tenant."""
    tenant_id = current_user["tenant_id"]

    result = await db.execute(
        select(
            CallRecord.outcome,
            func.count(CallRecord.id),
        ).where(
            CallRecord.tenant_id == tenant_id,
        ).group_by(CallRecord.outcome)
    )
    outcome_stats = {outcome.value: count for outcome, count in result.all()}

    result = await db.execute(
        select(
            CallRecord.direction,
            func.count(CallRecord.id),
        ).where(
            CallRecord.tenant_id == tenant_id,
        ).group_by(CallRecord.direction)
    )
    direction_stats = {direction.value: count for direction, count in result.all()}

    total = sum(outcome_stats.values())

    return {
        "tenant_id": tenant_id,
        "total_calls": total,
        "by_outcome": outcome_stats,
        "by_direction": direction_stats,
    }


def _record_to_response(record: CallRecord) -> CallRecordResponse:
    return CallRecordResponse(
        id=str(record.id),
        tenant_id=record.tenant_id,
        direction=record.direction.value,
        call_id=record.call_id,
        provider_event_id=record.provider_event_id,
        contact_id=record.contact_id,
        campaign_id=record.campaign_id,
        opportunity_id=record.opportunity_id,
        consent_record_id=record.consent_record_id,
        escalation_id=record.escalation_id,
        follow_up_id=record.follow_up_id,
        initiated_at=record.initiated_at.isoformat() if record.initiated_at else "",
        connected_at=record.connected_at.isoformat() if record.connected_at else "",
        ended_at=record.ended_at.isoformat() if record.ended_at else "",
        duration_seconds=record.duration_seconds,
        outcome=record.outcome.value,
        disposition_notes=record.disposition_notes,
        transcript_authorized=bool(record.transcript_authorized),
        dnc_checked=bool(record.dnc_checked),
        consent_verified=bool(record.consent_verified),
        business_hours_verified=bool(record.business_hours_verified),
        created_at=record.created_at.isoformat() if record.created_at else "",
    )
