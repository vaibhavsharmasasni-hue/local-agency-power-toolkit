"""
Call History and Audit Intelligence — T-10

Persistent tenant-scoped call records for simulated calls.

Includes:
- Call direction, customer and campaign references
- Consent decision reference
- Session timestamps and duration
- Conversation transcript where authorized
- Outcome and disposition
- Follow-up and escalation references
- Provider event identifiers
- Security-relevant audit events

Protects sensitive information and tenant boundaries.
Does not store unnecessary credentials or audio data.
"""

from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import Optional

from sqlalchemy import (
    DateTime,
    Enum as SQLEnum,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, UUIDPk, CreatedUtc, UpdatedUtc
from sqlalchemy.orm import relationship


class CallDirection(str, Enum):
    """Call direction."""
    INBOUND = "INBOUND"
    OUTBOUND = "OUTBOUND"


class CallOutcome(str, Enum):
    """Call outcome/disposition."""
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"
    CANCELLED = "CANCELLED"
    ESCALATED = "ESCALATED"
    BUSY = "BUSY"
    UNANSWERED = "UNANSWERED"
    REJECTED = "REJECTED"
    TIMEOUT = "TIMEOUT"
    UNKNOWN = "UNKNOWN"


class CallRecord(Base):
    """
    Persistent tenant-scoped call record.
    One record per simulated call session.
    """

    __tablename__ = "call_records"
    __table_args__ = (
        Index("ix_call_record_tenant_direction", "tenant_id", "direction"),
        Index("ix_call_record_tenant_outcome", "tenant_id", "outcome"),
        Index("ix_call_record_tenant_created", "tenant_id", "created_at"),
        Index("ix_call_record_contact", "contact_id"),
        Index("ix_call_record_campaign", "campaign_id"),
        Index("ix_call_record_provider_id", "provider_event_id"),
        {"extend_existing": True},
    )

    id: Mapped[UUIDPk]
    tenant_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("client_companies.id", ondelete="CASCADE"), nullable=False, index=True
    )

    # Call identification
    direction: Mapped[CallDirection] = mapped_column(
        SQLEnum(CallDirection), nullable=False, index=True
    )
    call_id: Mapped[str] = mapped_column(String(36), nullable=False, unique=True, index=True)
    provider_event_id: Mapped[Optional[str]] = mapped_column(String(100), nullable=True, index=True)

    # References
    contact_id: Mapped[Optional[str]] = mapped_column(String(36), nullable=True, index=True)
    campaign_id: Mapped[Optional[str]] = mapped_column(String(36), nullable=True, index=True)
    opportunity_id: Mapped[Optional[str]] = mapped_column(String(36), nullable=True)
    consent_record_id: Mapped[Optional[str]] = mapped_column(String(36), nullable=True)
    escalation_id: Mapped[Optional[str]] = mapped_column(String(36), nullable=True)
    follow_up_id: Mapped[Optional[str]] = mapped_column(String(36), nullable=True)

    # Session timing
    initiated_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    connected_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    ended_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    duration_seconds: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)

    # Outcome
    outcome: Mapped[CallOutcome] = mapped_column(
        SQLEnum(CallOutcome), default=CallOutcome.UNKNOWN, nullable=False, index=True
    )
    disposition_notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    # Conversation (transcript where authorized)
    transcript: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    transcript_authorized: Mapped[bool] = mapped_column(default=False, nullable=False)

    # Security-relevant fields
    dnc_checked: Mapped[bool] = mapped_column(default=False, nullable=False)
    consent_verified: Mapped[bool] = mapped_column(default=False, nullable=False)
    business_hours_verified: Mapped[bool] = mapped_column(default=False, nullable=False)

    # Metadata
    created_by: Mapped[str] = mapped_column(String(36), nullable=False)
    created_at: Mapped[CreatedUtc]
    updated_at: Mapped[UpdatedUtc]
    
    # Relationships
    payment_transactions: Mapped[list["PaymentTransaction"]] = relationship(
        "PaymentTransaction",
        back_populates="call_record",
        lazy="selectin"
    )
    
    def __init__(self, **kwargs):
        if "dnc_checked" not in kwargs:
            kwargs["dnc_checked"] = False
        if "consent_verified" not in kwargs:
            kwargs["consent_verified"] = False
        if "business_hours_verified" not in kwargs:
            kwargs["business_hours_verified"] = False
        if "transcript_authorized" not in kwargs:
            kwargs["transcript_authorized"] = False
        super().__init__(**kwargs)

    def __repr__(self) -> str:
        return f"<CallRecord id={self.id} call_id={self.call_id} direction={self.direction} outcome={self.outcome}>"
