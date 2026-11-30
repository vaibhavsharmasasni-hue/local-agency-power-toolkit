"""Pydantic schemas for Payment, Subscription, Invoice, and Commission APIs."""

from datetime import datetime
from typing import Optional, List
from pydantic import BaseModel, Field, ConfigDict


# =============================================================================
# P-01: Payment Verification Schemas
# =============================================================================

class PaymentVerifyRequest(BaseModel):
    """Request to verify payment for a completed call."""
    call_record_id: str = Field(..., description="Call record ID (must be COMPLETED)")
    amount_cents: int = Field(..., gt=0, description="Amount in INR paise")
    currency: str = Field(default="INR", pattern="^[A-Z]{3}$")
    idempotency_key: str = Field(..., min_length=1, max_length=100)
    metadata: Optional[dict] = None


class PaymentResponse(BaseModel):
    id: str
    tenant_id: str
    call_record_id: Optional[str]
    amount_cents: int
    currency: str
    status: str
    provider: str
    provider_transaction_id: Optional[str]
    idempotency_key: str
    metadata: dict
    created_at: str
    completed_at: Optional[str] = None


class PaymentListResponse(BaseModel):
    payments: List[PaymentResponse]
    total: int
    limit: int
    offset: int


class WebhookRequest(BaseModel):
    """Simulated webhook payload from payment provider."""
    event_type: str
    transaction_id: str
    amount_cents: int
    currency: str
    status: str
    provider_transaction_id: Optional[str] = None
    metadata: Optional[dict] = None


# =============================================================================
# P-02: Revenue Ledger Schemas
# =============================================================================

class LedgerEntryCreate(BaseModel):
    entry_type: str = Field(..., pattern="^(REVENUE|REFUND|ADJUSTMENT|COMMISSION)$")
    amount_cents: int = Field(..., description="Signed amount: positive for revenue, negative for refund")
    description: str = Field(..., min_length=1, max_length=500)
    correlation_id: str = Field(..., min_length=1, max_length=100)
    transaction_id: Optional[str] = None


class LedgerEntryResponse(BaseModel):
    id: str
    tenant_id: str
    transaction_id: Optional[str]
    entry_type: str
    amount_cents: int
    running_balance_cents: int
    description: str
    correlation_id: str
    created_at: str


class LedgerListResponse(BaseModel):
    entries: List[LedgerEntryResponse]
    total: int
    limit: int
    offset: int


class LedgerSummaryResponse(BaseModel):
    tenant_id: str
    current_balance_cents: int
    total_revenue_cents: int
    total_refunds_cents: int
    net_revenue_cents: int
    entry_count: int
    period_start: Optional[str] = None
    period_end: Optional[str] = None


class SnapshotResponse(BaseModel):
    id: str
    tenant_id: str
    as_of_date: str
    total_revenue_cents: int
    total_refunds_cents: int
    net_revenue_cents: int
    entry_count: int
    created_at: str


# =============================================================================
# P-03: Subscription & Invoice Management Schemas
# =============================================================================

class SubscriptionPlanBase(BaseModel):
    name: str = Field(..., min_length=1, max_length=100)
    description: str = Field(default="", max_length=500)
    amount_cents: int = Field(..., gt=0)
    currency: str = Field(default="INR", pattern="^[A-Z]{3}$")
    billing_cycle: str = Field(..., pattern="^(MONTHLY|QUARTERLY|ANNUAL)$")
    features: List[str] = Field(default=[])
    is_active: bool = True


class SubscriptionPlanCreate(SubscriptionPlanBase):
    pass


class SubscriptionPlanRead(SubscriptionPlanBase):
    model_config = ConfigDict(from_attributes=True)
    
    id: str
    tenant_id: str
    created_at: datetime


class SubscriptionPlanListResponse(BaseModel):
    plans: List[SubscriptionPlanRead]
    total: int
    limit: int
    offset: int


class CustomerSubscriptionBase(BaseModel):
    plan_id: str
    status: str = Field(default="ACTIVE", pattern="^(ACTIVE|PAUSED|CANCELLED|PAST_DUE)$")
    current_period_start: datetime
    current_period_end: datetime
    cancel_at_period_end: bool = False
    metadata: Optional[dict] = None


class CustomerSubscriptionCreate(BaseModel):
    plan_id: str
    payment_metadata: Optional[dict] = None


class CustomerSubscriptionRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    
    id: str
    tenant_id: str
    plan_id: str
    status: str
    current_period_start: datetime
    current_period_end: datetime
    cancel_at_period_end: bool
    payment_metadata: dict
    created_at: datetime
    updated_at: datetime


class CustomerSubscriptionUpdate(BaseModel):
    plan_id: Optional[str] = None
    status: Optional[str] = Field(None, pattern="^(ACTIVE|PAUSED|CANCELLED|PAST_DUE)$")
    cancel_at_period_end: Optional[bool] = None
    payment_metadata: Optional[dict] = None


class CustomerSubscriptionListResponse(BaseModel):
    subscriptions: List[CustomerSubscriptionRead]
    total: int
    limit: int
    offset: int


class InvoiceCreate(BaseModel):
    subscription_id: str
    amount_cents: int = Field(..., gt=0)
    currency: str = Field(default="INR", pattern="^[A-Z]{3}$")
    period_start: datetime
    period_end: datetime
    due_date: datetime
    payment_metadata: Optional[dict] = None
    draft: bool = True


class InvoiceRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    
    id: str
    subscription_id: str
    payment_transaction_id: Optional[str]
    amount_cents: int
    currency: str
    status: str
    invoice_number: str
    period_start: datetime
    period_end: datetime
    due_date: datetime
    paid_at: Optional[datetime] = None
    pdf_url: Optional[str] = None
    payment_metadata: dict
    created_at: datetime


class InvoicePayRequest(BaseModel):
    payment_metadata: Optional[dict] = None


class InvoiceListResponse(BaseModel):
    invoices: List[InvoiceRead]
    total: int
    limit: int
    offset: int


# =============================================================================
# P-04: Commission Calculation Schemas
# =============================================================================

class CommissionRuleBase(BaseModel):
    name: str = Field(..., min_length=1, max_length=100)
    rule_type: str = Field(..., pattern="^(FLAT_RATE|TIERED|VOLUME_BASED|SPLIT)$")
    config: dict = Field(default={})
    is_active: bool = True
    effective_from: datetime
    effective_to: Optional[datetime] = None


class CommissionRuleCreate(CommissionRuleBase):
    pass


class CommissionRuleRead(CommissionRuleBase):
    model_config = ConfigDict(from_attributes=True)
    
    id: str
    tenant_id: str
    created_at: datetime
    updated_at: datetime


class CommissionRuleListResponse(BaseModel):
    rules: List[CommissionRuleRead]
    total: int
    limit: int
    offset: int


class CommissionCalculationRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    
    id: str
    tenant_id: str
    rule_id: str
    call_record_id: Optional[str]
    payment_transaction_id: str
    gross_amount_cents: int
    commission_amount_cents: int
    split_details: dict
    status: str
    calculated_at: datetime
    approved_at: Optional[datetime] = None
    paid_at: Optional[datetime] = None
    approved_by: Optional[str] = None


class CommissionCalculationListResponse(BaseModel):
    calculations: List[CommissionCalculationRead]
    total: int
    limit: int
    offset: int


class CommissionCalculateRequest(BaseModel):
    period_start: Optional[datetime] = None
    period_end: Optional[datetime] = None
    payment_ids: Optional[List[str]] = None


class CommissionApproveRequest(BaseModel):
    pass  # No additional fields needed


class CommissionPayoutScheduleResponse(BaseModel):
    payouts: List[CommissionCalculationRead]
    total: int
    total_amount_cents: int
    limit: int
    offset: int