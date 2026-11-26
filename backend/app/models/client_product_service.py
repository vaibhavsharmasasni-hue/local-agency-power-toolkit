from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Index, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, UUIDPk, CreatedUtc, UpdatedUtc


class ClientProductServiceCatalog(Base):
    __tablename__ = "client_product_service_catalog"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    client_company_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("client_companies.id", ondelete="CASCADE"), nullable=False, index=True
    )
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    category: Mapped[str] = mapped_column(String(100), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    version: Mapped[str] = mapped_column(String(50), nullable=False, default="1.0")
    features: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    approved_benefits: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    target_customers: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    suitable_use_cases: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    eligibility_criteria: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    deliverables: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    exclusions: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    limitations: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    dependencies: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    approved_differentiators: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    approved_faqs: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    supporting_evidence: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    approval_status: Mapped[str] = mapped_column(String(50), nullable=False, default="DRAFT")
    approved_pricing: Mapped[float | None] = mapped_column(Float, nullable=True)
    currency: Mapped[str] = mapped_column(String(10), nullable=False, default="USD")
    pricing_model: Mapped[str | None] = mapped_column(String(100), nullable=True)
    pricing_conditions: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    package_inclusions: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    package_exclusions: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    minimum_commitment: Mapped[str | None] = mapped_column(Text, nullable=True)
    payment_terms: Mapped[str | None] = mapped_column(Text, nullable=True)
    cancellation_terms: Mapped[str | None] = mapped_column(Text, nullable=True)
    tax_information: Mapped[str | None] = mapped_column(Text, nullable=True)
    discount_authority: Mapped[str | None] = mapped_column(Text, nullable=True)
    escalation_rules: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    knowledge_lifecycle: Mapped[str] = mapped_column(String(50), nullable=False, default="DRAFT")
    approved_by: Mapped[str | None] = mapped_column(String(255), nullable=True)
    approved_at: Mapped[str | None] = mapped_column(String(50), nullable=True)
    approval_history: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    version_history: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    audit_history: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[str] = mapped_column(String(50), nullable=False, default="datetime('now')")
    updated_at: Mapped[str] = mapped_column(String(50), nullable=False, default="datetime('now')")