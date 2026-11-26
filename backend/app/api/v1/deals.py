"""Deal CRUD routes."""

from typing import Any, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.api import deps
from app.crud import deal, lead, client_company, audit_event
from app.schemas import (
    DealCreate,
    DealRead,
    DealUpdate,
    PaginatedResponse,
    AuditEventBase,
)

router = APIRouter()

ALLOWED_DEAL_STAGES = {"open", "qualified", "proposal", "negotiation", "won", "lost"}


@router.post(
    "/",
    response_model=DealRead,
    status_code=status.HTTP_201_CREATED,
    summary="Create a deal",
)
def create_deal(
    *,
    db: Session = Depends(deps.get_db),
    obj_in: DealCreate,
    current_client_id: str = Depends(deps.get_current_client_id),
    _csrf: None = Depends(deps.require_csrf),
) -> Any:
    owner = client_company.get(db, id=current_client_id)
    if not owner:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Owning client company not found",
        )
    l = lead.get(
        db, id=obj_in.lead_id, client_company_id=owner.id
    )
    if not l:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Lead not found",
        )
    db_obj = deal.create(
        db, obj_in=obj_in, client_company_id=owner.id
    )
    audit_event.create(
        db,
        obj_in=AuditEventBase(
            entity_type="deal",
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
    response_model=PaginatedResponse[DealRead],
    summary="List/filter deals",
)
def list_deals(
    *,
    db: Session = Depends(deps.get_db),
    current_client_id: str = Depends(deps.get_current_client_id),
    limit: int = Query(50, ge=1, le=100),
    offset: int = Query(0, ge=0),
    deal_stage: Optional[str] = Query(None, max_length=50),
) -> Any:
    if deal_stage:
        items = deal.get_multi_by_stage(
            db, client_company_id=current_client_id,
            deal_stage=deal_stage, limit=limit, offset=offset,
        )
        total = len(items)
    else:
        items = deal.get_multi(
            db, client_company_id=current_client_id, limit=limit, offset=offset
        )
        total = deal.count(db, client_company_id=current_client_id)
    return PaginatedResponse(
        items=items, total=total, limit=limit, offset=offset
    )


@router.get(
    "/{deal_id}",
    response_model=DealRead,
    summary="Read a deal",
)
def read_deal(
    *,
    db: Session = Depends(deps.get_db),
    deal_id: str,
    current_client_id: str = Depends(deps.get_current_client_id),
) -> Any:
    db_obj = deal.get(
        db, id=deal_id, client_company_id=current_client_id
    )
    if not db_obj:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Deal not found",
        )
    return db_obj


@router.put(
    "/{deal_id}/stage",
    response_model=DealRead,
    summary="Update deal stage with validation",
)
def update_deal_stage(
    *,
    db: Session = Depends(deps.get_db),
    deal_id: str,
    deal_stage: str = Query(..., max_length=50),
    current_client_id: str = Depends(deps.get_current_client_id),
    _csrf: None = Depends(deps.require_csrf),
) -> Any:
    if deal_stage not in ALLOWED_DEAL_STAGES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid deal stage. Allowed: {sorted(ALLOWED_DEAL_STAGES)}",
        )
    db_obj = deal.get(
        db, id=deal_id, client_company_id=current_client_id
    )
    if not db_obj:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Deal not found",
        )
    if db_obj.deal_stage in {"won", "lost"} and deal_stage != db_obj.deal_stage:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Cannot transition a {db_obj.deal_stage} deal",
        )
    db_obj.deal_stage = deal_stage
    db.flush()
    db.refresh(db_obj)
    audit_event.create(
        db,
        obj_in=AuditEventBase(
            entity_type="deal",
            entity_id=deal_id,
            event_type="stage_updated",
            actor="system",
            correlation_id=None,
            event_payload=None,
        ),
        client_company_id=current_client_id,
    )
    db.commit()
    return db_obj
