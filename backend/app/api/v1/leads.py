"""Lead CRUD routes."""

from typing import Any, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.api import deps
from app.crud import lead, prospect_company, contact, client_company, audit_event
from app.schemas import (
    LeadCreate,
    LeadRead,
    LeadUpdate,
    PaginatedResponse,
    AuditEventBase,
)

router = APIRouter()

ALLOWED_LEAD_STAGES = {"new", "qualified", "contacted", "converted", "lost"}


@router.post(
    "/",
    response_model=LeadRead,
    status_code=status.HTTP_201_CREATED,
    summary="Create a lead",
)
def create_lead(
    *,
    db: Session = Depends(deps.get_db),
    obj_in: LeadCreate,
    current_client_id: str = Depends(deps.get_current_client_id),
    _csrf: None = Depends(deps.require_csrf),
) -> Any:
    owner = client_company.get(db, id=current_client_id)
    if not owner:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Owning client company not found",
        )
    prospect = prospect_company.get(
        db, id=obj_in.prospect_company_id, client_company_id=owner.id
    )
    if not prospect:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Prospect company not found",
        )
    if obj_in.contact_id:
        c = contact.get(
            db, id=obj_in.contact_id, client_company_id=owner.id
        )
        if not c:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Contact not found",
            )
    db_obj = lead.create(
        db, obj_in=obj_in, client_company_id=owner.id
    )
    audit_event.create(
        db,
        obj_in=AuditEventBase(
            entity_type="lead",
            entity_id=db_obj.id,
            event_type="created",
            actor="system",
            correlation_id=None,
            event_payload=None,
        ),
        client_company_id=owner.id,
    )
    db.commit()
    return db_obj


@router.get(
    "/",
    response_model=PaginatedResponse[LeadRead],
    summary="List/filter leads",
)
def list_leads(
    *,
    db: Session = Depends(deps.get_db),
    current_client_id: str = Depends(deps.get_current_client_id),
    limit: int = Query(50, ge=1, le=100),
    offset: int = Query(0, ge=0),
    lead_stage: Optional[str] = Query(None, max_length=50),
) -> Any:
    if lead_stage:
        items = lead.get_multi_by_stage(
            db, client_company_id=current_client_id,
            lead_stage=lead_stage, limit=limit, offset=offset,
        )
        total = len(items)
    else:
        items = lead.get_multi(
            db, client_company_id=current_client_id, limit=limit, offset=offset
        )
        total = lead.count(db, client_company_id=current_client_id)
    return PaginatedResponse(
        items=items, total=total, limit=limit, offset=offset
    )


@router.get(
    "/{lead_id}",
    response_model=LeadRead,
    summary="Read a lead",
)
def read_lead(
    *,
    db: Session = Depends(deps.get_db),
    lead_id: str,
    current_client_id: str = Depends(deps.get_current_client_id),
) -> Any:
    db_obj = lead.get(
        db, id=lead_id, client_company_id=current_client_id
    )
    if not db_obj:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Lead not found",
        )
    return db_obj


@router.put(
    "/{lead_id}/stage",
    response_model=LeadRead,
    summary="Update lead stage with validation",
)
def update_lead_stage(
    *,
    db: Session = Depends(deps.get_db),
    lead_id: str,
    lead_stage: str = Query(..., max_length=50),
    current_client_id: str = Depends(deps.get_current_client_id),
    _csrf: None = Depends(deps.require_csrf),
) -> Any:
    if lead_stage not in ALLOWED_LEAD_STAGES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid lead stage. Allowed: {sorted(ALLOWED_LEAD_STAGES)}",
        )
    db_obj = lead.get(
        db, id=lead_id, client_company_id=current_client_id
    )
    if not db_obj:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Lead not found",
        )
    if db_obj.lead_stage == "converted" and lead_stage != "converted":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Cannot transition a converted lead to another stage",
        )
    db_obj.lead_stage = lead_stage
    db.flush()
    db.refresh(db_obj)
    audit_event.create(
        db,
        obj_in=AuditEventBase(
            entity_type="lead",
            entity_id=lead_id,
            event_type="stage_updated",
            actor="system",
            correlation_id=None,
            event_payload=None,
        ),
        client_company_id=current_client_id,
    )
    db.commit()
    return db_obj
