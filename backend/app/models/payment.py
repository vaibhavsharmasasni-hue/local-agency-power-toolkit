"""Payment models for P-01 Payment Verification, P-02 Revenue Ledger, P-03 Subscription & Invoice Management, P-04 Commission Calculation."""

import uuid
from datetime import datetime, timezone, date
from typing import Annotated, Optional, List
from sqlalchemy import DateTime, ForeignKey, Index, String, func, UniqueConstraint, JSON, Date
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
    
    subscription_invoices: Mapped[list["Invoice"]] = relationship(
        "Invoice",
        back_populates="payment_transaction",
        lazy="selectin"
    )
    
    commission_calculations: Mapped[list["CommissionCalculation"]] = relationship(
        "CommissionCalculation",
        back_populates="payment_transaction",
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


# =============================================================================
# P-03: Subscription & Invoice Management Models
# =============================================================================

class SubscriptionPlan(Base):
    """Subscription plan definition with billing configuration."""
    __tablename__ = "subscription_plans"
    
    id: Mapped[UUIDPk]
    
    tenant_id: Mapped[str] = mapped_column(
        ForeignKey("client_companies.id"),
        nullable=False,
        comment="Tenant that owns this plan"
    )
    
    name: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
        comment="Plan display name"
    )
    
    description: Mapped[str] = mapped_column(
        String(500),
        nullable=False,
        default="",
        comment="Plan description"
    )
    
    amount_cents: Mapped[int] = mapped_column(
        nullable=False,
        comment="Amount per billing period in currency minor units"
    )
    
    currency: Mapped[str] = mapped_column(
        String(3),
        default="INR",
        nullable=False,
        comment="ISO 4217 currency code"
    )
    
    billing_cycle: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        comment="MONTHLY, QUARTERLY, ANNUAL"
    )
    
    features: Mapped[List[str]] = mapped_column(
        JSON,
        default=[],
        nullable=False,
        comment="List of feature identifiers included in plan"
    )
    
    is_active: Mapped[bool] = mapped_column(
        default=True,
        nullable=False,
        comment="Whether plan is available for new subscriptions"
    )
    
    created_at: Mapped[CreatedUtc]
    
    # Relationships
    subscriptions: Mapped[list["CustomerSubscription"]] = relationship(
        "CustomerSubscription",
        back_populates="plan",
        lazy="selectin"
    )
    
    __table_args__ = (
        Index("ix_subscription_plan_active", "is_active"),
        Index("ix_subscription_plan_tenant", "tenant_id"),
    )


class CustomerSubscription(Base):
    """Customer's active subscription to a plan."""
    __tablename__ = "customer_subscriptions"
    
    id: Mapped[UUIDPk]
    
    tenant_id: Mapped[str] = mapped_column(
        ForeignKey("client_companies.id"),
        nullable=False,
        comment="Tenant that owns this subscription"
    )
    
    plan_id: Mapped[str] = mapped_column(
        ForeignKey("subscription_plans.id"),
        nullable=False,
        comment="Subscription plan"
    )
    
    status: Mapped[str] = mapped_column(
        String(20),
        default="ACTIVE",
        nullable=False,
        comment="ACTIVE, PAUSED, CANCELLED, PAST_DUE"
    )
    
    current_period_start: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        comment="Start of current billing period"
    )
    
    current_period_end: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        comment="End of current billing period"
    )
    
    cancel_at_period_end: Mapped[bool] = mapped_column(
        default=False,
        nullable=False,
        comment="Whether subscription will cancel at period end"
    )
    
    payment_metadata: Mapped[dict] = mapped_column(
        "metadata",
        JSON,
        default={},
        nullable=False,
        comment="Additional subscription metadata"
    )
    
    created_at: Mapped[CreatedUtc]
    
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
        nullable=False,
        comment="Last update timestamp"
    )
    
    # Relationships
    plan: Mapped["SubscriptionPlan"] = relationship(
        "SubscriptionPlan",
        back_populates="subscriptions",
        lazy="selectin"
    )
    
    invoices: Mapped[list["Invoice"]] = relationship(
        "Invoice",
        back_populates="subscription",
        lazy="selectin"
    )
    
    __table_args__ = (
        Index("ix_subscription_tenant_status", "tenant_id", "status"),
        Index("ix_subscription_tenant_period", "tenant_id", "current_period_end"),
        Index("ix_subscription_plan", "plan_id"),
    )


class Invoice(Base):
    """Invoice generated for subscription billing periods."""
    __tablename__ = "invoices"
    
    id: Mapped[UUIDPk]
    
    subscription_id: Mapped[str] = mapped_column(
        ForeignKey("customer_subscriptions.id"),
        nullable=False,
        comment="Associated subscription"
    )
    
    payment_transaction_id: Mapped[Optional[str]] = mapped_column(
        ForeignKey("payment_transactions.id"),
        nullable=True,
        comment="Payment that settled this invoice"
    )
    
    tenant_id: Mapped[str] = mapped_column(
        ForeignKey("client_companies.id"),
        nullable=False,
        comment="Tenant that owns this invoice"
    )
    
    amount_cents: Mapped[int] = mapped_column(
        nullable=False,
        comment="Invoice amount in currency minor units"
    )
    
    currency: Mapped[str] = mapped_column(
        String(3),
        default="INR",
        nullable=False,
        comment="ISO 4217 currency code"
    )
    
    status: Mapped[str] = mapped_column(
        String(20),
        default="DRAFT",
        nullable=False,
        comment="DRAFT, OPEN, PAID, VOID, UNCOLLECTIBLE"
    )
    
    invoice_number: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
        comment="Human-readable invoice number"
    )
    
    period_start: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        comment="Billing period start"
    )
    
    period_end: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        comment="Billing period end"
    )
    
    due_date: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        comment="Payment due date"
    )
    
    paid_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        comment="When invoice was paid"
    )
    
    pdf_url: Mapped[Optional[str]] = mapped_column(
        String(500),
        nullable=True,
        comment="URL to generated PDF invoice"
    )
    
    payment_metadata: Mapped[dict] = mapped_column(
        "metadata",
        JSON,
        default={},
        nullable=False,
        comment="Additional invoice metadata"
    )
    
    created_at: Mapped[CreatedUtc]
    
    # Relationships
    subscription: Mapped["CustomerSubscription"] = relationship(
        "CustomerSubscription",
        back_populates="invoices",
        lazy="selectin"
    )
    
    payment_transaction: Mapped[Optional["PaymentTransaction"]] = relationship(
        "PaymentTransaction",
        back_populates="subscription_invoices",
        lazy="selectin"
    )
    
    __table_args__ = (
        UniqueConstraint("tenant_id", "invoice_number", name="uq_invoice_tenant_number"),
        Index("ix_invoice_subscription", "subscription_id"),
        Index("ix_invoice_tenant_status", "tenant_id", "status"),
        Index("ix_invoice_due_date", "due_date"),
        Index("ix_invoice_payment_transaction", "payment_transaction_id"),
    )


# =============================================================================
# P-04: Commission Calculation Models
# =============================================================================

class CommissionRule(Base):
    """Commission rule definition for calculating agent/partner commissions."""
    __tablename__ = "commission_rules"
    
    id: Mapped[UUIDPk]
    
    tenant_id: Mapped[str] = mapped_column(
        ForeignKey("client_companies.id"),
        nullable=False,
        comment="Tenant that owns this commission rule"
    )
    
    name: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
        comment="Rule display name"
    )
    
    rule_type: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        comment="FLAT_RATE, TIERED, VOLUME_BASED, SPLIT"
    )
    
    config: Mapped[dict] = mapped_column(
        JSON,
        default={},
        nullable=False,
        comment="Rule parameters: flat_rate_percent, tiers, volume_thresholds, split_ratios, etc."
    )
    
    is_active: Mapped[bool] = mapped_column(
        default=True,
        nullable=False,
        comment="Whether rule is currently in effect"
    )
    
    effective_from: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        comment="When rule becomes effective"
    )
    
    effective_to: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        comment="When rule expires (None = indefinite)"
    )
    
    created_at: Mapped[CreatedUtc]
    
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
        nullable=False
    )
    
    # Relationships
    calculations: Mapped[list["CommissionCalculation"]] = relationship(
        "CommissionCalculation",
        back_populates="rule",
        lazy="selectin"
    )
    
    __table_args__ = (
        Index("ix_commission_rule_tenant_active", "tenant_id", "is_active"),
        Index("ix_commission_rule_effective", "effective_from", "effective_to"),
    )


class CommissionCalculation(Base):
    """Individual commission calculation for a specific transaction."""
    __tablename__ = "commission_calculations"
    
    id: Mapped[UUIDPk]
    
    tenant_id: Mapped[str] = mapped_column(
        ForeignKey("client_companies.id"),
        nullable=False,
        comment="Tenant that owns this calculation"
    )
    
    rule_id: Mapped[str] = mapped_column(
        ForeignKey("commission_rules.id"),
        nullable=False,
        comment="Commission rule applied"
    )
    
    call_record_id: Mapped[Optional[str]] = mapped_column(
        ForeignKey("call_records.id"),
        nullable=True,
        comment="Associated call record"
    )
    
    payment_transaction_id: Mapped[str] = mapped_column(
        ForeignKey("payment_transactions.id"),
        nullable=False,
        comment="Payment transaction this commission is based on"
    )
    
    gross_amount_cents: Mapped[int] = mapped_column(
        nullable=False,
        comment="Gross transaction amount before commission"
    )
    
    commission_amount_cents: Mapped[int] = mapped_column(
        nullable=False,
        comment="Calculated commission amount"
    )
    
    split_details: Mapped[dict] = mapped_column(
        JSON,
        default={},
        nullable=False,
        comment="For split commissions: {agent_id: amount_cents, ...}"
    )
    
    status: Mapped[str] = mapped_column(
        String(20),
        default="PENDING",
        nullable=False,
        comment="PENDING, APPROVED, PAID, CLAWED_BACK"
    )
    
    calculated_at: Mapped[CreatedUtc]
    
    approved_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        comment="When commission was approved for payout"
    )
    
    paid_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        comment="When commission was paid out"
    )
    
    approved_by: Mapped[Optional[str]] = mapped_column(
        ForeignKey("reviewer_accounts.id"),
        nullable=True,
        comment="Reviewer who approved the commission"
    )
    
    payment_metadata: Mapped[dict] = mapped_column(
        "metadata",
        JSON,
        default={},
        nullable=False,
        comment="Additional commission metadata"
    )
    
    # Relationships
    rule: Mapped["CommissionRule"] = relationship(
        "CommissionRule",
        back_populates="calculations",
        lazy="selectin"
    )
    
    payment_transaction: Mapped["PaymentTransaction"] = relationship(
        "PaymentTransaction",
        back_populates="commission_calculations",
        lazy="selectin"
    )
    
    call_record: Mapped[Optional["CallRecord"]] = relationship(
        "CallRecord",
        lazy="selectin"
    )
    
    __table_args__ = (
        Index("ix_commission_calc_tenant_status", "tenant_id", "status"),
        Index("ix_commission_calc_rule", "rule_id"),
        Index("ix_commission_calc_payment", "payment_transaction_id"),
        Index("ix_commission_calc_call", "call_record_id"),
        Index("ix_commission_calc_calculated", "calculated_at"),
    )