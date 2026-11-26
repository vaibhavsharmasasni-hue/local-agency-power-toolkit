"""Proposal Intelligence API routes (Week 4, SE-08, Command 019-R8)."""

import json
from typing import Any, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.api import deps
from app.crud import proposal as prop_crud
from app.schemas.proposal_intelligence import (
    ProposalCreate,
    ProposalRead,
    ProposalUpdate,
    PaginatedProposal,
)
from app.services import proposal_intelligence as prop_svc

router = APIRouter()


def _record_to_read(record: Any) -> ProposalRead:
    return ProposalRead(
        id=record.id,
        client_company_id=record.client_company_id,
        sales_opportunity_context_id=record.sales_opportunity_context_id,
        customer_discovery_id=record.customer_discovery_id,
        negotiation_record_id=record.negotiation_record_id,
        title=record.title,
        version=record.version,
        status=record.status,
        currency=record.currency,
        line_items=json.loads(record.line_items) if record.line_items else [],
        subtotal_paise=record.subtotal_paise,
        discount_paise=record.discount_paise,
        tax_paise=record.tax_paise,
        total_paise=record.total_paise,
        scope_of_work=record.scope_of_work,
        deliverables=json.loads(record.deliverables) if record.deliverables else [],
        exclusions=json.loads(record.exclusions) if record.exclusions else [],
        approved_payment_terms=record.approved_payment_terms,
        validity_days=record.validity_days,
        supporting_evidence=json.loads(record.supporting_evidence) if record.supporting_evidence else [],
        approval_history=json.loads(record.approval_history) if record.approval_history else [],
        version_history=json.loads(record.version_history) if record.version_history else [],
        audit_history=json.loads(record.audit_history) if record.audit_history else [],
        is_active=record.is_active,
        created_at=record.created_at,
        updated_at=record.updated_at,
    )


@router.get("/proposals", response_model=PaginatedProposal)
def list_proposals(
    db: Session = Depends(deps.get_db),
    current_client_id: str = Depends(deps.get_current_client_id),
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    status: Optional[str] = Query(None),
):
    items = prop_crud.list_by_tenant(db, current_client_id, limit=limit, offset=offset, status=status)
    total = prop_crud.count_by_tenant(db, current_client_id, status=status)
    return PaginatedProposal(
        items=[_record_to_read(r) for r in items],
        total=total, limit=limit, offset=offset,
    )


@router.get("/proposals/{record_id}", response_model=ProposalRead)
def get_proposal(
    record_id: str,
    db: Session = Depends(deps.get_db),
    current_client_id: str = Depends(deps.get_current_client_id),
):
    record = prop_crud.get_by_id(db, record_id, current_client_id)
    if not record:
        raise HTTPException(status_code=404, detail="Proposal not found")
    return _record_to_read(record)


@router.post("/proposals", response_model=ProposalRead)
def create_proposal(
    payload: ProposalCreate,
    db: Session = Depends(deps.get_db),
    current_client_id: str = Depends(deps.get_current_client_id),
    reviewer: dict = Depends(deps.review_permission),
    _csrf: None = Depends(deps.require_csrf),
):
    draft = prop_svc.generate_proposal_draft(
        title=payload.title,
        line_items=payload.line_items,
        scope_of_work=payload.scope_of_work,
        deliverables=payload.deliverables,
        exclusions=payload.exclusions,
        supporting_evidence=payload.supporting_evidence,
    )
    data = payload.model_dump()
    data.update(draft)
    record = prop_crud.create_proposal(db, data=data, client_company_id=current_client_id)
    return _record_to_read(record)


@router.post("/proposals/{record_id}/approve", response_model=ProposalRead)
def approve_proposal(
    record_id: str,
    db: Session = Depends(deps.get_db),
    current_client_id: str = Depends(deps.get_current_client_id),
    reviewer: dict = Depends(deps.approve_proposal_permission),
    _csrf: None = Depends(deps.require_csrf),
):
    record = prop_crud.get_by_id(db, record_id, current_client_id)
    if record and record.total_paise is None:
        raise HTTPException(status_code=409, detail="Cannot approve: total payable amount unknown (tax required)")
    record = prop_crud.update_status(db, record_id, current_client_id, status="APPROVED_FOR_INTERNAL_USE", approved_by=reviewer.get("reviewer_id", "unknown"))
    if not record:
        raise HTTPException(status_code=404, detail="Proposal not found")
    return _record_to_read(record)