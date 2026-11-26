"""Prospect company model.

Prospects are potential customer businesses researched by the Lead
Hunter agent. Each prospect belongs to exactly one client company.
"""

from typing import Optional
from datetime import datetime, timezone
from sqlalchemy import String, Text, ForeignKey, UniqueConstraint, DateTime, Boolean
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, UUIDPk, CreatedUtc, UpdatedUtc


class ProspectCompany(Base):
    __tablename__ = "prospect_companies"
    __table_args__ = (
        UniqueConstraint("client_company_id", "id", name="uq_prospect_company_tenant_id"),
    )

    id: Mapped[UUIDPk]
    client_company_id: Mapped[str] = mapped_column(
        ForeignKey("client_companies.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    name: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    website: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    domain: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    industry: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    city: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    state: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    business_size: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    data_source: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    verification_status: Mapped[str] = mapped_column(
        String(50), nullable=False, default="unverified"
    )
    is_deleted: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    deleted_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    created_at: Mapped[CreatedUtc]
    updated_at: Mapped[UpdatedUtc]

    def __repr__(self) -> str:  # pragma: no cover - debugging aid
        return f"<ProspectCompany id={self.id} name={self.name!r}>"
