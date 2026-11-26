"""Prospect company CRUD routes."""

from typing import Any, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.api import deps
from app.crud import prospect_company, client_company, audit_event
from app.models.prospect_company import ProspectCompany
from app.schemas import (
    ProspectCompanyCreate,
    ProspectCompanyRead,
    PaginatedResponse,
    AuditEventBase,
)

router = APIRouter()


@router.post(
    "/",
    response_model=ProspectCompanyRead,
    status_code=status.HTTP_201_CREATED,
    summary="Create a prospect company",
)
def create_prospect_company(
    *,
    db: Session = Depends(deps.get_db),
    obj_in: ProspectCompanyCreate,
    current_client_id: str = Depends(deps.get_current_client_id),
    _csrf: None = Depends(deps.require_csrf),
) -> Any:
    owner = client_company.get(db, id=current_client_id)
    if not owner:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Owning client company not found",
        )
    existing = prospect_company.get_by_name(
        db, name=obj_in.name, client_company_id=owner.id
    )
    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A prospect company with this name already exists",
        )
    db_obj = prospect_company.create(
        db, obj_in=obj_in, client_company_id=owner.id
    )
    audit_event.create(
        db,
        obj_in=AuditEventBase(
            entity_type="prospect_company",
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
    response_model=PaginatedResponse[ProspectCompanyRead],
    summary="List/filter prospect companies",
)
def list_prospect_companies(
    *,
    db: Session = Depends(deps.get_db),
    current_client_id: str = Depends(deps.get_current_client_id),
    limit: int = Query(50, ge=1, le=100),
    offset: int = Query(0, ge=0),
    verification_status: Optional[str] = Query(None, max_length=50),
    search: Optional[str] = Query(None, max_length=255),
) -> Any:
    items = prospect_company.get_multi(
        db,
        client_company_id=current_client_id,
        limit=limit,
        offset=offset,
        order_by=ProspectCompany.name.asc(),
        search=search,
    )
    if verification_status:
        items = [
            i for i in items if i.verification_status == verification_status
        ]
    total = prospect_company.count(
        db, client_company_id=current_client_id, search=search
    )
    return PaginatedResponse(
        items=items, total=total, limit=limit, offset=offset
    )


@router.get(
    "/{prospect_id}",
    response_model=ProspectCompanyRead,
    summary="Read a prospect company",
)
def read_prospect_company(
    *,
    db: Session = Depends(deps.get_db),
    prospect_id: str,
    current_client_id: str = Depends(deps.get_current_client_id),
) -> Any:
    db_obj = prospect_company.get(
        db, id=prospect_id, client_company_id=current_client_id
    )
    if not db_obj:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Prospect company not found",
        )
    return db_obj
