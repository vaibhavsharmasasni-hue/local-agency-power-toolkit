"""Research candidate API routes.

Tenant-scoped endpoints for listing and viewing research candidates.
All routes use server-resolved tenant context.
"""

from typing import Any, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.api import deps
from app.crud import research_candidate
from app.models.research_candidate import ResearchCandidate
from app.schemas.research_candidate import (
    ResearchCandidateRead,
    ResearchCandidateUpdate,
)

router = APIRouter()


@router.get(
    "/",
    response_model=list[ResearchCandidateRead],
    summary="List research candidates for the current tenant",
)
def list_research_candidates(
    *,
    db: Session = Depends(deps.get_db),
    current_client_id: str = Depends(deps.get_current_client_id),
    research_job_id: Optional[str] = Query(None, max_length=36),
    limit: int = Query(50, ge=1, le=100),
    offset: int = Query(0, ge=0),
) -> Any:
    """List research candidates for the current tenant.

    Optionally filter by research_job_id. All results are
    tenant-scoped.
    """
    from app.crud.research_candidate import research_candidate as rc

    if research_job_id:
        return rc.get_by_job(
            db,
            client_company_id=current_client_id,
            research_job_id=research_job_id,
            limit=limit,
            offset=offset,
        )
    return rc.get_multi(
        db,
        client_company_id=current_client_id,
        limit=limit,
        offset=offset,
    )


@router.get(
    "/{candidate_id}",
    response_model=ResearchCandidateRead,
    summary="View a research candidate",
)
def read_research_candidate(
    *,
    db: Session = Depends(deps.get_db),
    candidate_id: str,
    current_client_id: str = Depends(deps.get_current_client_id),
) -> Any:
    """View a research candidate — tenant-scoped."""
    candidate = research_candidate.get(
        db,
        id=candidate_id,
        client_company_id=current_client_id,
    )
    if not candidate:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Research candidate not found",
        )
    return candidate


@router.put(
    "/{candidate_id}",
    response_model=ResearchCandidateRead,
    summary="Update a research candidate",
)
def update_research_candidate(
    *,
    db: Session = Depends(deps.get_db),
    candidate_id: str,
    obj_in: ResearchCandidateUpdate,
    current_client_id: str = Depends(deps.get_current_client_id),
) -> Any:
    """Update a research candidate — tenant-scoped."""
    candidate = research_candidate.get(
        db,
        id=candidate_id,
        client_company_id=current_client_id,
    )
    if not candidate:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Research candidate not found",
        )
    return research_candidate.update(
        db,
        id=candidate_id,
        client_company_id=current_client_id,
        obj_in=obj_in,
    )
