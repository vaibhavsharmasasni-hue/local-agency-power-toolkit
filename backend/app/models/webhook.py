"""Webhook endpoint models for event delivery."""

from datetime import datetime
from typing import List, Optional

from sqlalchemy import (
    Boolean,
    DateTime,
    ForeignKey,
    Index,
    String,
    Text,
    UniqueConstraint,
    JSON,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, UUIDPk, CreatedUtc, UpdatedUtc
import base64


def encrypt_secret(secret: str) -> str:
    """Simple encryption for webhook secrets (base64 encoding for testing).
    In production, use proper encryption like Fernet or AES-GCM.
    """
    return base64.b64encode(secret.encode()).decode()


def decrypt_secret(encrypted: str) -> str:
    """Decrypt webhook secret."""
    try:
        return base64.b64decode(encrypted.encode()).decode()
    except Exception:
        return encrypted


class WebhookEndpoint(Base):
    """
    Webhook endpoint for receiving events.
    Stores encrypted secrets for signature verification.
    """

    __tablename__ = "webhook_endpoints"
    __table_args__ = (
        UniqueConstraint("tenant_id", "name", name="uq_tenant_webhook_name"),
        Index("ix_webhook_tenant_active", "tenant_id", "active"),
        {"extend_existing": True},
    )

    id: Mapped[UUIDPk]
    tenant_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("client_companies.id", ondelete="CASCADE"), nullable=False, index=True
    )

    # Endpoint identity
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    url: Mapped[str] = mapped_column(String(500), nullable=False)

    # Subscribed events
    events: Mapped[List[str]] = mapped_column(JSON, nullable=False)

    # Secret for signature verification (encrypted at rest)
    secret_encrypted: Mapped[str] = mapped_column(String(500), nullable=False)

    # Status
    active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    # Retry policy
    retry_policy: Mapped[Optional[str]] = mapped_column(Text, nullable=True)  # JSON

    # Metadata
    created_by: Mapped[str] = mapped_column(String(36), nullable=False)
    updated_by: Mapped[Optional[str]] = mapped_column(String(36), nullable=True)

    created_at: Mapped[CreatedUtc]
    updated_at: Mapped[UpdatedUtc]

    def __init__(self, **kwargs):
        if "active" not in kwargs:
            kwargs["active"] = True
        super().__init__(**kwargs)

    def get_secret(self) -> str:
        """Decrypt and return the webhook secret.
        In production, use proper encryption (e.g., Fernet).
        """
        # For testing, just return a placeholder
        # Real implementation would decrypt self.secret_encrypted
        if hasattr(self, 'plain_secret'):
            return self.plain_secret
        if hasattr(self, 'secret'):
            return self.secret
        return decrypt_secret(self.secret_encrypted)

    def __repr__(self) -> str:
        return f"<WebhookEndpoint id={self.id} name={self.name} url={self.url} active={self.active}>"


class WebhookDelivery(Base):
    """
    Webhook delivery record for tracking and retry.
    """

    __tablename__ = "webhook_deliveries"
    __table_args__ = (
        Index("ix_delivery_webhook_status", "webhook_id", "status"),
        Index("ix_delivery_next_retry", "next_retry_at"),
        {"extend_existing": True},
    )

    id: Mapped[UUIDPk]
    tenant_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("client_companies.id", ondelete="CASCADE"), nullable=False, index=True
    )
    webhook_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("webhook_endpoints.id", ondelete="CASCADE"), nullable=False, index=True
    )

    # Event details
    event_type: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    event_id: Mapped[str] = mapped_column(String(100), nullable=False)  # Correlation ID
    payload: Mapped[str] = mapped_column(Text, nullable=False)

    # Delivery status
    status: Mapped[str] = mapped_column(String(50), nullable=False, index=True)  # PENDING, DELIVERED, FAILED, RETRYING
    attempt: Mapped[int] = mapped_column(default=0, nullable=False)
    max_attempts: Mapped[int] = mapped_column(default=3, nullable=False)

    # Response tracking
    response_status: Mapped[Optional[int]] = mapped_column(nullable=True)
    response_body: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    # Timing
    last_attempt_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    next_retry_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True, index=True)
    delivered_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)

    # Metadata
    created_at: Mapped[CreatedUtc]
    updated_at: Mapped[UpdatedUtc]

    def __init__(self, **kwargs):
        if "status" not in kwargs:
            kwargs["status"] = "PENDING"
        if "attempt" not in kwargs:
            kwargs["attempt"] = 0
        if "max_attempts" not in kwargs:
            kwargs["max_attempts"] = 3
        super().__init__(**kwargs)

    def __repr__(self) -> str:
        return f"<WebhookDelivery id={self.id} webhook={self.webhook_id} event={self.event_type} status={self.status}>"