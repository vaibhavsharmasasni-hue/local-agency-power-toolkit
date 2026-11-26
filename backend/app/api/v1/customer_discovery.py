"""Customer Discovery & Requirement Analysis API routes (Week 4, SE-03, Command 019-R3)."""

import json
from typing import Any, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.api import deps
from app.crud import customer_discovery as cd_crud
from app.schemas.customer_discovery import (
    CustomerDiscoveryCreate,
    CustomerDiscoveryRead,
    CustomerDiscoveryUpdate,
    DiscoveryQuestionResult,
    PaginatedCustomerDiscovery,
)
from app.services import customer_discovery as cd_svc

router = APIRouter()


def _record_to_read(record: Any) -> CustomerDiscoveryRead:
    return CustomerDiscoveryRead(**cd_svc._record_to_read_dict(record))


@router.get("/discoveries", response_model=PaginatedCustomerDiscovery)
def list_discoveries(
    db: Session = Depends(deps.get_db),
    current_client_id: str = Depends(deps.get_current_client_id),
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    readiness: Optional[str] = Query(None),
):
    items = cd_crud.list_by_tenant(db, current_client_id, limit=limit, offset=offset, readiness=readiness)
    total = cd_crud.count_by_tenant(db, current_client_id, readiness=readiness)
    return PaginatedCustomerDiscovery(
        items=[_record_to_read(r) for r in items],
        total=total, limit=limit, offset=offset,
    )


@router.get("/discoveries/{record_id}", response_model=CustomerDiscoveryRead)
def get_discovery(
    record_id: str,
    db: Session = Depends(deps.get_db),
    current_client_id: str = Depends(deps.get_current_client_id),
):
    record = cd_crud.get_by_id(db, record_id, current_client_id)
    if not record:
        raise HTTPException(status_code=404, detail="Discovery not found")
    return _record_to_read(record)


@router.post("/discoveries", response_model=CustomerDiscoveryRead)
def create_discovery(
    payload: CustomerDiscoveryCreate,
    db: Session = Depends(deps.get_db),
    current_client_id: str = Depends(deps.get_current_client_id),
    reviewer: dict = Depends(deps.review_permission),
    _csrf: None = Depends(deps.require_csrf),
):
    record = cd_crud.create_record(db, data=payload.model_dump(), client_company_id=current_client_id)
    return _record_to_read(record)


@router.put("/discoveries/{record_id}", response_model=CustomerDiscoveryRead)
def update_discovery(
    record_id: str,
    payload: CustomerDiscoveryUpdate,
    db: Session = Depends(deps.get_db),
    current_client_id: str = Depends(deps.get_current_client_id),
    reviewer: dict = Depends(deps.review_permission),
    _csrf: None = Depends(deps.require_csrf),
):
    data = payload.model_dump(exclude_unset=True)
    record = cd_crud.update_record(db, record_id, current_client_id, data=data)
    if not record:
        raise HTTPException(status_code=404, detail="Discovery not found")
    return _record_to_read(record)


@router.post("/discoveries/{record_id}/questions", response_model=DiscoveryQuestionResult)
def generate_questions(
    record_id: str,
    db: Session = Depends(deps.get_db),
    current_client_id: str = Depends(deps.get_current_client_id),
):
    record = cd_crud.get_by_id(db, record_id, current_client_id)
    if not record:
        raise HTTPException(status_code=404, detail="Discovery not found")
    bs = cd_svc._parse(record.business_situation)
    bp = cd_svc._parse(record.business_problems)
    rq = cd_svc._parse(record.requirements)
    cc = cd_svc._parse(record.commercial_context)
    result = cd_svc.generate_discovery_questions(
        business_situation=bs if isinstance(bs, dict) else {},
        business_problems=bp if isinstance(bp, dict) else {},
        requirements=rq if isinstance(rq, dict) else {},
        commercial_context=cc if isinstance(cc, dict) else {},
    )
    return result


@router.post("/discoveries/{record_id}/readiness", response_model=dict)
def compute_readiness(
    record_id: str,
    db: Session = Depends(deps.get_db),
    current_client_id: str = Depends(deps.get_current_client_id),
):
    record = cd_crud.get_by_id(db, record_id, current_client_id)
    if not record:
        raise HTTPException(status_code=404, detail="Discovery not found")
    bs = cd_svc._parse(record.business_situation)
    bp = cd_svc._parse(record.business_problems)
    rq = cd_svc._parse(record.requirements)
    cc = cd_svc._parse(record.commercial_context)
    readiness = cd_svc.determine_discovery_readiness(
        business_situation=bs if isinstance(bs, dict) else {},
        business_problems=bp if isinstance(bp, dict) else {},
        requirements=rq if isinstance(rq, dict) else {},
        commercial_context=cc if isinstance(cc, dict) else {},
    )
    return {"discovery_readiness": readiness}