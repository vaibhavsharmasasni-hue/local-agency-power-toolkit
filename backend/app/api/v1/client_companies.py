"""Client company CRUD routes.

ClientCompany is the tenant root — it has no parent client_company_id.
Creation does not require an X-Client-Id header; the created record's
own id becomes the tenant context for all child records.
"""

from typing import Any, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.api import deps
from app.core.config import settings
from app.crud import client_company, audit_event
from app.schemas import (
    ClientCompanyCreate,
    ClientCompanyRead,
    ClientCompanyUpdate,
    PaginatedResponse,
    AuditEventBase,
)

router = APIRouter()


@router.post(
    "/",
    response_model=ClientCompanyRead,
    status_code=status.HTTP_201_CREATED,
    summary="Create a client company (tenant root)",
)
def create_client_company(
    *,
    db: Session = Depends(deps.get_db),
    obj_in: ClientCompanyCreate,
) -> Any:
    if not settings.bootstrap_enabled:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Client creation is disabled. Use the administrative "
            "bootstrap process to create tenants.",
        )
    existing = client_company.get_by_name(db, name=obj_in.name)
    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A client company with this name already exists",
        )
    db_obj = client_company.create(db, obj_in=obj_in)
    audit_event.create(
        db,
        obj_in=AuditEventBase(
            entity_type="client_company",
            entity_id=db_obj.id,
            event_type="created",
            actor="system",
            correlation_id=None,
            event_payload=None,
        ),
        client_company_id=db_obj.id,
    )
    db.commit()
    return db_obj


@router.get(
    "/",
    response_model=PaginatedResponse[ClientCompanyRead],
    summary="List client companies",
)
def list_client_companies(
    *,
    db: Session = Depends(deps.get_db),
    limit: int = Query(50, ge=1, le=100),
    offset: int = Query(0, ge=0),
) -> Any:
    items = client_company.get_multi(db, limit=limit, offset=offset)
    total = client_company.count(db)
    return PaginatedResponse(
        items=items, total=total, limit=limit, offset=offset
    )


@router.get(
    "/{company_id}",
    response_model=ClientCompanyRead,
    summary="Read a client company",
)
def read_client_company(
    *,
    db: Session = Depends(deps.get_db),
    company_id: str,
) -> Any:
    db_obj = client_company.get(db, id=company_id)
    if not db_obj:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Client company not found",
        )
    return db_obj


@router.put(
    "/{company_id}",
    response_model=ClientCompanyRead,
    summary="Update a client company",
)
def update_client_company(
    *,
    db: Session = Depends(deps.get_db),
    company_id: str,
    obj_in: ClientCompanyUpdate,
) -> Any:
    db_obj = client_company.update(
        db, id=company_id, obj_in=obj_in
    )
    if not db_obj:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Client company not found",
        )
    audit_event.create(
        db,
        obj_in=AuditEventBase(
            entity_type="client_company",
            entity_id=company_id,
            event_type="updated",
            actor="system",
            correlation_id=None,
            event_payload=None,
        ),
        client_company_id=company_id,
    )
    db.commit()
    return db_obj
