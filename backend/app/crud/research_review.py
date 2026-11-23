"""CRUD operations for research reviews."""

from typing import Optional
from sqlalchemy.orm import Session

from app.crud.base import CRUDBase
from app.models.research_review import ResearchReview
from app.schemas.research_review import ResearchReviewCreate, ResearchReviewUpdate


class CRUDResearchReview(CRUDBase[ResearchReview, ResearchReviewCreate, ResearchReviewUpdate]):
    def get_by_candidate(
        self,
        db: Session,
        client_company_id: str,
        candidate_id: str,
        *,
        limit: int = 50,
        offset: int = 0,
    ):
        return (
            db.query(ResearchReview)
            .filter(
                ResearchReview.client_company_id == client_company_id,
                ResearchReview.candidate_id == candidate_id,
            )
            .offset(offset)
            .limit(limit)
            .all()
        )


research_review = CRUDResearchReview(ResearchReview)
