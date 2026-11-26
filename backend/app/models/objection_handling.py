from sqlalchemy import Boolean, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base


class ObjectionRecord(Base):
    __tablename__ = "objection_record"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    client_company_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("client_companies.id", ondelete="CASCADE"), nullable=False, index=True
    )
    conversation_session_id: Mapped[str | None] = mapped_column(String(36), nullable=True, index=True)
    conversation_turn_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    category: Mapped[str] = mapped_column(String(50), nullable=False, default="UNKNOWN")
    customer_statement: Mapped[str] = mapped_column(Text, nullable=False)
    classification_basis: Mapped[str | None] = mapped_column(Text, nullable=True)
    supporting_evidence: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    response_proposal: Mapped[str | None] = mapped_column(Text, nullable=True)
    clarification_question: Mapped[str | None] = mapped_column(Text, nullable=True)
    known_limitations: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    recommended_action: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(String(50), nullable=False, default="DETECTED")
    resolution_confirmed_by: Mapped[str | None] = mapped_column(String(255), nullable=True)
    resolution_confirmed_at: Mapped[str | None] = mapped_column(String(50), nullable=True)
    knowledge_version: Mapped[str | None] = mapped_column(String(50), nullable=True)
    discovery_version: Mapped[int | None] = mapped_column(Integer, nullable=True)
    audit_history: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    version_history: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[str] = mapped_column(String(50), nullable=False, default="datetime('now')")
    updated_at: Mapped[str] = mapped_column(String(50), nullable=False, default="datetime('now')")