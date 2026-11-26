"""Research evidence model.

Evidence records tie each research candidate to a source URL and
observation, preserving provenance for every extracted fact. Every
factual attribute on a candidate must retain supporting evidence.
"""

from typing import Optional
from datetime import datetime, timezone
from sqlalchemy import String, Text, ForeignKey, UniqueConstraint, ForeignKeyConstraint, DateTime, Boolean
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, UUIDPk, CreatedUtc, UpdatedUtc


class ResearchEvidence(Base):
    __tablename__ = "research_evidence"
    __table_args__ = (
        UniqueConstraint("client_company_id", "id", name="uq_research_evidence_tenant_id"),
        ForeignKeyConstraint(
            ["client_company_id", "candidate_id"],
            ["research_candidates.client_company_id", "research_candidates.id"],
            name="fk_evidence_tenant_candidate",
            ondelete="CASCADE",
        ),
    )

    id: Mapped[UUIDPk]
    client_company_id: Mapped[str] = mapped_column(
        ForeignKey("client_companies.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    candidate_id: Mapped[str] = mapped_column(
        ForeignKey("research_candidates.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    source_url: Mapped[str] = mapped_column(String(255), nullable=False)
    source_title: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    source_classification: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    fact_supported: Mapped[str] = mapped_column(Text, nullable=False)
    observation_timestamp: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc)
    )
    confidence: Mapped[str] = mapped_column(
        String(50), nullable=False, default="low"
    )
    verification_outcome: Mapped[str] = mapped_column(
        String(50), nullable=False, default="unverified"
    )
    is_deleted: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False
    )
    deleted_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    created_at: Mapped[CreatedUtc]
    updated_at: Mapped[UpdatedUtc]

    def __repr__(self) -> str:  # pragma: no cover - debugging aid
        return f"<ResearchEvidence id={self.id} url={self.source_url!r}>"
