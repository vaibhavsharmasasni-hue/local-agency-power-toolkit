"""Objection Handling API routes (Week 4, SE-06, Command 019-R6)."""

import json
from typing import Any, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.api import deps
from app.crud import objection_record as or_crud
from app.schemas.objection_handling import (
    ObjectionRecordCreate,
    ObjectionRecordRead,
    ObjectionRecordUpdate,
    PaginatedObjectionRecord,
)
from app.services import objection_handling as oh_svc

router = APIRouter()


def _record_to_read(record: Any) -> ObjectionRecordRead:
    return ObjectionRecordRead(
        id=record.id,
        client_company_id=record.client_company_id,
        conversation_session_id=record.conversation_session_id,
        conversation_turn_id=record.conversation_turn_id,
        category=record.category,
        customer_statement=record.customer_statement,
        classification_basis=record.classification_basis,
        supporting_evidence=json.loads(record.supporting_evidence) if record.supporting_evidence else [],
        response_proposal=record.response_proposal,
        clarification_question=record.clarification_question,
        known_limitations=json.loads(record.known_limitations) if record.known_limitations else [],
        recommended_action=record.recommended_action,
        status=record.status,
        resolution_confirmed_by=record.resolution_confirmed_by,
        resolution_confirmed_at=record.resolution_confirmed_at,
        knowledge_version=record.knowledge_version,
        discovery_version=record.discovery_version,
        audit_history=json.loads(record.audit_history) if record.audit_history else [],
        version_history=json.loads(record.version_history) if record.version_history else [],
        is_active=record.is_active,
        created_at=record.created_at,
        updated_at=record.updated_at,
    )


@router.get("/objections", response_model=PaginatedObjectionRecord)
def list_objections(
    db: Session = Depends(deps.get_db),
    current_client_id: str = Depends(deps.get_current_client_id),
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    category: Optional[str] = Query(None),
    status: Optional[str] = Query(None),
    session_id: Optional[str] = Query(None),
):
    items = or_crud.list_by_tenant(db, current_client_id, limit=limit, offset=offset, category=category, status=status, session_id=session_id)
    total = or_crud.count_by_tenant(db, current_client_id)
    return PaginatedObjectionRecord(
        items=[_record_to_read(r) for r in items],
        total=total, limit=limit, offset=offset,
    )


@router.get("/objections/{record_id}", response_model=ObjectionRecordRead)
def get_objection(
    record_id: str,
    db: Session = Depends(deps.get_db),
    current_client_id: str = Depends(deps.get_current_client_id),
):
    record = or_crud.get_by_id(db, record_id, current_client_id)
    if not record:
        raise HTTPException(status_code=404, detail="Objection not found")
    return _record_to_read(record)


@router.post("/objections", response_model=ObjectionRecordRead)
def create_objection(
    payload: ObjectionRecordCreate,
    db: Session = Depends(deps.get_db),
    current_client_id: str = Depends(deps.get_current_client_id),
    reviewer: dict = Depends(deps.review_permission),
    _csrf: None = Depends(deps.require_csrf),
):
    # Classify if category is UNKNOWN
    category = payload.category
    if category == "UNKNOWN":
        cats = oh_svc.classify_objection(payload.customer_statement)
        category = cats[0] if cats else "UNKNOWN"
    # Generate response proposal
    proposal_data = oh_svc.generate_objection_response(
        category=category,
        customer_statement=payload.customer_statement,
    )
    data = payload.model_dump()
    data["category"] = category
    data["classification_basis"] = proposal_data.get("classification_basis")
    data["response_proposal"] = proposal_data.get("response_proposal")
    data["clarification_question"] = proposal_data.get("clarification_question")
    data["known_limitations"] = proposal_data.get("known_limitations", [])
    data["recommended_action"] = proposal_data.get("recommended_action")
    data["status"] = proposal_data.get("status", "DETECTED")
    record = or_crud.create_record(db, data=data, client_company_id=current_client_id)
    return _record_to_read(record)


@router.post("/objections/{record_id}/resolve", response_model=ObjectionRecordRead)
def resolve_objection(
    record_id: str,
    db: Session = Depends(deps.get_db),
    current_client_id: str = Depends(deps.get_current_client_id),
    reviewer: dict = Depends(deps.review_permission),
    _csrf: None = Depends(deps.require_csrf),
):
    record = or_crud.update_status(db, record_id, current_client_id, status="CUSTOMER_CONFIRMED_RESOLVED", confirmed_by=reviewer.get("reviewer_id", "unknown"))
    if not record:
        raise HTTPException(status_code=404, detail="Objection not found")
    return _record_to_read(record)


@router.post("/objections/{record_id}/classify", response_model=dict)
def classify(
    record_id: str,
    db: Session = Depends(deps.get_db),
    current_client_id: str = Depends(deps.get_current_client_id),
):
    record = or_crud.get_by_id(db, record_id, current_client_id)
    if not record:
        raise HTTPException(status_code=404, detail="Objection not found")
    cats = oh_svc.classify_objection(record.customer_statement)
    return {"categories": cats}