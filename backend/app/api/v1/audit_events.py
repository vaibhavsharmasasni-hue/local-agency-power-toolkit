"""Audit event routes."""

from typing import Any, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.api import deps
from app.crud import audit_event
from app.schemas import (
    AuditEventRead,
    PaginatedResponse,
)

router = APIRouter()


@router.get(
    "/",
    response_model=PaginatedResponse[AuditEventRead],
    summary="Read filtered audit events",
)
def list_audit_events(
    *,
    db: Session = Depends(deps.get_db),
    current_client_id: str = Depends(deps.get_current_client_id),
    limit: int = Query(50, ge=1, le=100),
    offset: int = Query(0, ge=0),
    entity_type: Optional[str] = Query(None, max_length=50),
    entity_id: Optional[str] = Query(None, max_length=255),
) -> Any:
    if entity_type and entity_id:
        items = audit_event.get_multi_by_entity(
            db,
            client_company_id=current_client_id,
            entity_type=entity_type,
            entity_id=entity_id,
            limit=limit,
            offset=offset,
        )
        total = len(items)
    else:
        items = audit_event.get_multi(
            db, client_company_id=current_client_id, limit=limit, offset=offset
        )
        total = audit_event.count(db, client_company_id=current_client_id)
    return PaginatedResponse(
        items=items, total=total, limit=limit, offset=offset
    )


@router.get(
    "/{event_id}",
    response_model=AuditEventRead,
    summary="Read an audit event",
)
def read_audit_event(
    *,
    db: Session = Depends(deps.get_db),
    event_id: str,
    current_client_id: str = Depends(deps.get_current_client_id),
) -> Any:
    db_obj = audit_event.get(
        db, id=event_id, client_company_id=current_client_id
    )
    if not db_obj:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Audit event not found",
        )
    return db_obj
