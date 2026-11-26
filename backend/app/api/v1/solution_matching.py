"""Consultative Selling & Solution Matching API routes (Week 4, SE-04, Command 019-R4)."""

from typing import Any, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.api import deps
from app.crud import solution_match as sm_crud
from app.crud import customer_discovery as cd_crud
from app.schemas.solution_match import (
    SolutionMatchCreate,
    SolutionMatchRead,
    SolutionMatchUpdate,
    PaginatedSolutionMatch,
)
from app.services import solution_matching as sm_svc

router = APIRouter()


def _record_to_read(record: Any) -> SolutionMatchRead:
    return SolutionMatchRead(**sm_svc._record_to_read_dict(record))


@router.get("/matches", response_model=PaginatedSolutionMatch)
def list_matches(
    db: Session = Depends(deps.get_db),
    current_client_id: str = Depends(deps.get_current_client_id),
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    disposition: Optional[str] = Query(None),
):
    items = sm_crud.list_by_tenant(db, current_client_id, limit=limit, offset=offset, disposition=disposition)
    total = sm_crud.count_by_tenant(db, current_client_id, disposition=disposition)
    return PaginatedSolutionMatch(
        items=[_record_to_read(r) for r in items],
        total=total, limit=limit, offset=offset,
    )


@router.get("/matches/{record_id}", response_model=SolutionMatchRead)
def get_match(
    record_id: str,
    db: Session = Depends(deps.get_db),
    current_client_id: str = Depends(deps.get_current_client_id),
):
    record = sm_crud.get_by_id(db, record_id, current_client_id)
    if not record:
        raise HTTPException(status_code=404, detail="Solution match not found")
    return _record_to_read(record)


@router.post("/matches/run", response_model=list)
def run_matching(
    customer_discovery_id: str,
    db: Session = Depends(deps.get_db),
    current_client_id: str = Depends(deps.get_current_client_id),
    reviewer: dict = Depends(deps.review_permission),
    _csrf: None = Depends(deps.require_csrf),
):
    results = sm_svc.match_solutions(db, client_company_id=current_client_id, customer_discovery_id=customer_discovery_id)
    # Persist each result
    persisted = []
    for r in results:
        record = sm_crud.create_record(db, data={
            "customer_discovery_id": customer_discovery_id,
            "product_service_catalog_id": r.get("product_service_catalog_id"),
            "disposition": r.get("disposition", "INSUFFICIENT_INFORMATION"),
            "matched_requirements": r.get("matched_requirements", []),
            "unmatched_requirements": r.get("unmatched_requirements", []),
            "supporting_evidence": r.get("supporting_evidence", []),
            "proposed_benefit": r.get("proposed_benefit"),
            "known_limitations": r.get("known_limitations", []),
            "unresolved_dependencies": r.get("unresolved_dependencies", []),
            "clarification_questions": r.get("clarification_questions", []),
            "human_approval_required": r.get("human_approval_required", True),
            "match_score": r.get("match_score", 0.0),
            "product_version": r.get("product_version"),
            "discovery_version": r.get("discovery_version"),
            "matching_policy_version": r.get("matching_policy_version", "1.0"),
        }, client_company_id=current_client_id)
        persisted.append(_record_to_read(record))
    return persisted


@router.post("/matches", response_model=SolutionMatchRead)
def create_match(
    payload: SolutionMatchCreate,
    db: Session = Depends(deps.get_db),
    current_client_id: str = Depends(deps.get_current_client_id),
    reviewer: dict = Depends(deps.review_permission),
    _csrf: None = Depends(deps.require_csrf),
):
    record = sm_crud.create_record(db, data=payload.model_dump(), client_company_id=current_client_id)
    return _record_to_read(record)