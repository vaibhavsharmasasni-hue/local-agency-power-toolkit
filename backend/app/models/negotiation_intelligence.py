from sqlalchemy import Boolean, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base


class NegotiationPolicy(Base):
    __tablename__ = "negotiation_policy"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    client_company_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("client_companies.id", ondelete="CASCADE"), nullable=False, index=True
    )
    product_service_catalog_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    base_price_paise: Mapped[int] = mapped_column(Integer, nullable=False)
    currency: Mapped[str] = mapped_column(String(10), nullable=False, default="INR")
    pricing_unit: Mapped[str | None] = mapped_column(String(50), nullable=True)
    max_discount_percent: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    min_approved_price_paise: Mapped[int] = mapped_column(Integer, nullable=False)
    approved_payment_terms: Mapped[str | None] = mapped_column(Text, nullable=True)
    contract_duration_months: Mapped[int | None] = mapped_column(Integer, nullable=True)
    offer_validity_days: Mapped[int | None] = mapped_column(Integer, nullable=True)
    approved_concessions: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    commercial_restrictions: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    human_approval_threshold: Mapped[float | None] = mapped_column(Float, nullable=True)
    knowledge_version: Mapped[str | None] = mapped_column(String(50), nullable=True)
    status: Mapped[str] = mapped_column(String(50), nullable=False, default="APPROVED")
    audit_history: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    version_history: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[str] = mapped_column(String(50), nullable=False, default="datetime('now')")
    updated_at: Mapped[str] = mapped_column(String(50), nullable=False, default="datetime('now')")


class NegotiationRecord(Base):
    __tablename__ = "negotiation_record"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    client_company_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("client_companies.id", ondelete="CASCADE"), nullable=False, index=True
    )
    negotiation_policy_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    conversation_session_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    conversation_turn_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    objection_record_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    request_type: Mapped[str] = mapped_column(String(50), nullable=False, default="UNKNOWN")
    customer_request: Mapped[str] = mapped_column(Text, nullable=False)
    requested_price_paise: Mapped[int | None] = mapped_column(Integer, nullable=True)
    requested_discount_percent: Mapped[float | None] = mapped_column(Float, nullable=True)
    calculated_price_paise: Mapped[int | None] = mapped_column(Integer, nullable=True)
    calculated_discount_percent: Mapped[float | None] = mapped_column(Float, nullable=True)
    disposition: Mapped[str] = mapped_column(String(50), nullable=False, default="INSUFFICIENT_INFORMATION")
    suggested_alternative: Mapped[str | None] = mapped_column(Text, nullable=True)
    required_approvals: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    supporting_evidence: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    missing_information: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    recommended_action: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(String(50), nullable=False, default="CUSTOMER_REQUEST")
    approval_actor: Mapped[str | None] = mapped_column(String(255), nullable=True)
    approval_timestamp: Mapped[str | None] = mapped_column(String(50), nullable=True)
    knowledge_version: Mapped[str | None] = mapped_column(String(50), nullable=True)
    policy_version: Mapped[str | None] = mapped_column(String(50), nullable=True)
    audit_history: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    version_history: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[str] = mapped_column(String(50), nullable=False, default="datetime('now')")
    updated_at: Mapped[str] = mapped_column(String(50), nullable=False, default="datetime('now')")