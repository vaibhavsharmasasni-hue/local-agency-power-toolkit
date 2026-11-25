"""Research review API routes (Stage 15, Command 018-R29).

Tenant-scoped endpoints for human exception review and authorized CRM
handoff. Implements a state machine over research candidates:

    PENDING_REVIEW -> APPROVED_FOR_HANDOFF -> HANDOFF_COMPLETED
              -> FURTHER_RESEARCH_REQUIRED -> PENDING_REVIEW
              -> REJECTED (terminal)
              -> SOURCE_RESTRICTED (terminal for review)
    APPROVED_FOR_HANDOFF -> APPROVAL_EXPIRED (TTL)
    APPROVED_FOR_HANDOFF -> APPROVAL_REVOKED -> PENDING_REVIEW

Never automatically imports. Never grants outreach permission.
Every transition is audited via ResearchReview records.
"""

from typing import Any, Optional
from datetime import datetime
from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api import deps
from app.crud import research_review
from app.models.research_review import ResearchReview
from app.schemas.research_review import ResearchReviewCreate, ResearchReviewRead
from app.services.research.opportunity_review import (
    OpportunityReview,
    get_opportunity_review,
    PENDING_REVIEW,
    APPROVED_FOR_HANDOFF,
    FURTHER_RESEARCH_REQUIRED,
    REJECTED,
    SOURCE_RESTRICTED,
    APPROVAL_EXPIRED,
    APPROVAL_REVOKED,
    HANDOFF_COMPLETED,
    HANDOFF_FAILED,
    OPPORTUNITY_REVIEW_POLICY_VERSION,
)

router = APIRouter()


# ---------------------------------------------------------------------------
# Request/response schemas for Stage 15 state machine
# ---------------------------------------------------------------------------

class ReviewDecisionRequest(BaseModel):
    decision: str = Field(..., description="Review decision: approved, rejected, pending, further_research, source_restricted")
    reason: Optional[str] = Field(None, max_length=1000)
    idempotency_key: Optional[str] = Field(None, max_length=128)


class ReviewStateResponse(BaseModel):
    candidate_id: str
    company_name: str
    review_state: str
    is_imported_to_crm: bool
    crm_prospect_id: Optional[str] = None
    policy_version: str
    authorization_level: str = "NOT_GRANTED"


class ApproveForHandoffRequest(BaseModel):
    idempotency_key: Optional[str] = Field(None, max_length=128)
    # opportunity_brief is optional; when provided, eligibility guardrails
    # check its brief_disposition before approving.
    opportunity_brief: Optional[dict] = Field(None)


class RevokeApprovalRequest(BaseModel):
    reason: Optional[str] = Field(None, max_length=1000)
    idempotency_key: Optional[str] = Field(None, max_length=128)


class RequireFurtherResearchRequest(BaseModel):
    reason: str = Field(..., min_length=1, max_length=1000)
    idempotency_key: Optional[str] = Field(None, max_length=128)


# ---------------------------------------------------------------------------
# Existing: submit review decision (enhanced for Stage 15 state machine)
# ---------------------------------------------------------------------------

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
    obj_in: ReviewDecisionRequest,
    current_client_id: str = Depends(deps.get_current_client_id),
    reviewer: dict = Depends(deps.review_permission),
    _csrf: None = Depends(deps.require_csrf),
) -> Any:
    """Submit a review decision for a research candidate.

    Transitions the candidate through the Stage 15 state machine.
    Only 'approved' decisions permit CRM import via the import endpoint.

    SECURITY: requires an authenticated reviewer holding REVIEW_CANDIDATE
    permission AND a valid CSRF token. Reviewer identity and tenant are
    derived from the trusted server-side session.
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

    review = OpportunityReview(db, current_client_id)
    try:
        result = review.submit_review_decision(
            candidate_id=candidate_id,
            reviewer_actor=reviewer["username"],
            decision=obj_in.decision,
            reason=obj_in.reason,
            idempotency_key=obj_in.idempotency_key,
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        )

    # Return the latest review record for this candidate.
    latest = (
        db.query(ResearchReview)
        .filter(
            ResearchReview.client_company_id == current_client_id,
            ResearchReview.candidate_id == candidate_id,
        )
        .order_by(ResearchReview.created_at.desc())
        .first()
    )
    if latest is None:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Review record was not created",
        )
    return latest


# ---------------------------------------------------------------------------
# Stage 15: review state query (read-only, no reviewer auth required)
# ---------------------------------------------------------------------------

@router.get(
    "/{candidate_id}/review-state",
    response_model=ReviewStateResponse,
    summary="Get the current review state for a candidate",
)
def get_review_state(
    *,
    db: Session = Depends(deps.get_db),
    candidate_id: str,
    current_client_id: str = Depends(deps.get_current_client_id),
) -> Any:
    """Return the current review state for a candidate — tenant-scoped.

    Read-only. Does not require reviewer authentication. Lazily expires
    APPROVED_FOR_HANDOFF approvals that have passed their TTL.
    """
    review = OpportunityReview(db, current_client_id)
    state = review.get_state(candidate_id)
    if state is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Research candidate not found",
        )
    return state


# ---------------------------------------------------------------------------
# Stage 15: approve for CRM handoff (requires REVIEW_CANDIDATE + CSRF)
# ---------------------------------------------------------------------------

@router.post(
    "/{candidate_id}/approve-for-handoff",
    response_model=ReviewStateResponse,
    summary="Approve a candidate for authorized CRM handoff",
)
def approve_for_handoff(
    *,
    db: Session = Depends(deps.get_db),
    candidate_id: str,
    obj_in: ApproveForHandoffRequest,
    current_client_id: str = Depends(deps.get_current_client_id),
    reviewer: dict = Depends(deps.review_permission),
    _csrf: None = Depends(deps.require_csrf),
) -> Any:
    """Approve a candidate for CRM handoff.

    Guardrails: candidate must not be excluded, source-restricted, or in a
    terminal state. The opportunity brief disposition (if provided) must
    not be EXCLUDED or SOURCE_RESTRICTED. Requires REVIEW_CANDIDATE
    permission and a valid CSRF token.

    Fail-closed: any failed guardrail raises 400 and no state change
    occurs.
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

    review = OpportunityReview(db, current_client_id)
    try:
        result = review.approve_for_handoff(
            candidate_id=candidate_id,
            reviewer_actor=reviewer["username"],
            opportunity_brief=obj_in.opportunity_brief,
            idempotency_key=obj_in.idempotency_key,
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        )
    return result


# ---------------------------------------------------------------------------
# Stage 15: expire approval (system or reviewer, CSRF required)
# ---------------------------------------------------------------------------

@router.post(
    "/{candidate_id}/expire-approval",
    response_model=ReviewStateResponse,
    summary="Expire an APPROVED_FOR_HANDOFF approval past its TTL",
)
def expire_approval(
    *,
    db: Session = Depends(deps.get_db),
    candidate_id: str,
    current_client_id: str = Depends(deps.get_current_client_id),
    reviewer: dict = Depends(deps.review_permission),
    _csrf: None = Depends(deps.require_csrf),
) -> Any:
    """Expire an APPROVED_FOR_HANDOFF approval that has passed its TTL.

    Idempotent: already-expired approvals are a no-op. Requires
    REVIEW_CANDIDATE permission and a valid CSRF token.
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

    review = OpportunityReview(db, current_client_id)
    result = review.expire_approval(
        candidate_id=candidate_id,
        reviewer_actor=reviewer["username"],
    )
    return result


# ---------------------------------------------------------------------------
# Stage 15: revoke approval (requires REVIEW_CANDIDATE + CSRF)
# ---------------------------------------------------------------------------

@router.post(
    "/{candidate_id}/revoke-approval",
    response_model=ReviewStateResponse,
    summary="Revoke an APPROVED_FOR_HANDOFF or APPROVAL_EXPIRED approval",
)
def revoke_approval(
    *,
    db: Session = Depends(deps.get_db),
    candidate_id: str,
    obj_in: RevokeApprovalRequest,
    current_client_id: str = Depends(deps.get_current_client_id),
    reviewer: dict = Depends(deps.review_permission),
    _csrf: None = Depends(deps.require_csrf),
) -> Any:
    """Revoke an approval and return the candidate to PENDING_REVIEW.

    Cannot revoke terminal states (REJECTED, HANDOFF_COMPLETED,
    HANDOFF_FAILED). Requires REVIEW_CANDIDATE permission and a valid
    CSRF token.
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

    review = OpportunityReview(db, current_client_id)
    try:
        result = review.revoke_approval(
            candidate_id=candidate_id,
            reviewer_actor=reviewer["username"],
            reason=obj_in.reason,
            idempotency_key=obj_in.idempotency_key,
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        )
    return result


# ---------------------------------------------------------------------------
# Stage 15: require further research (requires REVIEW_CANDIDATE + CSRF)
# ---------------------------------------------------------------------------

@router.post(
    "/{candidate_id}/require-further-research",
    response_model=ReviewStateResponse,
    summary="Mark a candidate as requiring further research before review",
)
def require_further_research(
    *,
    db: Session = Depends(deps.get_db),
    candidate_id: str,
    obj_in: RequireFurtherResearchRequest,
    current_client_id: str = Depends(deps.get_current_client_id),
    reviewer: dict = Depends(deps.review_permission),
    _csrf: None = Depends(deps.require_csrf),
) -> Any:
    """Mark a candidate as requiring further research before human review.

    Transitions to FURTHER_RESEARCH_REQUIRED (not terminal). Requires
    REVIEW_CANDIDATE permission and a valid CSRF token.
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

    review = OpportunityReview(db, current_client_id)
    try:
        result = review.require_further_research(
            candidate_id=candidate_id,
            reviewer_actor=reviewer["username"],
            reason=obj_in.reason,
            idempotency_key=obj_in.idempotency_key,
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        )
    return result


# ---------------------------------------------------------------------------
# Existing: list review decisions for a candidate
# ---------------------------------------------------------------------------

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
