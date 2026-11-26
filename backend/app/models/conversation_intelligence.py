from sqlalchemy import Boolean, ForeignKey, Index, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base


class ConversationSession(Base):
    __tablename__ = "conversation_session"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    client_company_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("client_companies.id", ondelete="CASCADE"), nullable=False, index=True
    )
    sales_opportunity_context_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    sales_preparation_session_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    customer_discovery_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    status: Mapped[str] = mapped_column(String(50), nullable=False, default="ACTIVE")
    conversation_policy_version: Mapped[str] = mapped_column(String(50), nullable=False, default="1.0")
    approved_knowledge_version: Mapped[str | None] = mapped_column(String(50), nullable=True)
    discovery_version: Mapped[int | None] = mapped_column(Integer, nullable=True)
    audit_history: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    version_history: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[str] = mapped_column(String(50), nullable=False, default="datetime('now')")
    updated_at: Mapped[str] = mapped_column(String(50), nullable=False, default="datetime('now')")


class ConversationTurn(Base):
    __tablename__ = "conversation_turn"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    client_company_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("client_companies.id", ondelete="CASCADE"), nullable=False, index=True
    )
    conversation_session_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("conversation_session.id", ondelete="CASCADE"), nullable=False, index=True
    )
    turn_number: Mapped[int] = mapped_column(Integer, nullable=False)
    speaker: Mapped[str] = mapped_column(String(50), nullable=False)
    role: Mapped[str] = mapped_column(String(50), nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    provenance: Mapped[str] = mapped_column(String(50), nullable=False, default="CUSTOMER_STATED")
    turn_type: Mapped[str] = mapped_column(String(50), nullable=False, default="MESSAGE")
    evidence_refs: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    created_at: Mapped[str] = mapped_column(String(50), nullable=False, default="datetime('now')")