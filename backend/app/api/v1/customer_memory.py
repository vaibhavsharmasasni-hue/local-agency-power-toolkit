from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from pydantic import BaseModel
from typing import List, Optional

from app.api import deps
from app.crud.customer_memory import customer_memory as cm_crud

router = APIRouter(prefix="/customer-memory", tags=["customer-memory"])


class MemoryCreate(BaseModel):
    customer_id: str
    contact_id: Optional[str] = None
    opportunity_id: Optional[str] = None
    memory_category: str
    memory_content: str
    source_type: str
    source_record_id: Optional[str] = None
    supporting_evidence: Optional[list] = None
    verification_status: Optional[str] = "HYPOTHESIS"


class MemoryRead(BaseModel):
    id: str
    client_company_id: str
    customer_id: str
    contact_id: Optional[str]
    opportunity_id: Optional[str]
    memory_category: str
    memory_content: str
    source_type: str
    source_record_id: Optional[str]
    supporting_evidence: Optional[list]
    verification_status: str
    created_at: str
    last_verified_at: Optional[str]
    validity_expires_at: Optional[str]
    superseded_by: Optional[str]
    is_archived: int


def _to_read(r):
    import json
    return MemoryRead(
        id=r.id,
        client_company_id=r.client_company_id,
        customer_id=r.customer_id,
        contact_id=r.contact_id,
        opportunity_id=r.opportunity_id,
        memory_category=r.memory_category,
        memory_content=r.memory_content,
        source_type=r.source_type,
        source_record_id=r.source_record_id,
        supporting_evidence=json.loads(r.supporting_evidence) if r.supporting_evidence else [],
        verification_status=r.verification_status,
        created_at=r.created_at,
        last_verified_at=r.last_verified_at,
        validity_expires_at=r.validity_expires_at,
        superseded_by=r.superseded_by,
        is_archived=r.is_archived,
    )


@router.post("/memories", response_model=MemoryRead)
def create_memory(
    payload: MemoryCreate,
    db: Session = Depends(deps.get_db),
    current_client_id: str = Depends(deps.get_current_client_id),
    reviewer: dict = Depends(deps.review_permission),
    _csrf: None = Depends(deps.require_csrf),
):
    record = cm_crud.create(db, data={
        "client_company_id": current_client_id,
        "customer_id": payload.customer_id,
        "contact_id": payload.contact_id,
        "opportunity_id": payload.opportunity_id,
        "memory_category": payload.memory_category,
        "memory_content": payload.memory_content,
        "source_type": payload.source_type,
        "source_record_id": payload.source_record_id,
        "supporting_evidence": payload.supporting_evidence or [],
        "verification_status": payload.verification_status,
    })
    return _to_read(record)


@router.get("/memories/{customer_id}", response_model=List[MemoryRead])
def list_memories(
    customer_id: str,
    db: Session = Depends(deps.get_db),
    current_client_id: str = Depends(deps.get_current_client_id),
):
    records = cm_crud.list_by_customer(db, current_client_id, customer_id)
    return [_to_read(r) for r in records]


@router.get("/context/{customer_id}")
def get_context(
    customer_id: str,
    db: Session = Depends(deps.get_db),
    current_client_id: str = Depends(deps.get_current_client_id),
):
    records = cm_crud.list_by_customer(db, current_client_id, customer_id)
    confirmed = [r for r in records if r.verification_status == "CONFIRMED_FACT"]
    stated = [r for r in records if r.verification_status == "CUSTOMER_STATED"]
    hypotheses = [r for r in records if r.verification_status == "HYPOTHESIS"]
    stale = [r for r in records if r.verification_status == "STALE"]
    superseded = [r for r in records if r.verification_status == "SUPERSEDED"]
    restrictions = [r for r in records if r.memory_category == "REFUSAL_RESTRICTION"]
    return {
        "customer_id": customer_id,
        "confirmed_facts": [_to_read(r).model_dump() for r in confirmed],
        "customer_stated": [_to_read(r).model_dump() for r in stated],
        "hypotheses": [_to_read(r).model_dump() for r in hypotheses],
        "stale": [_to_read(r).model_dump() for r in stale],
        "superseded": [_to_read(r).model_dump() for r in superseded],
        "restrictions": [_to_read(r).model_dump() for r in restrictions],
    }


@router.post("/correct/{record_id}", response_model=MemoryRead)
def correct_memory(
    record_id: str,
    payload: MemoryCreate,
    db: Session = Depends(deps.get_db),
    current_client_id: str = Depends(deps.get_current_client_id),
    reviewer: dict = Depends(deps.review_permission),
    _csrf: None = Depends(deps.require_csrf),
):
    old = cm_crud.get_by_id(db, record_id, current_client_id)
    if not old:
        raise HTTPException(status_code=404, detail="Memory not found")
    new_record = cm_crud.create(db, data={
        "client_company_id": current_client_id,
        "customer_id": payload.customer_id,
        "contact_id": payload.contact_id,
        "opportunity_id": payload.opportunity_id,
        "memory_category": payload.memory_category,
        "memory_content": payload.memory_content,
        "source_type": payload.source_type,
        "source_record_id": payload.source_record_id,
        "supporting_evidence": payload.supporting_evidence or [],
        "verification_status": "CUSTOMER_STATED",
    })
    cm_crud.supersede(db, old.id, new_record.id, current_client_id)
    return _to_read(new_record)
def archive_memory(
    record_id: str,
    db: Session = Depends(deps.get_db),
    current_client_id: str = Depends(deps.get_current_client_id),
    reviewer: dict = Depends(deps.review_permission),
    _csrf: None = Depends(deps.require_csrf),
):
    record = cm_crud.archive(db, record_id, current_client_id)
    if not record:
        raise HTTPException(status_code=404, detail="Memory not found")
    return {"status": "archived"}
