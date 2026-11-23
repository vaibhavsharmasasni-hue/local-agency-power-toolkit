"""Research evidence API routes.

Tenant-scoped, read-only endpoints for viewing evidence records
associated with research candidates.
"""

from typing import Any, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.api import deps
from app.crud import research_evidence
from app.models.research_evidence import ResearchEvidence
from app.schemas.research_evidence import ResearchEvidenceRead

router = APIRouter()


@router.get(
    "/{candidate_id}/evidence/",
    response_model=list[ResearchEvidenceRead],
    summary="List evidence records for a research candidate",
)
def list_research_evidence(
    *,
    db: Session = Depends(deps.get_db),
    candidate_id: str,
    current_client_id: str = Depends(deps.get_current_client_id),
    limit: int = Query(50, ge=1, le=100),
    offset: int = Query(0, ge=0),
) -> Any:
    """List evidence records for a candidate — tenant-scoped.

    Verifies the candidate belongs to the current tenant before
    returning evidence.
    """
    from app.crud.research_candidate import research_candidate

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

    return research_evidence.get_by_candidate(
        db,
        client_company_id=current_client_id,
        candidate_id=candidate_id,
        limit=limit,
        offset=offset,
    )
