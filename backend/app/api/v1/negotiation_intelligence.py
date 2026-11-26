"""Negotiation Intelligence API routes (Week 4, SE-07, Command 019-R7)."""

import json
from typing import Any, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.api import deps
from app.crud import negotiation_policy as np_crud, negotiation_record as nr_crud
from app.schemas.negotiation_intelligence import (
    NegotiationPolicyCreate,
    NegotiationPolicyRead,
    NegotiationRecordCreate,
    NegotiationRecordRead,
    NegotiationRecordUpdate,
    PaginatedNegotiationRecord,
)
from app.services import negotiation_intelligence as ni_svc

router = APIRouter()


def _policy_to_read(record: Any) -> NegotiationPolicyRead:
    return NegotiationPolicyRead(
        id=record.id,
        client_company_id=record.client_company_id,
        product_service_catalog_id=record.product_service_catalog_id,
        base_price_paise=record.base_price_paise,
        currency=record.currency,
        pricing_unit=record.pricing_unit,
        max_discount_percent=record.max_discount_percent,
        min_approved_price_paise=record.min_approved_price_paise,
        approved_payment_terms=record.approved_payment_terms,
        contract_duration_months=record.contract_duration_months,
        offer_validity_days=record.offer_validity_days,
        approved_concessions=json.loads(record.approved_concessions) if record.approved_concessions else [],
        commercial_restrictions=json.loads(record.commercial_restrictions) if record.commercial_restrictions else [],
        human_approval_threshold=record.human_approval_threshold,
        knowledge_version=record.knowledge_version,
        status=record.status,
        audit_history=json.loads(record.audit_history) if record.audit_history else [],
        version_history=json.loads(record.version_history) if record.version_history else [],
        is_active=record.is_active,
        created_at=record.created_at,
        updated_at=record.updated_at,
    )


def _record_to_read(record: Any) -> NegotiationRecordRead:
    return NegotiationRecordRead(
        id=record.id,
        client_company_id=record.client_company_id,
        negotiation_policy_id=record.negotiation_policy_id,
        conversation_session_id=record.conversation_session_id,
        conversation_turn_id=record.conversation_turn_id,
        objection_record_id=record.objection_record_id,
        request_type=record.request_type,
        customer_request=record.customer_request,
        requested_price_paise=record.requested_price_paise,
        requested_discount_percent=record.requested_discount_percent,
        calculated_price_paise=record.calculated_price_paise,
        calculated_discount_percent=record.calculated_discount_percent,
        disposition=record.disposition,
        suggested_alternative=record.suggested_alternative,
        required_approvals=json.loads(record.required_approvals) if record.required_approvals else [],
        supporting_evidence=json.loads(record.supporting_evidence) if record.supporting_evidence else [],
        missing_information=json.loads(record.missing_information) if record.missing_information else [],
        recommended_action=record.recommended_action,
        status=record.status,
        approval_actor=record.approval_actor,
        approval_timestamp=record.approval_timestamp,
        knowledge_version=record.knowledge_version,
        policy_version=record.policy_version,
        audit_history=json.loads(record.audit_history) if record.audit_history else [],
        version_history=json.loads(record.version_history) if record.version_history else [],
        is_active=record.is_active,
        created_at=record.created_at,
        updated_at=record.updated_at,
    )


@router.get("/policies", response_model=list)
def list_policies(
    db: Session = Depends(deps.get_db),
    current_client_id: str = Depends(deps.get_current_client_id),
):
    items = np_crud.list_by_tenant(db, current_client_id)
    return [_policy_to_read(r) for r in items]


@router.post("/policies", response_model=NegotiationPolicyRead)
def create_policy(
    payload: NegotiationPolicyCreate,
    db: Session = Depends(deps.get_db),
    current_client_id: str = Depends(deps.get_current_client_id),
    reviewer: dict = Depends(deps.manage_commercial_policy_permission),
    _csrf: None = Depends(deps.require_csrf),
):
    record = np_crud.create_policy(db, data=payload.model_dump(), client_company_id=current_client_id)
    return _policy_to_read(record)


@router.get("/negotiations", response_model=PaginatedNegotiationRecord)
def list_negotiations(
    db: Session = Depends(deps.get_db),
    current_client_id: str = Depends(deps.get_current_client_id),
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
):
    items = nr_crud.list_by_tenant(db, current_client_id, limit=limit, offset=offset)
    total = nr_crud.count_by_tenant(db, current_client_id)
    return PaginatedNegotiationRecord(
        items=[_record_to_read(r) for r in items],
        total=total, limit=limit, offset=offset,
    )


@router.get("/negotiations/{record_id}", response_model=NegotiationRecordRead)
def get_negotiation(
    record_id: str,
    db: Session = Depends(deps.get_db),
    current_client_id: str = Depends(deps.get_current_client_id),
):
    record = nr_crud.get_by_id(db, record_id, current_client_id)
    if not record:
        raise HTTPException(status_code=404, detail="Negotiation not found")
    return _record_to_read(record)


@router.post("/negotiations/evaluate", response_model=NegotiationRecordRead)
def evaluate(
    policy_id: str,
    customer_request: str,
    request_type: str = "UNKNOWN",
    requested_price_paise: Optional[int] = None,
    requested_discount_percent: Optional[float] = None,
    db: Session = Depends(deps.get_db),
    current_client_id: str = Depends(deps.get_current_client_id),
    reviewer: dict = Depends(deps.review_permission),
    _csrf: None = Depends(deps.require_csrf),
):
    policy = np_crud.get_by_id(db, policy_id, current_client_id)
    if not policy:
        raise HTTPException(status_code=404, detail="Policy not found")
    result = ni_svc.evaluate_negotiation(
        policy=policy,
        customer_request=customer_request,
        requested_price=requested_price_paise,
        requested_discount_percent=requested_discount_percent,
    )
    rtype = request_type if request_type != "UNKNOWN" else ni_svc.classify_request(customer_request)
    record = nr_crud.create_record(db, data={
        "negotiation_policy_id": policy_id,
        "request_type": rtype,
        "customer_request": customer_request,
        "requested_price_paise": requested_price_paise,
        "requested_discount_percent": requested_discount_percent,
        "calculated_price_paise": result.get("calculated_price_paise"),
        "calculated_discount_percent": result.get("calculated_discount_percent"),
        "disposition": result.get("disposition", "INSUFFICIENT_INFORMATION"),
        "suggested_alternative": result.get("suggested_alternative"),
        "required_approvals": result.get("required_approvals", []),
        "missing_information": result.get("missing_information", []),
        "recommended_action": result.get("recommended_action"),
        "knowledge_version": policy.knowledge_version,
        "policy_version": ni_svc.NEGOTIATION_POLICY_VERSION,
    }, client_company_id=current_client_id)
    return _record_to_read(record)


@router.post("/negotiations/{record_id}/approve", response_model=NegotiationRecordRead)
def approve_negotiation(
    record_id: str,
    db: Session = Depends(deps.get_db),
    current_client_id: str = Depends(deps.get_current_client_id),
    reviewer: dict = Depends(deps.approve_commercial_exception_permission),
    _csrf: None = Depends(deps.require_csrf),
):
    record = nr_crud.update_status(db, record_id, current_client_id, status="APPROVED_FOR_INTERNAL_USE", approved_by=reviewer.get("reviewer_id", "unknown"))
    if not record:
        raise HTTPException(status_code=404, detail="Negotiation not found")
    return _record_to_read(record)