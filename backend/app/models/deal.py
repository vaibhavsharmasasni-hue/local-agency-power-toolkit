"""Deal / opportunity model.

Deals represent sales opportunities associated with a lead. A deal
marked WON does not imply a verified payment.
"""

from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import (
    Boolean,
    Date,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Numeric,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, validates

from app.models.base import Base, CreatedUtc, UpdatedUtc, UUIDPk


class Deal(Base):
    __tablename__ = "deals"
    __table_args__ = (
        UniqueConstraint("client_company_id", "id", name="uq_deal_tenant_id"),
        ForeignKeyConstraint(
            ["client_company_id", "lead_id"],
            ["leads.client_company_id", "leads.id"],
            name="fk_deal_tenant_lead",
            ondelete="CASCADE",
        ),
    )

    id: Mapped[UUIDPk]
    client_company_id: Mapped[str] = mapped_column(
        ForeignKey("client_companies.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    lead_id: Mapped[str] = mapped_column(
        ForeignKey("leads.id", ondelete="CASCADE"), nullable=False, index=True
    )
    product_service: Mapped[str | None] = mapped_column(String(255), nullable=True)
    quoted_amount: Mapped[Decimal | None] = mapped_column(
        Numeric(12, 2), nullable=True
    )
    currency: Mapped[str] = mapped_column(String(10), nullable=False, default="USD")
    deal_stage: Mapped[str] = mapped_column(String(50), nullable=False, default="open")
    expected_close_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    actual_close_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    lost_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_deleted: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    deleted_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    created_at: Mapped[CreatedUtc]
    updated_at: Mapped[UpdatedUtc]

    @validates("deal_stage")
    def _validate_deal_stage(self, key, value):
        if self.deal_stage in {"won", "lost"} and value != self.deal_stage:
            raise ValueError(f"Cannot transition a {self.deal_stage} deal")
        return value

    def __repr__(self) -> str:  # pragma: no cover - debugging aid
        return f"<Deal id={self.id} stage={self.deal_stage!r}>"
