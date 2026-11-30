"""Conversation Intelligence API routes (Week 4, SE-05, Command 019-R5)."""

import json
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.api import deps
from app.crud import conversation_session as cs_crud
from app.crud import conversation_turn as ct_crud
from app.schemas.conversation_intelligence import (
    ConversationResponseProposal,
    ConversationSessionCreate,
    ConversationSessionRead,
    ConversationTurnCreate,
    ConversationTurnRead,
    PaginatedConversationSession,
)
from app.services import conversation_intelligence as ci_svc

router = APIRouter()


def _session_to_read(record: Any) -> ConversationSessionRead:
    return ConversationSessionRead(
        id=record.id,
        client_company_id=record.client_company_id,
        sales_opportunity_context_id=record.sales_opportunity_context_id,
        sales_preparation_session_id=record.sales_preparation_session_id,
        customer_discovery_id=record.customer_discovery_id,
        status=record.status,
        conversation_policy_version=record.conversation_policy_version,
        approved_knowledge_version=record.approved_knowledge_version,
        discovery_version=record.discovery_version,
        audit_history=json.loads(record.audit_history) if record.audit_history else [],
        version_history=json.loads(record.version_history) if record.version_history else [],
        is_active=record.is_active,
        created_at=record.created_at,
        updated_at=record.updated_at,
    )


def _turn_to_read(record: Any) -> ConversationTurnRead:
    return ConversationTurnRead(
        id=record.id,
        client_company_id=record.client_company_id,
        conversation_session_id=record.conversation_session_id,
        turn_number=record.turn_number,
        speaker=record.speaker,
        role=record.role,
        content=record.content,
        provenance=record.provenance,
        turn_type=record.turn_type,
        evidence_refs=json.loads(record.evidence_refs) if record.evidence_refs else [],
        created_at=record.created_at,
    )


@router.get("/conversations", response_model=PaginatedConversationSession)
def list_conversations(
    db: Session = Depends(deps.get_db),
    current_client_id: str = Depends(deps.get_current_client_id),
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
):
    items = cs_crud.list_by_tenant(db, current_client_id, limit=limit, offset=offset)
    total = cs_crud.count_by_tenant(db, current_client_id)
    return PaginatedConversationSession(
        items=[_session_to_read(r) for r in items],
        total=total, limit=limit, offset=offset,
    )


@router.get("/conversations/{session_id}", response_model=ConversationSessionRead)
def get_conversation(
    session_id: str,
    db: Session = Depends(deps.get_db),
    current_client_id: str = Depends(deps.get_current_client_id),
):
    record = cs_crud.get_by_id(db, session_id, current_client_id)
    if not record:
        raise HTTPException(status_code=404, detail="Conversation not found")
    return _session_to_read(record)


@router.post("/conversations", response_model=ConversationSessionRead)
def create_conversation(
    payload: ConversationSessionCreate,
    db: Session = Depends(deps.get_db),
    current_client_id: str = Depends(deps.get_current_client_id),
    reviewer: dict = Depends(deps.review_permission),
    _csrf: None = Depends(deps.require_csrf),
):
    record = cs_crud.create_session(db, data=payload.model_dump(), client_company_id=current_client_id)
    return _session_to_read(record)


@router.get("/conversations/{session_id}/turns", response_model=list)
def list_turns(
    session_id: str,
    db: Session = Depends(deps.get_db),
    current_client_id: str = Depends(deps.get_current_client_id),
):
    turns = ct_crud.get_by_session(db, session_id, current_client_id)
    return [_turn_to_read(t) for t in turns]


@router.post("/conversations/{session_id}/turns", response_model=ConversationTurnRead)
def add_turn(
    session_id: str,
    payload: ConversationTurnCreate,
    db: Session = Depends(deps.get_db),
    current_client_id: str = Depends(deps.get_current_client_id),
    reviewer: dict = Depends(deps.review_permission),
    _csrf: None = Depends(deps.require_csrf),
):
    session = cs_crud.get_by_id(db, session_id, current_client_id)
    if not session:
        raise HTTPException(status_code=404, detail="Conversation not found")
    turn_number = ct_crud.get_next_turn_number(db, session_id)
    data = payload.model_dump()
    data["conversation_session_id"] = session_id
    data["turn_number"] = turn_number
    record = ct_crud.create_turn(db, data=data, client_company_id=current_client_id)
    return _turn_to_read(record)


@router.post("/conversations/{session_id}/respond", response_model=ConversationResponseProposal)
def generate_response(
    session_id: str,
    message: str,
    db: Session = Depends(deps.get_db),
    current_client_id: str = Depends(deps.get_current_client_id),
):
    session = cs_crud.get_by_id(db, session_id, current_client_id)
    if not session:
        raise HTTPException(status_code=404, detail="Conversation not found")
    turns = ct_crud.get_by_session(db, session_id, current_client_id)
    history = [{"role": t.role, "content": t.content} for t in turns]
    # Add the current message
    history.append({"role": "customer", "content": message})
    turn_type = ci_svc.classify_turn(message)
    proposal = ci_svc.generate_response_proposal(
        current_message=message,
        conversation_history=history,
    )
    return ConversationResponseProposal(**proposal)