"""Consent management API routes — SIMULATION_ONLY."""

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from pydantic import BaseModel, Field
from typing import Optional, List
import uuid
import re
from datetime import datetime

from app.database_async import get_db_session
from app.api.deps import get_current_user
from app.models.consent import ConsentRecord, ConsentStatus, CommunicationChannel as ConsentChannel, ConsentProvenance
from app.services.scheduler.queue import DurableCallScheduler
from app.models.followup import FollowUpTask, FollowUpTaskStatus

router = APIRouter(prefix="/consent", tags=["consent"])


class ConsentRecordCreate(BaseModel):
    contact_id: str
    channel: ConsentChannel = ConsentChannel.VOICE
    contact_value: str = Field(..., min_length=1, max_length=500)
    provenance: str = Field("EXPLICIT_OPT_IN", pattern="^(EXPLICIT_OPT_IN|IMPLIED_FROM_CONTEXT|VERBAL_CONFIRMATION|WRITTEN_AGREEMENT|THIRD_PARTY_SOURCE|LEGITIMATE_INTEREST|CONTRACTUAL_NECESSITY)$")
    status: ConsentStatus = ConsentStatus.GRANTED
    purpose: Optional[str] = Field("SALES_OUTREACH", pattern="^(SALES_OUTREACH|CUSTOMER_SERVICE|APPOINTMENT_REMINDER|PROPOSAL_DELIVERY|CONTRACT_NEGOTIATION|ESCALATION|FOLLOW_UP|MARKETING|COMPLIANCE)$")


def validate_email(email: str) -> bool:
    """Validate email format."""
    pattern = r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$'
    return bool(re.match(pattern, email))


def validate_phone(phone: str) -> bool:
    """Validate phone number format."""
    # Simple validation - allow +, digits, spaces, dashes, parentheses
    pattern = r'^[\+]?[\d\s\-\(\)]{7,}$'
    return bool(re.match(pattern, phone))


class ConsentRecordResponse(BaseModel):
    id: str
    contact_id: str
    tenant_id: str
    channel: str
    contact_value: str
    contact_value_hash: str
    consent_type: str
    status: str
    created_at: Optional[str] = None
    expires_at: Optional[str] = None
    revoked_at: Optional[str] = None


@router.get("/records", response_model=List[ConsentRecordResponse])
async def list_consent_records(
    contact_id: Optional[str] = None,
    status_filter: Optional[str] = None,
    channel: Optional[str] = None,
    limit: int = 50,
    offset: int = 0,
    db: AsyncSession = Depends(get_db_session),
    current_user: dict = Depends(get_current_user),
):
    """List consent records for the current tenant."""
    tenant_id = current_user["tenant_id"]

    query = select(ConsentRecord).where(ConsentRecord.tenant_id == tenant_id)

    if contact_id:
        query = query.where(ConsentRecord.contact_id == contact_id)
    if status_filter:
        query = query.where(ConsentRecord.status == status_filter)
    if channel:
        query = query.where(ConsentRecord.channel == channel)

    query = query.order_by(ConsentRecord.created_at.desc()).limit(limit).offset(offset)
    result = await db.execute(query)
    records = result.scalars().all()

    return [
        ConsentRecordResponse(
            id=str(r.id),
            contact_id=r.contact_id,
            tenant_id=str(r.tenant_id),
            channel=r.channel.value,
            contact_value=r.contact_value,
            contact_value_hash=r.contact_value_hash,
            consent_type=r.purpose.value if hasattr(r.purpose, 'value') else r.purpose,
            status=r.status.value,
            created_at=r.created_at.isoformat() if r.created_at else None,
            expires_at=r.expires_at.isoformat() if r.expires_at else None,
            revoked_at=r.revoked_at.isoformat() if r.revoked_at else None,
        )
        for r in records
    ]


@router.post("/records", response_model=ConsentRecordResponse, status_code=status.HTTP_201_CREATED)
async def create_consent_record(
    payload: ConsentRecordCreate,
    db: AsyncSession = Depends(get_db_session),
    current_user: dict = Depends(get_current_user),
):
    """Create a new consent record."""
    tenant_id = current_user["tenant_id"]
    user_id = current_user["user_id"]

    # Validate contact value based on channel
    if payload.channel == ConsentChannel.EMAIL and not validate_email(payload.contact_value):
        raise HTTPException(status_code=400, detail="Invalid email format")
    if payload.channel in [ConsentChannel.VOICE, ConsentChannel.SMS, ConsentChannel.WHATSAPP] and not validate_phone(payload.contact_value):
        raise HTTPException(status_code=400, detail="Invalid phone number format")

    # Hash the contact value for privacy
    import hashlib
    contact_hash = hashlib.sha256(payload.contact_value.encode()).hexdigest()

    record = ConsentRecord(
        id=str(uuid.uuid4()),
        tenant_id=tenant_id,
        contact_id=payload.contact_id,
        channel=payload.channel,
        contact_value=payload.contact_value,
        contact_value_hash=contact_hash,
        provenance=payload.provenance,
        status=payload.status,
        purpose=payload.purpose,
        created_at=datetime.utcnow(),
    )

    db.add(record)
    await db.commit()
    await db.refresh(record)

    return ConsentRecordResponse(
        id=str(record.id),
        contact_id=record.contact_id,
        tenant_id=str(record.tenant_id),
        channel=record.channel.value,
        contact_value=record.contact_value,
        contact_value_hash=record.contact_value_hash,
        consent_type=record.purpose.value if hasattr(record.purpose, 'value') else record.purpose,
        status=record.status.value,
        created_at=record.created_at.isoformat() if record.created_at else None,
        expires_at=record.expires_at.isoformat() if record.expires_at else None,
        revoked_at=record.revoked_at.isoformat() if record.revoked_at else None,
    )


@router.post("/records/{record_id}/revoke", response_model=ConsentRecordResponse)
async def revoke_consent_record(
    record_id: str,
    db: AsyncSession = Depends(get_db_session),
    current_user: dict = Depends(get_current_user),
):
    """Revoke a consent record by record ID."""
    tenant_id = current_user["tenant_id"]

    result = await db.execute(
        select(ConsentRecord).where(
            ConsentRecord.id == record_id,
            ConsentRecord.tenant_id == tenant_id,
        )
    )
    record = result.scalar_one_or_none()

    if not record:
        raise HTTPException(status_code=404, detail="Consent record not found")

    record.status = ConsentStatus.REVOKED
    record.revoked_at = datetime.utcnow()
    await db.commit()

    return ConsentRecordResponse(
        id=str(record.id),
        contact_id=record.contact_id,
        tenant_id=str(record.tenant_id),
        channel=record.channel.value,
        contact_value=record.contact_value,
        contact_value_hash=record.contact_value_hash,
        consent_type=record.consent_type,
        status=record.status.value,
        created_at=record.created_at.isoformat() if record.created_at else None,
        expires_at=record.expires_at.isoformat() if record.expires_at else None,
        revoked_at=record.revoked_at.isoformat() if record.revoked_at else None,
    )


class RevokeConsentRequest(BaseModel):
    contact_id: str
    channel: ConsentChannel


@router.post("/revoke", response_model=List[ConsentRecordResponse])
async def revoke_consent_by_contact(
    payload: RevokeConsentRequest,
    db: AsyncSession = Depends(get_db_session),
    current_user: dict = Depends(get_current_user),
):
    """Revoke all consent records for a contact and channel, and cancel pending jobs."""
    tenant_id = current_user["tenant_id"]

    result = await db.execute(
        select(ConsentRecord).where(
            ConsentRecord.contact_id == payload.contact_id,
            ConsentRecord.channel == payload.channel,
            ConsentRecord.tenant_id == tenant_id,
            ConsentRecord.status == ConsentStatus.GRANTED,
        )
    )
    records = result.scalars().all()

    if not records:
        raise HTTPException(status_code=404, detail="No active consent records found for contact and channel")

    for record in records:
        record.status = ConsentStatus.REVOKED
        record.revoked_at = datetime.utcnow()

    # Cancel pending scheduler jobs for this contact
    scheduler = DurableCallScheduler(db, tenant_id, current_user["user_id"])
    await scheduler.revoke_consent_cancels_jobs(payload.contact_id)

    # Cancel pending follow-up tasks for this contact
    # When consent is revoked, any pending follow-up tasks (especially EMAIL) should be cancelled
    from app.models.followup import FollowUpTask, FollowUpTaskStatus, FollowUpChannel
    result = await db.execute(
        select(FollowUpTask).where(
            FollowUpTask.contact_id == payload.contact_id,
            FollowUpTask.tenant_id == tenant_id,
            FollowUpTask.status == FollowUpTaskStatus.PENDING,
        )
    )
    followup_tasks = result.scalars().all()

    for task in followup_tasks:
        # If the revoked channel matches the task channel, or if we're revoking all channels
        # For now, cancel all pending tasks for this contact when any consent is revoked
        task.status = FollowUpTaskStatus.CANCELLED
        task.error_message = f"Cancelled due to consent revocation for channel {payload.channel.value}"

    # Create audit event
    from app.models.audit_event import AuditEvent
    import json
    for record in records:
        audit = AuditEvent(
            client_company_id=tenant_id,
            entity_type="consent",
            entity_id=str(record.id),
            event_type="revoked",
            actor=current_user.get("username", current_user["user_id"]),
            correlation_id=current_user.get("correlation_id", f"consent-revoke-{record.id}"),
            event_payload=json.dumps({
                "contact_id": payload.contact_id,
                "channel": payload.channel.value,
            }),
        )
        db.add(audit)

    await db.commit()

    return [
        ConsentRecordResponse(
            id=str(record.id),
            contact_id=record.contact_id,
            tenant_id=str(record.tenant_id),
            channel=record.channel.value,
            contact_value=record.contact_value,
            contact_value_hash=record.contact_value_hash,
            consent_type=record.purpose.value if hasattr(record.purpose, 'value') else record.purpose,
            status=record.status.value,
            created_at=record.created_at.isoformat() if record.created_at else None,
            expires_at=record.expires_at.isoformat() if record.expires_at else None,
            revoked_at=record.revoked_at.isoformat() if record.revoked_at else None,
        )
        for record in records
    ]