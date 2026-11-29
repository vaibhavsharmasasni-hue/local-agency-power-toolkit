"""
Consent and Communication Permissions Model — T-02

Persistent tenant-scoped records for communication consent management.
Deny-by-default: UNKNOWN, REVOKED, EXPIRED, OPTED_OUT, CROSS_TENANT = DENIED
"""

from datetime import datetime
from enum import Enum
from typing import Optional

from sqlalchemy import (
    Boolean,
    DateTime,
    Enum as SQLEnum,
    ForeignKey,
    Index,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, UUIDPk, CreatedUtc, UpdatedUtc
from app.models.contact import Contact


class ConsentStatus(str, Enum):
    """Consent status values. Default deny: UNKNOWN, REVOKED, EXPIRED, OPTED_OUT, CROSS_TENANT."""
    UNKNOWN = "UNKNOWN"
    GRANTED = "GRANTED"
    REVOKED = "REVOKED"
    EXPIRED = "EXPIRED"
    OPTED_OUT = "OPTED_OUT"
    PENDING_VERIFICATION = "PENDING_VERIFICATION"


class ConsentProvenance(str, Enum):
    """How consent was obtained."""
    EXPLICIT_OPT_IN = "EXPLICIT_OPT_IN"
    IMPLIED_FROM_CONTEXT = "IMPLIED_FROM_CONTEXT"
    VERBAL_CONFIRMATION = "VERBAL_CONFIRMATION"
    WRITTEN_AGREEMENT = "WRITTEN_AGREEMENT"
    THIRD_PARTY_SOURCE = "THIRD_PARTY_SOURCE"
    LEGITIMATE_INTEREST = "LEGITIMATE_INTEREST"
    CONTRACTUAL_NECESSITY = "CONTRACTUAL_NECESSITY"


class CommunicationChannel(str, Enum):
    """Communication channels."""
    VOICE = "VOICE"
    EMAIL = "EMAIL"
    SMS = "SMS"
    WHATSAPP = "WHATSAPP"
    POSTAL = "POSTAL"
    IN_APP = "IN_APP"


class CommunicationPurpose(str, Enum):
    """Purpose of communication."""
    SALES_OUTREACH = "SALES_OUTREACH"
    CUSTOMER_SERVICE = "CUSTOMER_SERVICE"
    APPOINTMENT_REMINDER = "APPOINTMENT_REMINDER"
    PROPOSAL_DELIVERY = "PROPOSAL_DELIVERY"
    CONTRACT_NEGOTIATION = "CONTRACT_NEGOTIATION"
    ESCALATION = "ESCALATION"
    FOLLOW_UP = "FOLLOW_UP"
    MARKETING = "MARKETING"
    COMPLIANCE = "COMPLIANCE"


class ConsentRecord(Base):
    """
    Persistent tenant-scoped consent record.
    One record per contact per purpose per channel.
    """

    __tablename__ = "consent_records"

    id: Mapped[UUIDPk]
    contact_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("contacts.id", ondelete="CASCADE"), nullable=False, index=True
    )
    prospect_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("prospect_companies.id", ondelete="SET NULL"), nullable=True, index=True
    )
    client_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("client_companies.id", ondelete="SET NULL"), nullable=True, index=True
    )
    tenant_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("client_companies.id", ondelete="CASCADE"), nullable=False, index=True
    )

    created_at: Mapped[CreatedUtc]
    updated_at: Mapped[UpdatedUtc]

    # Consent details
    status: Mapped[ConsentStatus] = mapped_column(
        SQLEnum(ConsentStatus), default=ConsentStatus.UNKNOWN, nullable=False, index=True
    )
    provenance: Mapped[ConsentProvenance] = mapped_column(
        SQLEnum(ConsentProvenance), default=ConsentProvenance.THIRD_PARTY_SOURCE, nullable=False
    )
    purpose: Mapped[CommunicationPurpose] = mapped_column(
        SQLEnum(CommunicationPurpose), default=CommunicationPurpose.SALES_OUTREACH, nullable=False, index=True
    )
    channel: Mapped[CommunicationChannel] = mapped_column(
        SQLEnum(CommunicationChannel), default=CommunicationChannel.VOICE, nullable=False, index=True
    )

    # Contact value (encrypted/hashed for PII protection)
    contact_value: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    contact_value_hash: Mapped[str] = mapped_column(String(64), nullable=False)

    # Expiration and windows
    expires_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True, index=True)
    preferred_window_start: Mapped[Optional[str]] = mapped_column(String(5), nullable=True)  # HH:MM
    preferred_window_end: Mapped[Optional[str]] = mapped_column(String(5), nullable=True)   # HH:MM
    timezone: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)

    # Revocation
    revoked_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    revocation_reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    revoked_by: Mapped[Optional[str]] = mapped_column(String(36), nullable=True)  # user/system ID

    # Verification
    verified_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    verification_method: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    verification_reference: Mapped[Optional[str]] = mapped_column(String(200), nullable=True)

    # Human approval requirement
    requires_human_approval: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    approved_by: Mapped[Optional[str]] = mapped_column(String(36), nullable=True)
    approved_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)

    # Metadata
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    source_campaign_id: Mapped[Optional[str]] = mapped_column(String(36), nullable=True)
    source_opportunity_id: Mapped[Optional[str]] = mapped_column(String(36), nullable=True)

    # Relationships
    contact: Mapped["Contact"] = relationship("Contact", back_populates="consent_records")

    # Constraints
    __table_args__ = (
        UniqueConstraint(
            "tenant_id", "contact_id", "purpose", "channel",
            name="uq_tenant_contact_purpose_channel"
        ),
        Index("ix_consent_tenant_status_expires", "tenant_id", "status", "expires_at"),
        Index("ix_consent_contact_purpose", "contact_id", "purpose"),
        {"extend_existing": True},
    )

    def is_valid(self, at: Optional[datetime] = None) -> bool:
        """Check if consent is currently valid (GRANTED and not expired/revoked)."""
        if self.status != ConsentStatus.GRANTED:
            return False

        if at is None:
            at = datetime.utcnow()

        if self.expires_at and self.expires_at <= at:
            return False

        if self.revoked_at and self.revoked_at <= at:
            return False

        return True

    def is_denied(self) -> bool:
        """Check if consent is in a denied state (default deny)."""
        return self.status in {
            ConsentStatus.UNKNOWN,
            ConsentStatus.REVOKED,
            ConsentStatus.EXPIRED,
            ConsentStatus.OPTED_OUT,
        }

    def __repr__(self) -> str:
        return f"<ConsentRecord(contact={self.contact_id}, purpose={self.purpose}, channel={self.channel}, status={self.status})>"


class DoNotContactRecord(Base):
    """
    Global do-not-contact registry.
    Supersedes all other consent records for the contact.
    """

    __tablename__ = "do_not_contact_records"

    id: Mapped[UUIDPk]
    contact_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("contacts.id", ondelete="CASCADE"), nullable=False, unique=True, index=True
    )
    tenant_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("client_companies.id", ondelete="CASCADE"), nullable=False, index=True
    )

    created_at: Mapped[CreatedUtc]
    updated_at: Mapped[UpdatedUtc]

    # Scope
    applies_to_all_channels: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    channels: Mapped[Optional[str]] = mapped_column(Text, nullable=True)  # JSON array of channels if not all
    applies_to_all_purposes: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    purposes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)  # JSON array if not all

    # Details
    reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    source: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)  # "customer_request", "legal", "compliance"
    reference: Mapped[Optional[str]] = mapped_column(String(200), nullable=True)

    # Expiration (optional - permanent if null)
    expires_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True, index=True)

    # Relationships
    contact: Mapped["Contact"] = relationship("Contact")

    # Constraints
    __table_args__ = (
        {"extend_existing": True},
    )

    def is_active(self, at: Optional[datetime] = None) -> bool:
        """Check if DNC is currently active."""
        if at is None:
            at = datetime.utcnow()
        if self.expires_at and self.expires_at <= at:
            return False
        return True

    def blocks_channel(self, channel: CommunicationChannel) -> bool:
        """Check if this DNC blocks a specific channel."""
        if self.applies_to_all_channels:
            return True
        if self.channels:
            import json
            blocked_channels = json.loads(self.channels)
            return channel.value in blocked_channels
        return False

    def blocks_purpose(self, purpose: CommunicationPurpose) -> bool:
        """Check if this DNC blocks a specific purpose."""
        if self.applies_to_all_purposes:
            return True
        if self.purposes:
            import json
            blocked_purposes = json.loads(self.purposes)
            return purpose.value in blocked_purposes
        return False

    def __repr__(self) -> str:
        return f"<DoNotContactRecord(contact={self.contact_id}, active={self.is_active()})>"