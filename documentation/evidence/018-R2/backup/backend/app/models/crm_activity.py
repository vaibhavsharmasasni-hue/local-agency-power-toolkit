"""CRM activity model.

Activities record actions taken against leads and deals (research,
qualification, approved calls, follow-ups, meetings). Calling is not
implemented by this command.
"""

from typing import Optional
from datetime import datetime, timezone
from sqlalchemy import String, Text, ForeignKey, UniqueConstraint, ForeignKeyConstraint, DateTime, Boolean
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, UUIDPk, CreatedUtc, UpdatedUtc


class CrmActivity(Base):
    __tablename__ = "crm_activities"
    __table_args__ = (
        UniqueConstraint("client_company_id", "id", name="uq_crm_activity_tenant_id"),
        ForeignKeyConstraint(
            ["client_company_id", "lead_id"],
            ["leads.client_company_id", "leads.id"],
            name="fk_activity_tenant_lead",
            ondelete="SET NULL",
        ),
        ForeignKeyConstraint(
            ["client_company_id", "deal_id"],
            ["deals.client_company_id", "deals.id"],
            name="fk_activity_tenant_deal",
            ondelete="SET NULL",
        ),
    )

    id: Mapped[UUIDPk]
    client_company_id: Mapped[str] = mapped_column(
        ForeignKey("client_companies.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    lead_id: Mapped[Optional[str]] = mapped_column(
        ForeignKey("leads.id", ondelete="SET NULL"), nullable=True, index=True
    )
    deal_id: Mapped[Optional[str]] = mapped_column(
        ForeignKey("deals.id", ondelete="SET NULL"), nullable=True, index=True
    )
    activity_type: Mapped[str] = mapped_column(String(50), nullable=False, index=True)
    occurred_at: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    actor_type: Mapped[str] = mapped_column(String(50), nullable=False, default="system")
    activity_summary: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    execution_status: Mapped[str] = mapped_column(
        String(50), nullable=False, default="completed"
    )
    is_deleted: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    deleted_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    created_at: Mapped[CreatedUtc]
    updated_at: Mapped[UpdatedUtc]

    def __repr__(self) -> str:  # pragma: no cover - debugging aid
        return f"<CrmActivity id={self.id} type={self.activity_type!r}>"
