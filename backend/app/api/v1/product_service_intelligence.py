"""Client Product & Service Intelligence API routes (Week 4, SE-02, Command 019-R2).

Authenticated, tenant-scoped product/service catalog endpoints.
Follows existing API conventions: reviewer auth, RBAC, CSRF, session protections.
"""

import json
from datetime import datetime, timezone
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.api import deps
from app.crud import client_product_service_catalog
from app.schemas.product_service_intelligence import (
    ClientProductServiceCreate,
    ClientProductServiceRead,
    ClientProductServiceUpdate,
    PaginatedClientProductService,
    ProductKnowledgeRetrievalResult,
)
from app.services import product_service_intelligence as psi

router = APIRouter()


def _record_to_read(record: Any) -> ClientProductServiceRead:
    """Convert a DB record to a read schema, parsing JSON fields."""
    data = {
        "id": record.id,
        "client_company_id": record.client_company_id,
        "name": record.name,
        "category": record.category,
        "description": record.description,
        "version": record.version,
        "features": _parse(record.features),
        "approved_benefits": _parse(record.approved_benefits),
        "target_customers": _parse(record.target_customers),
        "suitable_use_cases": _parse(record.suitable_use_cases),
        "eligibility_criteria": _parse(record.eligibility_criteria),
        "deliverables": _parse(record.deliverables),
        "exclusions": _parse(record.exclusions),
        "limitations": _parse(record.limitations),
        "dependencies": _parse(record.dependencies),
        "approved_differentiators": _parse(record.approved_differentiators),
        "approved_faqs": _parse(record.approved_faqs),
        "supporting_evidence": _parse(record.supporting_evidence),
        "approval_status": record.approval_status,
        "approved_pricing": record.approved_pricing,
        "currency": record.currency,
        "pricing_model": record.pricing_model,
        "pricing_conditions": _parse(record.pricing_conditions),
        "package_inclusions": _parse(record.package_inclusions),
        "package_exclusions": _parse(record.package_exclusions),
        "minimum_commitment": record.minimum_commitment,
        "payment_terms": record.payment_terms,
        "cancellation_terms": record.cancellation_terms,
        "tax_information": record.tax_information,
        "discount_authority": record.discount_authority,
        "escalation_rules": _parse(record.escalation_rules),
        "knowledge_lifecycle": record.knowledge_lifecycle,
        "approved_by": record.approved_by,
        "approved_at": record.approved_at,
        "approval_history": _parse(record.approval_history),
        "version_history": _parse(record.version_history),
        "audit_history": _parse(record.audit_history),
        "is_active": record.is_active,
        "created_at": record.created_at,
        "updated_at": record.updated_at,
    }
    return ClientProductServiceRead(**data)


def _parse(value: Any) -> Any:
    if isinstance(value, str):
        try:
            return json.loads(value)
        except (json.JSONDecodeError, TypeError):
            return value
    return value


@router.get("/products", response_model=PaginatedClientProductService)
def list_products(
    db: Session = Depends(deps.get_db),
    current_client_id: str = Depends(deps.get_current_client_id),
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    approval_status: str | None = Query(None),
    knowledge_lifecycle: str | None = Query(None),
    category: str | None = Query(None),
):
    items = client_product_service_catalog.list_by_tenant(
        db, current_client_id, limit=limit, offset=offset,
        approval_status=approval_status, knowledge_lifecycle=knowledge_lifecycle,
        category=category,
    )
    total = client_product_service_catalog.count_by_tenant(
        db, current_client_id, approval_status=approval_status,
        knowledge_lifecycle=knowledge_lifecycle,
    )
    return PaginatedClientProductService(
        items=[_record_to_read(r) for r in items],
        total=total, limit=limit, offset=offset,
    )


@router.get("/products/{record_id}", response_model=ClientProductServiceRead)
def get_product(
    record_id: str,
    db: Session = Depends(deps.get_db),
    current_client_id: str = Depends(deps.get_current_client_id),
):
    record = client_product_service_catalog.get_by_id(db, record_id, current_client_id)
    if not record:
        raise HTTPException(status_code=404, detail="Product/service not found")
    return _record_to_read(record)


@router.post("/products", response_model=ClientProductServiceRead)
def create_product(
    payload: ClientProductServiceCreate,
    db: Session = Depends(deps.get_db),
    current_client_id: str = Depends(deps.get_current_client_id),
    reviewer: dict = Depends(deps.review_permission),
    _csrf: None = Depends(deps.require_csrf),
):
    record = client_product_service_catalog.create_record(
        db, data=payload.model_dump(), client_company_id=current_client_id,
    )
    return _record_to_read(record)


@router.put("/products/{record_id}", response_model=ClientProductServiceRead)
def update_product(
    record_id: str,
    payload: ClientProductServiceUpdate,
    db: Session = Depends(deps.get_db),
    current_client_id: str = Depends(deps.get_current_client_id),
    reviewer: dict = Depends(deps.review_permission),
    _csrf: None = Depends(deps.require_csrf),
):
    record = client_product_service_catalog.get_by_id(db, record_id, current_client_id)
    if not record:
        raise HTTPException(status_code=404, detail="Product/service not found")
    data = payload.model_dump(exclude_unset=True)
    # Update fields
    for key, val in data.items():
        if key in ("features", "approved_benefits", "target_customers", "suitable_use_cases",
                    "eligibility_criteria", "deliverables", "exclusions", "limitations",
                    "dependencies", "approved_differentiators", "approved_faqs",
                    "supporting_evidence", "pricing_conditions", "package_inclusions",
                    "package_exclusions", "escalation_rules"):
            setattr(record, key, json.dumps(val))
        else:
            setattr(record, key, val)
    db.commit()
    db.refresh(record)
    return _record_to_read(record)


@router.post("/products/{record_id}/approve", response_model=ClientProductServiceRead)
def approve_product(
    record_id: str,
    db: Session = Depends(deps.get_db),
    current_client_id: str = Depends(deps.get_current_client_id),
    reviewer: dict = Depends(deps.review_permission),
    _csrf: None = Depends(deps.require_csrf),
):
    from datetime import datetime
    record = client_product_service_catalog.update_approval_status(
        db, record_id, current_client_id,
        new_status="APPROVED",
        approved_by=reviewer.get("reviewer_id", "unknown"),
        approval_entry={
            "action": "approved",
            "approved_by": reviewer.get("reviewer_id", "unknown"),
            "timestamp": datetime.now(timezone.utc).isoformat(),
        },
    )
    if not record:
        raise HTTPException(status_code=404, detail="Product/service not found")
    return _record_to_read(record)


@router.post("/products/{record_id}/revoke", response_model=ClientProductServiceRead)
def revoke_product(
    record_id: str,
    db: Session = Depends(deps.get_db),
    current_client_id: str = Depends(deps.get_current_client_id),
    reviewer: dict = Depends(deps.review_permission),
    _csrf: None = Depends(deps.require_csrf),
):
    record = client_product_service_catalog.revoke_approval(
        db, record_id, current_client_id,
        revoked_by=reviewer.get("reviewer_id", "unknown"),
    )
    if not record:
        raise HTTPException(status_code=404, detail="Product/service not found")
    return _record_to_read(record)


@router.get("/products/retrieve/knowledge", response_model=ProductKnowledgeRetrievalResult)
def retrieve_knowledge(
    db: Session = Depends(deps.get_db),
    current_client_id: str = Depends(deps.get_current_client_id),
    candidate_id: str | None = Query(None),
):
    result = psi.retrieve_product_knowledge(
        db, client_company_id=current_client_id, candidate_id=candidate_id,
    )
    return result


@router.get("/guardrails", response_model=dict)
def get_product_guardrails(
    db: Session = Depends(deps.get_db),
    current_client_id: str = Depends(deps.get_current_client_id),
):
    records = client_product_service_catalog.list_by_tenant(
        db, current_client_id, approval_status="APPROVED", knowledge_lifecycle="APPROVED",
    )
    approved_products = [r.name for r in records]
    approved_claims = []
    for r in records:
        benefits = _parse(r.approved_benefits)
        if isinstance(benefits, list):
            approved_claims.extend([f"{r.name}: {b}" for b in benefits])
    return {
        "approved_products_services": approved_products,
        "approved_claims": approved_claims,
        "approved_pricing": {r.name: r.approved_pricing for r in records},
        "discount_authority": {r.name: r.discount_authority for r in records},
        "pricing_unknown": any(r.approved_pricing is None for r in records),
        "policy_version": psi.PRODUCT_SERVICE_POLICY_VERSION,
    }