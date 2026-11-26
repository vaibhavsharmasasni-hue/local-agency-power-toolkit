from sqlalchemy import Boolean, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base


class Proposal(Base):
    __tablename__ = "proposal"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    client_company_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("client_companies.id", ondelete="CASCADE"), nullable=False, index=True
    )
    sales_opportunity_context_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    customer_discovery_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    negotiation_record_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    status: Mapped[str] = mapped_column(String(50), nullable=False, default="DRAFT")
    currency: Mapped[str] = mapped_column(String(10), nullable=False, default="INR")
    line_items: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    subtotal_paise: Mapped[int | None] = mapped_column(Integer, nullable=True)
    discount_paise: Mapped[int | None] = mapped_column(Integer, nullable=True)
    tax_paise: Mapped[int | None] = mapped_column(Integer, nullable=True)
    total_paise: Mapped[int | None] = mapped_column(Integer, nullable=True)
    scope_of_work: Mapped[str | None] = mapped_column(Text, nullable=True)
    deliverables: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    exclusions: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    approved_payment_terms: Mapped[str | None] = mapped_column(Text, nullable=True)
    validity_days: Mapped[int | None] = mapped_column(Integer, nullable=True)
    supporting_evidence: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    approval_history: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    version_history: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    audit_history: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[str] = mapped_column(String(50), nullable=False, default="datetime('now')")
    updated_at: Mapped[str] = mapped_column(String(50), nullable=False, default="datetime('now')")