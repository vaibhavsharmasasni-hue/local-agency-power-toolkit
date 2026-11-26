from sqlalchemy import Boolean, Float, ForeignKey, Index, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base


class CustomerDiscovery(Base):
    __tablename__ = "customer_discovery"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    client_company_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("client_companies.id", ondelete="CASCADE"), nullable=False, index=True
    )
    sales_opportunity_context_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("sales_opportunity_context.id", ondelete="SET NULL"), nullable=True, index=True
    )
    sales_preparation_session_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("sales_preparation_session.id", ondelete="SET NULL"), nullable=True, index=True
    )
    research_candidate_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    business_situation: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    business_problems: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    requirements: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    commercial_context: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    discovery_questions: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    evidence_provenance: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    discovery_readiness: Mapped[str] = mapped_column(String(50), nullable=False, default="DISCOVERY_NOT_STARTED")
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    version_history: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    audit_history: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[str] = mapped_column(String(50), nullable=False, default="datetime('now')")
    updated_at: Mapped[str] = mapped_column(String(50), nullable=False, default="datetime('now')")