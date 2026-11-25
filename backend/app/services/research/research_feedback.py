"""Research feedback service (Stage 16, Command 018-R30).

Captures structured human feedback on research quality. Append-only —
historical decisions are never overwritten. All feedback references the
immutable job context and applicable policy version.
"""

from datetime import datetime, timezone
from typing import Optional, List, Dict, Any
from sqlalchemy.orm import Session
from sqlalchemy import func, and_

from app.crud import research_feedback as feedback_crud
from app.models.research_feedback import ResearchFeedback
from app.schemas.research_monitoring import (
    ResearchFeedbackCreate,
    ResearchFeedbackRead,
    PaginatedResearchFeedback,
    FeedbackReasonCount,
)


FEEDBACK_REASONS = {
    "incorrect_identity": "Incorrect company identity",
    "incorrect_industry": "Incorrect industry classification",
    "weak_icp_relevance": "Weak ICP relevance",
    "insufficient_evidence": "Insufficient evidence",
    "stale_source": "Stale source information",
    "duplicate_candidate": "Duplicate candidate",
    "incorrect_business_need": "Incorrect business need hypothesis",
    "inappropriate_buyer_role": "Inappropriate buyer role hypothesis",
    "explicit_exclusion": "Explicit exclusion",
    "source_governance_restriction": "Source governance restriction",
    "other": "Other documented review reason",
}


class ResearchFeedbackService:
    """Manages research feedback capture and retrieval."""

    def __init__(self, db: Session, client_company_id: str):
        self.db = db
        self.client_company_id = client_company_id

    def submit_feedback(
        self,
        *,
        candidate_id: str,
        research_job_id: str,
        reviewer_id: str,
        reviewer_actor: str,
        feedback_reason: str,
        review_decision: str,
        policy_version: str = "1.0",
        evidence_references: Optional[List[str]] = None,
        feedback_reason_other: Optional[str] = None,
        job_context: Optional[Dict[str, Any]] = None,
    ) -> ResearchFeedback:
        """Create a new feedback record. Append-only — never overwrites."""

        # Validate feedback_reason is a known category or "other"
        if feedback_reason not in FEEDBACK_REASONS and feedback_reason != "other":
            raise ValueError(f"Unknown feedback reason: {feedback_reason}")

        fb = feedback_crud.create_feedback(
            db=self.db,
            client_company_id=self.client_company_id,
            candidate_id=candidate_id,
            research_job_id=research_job_id,
            reviewer_id=reviewer_id,
            reviewer_actor=reviewer_actor,
            feedback_reason=feedback_reason,
            review_decision=review_decision,
            policy_version=policy_version,
            evidence_references=evidence_references,
            feedback_reason_other=feedback_reason_other,
            job_context=job_context,
        )
        self.db.commit()
        return fb

    def get_feedback_by_candidate(
        self,
        *,
        candidate_id: str,
        limit: int = 50,
        offset: int = 0,
    ) -> List[ResearchFeedback]:
        return feedback_crud.get_by_candidate(
            db=self.db,
            client_company_id=self.client_company_id,
            candidate_id=candidate_id,
            limit=limit,
            offset=offset,
        )

    def get_feedback_by_job(
        self,
        *,
        research_job_id: str,
        limit: int = 50,
        offset: int = 0,
    ) -> List[ResearchFeedback]:
        return feedback_crud.get_by_job(
            db=self.db,
            client_company_id=self.client_company_id,
            research_job_id=research_job_id,
            limit=limit,
            offset=offset,
        )

    def list_recent(
        self,
        *,
        limit: int = 50,
        offset: int = 0,
    ) -> List[ResearchFeedback]:
        return feedback_crud.list_recent(
            db=self.db,
            client_company_id=self.client_company_id,
            limit=limit,
            offset=offset,
        )

    def count_all(
        self,
        *,
        since: Optional[datetime] = None,
        until: Optional[datetime] = None,
    ) -> int:
        return feedback_crud.count_all(
            db=self.db,
            client_company_id=self.client_company_id,
            since=since,
            until=until,
        )

    def count_by_job_and_reason(
        self,
        *,
        research_job_id: str,
        feedback_reason: Optional[str] = None,
    ) -> int:
        return feedback_crud.count_by_job_and_reason(
            db=self.db,
            client_company_id=self.client_company_id,
            research_job_id=research_job_id,
            feedback_reason=feedback_reason,
        )

    def get_feedback_reasons(self) -> Dict[str, str]:
        """Return the catalog of valid feedback reasons."""
        return dict(FEEDBACK_REASONS)


def get_research_feedback_service(
    db: Session, client_company_id: str
) -> ResearchFeedbackService:
    return ResearchFeedbackService(db, client_company_id)
