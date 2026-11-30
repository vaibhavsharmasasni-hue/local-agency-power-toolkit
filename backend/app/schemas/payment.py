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


# =============================================================================
# P-05: Refund & Reconciliation Engine Schemas
# =============================================================================

class RefundRequestBase(BaseModel):
    payment_transaction_id: str
    invoice_id: Optional[str] = None
    commission_calculation_id: Optional[str] = None
    amount_cents: int = Field(..., gt=0)
    currency: str = Field(default="INR", pattern="^[A-Z]{3}$")
    refund_type: str = Field(..., pattern="^(FULL|PARTIAL)$")
    reason: str = Field(..., min_length=1, max_length=500)
    idempotency_key: str = Field(..., min_length=1, max_length=100)


class RefundRequestCreate(RefundRequestBase):
    pass


class RefundRequestRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    
    id: str
    tenant_id: str
    payment_transaction_id: str
    invoice_id: Optional[str]
    commission_calculation_id: Optional[str]
    amount_cents: int
    currency: str
    status: str
    refund_type: str
    reason: str
    idempotency_key: str
    requested_by: str
    reviewed_by: Optional[str] = None
    approved_by: Optional[str] = None
    processed_by: Optional[str] = None
    requested_at: datetime
    reviewed_at: Optional[datetime] = None
    approved_at: Optional[datetime] = None
    processed_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    rejected_at: Optional[datetime] = None
    rejection_reason: Optional[str] = None
    simulated_refund_transaction_id: Optional[str] = None
    payment_metadata: dict


class RefundRequestListResponse(BaseModel):
    refunds: List[RefundRequestRead]
    total: int
    limit: int
    offset: int


class RefundReviewRequest(BaseModel):
    status: str = Field(..., pattern="^(UNDER_REVIEW|APPROVED|REJECTED)$")
    rejection_reason: Optional[str] = Field(None, max_length=500)


class RefundApproveRequest(BaseModel):
    pass


class RefundProcessRequest(BaseModel):
    simulated_refund_transaction_id: str = Field(..., min_length=1, max_length=100)


class RefundRejectRequest(BaseModel):
    rejection_reason: str = Field(..., min_length=1, max_length=500)


class RefundAuditLogRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    
    id: str
    tenant_id: str
    refund_request_id: str
    event_type: str
    from_status: Optional[str] = None
    to_status: Optional[str] = None
    actor_id: str
    actor_role: str
    details: dict
    created_at: datetime


class RefundAuditLogListResponse(BaseModel):
    logs: List[RefundAuditLogRead]
    total: int
    limit: int
    offset: int


class ReconciliationExceptionBase(BaseModel):
    payment_transaction_id: Optional[str] = None
    ledger_entry_id: Optional[str] = None
    exception_type: str = Field(..., pattern="^(MISSING_LEDGER_ENTRY|MISSING_PAYMENT|AMOUNT_MISMATCH|CURRENCY_MISMATCH|DUPLICATE_PAYMENT|OVER_REFUNDED|UNMATCHED_REFUND)$")
    severity: str = Field(default="WARNING", pattern="^(INFO|WARNING|ERROR|CRITICAL)$")
    description: str = Field(..., min_length=1, max_length=500)
    expected_amount_cents: Optional[int] = None
    actual_amount_cents: Optional[int] = None


class ReconciliationExceptionRead(ReconciliationExceptionBase):
    model_config = ConfigDict(from_attributes=True)
    
    id: str
    tenant_id: str
    status: str
    resolved_by: Optional[str] = None
    resolved_at: Optional[datetime] = None
    resolution_notes: Optional[str] = None
    payment_metadata: dict
    created_at: datetime


class ReconciliationExceptionListResponse(BaseModel):
    exceptions: List[ReconciliationExceptionRead]
    total: int
    limit: int
    offset: int


class ReconciliationExceptionResolveRequest(BaseModel):
    status: str = Field(..., pattern="^(RESOLVED|FALSE_POSITIVE)$")
    resolution_notes: Optional[str] = Field(None, max_length=500)


class ReconciliationReportResponse(BaseModel):
    total_payments: int
    total_ledger_entries: int
    matched_count: int
    exception_count: int
    exceptions: List[ReconciliationExceptionRead]
    total_mismatch_amount_cents: int


# =============================================================================
# P-06: Revenue Analytics Intelligence Schemas
# =============================================================================

class RevenueAnalyticsBase(BaseModel):
    period_start: datetime
    period_end: datetime
    granularity: str = Field(..., pattern="^(DAILY|WEEKLY|MONTHLY|QUARTERLY|YEARLY)$")
    gross_collections_cents: int = Field(default=0, ge=0)
    refunds_cents: int = Field(default=0, ge=0)
    net_collections_cents: int = Field(default=0)
    outstanding_invoices_cents: int = Field(default=0, ge=0)
    commission_liability_cents: int = Field(default=0, ge=0)
    commission_paid_cents: int = Field(default=0, ge=0)
    revenue_by_source: dict = Field(default_factory=dict)
    revenue_by_channel: dict = Field(default_factory=dict)
    revenue_by_campaign: dict = Field(default_factory=dict)
    revenue_by_product: dict = Field(default_factory=dict)
    mrr_cents: int = Field(default=0, ge=0)
    arr_cents: int = Field(default=0, ge=0)
    new_mrr_cents: int = Field(default=0, ge=0)
    expansion_mrr_cents: int = Field(default=0, ge=0)
    contraction_mrr_cents: int = Field(default=0, ge=0)
    churned_mrr_cents: int = Field(default=0, ge=0)
    net_new_mrr_cents: int = Field(default=0)
    leads_count: int = Field(default=0, ge=0)
    qualified_leads_count: int = Field(default=0, ge=0)
    opportunities_count: int = Field(default=0, ge=0)
    closed_won_count: int = Field(default=0, ge=0)
    closed_lost_count: int = Field(default=0, ge=0)
    lead_to_opportunity_rate: float = Field(default=0.0, ge=0.0, le=1.0)
    opportunity_to_win_rate: float = Field(default=0.0, ge=0.0, le=1.0)
    overall_conversion_rate: float = Field(default=0.0, ge=0.0, le=1.0)
    avg_deal_size_cents: int = Field(default=0, ge=0)
    avg_sales_cycle_days: float = Field(default=0.0, ge=0.0)


class RevenueAnalyticsRead(RevenueAnalyticsBase):
    model_config = ConfigDict(from_attributes=True)
    
    id: str
    tenant_id: str
    computed_at: datetime
    computation_metadata: dict


class RevenueAnalyticsListResponse(BaseModel):
    analytics: List[RevenueAnalyticsRead]
    total: int
    limit: int
    offset: int


class RevenueAttributionRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    
    id: str
    tenant_id: str
    payment_transaction_id: str
    attribution_source: str
    attribution_channel: str
    campaign_id: Optional[str] = None
    product_service_id: Optional[str] = None
    amount_cents: int
    currency: str
    attribution_date: datetime
    touchpoints: dict
    computed_at: datetime


class RevenueAttributionListResponse(BaseModel):
    attributions: List[RevenueAttributionRead]
    total: int
    limit: int
    offset: int


class RecurringRevenueMetricsRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    
    id: str
    tenant_id: str
    subscription_id: str
    period_start: datetime
    period_end: datetime
    mrr_cents: int
    arr_cents: int
    status: str
    previous_mrr_cents: int
    change_type: Optional[str] = None
    change_amount_cents: int
    computed_at: datetime


class RecurringRevenueMetricsListResponse(BaseModel):
    metrics: List[RecurringRevenueMetricsRead]
    total: int
    limit: int
    offset: int


class ConversionMetricsRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    
    id: str
    tenant_id: str
    period_start: datetime
    period_end: datetime
    granularity: str
    visitors_count: int
    leads_count: int
    mql_count: int
    sql_count: int
    opportunities_count: int
    proposals_sent_count: int
    closed_won_count: int
    closed_lost_count: int
    visitor_to_lead_rate: float
    lead_to_mql_rate: float
    mql_to_sql_rate: float
    sql_to_opportunity_rate: float
    opportunity_to_proposal_rate: float
    proposal_to_win_rate: float
    overall_conversion_rate: float
    avg_time_lead_to_mql_days: float
    avg_time_mql_to_sql_days: float
    avg_time_sql_to_opportunity_days: float
    avg_time_opportunity_to_close_days: float
    avg_sales_cycle_days: float
    conversion_by_source: dict
    conversion_by_campaign: dict
    computed_at: datetime


class ConversionMetricsListResponse(BaseModel):
    metrics: List[ConversionMetricsRead]
    total: int
    limit: int
    offset: int


class DashboardConfigBase(BaseModel):
    config_name: str = Field(..., min_length=1, max_length=100)
    widgets: dict = Field(default_factory=dict)
    default_period: str = Field(default="THIS_MONTH", pattern="^(THIS_MONTH|LAST_MONTH|THIS_QUARTER|LAST_QUARTER|THIS_YEAR|CUSTOM)$")
    custom_period_start: Optional[datetime] = None
    custom_period_end: Optional[datetime] = None
    chart_type: str = Field(default="LINE", pattern="^(LINE|BAR|AREA|COMBO)$")
    currency: str = Field(default="INR", pattern="^[A-Z]{3}$")
    is_default: bool = False


class DashboardConfigCreate(DashboardConfigBase):
    pass


class DashboardConfigUpdate(DashboardConfigBase):
    pass


class DashboardConfigRead(DashboardConfigBase):
    model_config = ConfigDict(from_attributes=True)
    
    id: str
    tenant_id: str
    user_id: str
    created_at: datetime
    updated_at: datetime


class DashboardConfigListResponse(BaseModel):
    configs: List[DashboardConfigRead]
    total: int
    limit: int
    offset: int


class FinancialSummaryResponse(BaseModel):
    """Real-time computed financial summary for dashboard."""
    gross_collections_cents: int
    refunds_cents: int
    net_collections_cents: int
    outstanding_invoices_cents: int
    commission_liability_cents: int
    commission_paid_cents: int
    currency: str
    period_start: datetime
    period_end: datetime
    computed_at: datetime


class RevenueTrendPoint(BaseModel):
    period: str
    gross_collections_cents: int
    refunds_cents: int
    net_collections_cents: int
    mrr_cents: int
    arr_cents: int


class RevenueTrendResponse(BaseModel):
    trend: List[RevenueTrendPoint]
    period_start: datetime
    period_end: datetime
    granularity: str


class RevenueBreakdownResponse(BaseModel):
    by_source: List[dict]
    by_channel: List[dict]
    by_campaign: List[dict]
    by_product: List[dict]


class RecurringRevenueSummaryResponse(BaseModel):
    current_mrr_cents: int
    current_arr_cents: int
    new_mrr_cents: int
    expansion_mrr_cents: int
    contraction_mrr_cents: int
    churned_mrr_cents: int
    net_new_mrr_cents: int
    mrr_growth_rate: float
    active_subscriptions: int
    churned_subscriptions: int


class ConversionFunnelResponse(BaseModel):
    visitors: int
    leads: int
    mqls: int
    sqls: int
    opportunities: int
    proposals_sent: int
    closed_won: int
    closed_lost: int
    visitor_to_lead_rate: float
    lead_to_mql_rate: float
    mql_to_sql_rate: float
    sql_to_opportunity_rate: float
    opportunity_to_proposal_rate: float
    proposal_to_win_rate: float
    overall_conversion_rate: float
    avg_sales_cycle_days: float
    conversion_by_source: List[dict]
    conversion_by_campaign: List[dict]


class ComputeAnalyticsRequest(BaseModel):
    period_start: datetime
    period_end: datetime
    granularity: str = Field(default="MONTHLY", pattern="^(DAILY|WEEKLY|MONTHLY|QUARTERLY|YEARLY)$")
    force_recompute: bool = False