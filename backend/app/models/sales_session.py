"""Sales preparation session model (Week 4, SE-01, Command 019-R1).

Local internal sales preparation session bound to a tenant, opportunity,
research job, and immutable research context. No fabricated conversations
or simulated customer interactions.
"""

from typing import Optional

from sqlalchemy import String, ForeignKey, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, UUIDPk, CreatedUtc, UpdatedUtc


class SalesPreparationSession(Base):
    __tablename__ = "sales_preparation_session"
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
    sales_opportunity_context_id: Mapped[str] = mapped_column(
        ForeignKey("sales_opportunity_context.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    session_state: Mapped[str] = mapped_column(
        String(50), nullable=False, default="CREATED"
    )
    sales_policy_version: Mapped[str] = mapped_column(
        String(50), nullable=False, default="1.0"
    )
    created_at: Mapped[CreatedUtc]
    updated_at: Mapped[UpdatedUtc]

    def __repr__(self) -> str:  # pragma: no cover - debugging aid
        return f"<SalesPreparationSession id={self.id} state={self.session_state!r}>"