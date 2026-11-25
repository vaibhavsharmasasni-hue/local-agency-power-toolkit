"""Research feedback CRUD (Stage 16, Command 018-R30).

Tenant-scoped. Append-only: feedback records are never overwritten.
"""

from typing import Optional, List
from datetime import datetime, timezone

from sqlalchemy.orm import Session

from app.crud.base import CRUDBase
from app.models.research_feedback import ResearchFeedback


class ResearchFeedbackCRUD(CRUDBase[ResearchFeedback, dict, dict]):
    def create_feedback(
        self,
        db: Session,
        *,
        client_company_id: str,
        candidate_id: str,
        research_job_id: str,
        reviewer_id: str,
        reviewer_actor: str,
        feedback_reason: str,
        review_decision: str,
        policy_version: str = "1.0",
        evidence_references: Optional[List[str]] = None,
        feedback_reason_other: Optional[str] = None,
        job_context: Optional[dict] = None,
    ) -> ResearchFeedback:
        import json

        fb = ResearchFeedback(
            client_company_id=client_company_id,
            candidate_id=candidate_id,
            research_job_id=research_job_id,
            reviewer_id=reviewer_id,
            reviewer_actor=reviewer_actor,
            feedback_reason=feedback_reason,
            review_decision=review_decision,
            policy_version=policy_version,
            feedback_reason_other=feedback_reason_other,
            evidence_references=(
                json.dumps(evidence_references) if evidence_references else None
            ),
            job_context=json.dumps(job_context) if job_context else None,
        )
        db.add(fb)
        db.flush()
        db.refresh(fb)
        return fb

    def get_by_candidate(
        self,
        db: Session,
        *,
        client_company_id: str,
        candidate_id: str,
        limit: int = 50,
        offset: int = 0,
    ) -> List[ResearchFeedback]:
        return (
            db.query(ResearchFeedback)
            .filter(
                ResearchFeedback.client_company_id == client_company_id,
                ResearchFeedback.candidate_id == candidate_id,
            )
            .order_by(ResearchFeedback.created_at.desc())
            .offset(offset)
            .limit(limit)
            .all()
        )

    def get_by_job(
        self,
        db: Session,
        *,
        client_company_id: str,
        research_job_id: str,
        limit: int = 50,
        offset: int = 0,
    ) -> List[ResearchFeedback]:
        return (
            db.query(ResearchFeedback)
            .filter(
                ResearchFeedback.client_company_id == client_company_id,
                ResearchFeedback.research_job_id == research_job_id,
            )
            .order_by(ResearchFeedback.created_at.desc())
            .offset(offset)
            .limit(limit)
            .all()
        )

    def count_by_job_and_reason(
        self,
        db: Session,
        *,
        client_company_id: str,
        research_job_id: str,
        feedback_reason: Optional[str] = None,
    ) -> int:
        query = db.query(ResearchFeedback).filter(
            ResearchFeedback.client_company_id == client_company_id,
            ResearchFeedback.research_job_id == research_job_id,
        )
        if feedback_reason:
            query = query.filter(ResearchFeedback.feedback_reason == feedback_reason)
        return query.count()

    def count_all(
        self,
        db: Session,
        *,
        client_company_id: str,
        since: Optional[datetime] = None,
        until: Optional[datetime] = None,
    ) -> int:
        query = db.query(ResearchFeedback).filter(
            ResearchFeedback.client_company_id == client_company_id
        )
        if since:
            query = query.filter(ResearchFeedback.created_at >= since)
        if until:
            query = query.filter(ResearchFeedback.created_at <= until)
        return query.count()

    def list_recent(
        self,
        db: Session,
        *,
        client_company_id: str,
        limit: int = 50,
        offset: int = 0,
    ) -> List[ResearchFeedback]:
        return (
            db.query(ResearchFeedback)
            .filter(ResearchFeedback.client_company_id == client_company_id)
            .order_by(ResearchFeedback.created_at.desc())
            .offset(offset)
            .limit(limit)
            .all()
        )


research_feedback = ResearchFeedbackCRUD(ResearchFeedback)
