"""CRUD operations for research jobs."""

from typing import Optional
from sqlalchemy.orm import Session

from app.crud.base import CRUDBase
from app.models.research_job import ResearchJob
from app.schemas.research_job import ResearchJobCreate, ResearchJobUpdate


class CRUDResearchJob(CRUDBase[ResearchJob, ResearchJobCreate, ResearchJobUpdate]):
    def get_by_status(
        self,
        db: Session,
        client_company_id: str,
        *,
        research_status: str,
        limit: int = 50,
        offset: int = 0,
    ):
        return (
            db.query(ResearchJob)
            .filter(
                ResearchJob.client_company_id == client_company_id,
                ResearchJob.research_status == research_status,
                ResearchJob.is_deleted == False,  # noqa: E712
            )
            .offset(offset)
            .limit(limit)
            .all()
        )


research_job = CRUDResearchJob(ResearchJob)
