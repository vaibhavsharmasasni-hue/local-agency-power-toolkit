"""CRUD operations for research evidence."""

from typing import Optional
from sqlalchemy.orm import Session

from app.crud.base import CRUDBase
from app.models.research_evidence import ResearchEvidence
from app.schemas.research_evidence import ResearchEvidenceCreate, ResearchEvidenceUpdate


class CRUDResearchEvidence(CRUDBase[ResearchEvidence, ResearchEvidenceCreate, ResearchEvidenceUpdate]):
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
            db.query(ResearchEvidence)
            .filter(
                ResearchEvidence.client_company_id == client_company_id,
                ResearchEvidence.candidate_id == candidate_id,
                ResearchEvidence.is_deleted == False,  # noqa: E712
            )
            .offset(offset)
            .limit(limit)
            .all()
        )


research_evidence = CRUDResearchEvidence(ResearchEvidence)
