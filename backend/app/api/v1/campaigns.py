"""Campaign management API routes — SIMULATION_ONLY.

All campaigns are SIMULATION_ONLY by design. No live calls are ever made.
"""

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.ext.asyncio import AsyncSession
from pydantic import BaseModel, Field
from typing import Optional, List
import uuid

from app.database_async import get_db_session
from app.api.deps import get_current_user, get_current_client_id
from app.models.campaign import Campaign, CampaignStatus, CampaignMode
from app.services.campaign.configuration import (
    CampaignConfigurationService,
    CampaignConfig,
)
from app.core.rate_limit import limiter

router = APIRouter(prefix="/campaigns", tags=["campaigns"])


class CampaignCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=255)
    description: Optional[str] = None
    purpose: str = Field(..., min_length=1, max_length=100)
    client_company_id: str
    approved_opportunity_cohort: Optional[List[str]] = None


class CampaignUpdate(BaseModel):
    name: Optional[str] = Field(None, min_length=1, max_length=255)
    description: Optional[str] = None
    purpose: Optional[str] = Field(None, min_length=1, max_length=100)


class CampaignResponse(BaseModel):
    id: str
    name: str
    description: Optional[str]
    purpose: str
    status: str
    mode: str
    client_company_id: str
    created_at: Optional[str] = None


@router.get("", response_model=List[CampaignResponse])
@limiter.limit("60/minute")
async def list_campaigns(
    request: Request,
    status_filter: Optional[str] = None,
    client_company_id: Optional[str] = None,
    limit: int = 50,
    offset: int = 0,
    db: AsyncSession = Depends(get_db_session),
    current_user: dict = Depends(get_current_user),
):
    """List campaigns for the current tenant."""
    tenant_id = current_user["tenant_id"]

    from sqlalchemy import select
    query = select(Campaign).where(Campaign.tenant_id == tenant_id)

    if status_filter:
        query = query.where(Campaign.status == status_filter)
    if client_company_id:
        query = query.where(Campaign.client_company_id == client_company_id)

    query = query.order_by(Campaign.created_at.desc()).limit(limit).offset(offset)
    result = await db.execute(query)
    campaigns = result.scalars().all()

    return [
        CampaignResponse(
            id=str(c.id),
            name=c.name,
            description=c.description,
            purpose=c.purpose,
            status=c.status.value,
            mode=c.mode.value,
            client_company_id=str(c.client_company_id),
            created_at=c.created_at.isoformat() if c.created_at else None,
        )
        for c in campaigns
    ]


@router.post("", response_model=CampaignResponse, status_code=status.HTTP_201_CREATED)
@limiter.limit("20/minute")
async def create_campaign(
    request: Request,
    payload: CampaignCreate,
    current_user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    """Create a new campaign in DRAFT status (SIMULATION_ONLY)."""
    # Agents should not be able to create campaigns
    if current_user.get("role") == "AGENT":
        raise HTTPException(status_code=403, detail="Agents cannot create campaigns")

    tenant_id = current_user["tenant_id"]
    user_id = current_user["user_id"]

    service = CampaignConfigurationService(db, tenant_id, user_id)
    config = CampaignConfig(
        name=payload.name,
        description=payload.description,
        purpose=payload.purpose,
        client_company_id=payload.client_company_id,
        approved_opportunity_cohort=payload.approved_opportunity_cohort,
    )
    result = await service.create_campaign(config)

    if not result.success:
        raise HTTPException(status_code=400, detail=result.message)

    await db.commit()

    # Create audit event
    from app.models.audit_event import AuditEvent
    import json
    audit = AuditEvent(
        client_company_id=tenant_id,
        entity_type="campaign",
        entity_id=str(result.campaign.id),
        event_type="created",
        actor=current_user.get("username", user_id),
        correlation_id=current_user.get("correlation_id", f"campaign-{result.campaign.id}"),
        event_payload=json.dumps({"name": payload.name, "purpose": payload.purpose}),
    )
    db.add(audit)
    await db.commit()

    c = result.campaign
    return CampaignResponse(
        id=str(c.id),
        name=c.name,
        description=c.description,
        purpose=c.purpose,
        status=c.status.value,
        mode=c.mode.value,
        client_company_id=str(c.client_company_id),
        created_at=c.created_at.isoformat() if c.created_at else None,
    )


@router.get("/{campaign_id}", response_model=CampaignResponse)
@limiter.limit("60/minute")
async def get_campaign(
    request: Request,
    campaign_id: str,
    current_user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    """Get a single campaign by ID."""
    tenant_id = current_user["tenant_id"]

    from sqlalchemy import select
    # First check if campaign exists in any tenant
    result = await db.execute(
        select(Campaign).where(Campaign.id == campaign_id)
    )
    campaign = result.scalar_one_or_none()

    if not campaign:
        raise HTTPException(status_code=404, detail="Campaign not found")

    # Check if campaign belongs to user's tenant
    if str(campaign.tenant_id) != tenant_id:
        raise HTTPException(status_code=403, detail="Access denied: campaign belongs to another tenant")

    return CampaignResponse(
        id=str(campaign.id),
        name=campaign.name,
        description=campaign.description,
        purpose=campaign.purpose,
        status=campaign.status.value,
        mode=campaign.mode.value,
        client_company_id=str(campaign.client_company_id),
        created_at=campaign.created_at.isoformat() if campaign.created_at else None,
    )


@router.patch("/{campaign_id}", response_model=CampaignResponse)
@limiter.limit("30/minute")
async def update_campaign(
    request: Request,
    campaign_id: str,
    payload: CampaignUpdate,
    current_user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    """Update a campaign (only in DRAFT or PAUSED status)."""
    tenant_id = current_user["tenant_id"]
    user_id = current_user["user_id"]

    service = CampaignConfigurationService(db, tenant_id, user_id)
    campaign = await service.get_campaign(campaign_id)

    if not campaign:
        raise HTTPException(status_code=404, detail="Campaign not found")

    # Check ownership
    if campaign.created_by != user_id:
        raise HTTPException(status_code=403, detail="Not authorized to modify this campaign")

    if campaign.status not in {CampaignStatus.DRAFT, CampaignStatus.PAUSED}:
        raise HTTPException(
            status_code=400,
            detail=f"Cannot update campaign in {campaign.status.value} status"
        )

    config = CampaignConfig(
        name=payload.name or campaign.name,
        description=payload.description or campaign.description,
        purpose=payload.purpose or campaign.purpose,
        client_company_id=str(campaign.client_company_id),
    )
    result = await service.update_campaign(campaign_id, config)

    if not result.success:
        raise HTTPException(status_code=400, detail=result.message)

    await db.commit()

    c = result.campaign
    return CampaignResponse(
        id=str(c.id),
        name=c.name,
        description=c.description,
        purpose=c.purpose,
        status=c.status.value,
        mode=c.mode.value,
        client_company_id=str(c.client_company_id),
        created_at=c.created_at.isoformat() if c.created_at else None,
    )


@router.post("/{campaign_id}/submit", response_model=CampaignResponse)
@limiter.limit("20/minute")
async def submit_for_approval(
    request: Request,
    campaign_id: str,
    current_user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    """Submit campaign for approval (DRAFT -> PENDING_APPROVAL)."""
    tenant_id = current_user["tenant_id"]
    user_id = current_user["user_id"]

    service = CampaignConfigurationService(db, tenant_id, user_id)
    result = await service.submit_for_approval(campaign_id)

    if not result.success:
        raise HTTPException(status_code=400, detail=result.message)

    await db.commit()

    c = result.campaign
    return CampaignResponse(
        id=str(c.id),
        name=c.name,
        description=c.description,
        purpose=c.purpose,
        status=c.status.value,
        mode=c.mode.value,
        client_company_id=str(c.client_company_id),
        created_at=c.created_at.isoformat() if c.created_at else None,
    )


@router.post("/{campaign_id}/approve", response_model=CampaignResponse)
async def approve_campaign(
    campaign_id: str,
    current_user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    """Approve campaign (PENDING_APPROVAL -> ACTIVE)."""
    tenant_id = current_user["tenant_id"]
    user_id = current_user["user_id"]

    service = CampaignConfigurationService(db, tenant_id, user_id)
    result = await service.approve_campaign(campaign_id, user_id)

    if not result.success:
        raise HTTPException(status_code=400, detail=result.message)

    await db.commit()

    c = result.campaign
    return CampaignResponse(
        id=str(c.id),
        name=c.name,
        description=c.description,
        purpose=c.purpose,
        status=c.status.value,
        mode=c.mode.value,
        client_company_id=str(c.client_company_id),
        created_at=c.created_at.isoformat() if c.created_at else None,
    )


@router.post("/{campaign_id}/pause", response_model=CampaignResponse)
async def pause_campaign(
    campaign_id: str,
    payload: dict,
    current_user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    """Pause active campaign."""
    tenant_id = current_user["tenant_id"]
    user_id = current_user["user_id"]

    service = CampaignConfigurationService(db, tenant_id, user_id)
    result = await service.pause_campaign(campaign_id, payload.get("reason", "Paused"))

    if not result.success:
        raise HTTPException(status_code=400, detail=result.message)

    await db.commit()

    c = result.campaign
    return CampaignResponse(
        id=str(c.id),
        name=c.name,
        description=c.description,
        purpose=c.purpose,
        status=c.status.value,
        mode=c.mode.value,
        client_company_id=str(c.client_company_id),
        created_at=c.created_at.isoformat() if c.created_at else None,
    )


@router.post("/{campaign_id}/resume", response_model=CampaignResponse)
async def resume_campaign(
    campaign_id: str,
    current_user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    """Resume paused campaign."""
    tenant_id = current_user["tenant_id"]
    user_id = current_user["user_id"]

    service = CampaignConfigurationService(db, tenant_id, user_id)
    result = await service.resume_campaign(campaign_id)

    if not result.success:
        raise HTTPException(status_code=400, detail=result.message)

    await db.commit()

    c = result.campaign
    return CampaignResponse(
        id=str(c.id),
        name=c.name,
        description=c.description,
        purpose=c.purpose,
        status=c.status.value,
        mode=c.mode.value,
        client_company_id=str(c.client_company_id),
        created_at=c.created_at.isoformat() if c.created_at else None,
    )


@router.post("/{campaign_id}/emergency-stop", response_model=CampaignResponse)
async def emergency_stop_campaign(
    campaign_id: str,
    current_user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    """Emergency stop campaign."""
    tenant_id = current_user["tenant_id"]
    user_id = current_user["user_id"]

    service = CampaignConfigurationService(db, tenant_id, user_id)
    result = await service.emergency_stop(campaign_id)

    if not result.success:
        raise HTTPException(status_code=400, detail=result.message)

    await db.commit()

    c = result.campaign
    return CampaignResponse(
        id=str(c.id),
        name=c.name,
        description=c.description,
        purpose=c.purpose,
        status=c.status.value,
        mode=c.mode.value,
        client_company_id=str(c.client_company_id),
        created_at=c.created_at.isoformat() if c.created_at else None,
    )