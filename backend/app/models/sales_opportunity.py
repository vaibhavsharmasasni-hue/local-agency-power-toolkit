"""Sales opportunity context model (Week 4, SE-01, Command 019-R1).

Versioned internal sales opportunity context derived from the Lead Hunter
Stage 14 Opportunity Brief. Separates verified company information, source
claims, research hypotheses, customer-confirmed information, missing
information, proposed sales actions, and authorized sales actions.

Tenant-scoped. Immutable research context is preserved in the context snapshot.
"""

from typing import Optional
from datetime import datetime

from sqlalchemy import String, ForeignKey, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, UUIDPk, CreatedUtc, UpdatedUtc


class SalesOpportunityContext(Base):
    __tablename__ = "sales_opportunity_context"
    __table_args__ = ()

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
    research_job_id: Mapped[str] = mapped_column(
        ForeignKey("research_jobs.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    crm_opportunity_reference: Mapped[Optional[str]] = mapped_column(
        String(255), nullable=True, default=None
    )
    brief_schema_version: Mapped[str] = mapped_column(
        String(50), nullable=False, default="1.0"
    )
    research_priority: Mapped[Optional[str]] = mapped_column(
        String(50), nullable=True, default=None
    )
    company_name: Mapped[str] = mapped_column(String(255), nullable=False)
    readiness_state: Mapped[str] = mapped_column(
        String(50), nullable=False, default="RESEARCH_CONTEXT_AVAILABLE"
    )
    authorization_level: Mapped[str] = mapped_column(
        String(50), nullable=False, default="NOT_GRANTED"
    )
    context_snapshot: Mapped[Optional[str]] = mapped_column(
        Text, nullable=True, default=None
    )  # JSON immutable sales opportunity context snapshot
    created_at: Mapped[CreatedUtc]
    updated_at: Mapped[UpdatedUtc]

    def __repr__(self) -> str:  # pragma: no cover - debugging aid
        return f"<SalesOpportunityContext id={self.id} candidate={self.candidate_id} readiness={self.readiness_state!r}>"