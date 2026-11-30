"""Payment models for P-01 Payment Verification and P-02 Revenue Ledger."""

import uuid
from datetime import datetime, timezone
from typing import Annotated, Optional
from sqlalchemy import DateTime, ForeignKey, Index, String, func, UniqueConstraint, JSON
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship

from app.models.base import Base, UUIDPk, CreatedUtc


class PaymentTransaction(Base):
    """Simulated payment transaction for completed calls.
    
    Simulation-only: No real payment provider integration.
    All payments use SIMULATED provider.
    """
    __tablename__ = "payment_transactions"
    
    id: Mapped[UUIDPk]
    
    tenant_id: Mapped[str] = mapped_column(
        ForeignKey("client_companies.id"),
        nullable=False,
        comment="Tenant that owns this payment"
    )
    
    call_record_id: Mapped[Optional[str]] = mapped_column(
        ForeignKey("call_records.id"),
        nullable=True,
        comment="Associated call record (if payment from call)"
    )
    
    amount_cents: Mapped[int] = mapped_column(
        nullable=False,
        comment="Amount in INR paise (positive)"
    )
    
    currency: Mapped[str] = mapped_column(
        String(3),
        default="INR",
        nullable=False,
        comment="ISO 4217 currency code"
    )
    
    status: Mapped[str] = mapped_column(
        String(20),
        default="PENDING",
        nullable=False,
        comment="PENDING, COMPLETED, FAILED, REFUNDED"
    )
    
    provider: Mapped[str] = mapped_column(
        String(20),
        default="SIMULATED",
        nullable=False,
        comment="SIMULATED, RAZORPAY, STRIPE"
    )
    
    provider_transaction_id: Mapped[Optional[str]] = mapped_column(
        String(100),
        nullable=True,
        comment="External provider transaction ID"
    )
    
    idempotency_key: Mapped[str] = mapped_column(
        String(100),
        unique=True,
        nullable=False,
        index=True,
        comment="Client-provided idempotency key for deduplication"
    )
    
    payment_metadata: Mapped[dict] = mapped_column(
        "metadata",
        JSON,
        default={},
        nullable=False,
        comment="Additional payment metadata"
    )
    
    created_at: Mapped[CreatedUtc]
    
    completed_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        comment="When payment reached COMPLETED status"
    )
    
    # Relationships
    call_record: Mapped[Optional["CallRecord"]] = relationship(
        "CallRecord",
        back_populates="payment_transactions",
        lazy="selectin"
    )
    
    webhook_events: Mapped[list["PaymentWebhookEvent"]] = relationship(
        "PaymentWebhookEvent",
        back_populates="transaction",
        lazy="selectin"
    )
    
    ledger_entries: Mapped[list["RevenueLedgerEntry"]] = relationship(
        "RevenueLedgerEntry",
        back_populates="transaction",
        lazy="selectin"
    )
    
    __table_args__ = (
        Index("ix_payment_tenant_status", "tenant_id", "status"),
        Index("ix_payment_tenant_created", "tenant_id", "created_at"),
        Index("ix_payment_call_record", "call_record_id"),
    )


class PaymentWebhookEvent(Base):
    """Simulated webhook event from payment provider.
    
    Used to simulate and test webhook handling without external dependencies.
    """
    __tablename__ = "payment_webhook_events"
    
    id: Mapped[UUIDPk]
    
    transaction_id: Mapped[str] = mapped_column(
        ForeignKey("payment_transactions.id"),
        nullable=False
    )
    
    event_type: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
        comment="payment.captured, payment.failed, refund.processed"
    )
    
    payload: Mapped[dict] = mapped_column(
        JSON,
        nullable=False,
        comment="Full webhook payload"
    )
    
    signature_verified: Mapped[bool] = mapped_column(
        default=False,
        nullable=False,
        comment="Whether HMAC signature was verified"
    )
    
    processed_at: Mapped[CreatedUtc]
    
    # Relationship
    transaction: Mapped["PaymentTransaction"] = relationship(
        "PaymentTransaction",
        back_populates="webhook_events",
        lazy="selectin"
    )
    
    __table_args__ = (
        Index("ix_webhook_transaction", "transaction_id"),
        Index("ix_webhook_event_type", "event_type"),
        Index("ix_webhook_processed", "processed_at"),
    )


class RevenueLedgerEntry(Base):
    """Immutable append-only revenue ledger entry.
    
    No UPDATE/DELETE allowed - only INSERT.
    Running balance maintained for audit trail.
    """
    __tablename__ = "revenue_ledger_entries"
    
    id: Mapped[UUIDPk]
    
    tenant_id: Mapped[str] = mapped_column(
        ForeignKey("client_companies.id"),
        nullable=False,
        comment="Tenant that owns this ledger entry"
    )
    
    transaction_id: Mapped[Optional[str]] = mapped_column(
        ForeignKey("payment_transactions.id"),
        nullable=True,
        comment="Source payment transaction"
    )
    
    entry_type: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        comment="REVENUE, REFUND, ADJUSTMENT, COMMISSION"
    )
    
    amount_cents: Mapped[int] = mapped_column(
        nullable=False,
        comment="Signed amount: positive for revenue, negative for refund/adjustment"
    )
    
    running_balance_cents: Mapped[int] = mapped_column(
        nullable=False,
        comment="Running balance after this entry"
    )
    
    description: Mapped[str] = mapped_column(
        String(500),
        nullable=False,
        comment="Human-readable description"
    )
    
    correlation_id: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
        index=True,
        comment="Correlation ID for end-to-end traceability"
    )
    
    created_at: Mapped[CreatedUtc]
    
    # Relationship
    transaction: Mapped[Optional["PaymentTransaction"]] = relationship(
        "PaymentTransaction",
        back_populates="ledger_entries",
        lazy="selectin"
    )
    
    __table_args__ = (
        Index("ix_ledger_tenant_correlation", "tenant_id", "correlation_id"),
        Index("ix_ledger_tenant_created", "tenant_id", "created_at"),
        Index("ix_ledger_transaction", "transaction_id"),
        # Enforce immutability at application level (no UPDATE/DELETE)
    )


class RevenueLedgerSnapshot(Base):
    """Periodic snapshot of revenue ledger for fast queries."""
    __tablename__ = "revenue_ledger_snapshots"
    
    id: Mapped[UUIDPk]
    
    tenant_id: Mapped[str] = mapped_column(
        ForeignKey("client_companies.id"),
        nullable=False
    )
    
    as_of_date: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        comment="Date this snapshot represents"
    )
    
    total_revenue_cents: Mapped[int] = mapped_column(
        default=0,
        nullable=False
    )
    
    total_refunds_cents: Mapped[int] = mapped_column(
        default=0,
        nullable=False
    )
    
    net_revenue_cents: Mapped[int] = mapped_column(
        default=0,
        nullable=False
    )
    
    entry_count: Mapped[int] = mapped_column(
        default=0,
        nullable=False
    )
    
    created_at: Mapped[CreatedUtc]
    
    __table_args__ = (
        UniqueConstraint("tenant_id", "as_of_date", name="uq_snapshot_tenant_date"),
        Index("ix_snapshot_tenant_date", "tenant_id", "as_of_date"),
    )