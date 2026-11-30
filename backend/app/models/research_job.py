"""Research job model.

A research job is a tenant-scoped request to discover and research
businesses matching specific criteria. Each job drives one or more
research candidates through the Lead Hunter pipeline.
"""

from datetime import datetime

from sqlalchemy import (
    Boolean,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.types import JSON

from app.models.base import Base, CreatedUtc, UpdatedUtc, UUIDPk


class ResearchJob(Base):
    __tablename__ = "research_jobs"
    __table_args__ = (
        UniqueConstraint("client_company_id", "id", name="uq_research_job_tenant_id"),
    )

    id: Mapped[UUIDPk]
    client_company_id: Mapped[str] = mapped_column(
        ForeignKey("client_companies.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    target_industry: Mapped[str | None] = mapped_column(String(100), nullable=True)
    target_geography: Mapped[str | None] = mapped_column(String(100), nullable=True)
    target_product_service: Mapped[str | None] = mapped_column(
        String(255), nullable=True
    )
    max_candidates: Mapped[int] = mapped_column(
        Integer, nullable=False, default=25
    )
    research_status: Mapped[str] = mapped_column(
        String(50), nullable=False, default="pending"
    )
    error_details: Mapped[str | None] = mapped_column(Text, nullable=True)
    business_profile_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    icp_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    icp_snapshot: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    service_snapshot: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    is_deleted: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False
    )
    deleted_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    created_at: Mapped[CreatedUtc]
    updated_at: Mapped[UpdatedUtc]

    def __repr__(self) -> str:  # pragma: no cover - debugging aid
        return f"<ResearchJob id={self.id} status={self.research_status!r}>"
