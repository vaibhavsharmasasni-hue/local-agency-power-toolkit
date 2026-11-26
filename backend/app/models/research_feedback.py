"""Research feedback model (Stage 16, Command 018-R30).

Stores structured human feedback on research quality. Append-only —
historical decisions are never overwritten. Tenant-scoped.
"""

from typing import Optional
from datetime import datetime

from sqlalchemy import String, ForeignKey, Text, Integer
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, UUIDPk, CreatedUtc


class ResearchFeedback(Base):
    __tablename__ = "research_feedback"
    __table_args__ = (
        # Indexes are created in migration 012.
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
    research_job_id: Mapped[str] = mapped_column(
        ForeignKey("research_jobs.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    reviewer_id: Mapped[str] = mapped_column(String(36), nullable=False)
    reviewer_actor: Mapped[str] = mapped_column(String(255), nullable=False)
    feedback_reason: Mapped[str] = mapped_column(String(100), nullable=False)
    feedback_reason_other: Mapped[Optional[str]] = mapped_column(
        String(255), nullable=True, default=None
    )
    evidence_references: Mapped[Optional[str]] = mapped_column(
        Text, nullable=True, default=None
    )  # JSON array of evidence IDs
    review_decision: Mapped[str] = mapped_column(String(50), nullable=False)
    policy_version: Mapped[str] = mapped_column(
        String(50), nullable=False, default="1.0"
    )
    job_context: Mapped[Optional[str]] = mapped_column(
        Text, nullable=True, default=None
    )  # JSON immutable snapshot of job context
    created_at: Mapped[CreatedUtc]

    def __repr__(self) -> str:  # pragma: no cover - debugging aid
        return f"<ResearchFeedback id={self.id} reason={self.feedback_reason!r}>"
