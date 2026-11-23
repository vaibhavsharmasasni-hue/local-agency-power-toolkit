"""CRUD operations for research candidates."""

from typing import Any, Optional
import re
from sqlalchemy.orm import Session

from app.crud.base import CRUDBase
from app.models.research_candidate import ResearchCandidate
from app.schemas.research_candidate import (
    ResearchCandidateCreate,
    ResearchCandidateUpdate,
)


class CRUDResearchCandidate(CRUDBase[ResearchCandidate, ResearchCandidateCreate, ResearchCandidateUpdate]):
    def create(
        self,
        db: Session,
        *,
        obj_in: ResearchCandidateCreate,
        client_company_id: str,
        extra: Optional[dict[str, Any]] = None,
    ) -> ResearchCandidate:
        data = obj_in.model_dump(exclude_unset=True) if hasattr(obj_in, "model_dump") else dict(obj_in)
        if client_company_id is not None:
            data["client_company_id"] = client_company_id
        if extra:
            data.update(extra)
        # Auto-compute normalized_name from company_name if not provided
        if not data.get("normalized_name") and data.get("company_name"):
            data["normalized_name"] = self._normalize_name(data["company_name"])
        db_obj = self.model(**data)
        db.add(db_obj)
        db.flush()
        db.refresh(db_obj)
        return db_obj

    @staticmethod
    def _normalize_name(name: str) -> str:
        if not name:
            return ""
        norm = name.lower().strip()
        norm = re.sub(r"[^\w\s]", "", norm)
        for suffix in (
            "inc", "llc", "ltd", "limited", "corp", "corporation",
            "company", "co", "plc", "gmbh", "sa", "ag",
        ):
            norm = re.sub(rf"\b{suffix}\b", "", norm)
        norm = re.sub(r"\s+", " ", norm).strip()
        return norm

    def get_by_job(
        self,
        db: Session,
        client_company_id: str,
        research_job_id: str,
        *,
        limit: int = 50,
        offset: int = 0,
    ):
        return (
            db.query(ResearchCandidate)
            .filter(
                ResearchCandidate.client_company_id == client_company_id,
                ResearchCandidate.research_job_id == research_job_id,
                ResearchCandidate.is_deleted == False,  # noqa: E712
            )
            .offset(offset)
            .limit(limit)
            .all()
        )

    def get_by_domain(
        self,
        db: Session,
        client_company_id: str,
        *,
        domain: str,
        limit: int = 50,
        offset: int = 0,
    ):
        return (
            db.query(ResearchCandidate)
            .filter(
                ResearchCandidate.client_company_id == client_company_id,
                ResearchCandidate.domain == domain,
                ResearchCandidate.is_deleted == False,  # noqa: E712
            )
            .offset(offset)
            .limit(limit)
            .all()
        )

    def get_by_normalized_name(
        self,
        db: Session,
        client_company_id: str,
        *,
        normalized_name: str,
        limit: int = 50,
        offset: int = 0,
    ):
        return (
            db.query(ResearchCandidate)
            .filter(
                ResearchCandidate.client_company_id == client_company_id,
                ResearchCandidate.normalized_name == normalized_name,
                ResearchCandidate.is_deleted == False,  # noqa: E712
            )
            .offset(offset)
            .limit(limit)
            .all()
        )


research_candidate = CRUDResearchCandidate(ResearchCandidate)
