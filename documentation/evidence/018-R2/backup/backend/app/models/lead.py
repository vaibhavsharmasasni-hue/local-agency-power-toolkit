"""Lead model.

Leads are qualified prospects handed from the Lead Hunter agent to the
Sales Expert agent. Each lead carries a qualification score and stage.
"""

from typing import Optional
from datetime import datetime, timezone
from sqlalchemy import String, Text, Integer, ForeignKey, UniqueConstraint, ForeignKeyConstraint, DateTime, Boolean
from sqlalchemy.orm import Mapped, mapped_column, validates

from app.models.base import Base, UUIDPk, CreatedUtc, UpdatedUtc


class Lead(Base):
    __tablename__ = "leads"
    __table_args__ = (
        UniqueConstraint("client_company_id", "id", name="uq_lead_tenant_id"),
        ForeignKeyConstraint(
            ["client_company_id", "prospect_company_id"],
            ["prospect_companies.client_company_id", "prospect_companies.id"],
            name="fk_lead_tenant_prospect",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["client_company_id", "contact_id"],
            ["contacts.client_company_id", "contacts.id"],
            name="fk_lead_tenant_contact",
            ondelete="SET NULL",
        ),
    )

    id: Mapped[UUIDPk]
    client_company_id: Mapped[str] = mapped_column(
        ForeignKey("client_companies.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    prospect_company_id: Mapped[str] = mapped_column(
        ForeignKey("prospect_companies.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    contact_id: Mapped[Optional[str]] = mapped_column(
        ForeignKey("contacts.id", ondelete="SET NULL"), nullable=True, index=True
    )
    source: Mapped[str] = mapped_column(String(100), nullable=False, default="manual")
    qualification_score: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    qualification_reasoning: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    lead_stage: Mapped[str] = mapped_column(String(50), nullable=False, default="new")
    verification_status: Mapped[str] = mapped_column(
        String(50), nullable=False, default="unverified"
    )
    contact_eligibility: Mapped[str] = mapped_column(
        String(50), nullable=False, default="UNKNOWN"
    )
    assigned_agent: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    is_deleted: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    deleted_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    created_at: Mapped[CreatedUtc]
    updated_at: Mapped[UpdatedUtc]

    @validates("lead_stage")
    def _validate_lead_stage(self, key, value):
        if self.lead_stage == "converted" and value != "converted":
            raise ValueError("Cannot transition a converted lead to another stage")
        return value

    def __repr__(self) -> str:  # pragma: no cover - debugging aid
        return f"<Lead id={self.id} stage={self.lead_stage!r}>"
