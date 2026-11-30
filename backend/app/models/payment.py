"""Payment models for P-01 Payment Verification, P-02 Revenue Ledger, P-03 Subscription & Invoice Management, P-04 Commission Calculation."""

import uuid
from datetime import datetime, timezone, date
from typing import Annotated, Optional, List
from sqlalchemy import DateTime, ForeignKey, Index, String, func, UniqueConstraint, JSON, Date
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship

from app.models.base import Base, UUIDPk, CreatedUtc, UpdatedUtc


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
    
    refund_requests: Mapped[list["RefundRequest"]] = relationship(
        "RefundRequest",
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
    
    refund_requests: Mapped[list["RefundRequest"]] = relationship(
        "RefundRequest",
        back_populates="invoice",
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
    
    refund_requests: Mapped[list["RefundRequest"]] = relationship(
        "RefundRequest",
        back_populates="commission_calculation",
        lazy="selectin"
    )
    
    __table_args__ = (
        Index("ix_commission_calc_tenant_status", "tenant_id", "status"),
        Index("ix_commission_calc_rule", "rule_id"),
        Index("ix_commission_calc_payment", "payment_transaction_id"),
        Index("ix_commission_calc_call", "call_record_id"),
        Index("ix_commission_calc_calculated", "calculated_at"),
    )


# =============================================================================
# P-05: Refund & Reconciliation Engine Models
# =============================================================================

class RefundRequest(Base):
    """Refund request with full lifecycle tracking."""
    __tablename__ = "refund_requests"
    
    id: Mapped[UUIDPk]
    
    tenant_id: Mapped[str] = mapped_column(
        ForeignKey("client_companies.id"),
        nullable=False,
        comment="Tenant that owns this refund request"
    )
    
    payment_transaction_id: Mapped[str] = mapped_column(
        ForeignKey("payment_transactions.id"),
        nullable=False,
        comment="Original payment transaction to refund"
    )
    
    invoice_id: Mapped[Optional[str]] = mapped_column(
        ForeignKey("invoices.id"),
        nullable=True,
        comment="Associated invoice if applicable"
    )
    
    commission_calculation_id: Mapped[Optional[str]] = mapped_column(
        ForeignKey("commission_calculations.id"),
        nullable=True,
        comment="Associated commission calculation for reversal"
    )
    
    amount_cents: Mapped[int] = mapped_column(
        nullable=False,
        comment="Refund amount in currency minor units (positive)"
    )
    
    currency: Mapped[str] = mapped_column(
        String(3),
        default="INR",
        nullable=False,
        comment="ISO 4217 currency code"
    )
    
    status: Mapped[str] = mapped_column(
        String(20),
        default="REQUESTED",
        nullable=False,
        comment="REQUESTED, UNDER_REVIEW, APPROVED, PROCESSING, COMPLETED, REJECTED, FAILED"
    )
    
    refund_type: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        comment="FULL, PARTIAL"
    )
    
    reason: Mapped[str] = mapped_column(
        String(500),
        nullable=False,
        comment="Reason for refund request"
    )
    
    idempotency_key: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
        unique=True,
        comment="Idempotency key to prevent duplicate refunds"
    )
    
    requested_by: Mapped[str] = mapped_column(
        ForeignKey("reviewer_accounts.id"),
        nullable=False,
        comment="Reviewer who requested the refund"
    )
    
    reviewed_by: Mapped[Optional[str]] = mapped_column(
        ForeignKey("reviewer_accounts.id"),
        nullable=True,
        comment="Reviewer who reviewed the refund"
    )
    
    approved_by: Mapped[Optional[str]] = mapped_column(
        ForeignKey("reviewer_accounts.id"),
        nullable=True,
        comment="Reviewer who approved the refund"
    )
    
    processed_by: Mapped[Optional[str]] = mapped_column(
        ForeignKey("reviewer_accounts.id"),
        nullable=True,
        comment="Reviewer who processed the refund"
    )
    
    requested_at: Mapped[CreatedUtc]
    
    reviewed_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        comment="When refund was reviewed"
    )
    
    approved_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        comment="When refund was approved"
    )
    
    processed_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        comment="When refund was processed (simulated)"
    )
    
    completed_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        comment="When refund was completed"
    )
    
    rejected_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        comment="When refund was rejected"
    )
    
    rejection_reason: Mapped[Optional[str]] = mapped_column(
        String(500),
        nullable=True,
        comment="Reason for rejection"
    )
    
    simulated_refund_transaction_id: Mapped[Optional[str]] = mapped_column(
        String(100),
        nullable=True,
        comment="Simulated refund transaction ID"
    )
    
    payment_metadata: Mapped[dict] = mapped_column(
        "metadata",
        JSON,
        default={},
        nullable=False,
        comment="Additional refund metadata"
    )
    
    # Relationships
    payment_transaction: Mapped["PaymentTransaction"] = relationship(
        "PaymentTransaction",
        back_populates="refund_requests",
        lazy="selectin"
    )
    
    invoice: Mapped[Optional["Invoice"]] = relationship(
        "Invoice",
        back_populates="refund_requests",
        lazy="selectin"
    )
    
    commission_calculation: Mapped[Optional["CommissionCalculation"]] = relationship(
        "CommissionCalculation",
        back_populates="refund_requests",
        lazy="selectin"
    )
    
    audit_logs: Mapped[list["RefundAuditLog"]] = relationship(
        "RefundAuditLog",
        back_populates="refund_request",
        lazy="selectin"
    )
    
    __table_args__ = (
        Index("ix_refund_tenant_status", "tenant_id", "status"),
        Index("ix_refund_payment", "payment_transaction_id"),
        Index("ix_refund_invoice", "invoice_id"),
        Index("ix_refund_commission", "commission_calculation_id"),
        Index("ix_refund_idempotency", "idempotency_key"),
        Index("ix_refund_requested_at", "requested_at"),
    )


class RefundAuditLog(Base):
    """Audit log for refund request lifecycle events."""
    __tablename__ = "refund_audit_logs"
    
    id: Mapped[UUIDPk]
    
    tenant_id: Mapped[str] = mapped_column(
        ForeignKey("client_companies.id"),
        nullable=False,
        comment="Tenant that owns this audit log"
    )
    
    refund_request_id: Mapped[str] = mapped_column(
        ForeignKey("refund_requests.id"),
        nullable=False,
        comment="Associated refund request"
    )
    
    event_type: Mapped[str] = mapped_column(
        String(30),
        nullable=False,
        comment="REQUESTED, UNDER_REVIEW, APPROVED, PROCESSING, COMPLETED, REJECTED, FAILED, REVIEWED, UPDATED"
    )
    
    from_status: Mapped[Optional[str]] = mapped_column(
        String(20),
        nullable=True,
        comment="Previous status"
    )
    
    to_status: Mapped[Optional[str]] = mapped_column(
        String(20),
        nullable=True,
        comment="New status"
    )
    
    actor_id: Mapped[str] = mapped_column(
        ForeignKey("reviewer_accounts.id"),
        nullable=False,
        comment="Actor who triggered the event"
    )
    
    actor_role: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        comment="Role of actor: REQUESTER, REVIEWER, APPROVER, PROCESSOR"
    )
    
    details: Mapped[dict] = mapped_column(
        JSON,
        default={},
        nullable=False,
        comment="Event details"
    )
    
    created_at: Mapped[CreatedUtc]
    
    # Relationships
    refund_request: Mapped["RefundRequest"] = relationship(
        "RefundRequest",
        back_populates="audit_logs",
        lazy="selectin"
    )
    
    __table_args__ = (
        Index("ix_refund_audit_refund", "refund_request_id"),
        Index("ix_refund_audit_tenant", "tenant_id"),
        Index("ix_refund_audit_created", "created_at"),
    )


class ReconciliationException(Base):
    """Reconciliation exceptions for payment-to-ledger matching."""
    __tablename__ = "reconciliation_exceptions"
    
    id: Mapped[UUIDPk]
    
    tenant_id: Mapped[str] = mapped_column(
        ForeignKey("client_companies.id"),
        nullable=False,
        comment="Tenant that owns this exception"
    )
    
    payment_transaction_id: Mapped[Optional[str]] = mapped_column(
        ForeignKey("payment_transactions.id"),
        nullable=True,
        comment="Associated payment transaction"
    )
    
    ledger_entry_id: Mapped[Optional[str]] = mapped_column(
        ForeignKey("revenue_ledger_entries.id"),
        nullable=True,
        comment="Associated ledger entry"
    )
    
    exception_type: Mapped[str] = mapped_column(
        String(30),
        nullable=False,
        comment="MISSING_LEDGER_ENTRY, MISSING_PAYMENT, AMOUNT_MISMATCH, CURRENCY_MISMATCH, DUPLICATE_PAYMENT, OVER_REFUNDED, UNMATCHED_REFUND"
    )
    
    severity: Mapped[str] = mapped_column(
        String(20),
        default="WARNING",
        nullable=False,
        comment="INFO, WARNING, ERROR, CRITICAL"
    )
    
    description: Mapped[str] = mapped_column(
        String(500),
        nullable=False,
        comment="Human-readable description of the exception"
    )
    
    expected_amount_cents: Mapped[Optional[int]] = mapped_column(
        nullable=True,
        comment="Expected amount from payment"
    )
    
    actual_amount_cents: Mapped[Optional[int]] = mapped_column(
        nullable=True,
        comment="Actual amount in ledger"
    )
    
    status: Mapped[str] = mapped_column(
        String(20),
        default="OPEN",
        nullable=False,
        comment="OPEN, INVESTIGATING, RESOLVED, FALSE_POSITIVE"
    )
    
    resolved_by: Mapped[Optional[str]] = mapped_column(
        ForeignKey("reviewer_accounts.id"),
        nullable=True,
        comment="Reviewer who resolved the exception"
    )
    
    resolved_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        comment="When exception was resolved"
    )
    
    resolution_notes: Mapped[Optional[str]] = mapped_column(
        String(500),
        nullable=True,
        comment="Resolution notes"
    )
    
    created_at: Mapped[CreatedUtc]
    
    payment_metadata: Mapped[dict] = mapped_column(
        "metadata",
        JSON,
        default={},
        nullable=False,
        comment="Additional exception metadata"
    )
    
    __table_args__ = (
        Index("ix_recon_exc_tenant_status", "tenant_id", "status"),
        Index("ix_recon_exc_payment", "payment_transaction_id"),
        Index("ix_recon_exc_ledger", "ledger_entry_id"),
        Index("ix_recon_exc_type", "exception_type"),
        Index("ix_recon_exc_created", "created_at"),
    )


# =============================================================================
# P-06: Revenue Analytics Intelligence Models
# =============================================================================

class RevenueAnalytics(Base):
    """Pre-computed revenue analytics snapshot for fast dashboard queries.
    
    Computed from source records (payments, ledger, invoices, commissions)
    on a scheduled basis or on-demand.
    """
    __tablename__ = "revenue_analytics"
    
    id: Mapped[UUIDPk]
    
    tenant_id: Mapped[str] = mapped_column(
        ForeignKey("client_companies.id"),
        nullable=False,
        comment="Tenant that owns this analytics snapshot"
    )
    
    period_start: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        comment="Analytics period start (inclusive)"
    )
    
    period_end: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        comment="Analytics period end (inclusive)"
    )
    
    granularity: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        comment="DAILY, WEEKLY, MONTHLY, QUARTERLY, YEARLY"
    )
    
    # Core financial metrics (all in cents)
    gross_collections_cents: Mapped[int] = mapped_column(
        default=0,
        nullable=False,
        comment="Total payments received"
    )
    
    refunds_cents: Mapped[int] = mapped_column(
        default=0,
        nullable=False,
        comment="Total refunds processed"
    )
    
    net_collections_cents: Mapped[int] = mapped_column(
        default=0,
        nullable=False,
        comment="Gross collections - refunds"
    )
    
    outstanding_invoices_cents: Mapped[int] = mapped_column(
        default=0,
        nullable=False,
        comment="Unpaid invoice amounts"
    )
    
    commission_liability_cents: Mapped[int] = mapped_column(
        default=0,
        nullable=False,
        comment="Commissions owed but not yet paid"
    )
    
    commission_paid_cents: Mapped[int] = mapped_column(
        default=0,
        nullable=False,
        comment="Commissions paid out in period"
    )
    
    # Revenue attribution (JSON for flexibility)
    revenue_by_source: Mapped[dict] = mapped_column(
        JSON,
        default={},
        nullable=False,
        comment="Revenue broken down by source: {'organic': 10000, 'paid': 5000, ...}"
    )
    
    revenue_by_channel: Mapped[dict] = mapped_column(
        JSON,
        default={},
        nullable=False,
        comment="Revenue by channel: {'inbound': 8000, 'outbound': 7000, ...}"
    )
    
    revenue_by_campaign: Mapped[dict] = mapped_column(
        JSON,
        default={},
        nullable=False,
        comment="Revenue by campaign ID"
    )
    
    revenue_by_product: Mapped[dict] = mapped_column(
        JSON,
        default={},
        nullable=False,
        comment="Revenue by product/service"
    )
    
    # Recurring revenue metrics
    mrr_cents: Mapped[int] = mapped_column(
        default=0,
        nullable=False,
        comment="Monthly Recurring Revenue"
    )
    
    arr_cents: Mapped[int] = mapped_column(
        default=0,
        nullable=False,
        comment="Annual Recurring Revenue"
    )
    
    new_mrr_cents: Mapped[int] = mapped_column(
        default=0,
        nullable=False,
        comment="New MRR added in period"
    )
    
    expansion_mrr_cents: Mapped[int] = mapped_column(
        default=0,
        nullable=False,
        comment="Expansion MRR from upgrades"
    )
    
    contraction_mrr_cents: Mapped[int] = mapped_column(
        default=0,
        nullable=False,
        comment="Contraction MRR from downgrades"
    )
    
    churned_mrr_cents: Mapped[int] = mapped_column(
        default=0,
        nullable=False,
        comment="Churned MRR from cancellations"
    )
    
    net_new_mrr_cents: Mapped[int] = mapped_column(
        default=0,
        nullable=False,
        comment="Net new MRR (new + expansion - contraction - churn)"
    )
    
    # Conversion metrics
    leads_count: Mapped[int] = mapped_column(
        default=0,
        nullable=False,
        comment="Total leads in period"
    )
    
    qualified_leads_count: Mapped[int] = mapped_column(
        default=0,
        nullable=False,
        comment="Marketing qualified leads"
    )
    
    opportunities_count: Mapped[int] = mapped_column(
        default=0,
        nullable=False,
        comment="Sales opportunities created"
    )
    
    closed_won_count: Mapped[int] = mapped_column(
        default=0,
        nullable=False,
        comment="Deals closed won"
    )
    
    closed_lost_count: Mapped[int] = mapped_column(
        default=0,
        nullable=False,
        comment="Deals closed lost"
    )
    
    lead_to_opportunity_rate: Mapped[float] = mapped_column(
        default=0.0,
        nullable=False,
        comment="Lead to opportunity conversion rate"
    )
    
    opportunity_to_win_rate: Mapped[float] = mapped_column(
        default=0.0,
        nullable=False,
        comment="Opportunity to win conversion rate"
    )
    
    overall_conversion_rate: Mapped[float] = mapped_column(
        default=0.0,
        nullable=False,
        comment="Overall lead to win conversion rate"
    )
    
    avg_deal_size_cents: Mapped[int] = mapped_column(
        default=0,
        nullable=False,
        comment="Average deal size"
    )
    
    avg_sales_cycle_days: Mapped[float] = mapped_column(
        default=0.0,
        nullable=False,
        comment="Average sales cycle in days"
    )
    
    # Metadata
    computed_at: Mapped[CreatedUtc]
    
    computation_metadata: Mapped[dict] = mapped_column(
        JSON,
        default={},
        nullable=False,
        comment="Computation details: source record counts, computation time, etc."
    )
    
    __table_args__ = (
        Index("ix_rev_analytics_tenant_period", "tenant_id", "period_start", "period_end"),
        Index("ix_rev_analytics_tenant_granularity", "tenant_id", "granularity"),
        Index("ix_rev_analytics_computed", "computed_at"),
        UniqueConstraint("tenant_id", "period_start", "period_end", "granularity", name="uq_analytics_tenant_period_granularity"),
    )


class RevenueAttribution(Base):
    """Granular revenue attribution records for drill-down analysis."""
    __tablename__ = "revenue_attribution"
    
    id: Mapped[UUIDPk]
    
    tenant_id: Mapped[str] = mapped_column(
        ForeignKey("client_companies.id"),
        nullable=False,
    )
    
    payment_transaction_id: Mapped[str] = mapped_column(
        ForeignKey("payment_transactions.id"),
        nullable=False,
    )
    
    attribution_source: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
        comment="ORGANIC, PAID_SEARCH, PAID_SOCIAL, EMAIL, REFERRAL, DIRECT, OUTBOUND, EVENT"
    )
    
    attribution_channel: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
        comment="INBOUND, OUTBOUND, PARTNER, EVENT, WEBINAR, CONTENT"
    )
    
    campaign_id: Mapped[Optional[str]] = mapped_column(
        String(36),
        nullable=True,
        comment="Associated campaign ID"
    )
    
    product_service_id: Mapped[Optional[str]] = mapped_column(
        String(36),
        nullable=True,
        comment="Product/service identifier"
    )
    
    amount_cents: Mapped[int] = mapped_column(
        nullable=False,
        comment="Attributed revenue amount"
    )
    
    currency: Mapped[str] = mapped_column(
        String(3),
        default="INR",
        nullable=False,
    )
    
    attribution_date: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        comment="Date of attribution (payment date)"
    )
    
    touchpoints: Mapped[dict] = mapped_column(
        JSON,
        default={},
        nullable=False,
        comment="Touchpoint journey: {'first_touch': 'email', 'last_touch': 'call', ...}"
    )
    
    computed_at: Mapped[CreatedUtc]
    
    __table_args__ = (
        Index("ix_rev_attr_tenant_date", "tenant_id", "attribution_date"),
        Index("ix_rev_attr_tenant_source", "tenant_id", "attribution_source"),
        Index("ix_rev_attr_tenant_channel", "tenant_id", "attribution_channel"),
        Index("ix_rev_attr_campaign", "campaign_id"),
        Index("ix_rev_attr_payment", "payment_transaction_id"),
    )


class RecurringRevenueMetrics(Base):
    """Recurring revenue metrics computed per subscription period."""
    __tablename__ = "recurring_revenue_metrics"
    
    id: Mapped[UUIDPk]
    
    tenant_id: Mapped[str] = mapped_column(
        ForeignKey("client_companies.id"),
        nullable=False,
    )
    
    subscription_id: Mapped[str] = mapped_column(
        ForeignKey("customer_subscriptions.id"),
        nullable=False,
    )
    
    period_start: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
    )
    
    period_end: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
    )
    
    mrr_cents: Mapped[int] = mapped_column(
        default=0,
        nullable=False,
        comment="Monthly recurring revenue for this subscription"
    )
    
    arr_cents: Mapped[int] = mapped_column(
        default=0,
        nullable=False,
        comment="Annual recurring revenue"
    )
    
    status: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        comment="ACTIVE, PAUSED, CANCELLED, CHURNED, EXPANDED, CONTRACTED"
    )
    
    previous_mrr_cents: Mapped[int] = mapped_column(
        default=0,
        nullable=False,
        comment="MRR from previous period for comparison"
    )
    
    change_type: Mapped[Optional[str]] = mapped_column(
        String(20),
        nullable=True,
        comment="NEW, EXPANSION, CONTRACTION, CHURN, REACTIVATION, NO_CHANGE"
    )
    
    change_amount_cents: Mapped[int] = mapped_column(
        default=0,
        nullable=False,
        comment="MRR change amount (positive or negative)"
    )
    
    computed_at: Mapped[CreatedUtc]
    
    __table_args__ = (
        Index("ix_recur_rev_tenant_period", "tenant_id", "period_start", "period_end"),
        Index("ix_recur_rev_subscription", "subscription_id"),
        Index("ix_recur_rev_status", "status"),
        Index("ix_recur_rev_change_type", "change_type"),
    )


class ConversionMetrics(Base):
    """Conversion funnel metrics computed from CRM data."""
    __tablename__ = "conversion_metrics"
    
    id: Mapped[UUIDPk]
    
    tenant_id: Mapped[str] = mapped_column(
        ForeignKey("client_companies.id"),
        nullable=False,
    )
    
    period_start: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
    )
    
    period_end: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
    )
    
    granularity: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        comment="DAILY, WEEKLY, MONTHLY, QUARTERLY"
    )
    
    # Funnel stages
    visitors_count: Mapped[int] = mapped_column(default=0, nullable=False)
    leads_count: Mapped[int] = mapped_column(default=0, nullable=False)
    mql_count: Mapped[int] = mapped_column(default=0, nullable=False)
    sql_count: Mapped[int] = mapped_column(default=0, nullable=False)
    opportunities_count: Mapped[int] = mapped_column(default=0, nullable=False)
    proposals_sent_count: Mapped[int] = mapped_column(default=0, nullable=False)
    closed_won_count: Mapped[int] = mapped_column(default=0, nullable=False)
    closed_lost_count: Mapped[int] = mapped_column(default=0, nullable=False)
    
    # Conversion rates (0.0 to 1.0)
    visitor_to_lead_rate: Mapped[float] = mapped_column(default=0.0, nullable=False)
    lead_to_mql_rate: Mapped[float] = mapped_column(default=0.0, nullable=False)
    mql_to_sql_rate: Mapped[float] = mapped_column(default=0.0, nullable=False)
    sql_to_opportunity_rate: Mapped[float] = mapped_column(default=0.0, nullable=False)
    opportunity_to_proposal_rate: Mapped[float] = mapped_column(default=0.0, nullable=False)
    proposal_to_win_rate: Mapped[float] = mapped_column(default=0.0, nullable=False)
    overall_conversion_rate: Mapped[float] = mapped_column(default=0.0, nullable=False)
    
    # Velocity metrics
    avg_time_lead_to_mql_days: Mapped[float] = mapped_column(default=0.0, nullable=False)
    avg_time_mql_to_sql_days: Mapped[float] = mapped_column(default=0.0, nullable=False)
    avg_time_sql_to_opportunity_days: Mapped[float] = mapped_column(default=0.0, nullable=False)
    avg_time_opportunity_to_close_days: Mapped[float] = mapped_column(default=0.0, nullable=False)
    avg_sales_cycle_days: Mapped[float] = mapped_column(default=0.0, nullable=False)
    
    # Segmented by source
    conversion_by_source: Mapped[dict] = mapped_column(
        JSON,
        default={},
        nullable=False,
        comment="Conversion rates by lead source"
    )
    
    conversion_by_campaign: Mapped[dict] = mapped_column(
        JSON,
        default={},
        nullable=False,
        comment="Conversion rates by campaign"
    )
    
    computed_at: Mapped[CreatedUtc]
    
    __table_args__ = (
        Index("ix_conv_metrics_tenant_period", "tenant_id", "period_start", "period_end"),
        Index("ix_conv_metrics_tenant_granularity", "tenant_id", "granularity"),
    )


class DashboardConfig(Base):
    """User dashboard configuration for personalized analytics views."""
    __tablename__ = "dashboard_configs"
    
    id: Mapped[UUIDPk]
    
    tenant_id: Mapped[str] = mapped_column(
        ForeignKey("client_companies.id"),
        nullable=False,
    )
    
    user_id: Mapped[str] = mapped_column(
        ForeignKey("reviewer_accounts.id"),
        nullable=False,
    )
    
    config_name: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
        default="default",
    )
    
    # Widget layout and visibility
    widgets: Mapped[dict] = mapped_column(
        JSON,
        default={
            "financial_summary": {"enabled": True, "position": 1, "size": "large"},
            "revenue_trend": {"enabled": True, "position": 2, "size": "large"},
            "revenue_by_source": {"enabled": True, "position": 3, "size": "medium"},
            "recurring_revenue": {"enabled": True, "position": 4, "size": "medium"},
            "conversion_funnel": {"enabled": True, "position": 5, "size": "large"},
            "commission_summary": {"enabled": True, "position": 6, "size": "medium"},
            "outstanding_invoices": {"enabled": True, "position": 7, "size": "medium"},
            "top_campaigns": {"enabled": True, "position": 8, "size": "small"},
        },
        nullable=False,
    )
    
    # Date range preferences
    default_period: Mapped[str] = mapped_column(
        String(20),
        default="THIS_MONTH",
        nullable=False,
        comment="THIS_MONTH, LAST_MONTH, THIS_QUARTER, LAST_QUARTER, THIS_YEAR, CUSTOM"
    )
    
    custom_period_start: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    
    custom_period_end: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    
    # Chart preferences
    chart_type: Mapped[str] = mapped_column(
        String(20),
        default="LINE",
        nullable=False,
        comment="LINE, BAR, AREA, COMBO"
    )
    
    currency: Mapped[str] = mapped_column(
        String(3),
        default="INR",
        nullable=False,
    )
    
    is_default: Mapped[bool] = mapped_column(
        default=False,
        nullable=False,
    )
    
    created_at: Mapped[CreatedUtc]
    updated_at: Mapped[UpdatedUtc]
    
    __table_args__ = (
        Index("ix_dashboard_config_tenant_user", "tenant_id", "user_id"),
        UniqueConstraint("tenant_id", "user_id", "config_name", name="uq_dashboard_config_tenant_user_name"),
    )