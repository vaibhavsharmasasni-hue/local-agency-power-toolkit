"""Research candidate model.

A research candidate is a company discovered by a research job. Each
candidate carries extracted facts, verification status, qualification
score, and duplicate detection state before human review.
"""

from typing import Optional
from datetime import datetime, timezone
from sqlalchemy import (
    String, Text, Integer, ForeignKey, UniqueConstraint, ForeignKeyConstraint,
    DateTime, Boolean,
)
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.types import JSON

from app.models.base import Base, UUIDPk, CreatedUtc, UpdatedUtc


class ResearchCandidate(Base):
    __tablename__ = "research_candidates"
    __table_args__ = (
        UniqueConstraint("client_company_id", "id", name="uq_research_candidate_tenant_id"),
        ForeignKeyConstraint(
            ["client_company_id", "research_job_id"],
            ["research_jobs.client_company_id", "research_jobs.id"],
            name="fk_candidate_tenant_job",
            ondelete="CASCADE",
        ),
    )

    id: Mapped[UUIDPk]
    client_company_id: Mapped[str] = mapped_column(
        ForeignKey("client_companies.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    research_job_id: Mapped[str] = mapped_column(
        ForeignKey("research_jobs.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    company_name: Mapped[str] = mapped_column(String(255), nullable=False)
    normalized_name: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    website: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    domain: Mapped[Optional[str]] = mapped_column(String(100), nullable=True, index=True)
    industry: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    city: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    region: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    business_description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    published_services: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    data_source: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    source_url: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    registration_id: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    registration_namespace: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    research_status: Mapped[str] = mapped_column(
        String(50), nullable=False, default="discovered"
    )
    verification_status: Mapped[str] = mapped_column(
        String(50), nullable=False, default="insufficient_evidence"
    )
    qualification_score: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0
    )
    qualification_explanation: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    qualification_confidence: Mapped[str] = mapped_column(
        String(50), nullable=False, default="low"
    )
    icp_assessment: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)
    intelligence_dossier: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)
    is_duplicate: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False
    )
    duplicate_of: Mapped[Optional[str]] = mapped_column(
        String(36), nullable=True
    )
    is_imported_to_crm: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False
    )
    crm_prospect_id: Mapped[Optional[str]] = mapped_column(String(36), nullable=True)
    is_deleted: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False
    )
    deleted_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    created_at: Mapped[CreatedUtc]
    updated_at: Mapped[UpdatedUtc]

    def __repr__(self) -> str:  # pragma: no cover - debugging aid
        return (
            f"<ResearchCandidate id={self.id} "
            f"name={self.company_name!r} "
            f"status={self.research_status!r}>"
        )
