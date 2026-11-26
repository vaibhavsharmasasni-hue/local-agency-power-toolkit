"""CRM activity routes."""

from typing import Any, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.api import deps
from app.crud import crm_activity, client_company, audit_event
from app.schemas import (
    CrmActivityCreate,
    CrmActivityRead,
    PaginatedResponse,
    AuditEventBase,
)

router = APIRouter()


@router.post(
    "/",
    response_model=CrmActivityRead,
    status_code=status.HTTP_201_CREATED,
    summary="Create a CRM activity",
)
def create_crm_activity(
    *,
    db: Session = Depends(deps.get_db),
    obj_in: CrmActivityCreate,
    current_client_id: str = Depends(deps.get_current_client_id),
    _csrf: None = Depends(deps.require_csrf),
) -> Any:
    owner = client_company.get(db, id=current_client_id)
    if not owner:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Owning client company not found",
        )
    db_obj = crm_activity.create(
        db, obj_in=obj_in, client_company_id=owner.id
    )
    audit_event.create(
        db,
        obj_in=AuditEventBase(
            entity_type="crm_activity",
            entity_id=db_obj.id,
            event_type="created",
            actor=obj_in.actor_type,
            correlation_id=None,
            event_payload=obj_in.activity_summary,
        ),
        client_company_id=owner.id,
    )
    db.commit()
    return db_obj


@router.get(
    "/",
    response_model=PaginatedResponse[CrmActivityRead],
    summary="List/filter CRM activities",
)
def list_crm_activities(
    *,
    db: Session = Depends(deps.get_db),
    current_client_id: str = Depends(deps.get_current_client_id),
    limit: int = Query(50, ge=1, le=100),
    offset: int = Query(0, ge=0),
) -> Any:
    items = crm_activity.get_multi(
        db, client_company_id=current_client_id, limit=limit, offset=offset
    )
    total = crm_activity.count(db, client_company_id=current_client_id)
    return PaginatedResponse(
        items=items, total=total, limit=limit, offset=offset
    )


@router.get(
    "/{activity_id}",
    response_model=CrmActivityRead,
    summary="Read a CRM activity",
)
def read_crm_activity(
    *,
    db: Session = Depends(deps.get_db),
    activity_id: str,
    current_client_id: str = Depends(deps.get_current_client_id),
) -> Any:
    db_obj = crm_activity.get(
        db, id=activity_id, client_company_id=current_client_id
    )
    if not db_obj:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="CRM activity not found",
        )
    return db_obj


@router.get(
    "/leads/{lead_id}",
    response_model=PaginatedResponse[CrmActivityRead],
    summary="List activities for a lead",
)
def list_activities_for_lead(
    *,
    db: Session = Depends(deps.get_db),
    lead_id: str,
    current_client_id: str = Depends(deps.get_current_client_id),
    limit: int = Query(50, ge=1, le=100),
    offset: int = Query(0, ge=0),
) -> Any:
    items = crm_activity.get_multi_by_lead(
        db,
        client_company_id=current_client_id,
        lead_id=lead_id,
        limit=limit,
        offset=offset,
    )
    total = len(items)
    return PaginatedResponse(
        items=items, total=total, limit=limit, offset=offset
    )
