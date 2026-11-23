"""Research review API routes.

Tenant-scoped endpoints for submitting human review decisions on
research candidates. Only 'approved' decisions permit CRM import.
"""

from typing import Any
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.api import deps
from app.crud import research_review
from app.models.research_review import ResearchReview
from app.schemas.research_review import ResearchReviewCreate, ResearchReviewRead

router = APIRouter()


@router.post(
    "/{candidate_id}/reviews/",
    response_model=ResearchReviewRead,
    status_code=status.HTTP_201_CREATED,
    summary="Submit a human review decision for a candidate",
)
def submit_review_decision(
    *,
    db: Session = Depends(deps.get_db),
    candidate_id: str,
    obj_in: ResearchReviewCreate,
    current_client_id: str = Depends(deps.get_current_client_id),
    reviewer: dict = Depends(deps.review_permission),
    _csrf: None = Depends(deps.require_csrf),
) -> Any:
    """Submit a review decision for a research candidate.

    Only 'approved' decisions permit CRM import via the import
    endpoint. 'rejected' and 'pending' decisions do not import.

    SECURITY: requires an authenticated reviewer (session cookie) holding
    REVIEW_CANDIDATE permission AND a valid CSRF token. The reviewer
    identity and tenant are derived from the trusted server-side session,
    never from the request body (``reviewer_actor`` is ignored) or headers.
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

    if obj_in.decision not in ("approved", "rejected", "pending"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid decision: must be 'approved', 'rejected', or 'pending'",
        )

    # Trust the server-resolved reviewer identity, never the body.
    review_in = obj_in.model_copy(
        update={"reviewer_actor": reviewer["username"]}
    )
    review = research_review.create(
        db,
        obj_in=review_in,
        client_company_id=current_client_id,
        extra={"candidate_id": candidate_id},
    )

    if obj_in.decision == "approved":
        from app.schemas.research_candidate import ResearchCandidateUpdate

        update = ResearchCandidateUpdate(research_status="approved")
        research_candidate.update(
            db,
            id=candidate_id,
            client_company_id=current_client_id,
            obj_in=update,
        )

    db.commit()
    db.refresh(review)
    return review


@router.get(
    "/{candidate_id}/reviews/",
    response_model=list[ResearchReviewRead],
    summary="List review decisions for a candidate",
)
def list_research_reviews(
    *,
    db: Session = Depends(deps.get_db),
    candidate_id: str,
    current_client_id: str = Depends(deps.get_current_client_id),
    limit: int = Query(50, ge=1, le=100),
    offset: int = Query(0, ge=0),
) -> Any:
    """List review decisions for a candidate — tenant-scoped."""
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

    return research_review.get_by_candidate(
        db,
        client_company_id=current_client_id,
        candidate_id=candidate_id,
        limit=limit,
        offset=offset,
    )
