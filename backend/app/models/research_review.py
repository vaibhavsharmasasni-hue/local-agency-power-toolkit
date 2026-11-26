"""Research review model.

Review decisions capture human review outcomes for research candidates.
Each decision references its candidate and tenant, and is append-only
(like audit events) to preserve review history.
"""

from typing import Optional
from datetime import datetime, timezone
from sqlalchemy import String, Text, ForeignKey, UniqueConstraint, ForeignKeyConstraint, DateTime, Boolean
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, UUIDPk, CreatedUtc


class ResearchReview(Base):
    __tablename__ = "research_reviews"
    __table_args__ = (
        UniqueConstraint("client_company_id", "id", name="uq_research_review_tenant_id"),
        ForeignKeyConstraint(
            ["client_company_id", "candidate_id"],
            ["research_candidates.client_company_id", "research_candidates.id"],
            name="fk_review_tenant_candidate",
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
    reviewer_actor: Mapped[str] = mapped_column(String(255), nullable=False)
    decision: Mapped[str] = mapped_column(String(50), nullable=False)
    reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    crm_import_reference: Mapped[Optional[str]] = mapped_column(String(36), nullable=True)

    created_at: Mapped[CreatedUtc]

    def __repr__(self) -> str:  # pragma: no cover - debugging aid
        return f"<ResearchReview id={self.id} decision={self.decision!r}>"
