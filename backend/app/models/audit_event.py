"""Audit / event log model.

Events are traceable and append-only in normal application use. Each
event carries a sanitized payload and a correlation ID for tracing.
"""

from typing import Optional
from sqlalchemy import String, Text, ForeignKey
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, UUIDPk, CreatedUtc


class AuditEvent(Base):
    __tablename__ = "audit_events"

    id: Mapped[UUIDPk]
    client_company_id: Mapped[str] = mapped_column(
        ForeignKey("client_companies.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    entity_type: Mapped[str] = mapped_column(String(50), nullable=False, index=True)
    entity_id: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    event_type: Mapped[str] = mapped_column(String(50), nullable=False, index=True)
    actor: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    correlation_id: Mapped[Optional[str]] = mapped_column(String(255), nullable=True, index=True)
    event_payload: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    created_at: Mapped[CreatedUtc]

    def __repr__(self) -> str:  # pragma: no cover - debugging aid
        return f"<AuditEvent id={self.id} type={self.event_type!r}>"
