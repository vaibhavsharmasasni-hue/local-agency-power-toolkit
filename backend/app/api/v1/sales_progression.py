from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from pydantic import BaseModel
from typing import List, Optional
import json

from app.api import deps
from app.crud.sales_progression import sales_progression as sp_crud, VALID_TRANSITIONS

router = APIRouter(prefix="/sales-progression", tags=["sales-progression"])


class ProgressionCreate(BaseModel):
    opportunity_id: str
    current_stage: str
    transition_reason: Optional[str] = None
    supporting_evidence: Optional[list] = None
    blocking_conditions: Optional[list] = None
    readiness_status: Optional[str] = None
    recommended_action: Optional[str] = None


class ProgressionRead(BaseModel):
    id: str
    client_company_id: str
    opportunity_id: str
    current_stage: str
    previous_stage: Optional[str]
    transition_reason: Optional[str]
    supporting_evidence: Optional[list]
    blocking_conditions: Optional[list]
    readiness_status: Optional[str]
    recommended_action: Optional[str]
    authorized_by: Optional[str]
    created_at: str


def _to_read(r):
    return ProgressionRead(
        id=r.id,
        client_company_id=r.client_company_id,
        opportunity_id=r.opportunity_id,
        current_stage=r.current_stage,
        previous_stage=r.previous_stage,
        transition_reason=r.transition_reason,
        supporting_evidence=json.loads(r.supporting_evidence) if r.supporting_evidence else [],
        blocking_conditions=json.loads(r.blocking_conditions) if r.blocking_conditions else [],
        readiness_status=r.readiness_status,
        recommended_action=r.recommended_action,
        authorized_by=r.authorized_by,
        created_at=r.created_at,
    )


@router.post("/transition", response_model=ProgressionRead)
def transition_stage(
    payload: ProgressionCreate,
    db: Session = Depends(deps.get_db),
    current_client_id: str = Depends(deps.get_current_client_id),
    reviewer: dict = Depends(deps.review_permission),
    _csrf: None = Depends(deps.require_csrf),
):
    latest = sp_crud.latest(db, current_client_id, payload.opportunity_id)
    prev_stage = latest.current_stage if latest else "DISCOVERY_PENDING"
    if payload.current_stage not in VALID_TRANSITIONS.get(prev_stage, []):
        raise HTTPException(status_code=400, detail=f"Invalid transition from {prev_stage} to {payload.current_stage}")
    # WON requires authorized human
    if payload.current_stage == "WON" and not payload.transition_reason:
        raise HTTPException(status_code=400, detail="WON requires customer acceptance evidence")
    record = sp_crud.create(db, data={
        "client_company_id": current_client_id,
        "opportunity_id": payload.opportunity_id,
        "current_stage": payload.current_stage,
        "previous_stage": prev_stage,
        "transition_reason": payload.transition_reason,
        "supporting_evidence": payload.supporting_evidence or [],
        "blocking_conditions": payload.blocking_conditions or [],
        "readiness_status": payload.readiness_status,
        "recommended_action": payload.recommended_action,
        "authorized_by": reviewer.get("reviewer_id"),
    })
    return _to_read(record)


@router.get("/history/{opportunity_id}", response_model=List[ProgressionRead])
def get_history(
    opportunity_id: str,
    db: Session = Depends(deps.get_db),
    current_client_id: str = Depends(deps.get_current_client_id),
):
    records = sp_crud.list_by_opportunity(db, current_client_id, opportunity_id)
    return [_to_read(r) for r in records]


@router.get("/current/{opportunity_id}", response_model=Optional[ProgressionRead])
def get_current(
    opportunity_id: str,
    db: Session = Depends(deps.get_db),
    current_client_id: str = Depends(deps.get_current_client_id),
):
    record = sp_crud.latest(db, current_client_id, opportunity_id)
    return _to_read(record) if record else None
