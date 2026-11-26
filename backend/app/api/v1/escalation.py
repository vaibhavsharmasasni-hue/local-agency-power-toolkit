from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from pydantic import BaseModel
from typing import List, Optional
import json

from app.api import deps
from app.crud.escalation import escalation as esc_crud, VALID_ESCALATION_TRANSITIONS

router = APIRouter(prefix="/escalations", tags=["escalations"])


class EscalationCreate(BaseModel):
    customer_id: Optional[str] = None
    opportunity_id: Optional[str] = None
    originating_workflow: str
    escalation_category: str
    priority: Optional[str] = "MEDIUM"
    reason: str
    supporting_evidence: Optional[list] = None
    blocking_conditions: Optional[list] = None
    requested_action: str
    required_permission: str


class EscalationRead(BaseModel):
    id: str
    client_company_id: str
    customer_id: Optional[str]
    opportunity_id: Optional[str]
    originating_workflow: str
    escalation_category: str
    priority: str
    reason: str
    supporting_evidence: Optional[list]
    blocking_conditions: Optional[list]
    requested_action: str
    required_permission: str
    assigned_reviewer: Optional[str]
    status: str
    created_at: str
    resolved_at: Optional[str]
    resolution_history: Optional[list]


def _to_read(r):
    return EscalationRead(
        id=r.id,
        client_company_id=r.client_company_id,
        customer_id=r.customer_id,
        opportunity_id=r.opportunity_id,
        originating_workflow=r.originating_workflow,
        escalation_category=r.escalation_category,
        priority=r.priority,
        reason=r.reason,
        supporting_evidence=json.loads(r.supporting_evidence) if r.supporting_evidence else [],
        blocking_conditions=json.loads(r.blocking_conditions) if r.blocking_conditions else [],
        requested_action=r.requested_action,
        required_permission=r.required_permission,
        assigned_reviewer=r.assigned_reviewer,
        status=r.status,
        created_at=r.created_at,
        resolved_at=r.resolved_at,
        resolution_history=json.loads(r.resolution_history) if r.resolution_history else [],
    )


@router.post("", response_model=EscalationRead)
def create_escalation(
    payload: EscalationCreate,
    db: Session = Depends(deps.get_db),
    current_client_id: str = Depends(deps.get_current_client_id),
    reviewer: dict = Depends(deps.review_permission),
    _csrf: None = Depends(deps.require_csrf),
):
    record = esc_crud.create(db, data={
        "client_company_id": current_client_id,
        "customer_id": payload.customer_id,
        "opportunity_id": payload.opportunity_id,
        "originating_workflow": payload.originating_workflow,
        "escalation_category": payload.escalation_category,
        "priority": payload.priority,
        "reason": payload.reason,
        "supporting_evidence": payload.supporting_evidence or [],
        "blocking_conditions": payload.blocking_conditions or [],
        "requested_action": payload.requested_action,
        "required_permission": payload.required_permission,
    })
    return _to_read(record)


@router.get("/pending", response_model=List[EscalationRead])
def list_pending(
    db: Session = Depends(deps.get_db),
    current_client_id: str = Depends(deps.get_current_client_id),
):
    records = esc_crud.list_pending(db, current_client_id)
    return [_to_read(r) for r in records]


@router.post("/{record_id}/transition", response_model=EscalationRead)
def transition_escalation(
    record_id: str,
    status: str,
    db: Session = Depends(deps.get_db),
    current_client_id: str = Depends(deps.get_current_client_id),
    reviewer: dict = Depends(deps.review_permission),
    _csrf: None = Depends(deps.require_csrf),
):
    record = esc_crud.update_status(db, record_id, current_client_id, status=status, actor=reviewer.get("reviewer_id", "unknown"))
    if not record:
        raise HTTPException(status_code=400, detail="Invalid transition or not found")
    return _to_read(record)
