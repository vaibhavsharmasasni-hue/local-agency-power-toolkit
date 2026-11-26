"""Contact CRUD routes."""

from typing import Any, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.api import deps
from app.crud import contact, prospect_company, client_company, audit_event
from app.schemas import (
    ContactCreate,
    ContactRead,
    ContactUpdate,
    PaginatedResponse,
    AuditEventBase,
)

router = APIRouter()


@router.post(
    "/",
    response_model=ContactRead,
    status_code=status.HTTP_201_CREATED,
    summary="Create a contact",
)
def create_contact(
    *,
    db: Session = Depends(deps.get_db),
    obj_in: ContactCreate,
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
    if obj_in.email:
        existing = contact.get_by_email(
            db, email=obj_in.email, client_company_id=owner.id
        )
        if existing:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="A contact with this email already exists",
            )
    db_obj = contact.create(
        db, obj_in=obj_in, client_company_id=owner.id
    )
    audit_event.create(
        db,
        obj_in=AuditEventBase(
            entity_type="contact",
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
    response_model=PaginatedResponse[ContactRead],
    summary="List/filter contacts",
)
def list_contacts(
    *,
    db: Session = Depends(deps.get_db),
    current_client_id: str = Depends(deps.get_current_client_id),
    limit: int = Query(50, ge=1, le=100),
    offset: int = Query(0, ge=0),
    outreach_eligibility: Optional[str] = Query(None, max_length=50),
) -> Any:
    if outreach_eligibility:
        items = contact.get_multi_by_eligibility(
            db,
            client_company_id=current_client_id,
            outreach_eligibility=outreach_eligibility,
            limit=limit,
            offset=offset,
        )
        total = len(items)
    else:
        items = contact.get_multi(
            db, client_company_id=current_client_id, limit=limit, offset=offset
        )
        total = contact.count(db, client_company_id=current_client_id)
    return PaginatedResponse(
        items=items, total=total, limit=limit, offset=offset
    )


@router.get(
    "/{contact_id}",
    response_model=ContactRead,
    summary="Read a contact",
)
def read_contact(
    *,
    db: Session = Depends(deps.get_db),
    contact_id: str,
    current_client_id: str = Depends(deps.get_current_client_id),
) -> Any:
    db_obj = contact.get(
        db, id=contact_id, client_company_id=current_client_id
    )
    if not db_obj:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Contact not found",
        )
    return db_obj
