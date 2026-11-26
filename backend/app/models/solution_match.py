from sqlalchemy import Boolean, Float, ForeignKey, Index, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base


class SolutionMatch(Base):
    __tablename__ = "solution_match"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    client_company_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("client_companies.id", ondelete="CASCADE"), nullable=False, index=True
    )
    customer_discovery_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("customer_discovery.id", ondelete="SET NULL"), nullable=True, index=True
    )
    sales_opportunity_context_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    sales_preparation_session_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    product_service_catalog_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    disposition: Mapped[str] = mapped_column(String(50), nullable=False, default="INSUFFICIENT_INFORMATION")
    matched_requirements: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    unmatched_requirements: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    supporting_evidence: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    proposed_benefit: Mapped[str | None] = mapped_column(Text, nullable=True)
    known_limitations: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    unresolved_dependencies: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    clarification_questions: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    human_approval_required: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    match_score: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    is_stale: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    stale_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    product_version: Mapped[str | None] = mapped_column(String(50), nullable=True)
    discovery_version: Mapped[int | None] = mapped_column(Integer, nullable=True)
    matching_policy_version: Mapped[str] = mapped_column(String(50), nullable=False, default="1.0")
    audit_history: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    version_history: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[str] = mapped_column(String(50), nullable=False, default="datetime('now')")
    updated_at: Mapped[str] = mapped_column(String(50), nullable=False, default="datetime('now')")