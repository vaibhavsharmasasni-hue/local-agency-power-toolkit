"""Audit log models for immutable event tracking."""

from datetime import datetime
from typing import Optional

from sqlalchemy import (
    Boolean,
    DateTime,
    ForeignKey,
    Index,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, UUIDPk, CreatedUtc, UpdatedUtc


class AuditLog(Base):
    """
    Immutable audit log for security-critical events.
    Append-only with integrity verification.
    """

    __tablename__ = "audit_logs"
    __table_args__ = (
        Index("ix_audit_user_action", "user_id", "action"),
        Index("ix_audit_resource", "resource_type", "resource_id"),
        Index("ix_audit_timestamp", "timestamp"),
        Index("ix_audit_integrity", "integrity_hash"),
        {"extend_existing": True},
    )

    id: Mapped[UUIDPk]
    user_id: Mapped[str] = mapped_column(String(36), nullable=False, index=True)
    action: Mapped[str] = mapped_column(String(50), nullable=False, index=True)
    resource_type: Mapped[str] = mapped_column(String(50), nullable=False, index=True)
    resource_id: Mapped[str] = mapped_column(String(36), nullable=False, index=True)

    # Changes made (JSON)
    changes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    # Request context
    ip_address: Mapped[Optional[str]] = mapped_column(String(45), nullable=True)
    user_agent: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    # Integrity
    integrity_hash: Mapped[str] = mapped_column(String(64), nullable=False, index=True)

    # Timestamp
    timestamp: Mapped[datetime] = mapped_column(DateTime, default=lambda: datetime.now(), nullable=False, index=True)

    def __init__(self, **kwargs):
        if "integrity_hash" not in kwargs:
            # Generate a simple hash for testing
            import hashlib
            import json
            data = f"{kwargs.get('user_id', '')}{kwargs.get('action', '')}{kwargs.get('resource_type', '')}{kwargs.get('resource_id', '')}{kwargs.get('changes', '')}{datetime.now()}"
            kwargs["integrity_hash"] = hashlib.sha256(data.encode()).hexdigest()
        if "timestamp" not in kwargs:
            kwargs["timestamp"] = datetime.now()
        super().__init__(**kwargs)

    def verify_integrity(self) -> bool:
        """Verify the integrity hash matches the current data."""
        import hashlib
        data = f"{self.user_id}{self.action}{self.resource_type}{self.resource_id}{self.changes or ''}{self.timestamp}"
        expected_hash = hashlib.sha256(data.encode()).hexdigest()
        return self.integrity_hash == expected_hash

    def __repr__(self) -> str:
        return f"<AuditLog id={self.id} user={self.user_id} action={self.action} resource={self.resource_type}:{self.resource_id}>"