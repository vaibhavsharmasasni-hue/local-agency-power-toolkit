"""P-06: Revenue Analytics Intelligence API endpoints."""

import uuid
from datetime import datetime, timezone, timedelta
from typing import Optional, List, Dict, Any
from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy import select, func, and_, or_, case
from sqlalchemy.ext.asyncio import AsyncSession

from app.database_async import get_db_session
from app.api.deps import get_current_user
from app.models.payment import (
    PaymentTransaction,
    RevenueLedgerEntry,
    RefundRequest,
    Invoice,
    CommissionCalculation,
    CommissionRule,
    SubscriptionPlan,
    CustomerSubscription,
    RevenueAnalytics,
    RevenueAttribution,
    RecurringRevenueMetrics,
    ConversionMetrics,
    DashboardConfig,
)
from app.schemas.payment import (
    RevenueAnalyticsRead,
    RevenueAnalyticsListResponse,
    RevenueAttributionRead,
    RevenueAttributionListResponse,
    RecurringRevenueMetricsRead,
    RecurringRevenueMetricsListResponse,
    ConversionMetricsRead,
    ConversionMetricsListResponse,
    DashboardConfigCreate,
    DashboardConfigUpdate,
    DashboardConfigRead,
    DashboardConfigListResponse,
    FinancialSummaryResponse,
    RevenueTrendResponse,
    RevenueTrendPoint,
    RevenueBreakdownResponse,
    RecurringRevenueSummaryResponse,
    ConversionFunnelResponse,
    ComputeAnalyticsRequest,
)

router = APIRouter(prefix="/analytics", tags=["Revenue Analytics"])


# =============================================================================
# Helper Functions
# =============================================================================

def _parse_period(period: str, custom_start: Optional[datetime] = None, custom_end: Optional[datetime] = None) -> tuple[datetime, datetime]:
    """Parse period string into start and end datetimes."""
    now = datetime.now(timezone.utc)
    
    if period == "CUSTOM" and custom_start and custom_end:
        return custom_start, custom_end
    elif period == "THIS_MONTH":
        start = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
        if start.month == 12:
            end = start.replace(year=start.year + 1, month=1) - timedelta(seconds=1)
        else:
            end = start.replace(month=start.month + 1) - timedelta(seconds=1)
        return start, end
    elif period == "LAST_MONTH":
        if now.month == 1:
            start = now.replace(year=now.year - 1, month=12, day=1, hour=0, minute=0, second=0, microsecond=0)
        else:
            start = now.replace(month=now.month - 1, day=1, hour=0, minute=0, second=0, microsecond=0)
        end = start.replace(month=start.month + 1) - timedelta(seconds=1) if start.month < 12 else start.replace(year=start.year + 1, month=1) - timedelta(seconds=1)
        return start, end
    elif period == "THIS_QUARTER":
        quarter = (now.month - 1) // 3
        start = now.replace(month=quarter * 3 + 1, day=1, hour=0, minute=0, second=0, microsecond=0)
        end_month = quarter * 3 + 4
        if end_month > 12:
            end = start.replace(year=start.year + 1, month=end_month - 12) - timedelta(seconds=1)
        else:
            end = start.replace(month=end_month) - timedelta(seconds=1)
        return start, end
    elif period == "LAST_QUARTER":
        quarter = (now.month - 1) // 3
        if quarter == 0:
            start = now.replace(year=now.year - 1, month=10, day=1, hour=0, minute=0, second=0, microsecond=0)
        else:
            start = now.replace(month=(quarter - 1) * 3 + 1, day=1, hour=0, minute=0, second=0, microsecond=0)
        end_month = (quarter if quarter > 0 else 4) * 3
        if end_month > 12:
            end = start.replace(year=start.year + 1, month=end_month - 12) - timedelta(seconds=1)
        else:
            end = start.replace(month=end_month) - timedelta(seconds=1)
        return start, end
    elif period == "THIS_YEAR":
        start = now.replace(month=1, day=1, hour=0, minute=0, second=0, microsecond=0)
        end = start.replace(year=start.year + 1) - timedelta(seconds=1)
        return start, end
    else:
        # Default to this month
        start = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
        if start.month == 12:
            end = start.replace(year=start.year + 1, month=1) - timedelta(seconds=1)
        else:
            end = start.replace(month=start.month + 1) - timedelta(seconds=1)
        return start, end


async def _compute_financial_summary(
    db: AsyncSession,
    tenant_id: str,
    period_start: datetime,
    period_end: datetime,
) -> FinancialSummaryResponse:
    """Compute real-time financial summary from source records."""
    
    # Gross collections: completed payments in period
    payments_result = await db.execute(
        select(func.coalesce(func.sum(PaymentTransaction.amount_cents), 0)).where(
            PaymentTransaction.tenant_id == tenant_id,
            PaymentTransaction.status == "COMPLETED",
            PaymentTransaction.completed_at >= period_start,
            PaymentTransaction.completed_at <= period_end,
        )
    )
    gross_collections = payments_result.scalar_one() or 0
    
    # Refunds: completed refunds in period
    refunds_result = await db.execute(
        select(func.coalesce(func.sum(RefundRequest.amount_cents), 0)).where(
            RefundRequest.tenant_id == tenant_id,
            RefundRequest.status == "COMPLETED",
            RefundRequest.completed_at >= period_start,
            RefundRequest.completed_at <= period_end,
        )
    )
    refunds = refunds_result.scalar_one() or 0
    
    # Outstanding invoices: OPEN invoices as of period end
    invoices_result = await db.execute(
        select(func.coalesce(func.sum(Invoice.amount_cents), 0)).where(
            Invoice.tenant_id == tenant_id,
            Invoice.status.in_(["OPEN", "DRAFT"]),
            Invoice.due_date <= period_end,
        )
    )
    outstanding_invoices = invoices_result.scalar_one() or 0
    
    # Commission liability: approved but unpaid commissions
    commission_liability_result = await db.execute(
        select(func.coalesce(func.sum(CommissionCalculation.commission_amount_cents), 0)).where(
            CommissionCalculation.tenant_id == tenant_id,
            CommissionCalculation.status == "APPROVED",
        )
    )
    commission_liability = commission_liability_result.scalar_one() or 0
    
    # Commission paid in period
    commission_paid_result = await db.execute(
        select(func.coalesce(func.sum(CommissionCalculation.commission_amount_cents), 0)).where(
            CommissionCalculation.tenant_id == tenant_id,
            CommissionCalculation.status == "PAID",
            CommissionCalculation.paid_at >= period_start,
            CommissionCalculation.paid_at <= period_end,
        )
    )
    commission_paid = commission_paid_result.scalar_one() or 0
    
    return FinancialSummaryResponse(
        gross_collections_cents=gross_collections,
        refunds_cents=refunds,
        net_collections_cents=gross_collections - refunds,
        outstanding_invoices_cents=outstanding_invoices,
        commission_liability_cents=commission_liability,
        commission_paid_cents=commission_paid,
        currency="INR",
        period_start=period_start,
        period_end=period_end,
        computed_at=datetime.now(timezone.utc),
    )


async def _compute_revenue_trend(
    db: AsyncSession,
    tenant_id: str,
    period_start: datetime,
    period_end: datetime,
    granularity: str,
) -> RevenueTrendResponse:
    """Compute revenue trend over time periods."""
    
    # Determine interval
    if granularity == "DAILY":
        interval_days = 1
    elif granularity == "WEEKLY":
        interval_days = 7
    elif granularity == "MONTHLY":
        interval_days = 30
    elif granularity == "QUARTERLY":
        interval_days = 90
    else:
        interval_days = 365
    
    # Generate periods
    periods = []
    current = period_start
    while current <= period_end:
        next_period = current + timedelta(days=interval_days)
        if next_period > period_end:
            next_period = period_end + timedelta(seconds=1)
        periods.append((current, next_period - timedelta(seconds=1)))
        current = next_period
    
    trend_points = []
    for p_start, p_end in periods:
        # Gross collections
        payments_result = await db.execute(
            select(func.coalesce(func.sum(PaymentTransaction.amount_cents), 0)).where(
                PaymentTransaction.tenant_id == tenant_id,
                PaymentTransaction.status == "COMPLETED",
                PaymentTransaction.completed_at >= p_start,
                PaymentTransaction.completed_at <= p_end,
            )
        )
        gross = payments_result.scalar_one() or 0
        
        # Refunds
        refunds_result = await db.execute(
            select(func.coalesce(func.sum(RefundRequest.amount_cents), 0)).where(
                RefundRequest.tenant_id == tenant_id,
                RefundRequest.status == "COMPLETED",
                RefundRequest.completed_at >= p_start,
                RefundRequest.completed_at <= p_end,
            )
        )
        refunds = refunds_result.scalar_one() or 0
        
        # MRR - join with SubscriptionPlan to get amount
        from app.models.payment import SubscriptionPlan
        mrr_result = await db.execute(
            select(func.coalesce(func.sum(SubscriptionPlan.amount_cents), 0)).select_from(
                CustomerSubscription.__table__.join(SubscriptionPlan, CustomerSubscription.plan_id == SubscriptionPlan.id)
            ).where(
                CustomerSubscription.tenant_id == tenant_id,
                CustomerSubscription.status == "ACTIVE",
                CustomerSubscription.current_period_start <= p_end,
                or_(
                    CustomerSubscription.current_period_end.is_(None),
                    CustomerSubscription.current_period_end >= p_start,
                ),
            )
        )
        mrr = mrr_result.scalar_one() or 0
        
        trend_points.append(RevenueTrendPoint(
            period=p_start.strftime("%Y-%m-%d"),
            gross_collections_cents=gross,
            refunds_cents=refunds,
            net_collections_cents=gross - refunds,
            mrr_cents=mrr,
            arr_cents=mrr * 12,
        ))
    
    return RevenueTrendResponse(
        trend=trend_points,
        period_start=period_start,
        period_end=period_end,
        granularity=granularity,
    )


async def _compute_revenue_breakdown(
    db: AsyncSession,
    tenant_id: str,
    period_start: datetime,
    period_end: datetime,
) -> RevenueBreakdownResponse:
    """Compute revenue breakdown by source, channel, campaign, product."""
    
    # By source (using payment metadata or attribution)
    # For now, use a simplified approach based on payment source
    # In production, this would use RevenueAttribution table
    
    # By channel - simplified
    by_channel = [
        {"channel": "INBOUND", "amount_cents": 0, "count": 0},
        {"channel": "OUTBOUND", "amount_cents": 0, "count": 0},
        {"channel": "PARTNER", "amount_cents": 0, "count": 0},
    ]
    
    # By campaign
    campaigns_result = await db.execute(
        select(
            PaymentTransaction.payment_metadata,
            func.sum(PaymentTransaction.amount_cents).label("total"),
            func.count().label("count"),
        ).where(
            PaymentTransaction.tenant_id == tenant_id,
            PaymentTransaction.status == "COMPLETED",
            PaymentTransaction.completed_at >= period_start,
            PaymentTransaction.completed_at <= period_end,
        ).group_by(PaymentTransaction.payment_metadata)
    )
    by_campaign = []
    for row in campaigns_result:
        meta = row.payment_metadata or {}
        campaign_id = meta.get("campaign_id", "unknown")
        by_campaign.append({
            "campaign_id": campaign_id,
            "amount_cents": row.total or 0,
            "count": row.count or 0,
        })
    
    # By product (from invoice line items or subscription plans)
    by_product = []
    
    return RevenueBreakdownResponse(
        by_source=[],  # Would be populated from attribution table
        by_channel=by_channel,
        by_campaign=by_campaign,
        by_product=by_product,
    )


async def _compute_recurring_revenue_summary(
    db: AsyncSession,
    tenant_id: str,
    period_start: datetime,
    period_end: datetime,
) -> RecurringRevenueSummaryResponse:
    """Compute recurring revenue summary from subscriptions."""
    from app.models.payment import SubscriptionPlan
    
    # Active subscriptions
    active_result = await db.execute(
        select(func.coalesce(func.sum(SubscriptionPlan.amount_cents), 0), func.count()).select_from(
            CustomerSubscription.__table__.join(SubscriptionPlan, CustomerSubscription.plan_id == SubscriptionPlan.id)
        ).where(
            CustomerSubscription.tenant_id == tenant_id,
            CustomerSubscription.status == "ACTIVE",
        )
    )
    active_mrr, active_count = active_result.one() or (0, 0)
    
    # Churned in period
    churned_result = await db.execute(
        select(func.coalesce(func.sum(SubscriptionPlan.amount_cents), 0), func.count()).select_from(
            CustomerSubscription.__table__.join(SubscriptionPlan, CustomerSubscription.plan_id == SubscriptionPlan.id)
        ).where(
            CustomerSubscription.tenant_id == tenant_id,
            CustomerSubscription.status == "CANCELLED",
            CustomerSubscription.updated_at >= period_start,
            CustomerSubscription.updated_at <= period_end,
        )
    )
    churned_mrr, churned_count = churned_result.one() or (0, 0)
    
    # New in period
    new_result = await db.execute(
        select(func.coalesce(func.sum(SubscriptionPlan.amount_cents), 0)).select_from(
            CustomerSubscription.__table__.join(SubscriptionPlan, CustomerSubscription.plan_id == SubscriptionPlan.id)
        ).where(
            CustomerSubscription.tenant_id == tenant_id,
            CustomerSubscription.created_at >= period_start,
            CustomerSubscription.created_at <= period_end,
        )
    )
    new_mrr = new_result.scalar_one() or 0
    
    # Expansion/Contraction (plan changes)
    # Simplified - would need subscription history tracking
    expansion_mrr = 0
    contraction_mrr = 0
    
    net_new_mrr = new_mrr + expansion_mrr - contraction_mrr - churned_mrr
    mrr_growth_rate = (net_new_mrr / active_mrr * 100) if active_mrr > 0 else 0
    
    return RecurringRevenueSummaryResponse(
        current_mrr_cents=active_mrr,
        current_arr_cents=active_mrr * 12,
        new_mrr_cents=new_mrr,
        expansion_mrr_cents=expansion_mrr,
        contraction_mrr_cents=contraction_mrr,
        churned_mrr_cents=churned_mrr,
        net_new_mrr_cents=net_new_mrr,
        mrr_growth_rate=round(mrr_growth_rate, 2),
        active_subscriptions=active_count,
        churned_subscriptions=churned_count,
    )


async def _compute_conversion_funnel(
    db: AsyncSession,
    tenant_id: str,
    period_start: datetime,
    period_end: datetime,
) -> ConversionFunnelResponse:
    """Compute conversion funnel from CRM data."""
    
    # Import CRM models
    from app.models.lead import Lead
    from app.models.deal import Deal
    from app.models.prospect_company import ProspectCompany
    
    # Leads created in period
    leads_result = await db.execute(
        select(func.count()).where(
            Lead.client_company_id == tenant_id,
            Lead.created_at >= period_start,
            Lead.created_at <= period_end,
        )
    )
    leads = leads_result.scalar_one() or 0
    
    # MQLs (qualified leads)
    mqls_result = await db.execute(
        select(func.count()).where(
            Lead.client_company_id == tenant_id,
            Lead.lead_stage == "qualified",
            Lead.created_at >= period_start,
            Lead.created_at <= period_end,
        )
    )
    mqls = mqls_result.scalar_one() or 0
    
    # SQLs (sales qualified - converted to opportunities)
    sqls_result = await db.execute(
        select(func.count()).where(
            Lead.client_company_id == tenant_id,
            Lead.lead_stage == "converted",
            Lead.created_at >= period_start,
            Lead.created_at <= period_end,
        )
    )
    sqls = sqls_result.scalar_one() or 0
    
    # Opportunities (deals)
    opps_result = await db.execute(
        select(func.count()).where(
            Deal.client_company_id == tenant_id,
            Deal.created_at >= period_start,
            Deal.created_at <= period_end,
        )
    )
    opportunities = opps_result.scalar_one() or 0
    
    # Proposals sent
    proposals_result = await db.execute(
        select(func.count()).where(
            Deal.client_company_id == tenant_id,
            Deal.deal_stage.in_(["open", "won"]),
            Deal.created_at >= period_start,
            Deal.created_at <= period_end,
        )
    )
    proposals_sent = proposals_result.scalar_one() or 0
    
    # Closed won
    won_result = await db.execute(
        select(func.count()).where(
            Deal.client_company_id == tenant_id,
            Deal.deal_stage == "won",
            Deal.updated_at >= period_start,
            Deal.updated_at <= period_end,
        )
    )
    closed_won = won_result.scalar_one() or 0
    
    # Closed lost
    lost_result = await db.execute(
        select(func.count()).where(
            Deal.client_company_id == tenant_id,
            Deal.deal_stage == "lost",
            Deal.updated_at >= period_start,
            Deal.updated_at <= period_end,
        )
    )
    closed_lost = lost_result.scalar_one() or 0
    
    # Visitors (placeholder - would need web analytics)
    visitors = 0
    
    # Calculate rates
    visitor_to_lead = (leads / visitors * 100) if visitors > 0 else 0
    lead_to_mql = (mqls / leads * 100) if leads > 0 else 0
    mql_to_sql = (sqls / mqls * 100) if mqls > 0 else 0
    sql_to_opp = (opportunities / sqls * 100) if sqls > 0 else 0
    opp_to_proposal = (proposals_sent / opportunities * 100) if opportunities > 0 else 0
    proposal_to_win = (closed_won / proposals_sent * 100) if proposals_sent > 0 else 0
    overall = (closed_won / leads * 100) if leads > 0 else 0
    
    return ConversionFunnelResponse(
        visitors=visitors,
        leads=leads,
        mqls=mqls,
        sqls=sqls,
        opportunities=opportunities,
        proposals_sent=proposals_sent,
        closed_won=closed_won,
        closed_lost=closed_lost,
        visitor_to_lead_rate=round(visitor_to_lead, 2),
        lead_to_mql_rate=round(lead_to_mql, 2),
        mql_to_sql_rate=round(mql_to_sql, 2),
        sql_to_opportunity_rate=round(sql_to_opp, 2),
        opportunity_to_proposal_rate=round(opp_to_proposal, 2),
        proposal_to_win_rate=round(proposal_to_win, 2),
        overall_conversion_rate=round(overall, 2),
        avg_sales_cycle_days=0.0,  # Would need deal history
        conversion_by_source=[],
        conversion_by_campaign=[],
    )


# =============================================================================
# Real-time Dashboard Endpoints
# =============================================================================

@router.get("/financial-summary", response_model=FinancialSummaryResponse)
async def get_financial_summary(
    period: str = Query("THIS_MONTH"),
    custom_start: Optional[datetime] = Query(None),
    custom_end: Optional[datetime] = Query(None),
    db: AsyncSession = Depends(get_db_session),
    current_user: dict = Depends(get_current_user),
):
    """Get real-time computed financial summary."""
    tenant_id = current_user["tenant_id"]
    period_start, period_end = _parse_period(period, custom_start, custom_end)
    
    return await _compute_financial_summary(db, tenant_id, period_start, period_end)


@router.get("/revenue-trend", response_model=RevenueTrendResponse)
async def get_revenue_trend(
    period: str = Query("THIS_MONTH"),
    granularity: str = Query("DAILY", pattern="^(DAILY|WEEKLY|MONTHLY|QUARTERLY|YEARLY)$"),
    custom_start: Optional[datetime] = Query(None),
    custom_end: Optional[datetime] = Query(None),
    db: AsyncSession = Depends(get_db_session),
    current_user: dict = Depends(get_current_user),
):
    """Get revenue trend over time."""
    tenant_id = current_user["tenant_id"]
    period_start, period_end = _parse_period(period, custom_start, custom_end)
    
    return await _compute_revenue_trend(db, tenant_id, period_start, period_end, granularity)


@router.get("/revenue-breakdown", response_model=RevenueBreakdownResponse)
async def get_revenue_breakdown(
    period: str = Query("THIS_MONTH"),
    custom_start: Optional[datetime] = Query(None),
    custom_end: Optional[datetime] = Query(None),
    db: AsyncSession = Depends(get_db_session),
    current_user: dict = Depends(get_current_user),
):
    """Get revenue breakdown by source, channel, campaign, product."""
    tenant_id = current_user["tenant_id"]
    period_start, period_end = _parse_period(period, custom_start, custom_end)
    
    return await _compute_revenue_breakdown(db, tenant_id, period_start, period_end)


@router.get("/recurring-revenue", response_model=RecurringRevenueSummaryResponse)
async def get_recurring_revenue(
    period: str = Query("THIS_MONTH"),
    custom_start: Optional[datetime] = Query(None),
    custom_end: Optional[datetime] = Query(None),
    db: AsyncSession = Depends(get_db_session),
    current_user: dict = Depends(get_current_user),
):
    """Get recurring revenue summary (MRR, ARR, churn, expansion)."""
    tenant_id = current_user["tenant_id"]
    period_start, period_end = _parse_period(period, custom_start, custom_end)
    
    return await _compute_recurring_revenue_summary(db, tenant_id, period_start, period_end)


@router.get("/conversion-funnel", response_model=ConversionFunnelResponse)
async def get_conversion_funnel(
    period: str = Query("THIS_MONTH"),
    custom_start: Optional[datetime] = Query(None),
    custom_end: Optional[datetime] = Query(None),
    db: AsyncSession = Depends(get_db_session),
    current_user: dict = Depends(get_current_user),
):
    """Get conversion funnel metrics."""
    tenant_id = current_user["tenant_id"]
    period_start, period_end = _parse_period(period, custom_start, custom_end)
    
    return await _compute_conversion_funnel(db, tenant_id, period_start, period_end)


# =============================================================================
# Pre-computed Analytics Endpoints
# =============================================================================

@router.post("/compute", response_model=RevenueAnalyticsRead, status_code=status.HTTP_201_CREATED)
async def compute_analytics(
    request: ComputeAnalyticsRequest,
    db: AsyncSession = Depends(get_db_session),
    current_user: dict = Depends(get_current_user),
):
    """Compute and store analytics snapshot for a period."""
    tenant_id = current_user["tenant_id"]
    
    # Check if already exists
    existing_result = await db.execute(
        select(RevenueAnalytics).where(
            RevenueAnalytics.tenant_id == tenant_id,
            RevenueAnalytics.period_start == request.period_start,
            RevenueAnalytics.period_end == request.period_end,
            RevenueAnalytics.granularity == request.granularity,
        )
    )
    existing = existing_result.scalar_one_or_none()
    
    if existing and not request.force_recompute:
        return existing
    
    # Compute all metrics
    financial = await _compute_financial_summary(db, tenant_id, request.period_start, request.period_end)
    recurring = await _compute_recurring_revenue_summary(db, tenant_id, request.period_start, request.period_end)
    funnel = await _compute_conversion_funnel(db, tenant_id, request.period_start, request.period_end)
    breakdown = await _compute_revenue_breakdown(db, tenant_id, request.period_start, request.period_end)
    
    # Create analytics record
    analytics = RevenueAnalytics(
        tenant_id=tenant_id,
        period_start=request.period_start,
        period_end=request.period_end,
        granularity=request.granularity,
        gross_collections_cents=financial.gross_collections_cents,
        refunds_cents=financial.refunds_cents,
        net_collections_cents=financial.net_collections_cents,
        outstanding_invoices_cents=financial.outstanding_invoices_cents,
        commission_liability_cents=financial.commission_liability_cents,
        commission_paid_cents=financial.commission_paid_cents,
        revenue_by_source={item.get("source", "unknown"): item.get("amount_cents", 0) for item in breakdown.by_source},
        revenue_by_channel={item.get("channel", "unknown"): item.get("amount_cents", 0) for item in breakdown.by_channel},
        revenue_by_campaign={item.get("campaign_id", "unknown"): item.get("amount_cents", 0) for item in breakdown.by_campaign},
        revenue_by_product={item.get("product", "unknown"): item.get("amount_cents", 0) for item in breakdown.by_product},
        mrr_cents=recurring.current_mrr_cents,
        arr_cents=recurring.current_arr_cents,
        new_mrr_cents=recurring.new_mrr_cents,
        expansion_mrr_cents=recurring.expansion_mrr_cents,
        contraction_mrr_cents=recurring.contraction_mrr_cents,
        churned_mrr_cents=recurring.churned_mrr_cents,
        net_new_mrr_cents=recurring.net_new_mrr_cents,
        leads_count=funnel.leads,
        qualified_leads_count=funnel.mqls,
        opportunities_count=funnel.opportunities,
        closed_won_count=funnel.closed_won,
        closed_lost_count=funnel.closed_lost,
        lead_to_opportunity_rate=funnel.sql_to_opportunity_rate / 100.0,
        opportunity_to_win_rate=funnel.proposal_to_win_rate / 100.0,
        overall_conversion_rate=funnel.overall_conversion_rate / 100.0,
        avg_deal_size_cents=0,  # Would compute from deals
        avg_sales_cycle_days=funnel.avg_sales_cycle_days,
        computation_metadata={
            "computed_at": datetime.now(timezone.utc).isoformat(),
            "source_records": {
                "payments": financial.gross_collections_cents,
                "refunds": financial.refunds_cents,
                "invoices": financial.outstanding_invoices_cents,
                "commissions": financial.commission_liability_cents,
            },
        },
    )
    
    if existing:
        # Update existing
        for key, value in analytics.__dict__.items():
            if key not in ("id", "tenant_id", "period_start", "period_end", "granularity", "_sa_instance_state"):
                setattr(existing, key, value)
        analytics = existing
    else:
        db.add(analytics)
    
    await db.commit()
    await db.refresh(analytics)
    
    return analytics


@router.get("", response_model=RevenueAnalyticsListResponse)
async def list_analytics(
    granularity: Optional[str] = Query(None, pattern="^(DAILY|WEEKLY|MONTHLY|QUARTERLY|YEARLY)$"),
    period_start: Optional[datetime] = Query(None),
    period_end: Optional[datetime] = Query(None),
    limit: int = Query(50, ge=1, le=100),
    offset: int = Query(0, ge=0),
    db: AsyncSession = Depends(get_db_session),
    current_user: dict = Depends(get_current_user),
):
    """List pre-computed analytics snapshots."""
    tenant_id = current_user["tenant_id"]
    
    query = select(RevenueAnalytics).where(RevenueAnalytics.tenant_id == tenant_id)
    
    if granularity:
        query = query.where(RevenueAnalytics.granularity == granularity)
    if period_start:
        query = query.where(RevenueAnalytics.period_start >= period_start)
    if period_end:
        query = query.where(RevenueAnalytics.period_end <= period_end)
    
    query = query.order_by(RevenueAnalytics.period_start.desc())
    
    count_query = select(func.count()).select_from(query.subquery())
    total = (await db.execute(count_query)).scalar_one()
    
    query = query.limit(limit).offset(offset)
    result = await db.execute(query)
    analytics = result.scalars().all()
    
    return RevenueAnalyticsListResponse(
        analytics=[RevenueAnalyticsRead.model_validate(a) for a in analytics],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.get("/attribution", response_model=RevenueAttributionListResponse)
async def list_attribution(
    source: Optional[str] = Query(None),
    channel: Optional[str] = Query(None),
    campaign_id: Optional[str] = Query(None),
    period_start: Optional[datetime] = Query(None),
    period_end: Optional[datetime] = Query(None),
    limit: int = Query(50, ge=1, le=100),
    offset: int = Query(0, ge=0),
    db: AsyncSession = Depends(get_db_session),
    current_user: dict = Depends(get_current_user),
):
    """List revenue attribution records."""
    tenant_id = current_user["tenant_id"]
    
    query = select(RevenueAttribution).where(RevenueAttribution.tenant_id == tenant_id)
    
    if source:
        query = query.where(RevenueAttribution.attribution_source == source)
    if channel:
        query = query.where(RevenueAttribution.attribution_channel == channel)
    if campaign_id:
        query = query.where(RevenueAttribution.campaign_id == campaign_id)
    if period_start:
        query = query.where(RevenueAttribution.attribution_date >= period_start)
    if period_end:
        query = query.where(RevenueAttribution.attribution_date <= period_end)
    
    query = query.order_by(RevenueAttribution.attribution_date.desc())
    
    count_query = select(func.count()).select_from(query.subquery())
    total = (await db.execute(count_query)).scalar_one()
    
    query = query.limit(limit).offset(offset)
    result = await db.execute(query)
    attributions = result.scalars().all()
    
    return RevenueAttributionListResponse(
        attributions=[RevenueAttributionRead.model_validate(a) for a in attributions],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.get("/recurring-revenue", response_model=RecurringRevenueMetricsListResponse)
async def list_recurring_revenue(
    subscription_id: Optional[str] = Query(None),
    status: Optional[str] = Query(None),
    change_type: Optional[str] = Query(None),
    period_start: Optional[datetime] = Query(None),
    period_end: Optional[datetime] = Query(None),
    limit: int = Query(50, ge=1, le=100),
    offset: int = Query(0, ge=0),
    db: AsyncSession = Depends(get_db_session),
    current_user: dict = Depends(get_current_user),
):
    """List recurring revenue metrics."""
    tenant_id = current_user["tenant_id"]
    
    query = select(RecurringRevenueMetrics).where(RecurringRevenueMetrics.tenant_id == tenant_id)
    
    if subscription_id:
        query = query.where(RecurringRevenueMetrics.subscription_id == subscription_id)
    if status:
        query = query.where(RecurringRevenueMetrics.status == status)
    if change_type:
        query = query.where(RecurringRevenueMetrics.change_type == change_type)
    if period_start:
        query = query.where(RecurringRevenueMetrics.period_start >= period_start)
    if period_end:
        query = query.where(RecurringRevenueMetrics.period_end <= period_end)
    
    query = query.order_by(RecurringRevenueMetrics.period_start.desc())
    
    count_query = select(func.count()).select_from(query.subquery())
    total = (await db.execute(count_query)).scalar_one()
    
    query = query.limit(limit).offset(offset)
    result = await db.execute(query)
    metrics = result.scalars().all()
    
    return RecurringRevenueMetricsListResponse(
        metrics=[RecurringRevenueMetricsRead.model_validate(m) for m in metrics],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.get("/conversion-metrics", response_model=ConversionMetricsListResponse)
async def list_conversion_metrics(
    granularity: Optional[str] = Query(None, pattern="^(DAILY|WEEKLY|MONTHLY|QUARTERLY)$"),
    period_start: Optional[datetime] = Query(None),
    period_end: Optional[datetime] = Query(None),
    limit: int = Query(50, ge=1, le=100),
    offset: int = Query(0, ge=0),
    db: AsyncSession = Depends(get_db_session),
    current_user: dict = Depends(get_current_user),
):
    """List conversion funnel metrics."""
    tenant_id = current_user["tenant_id"]
    
    query = select(ConversionMetrics).where(ConversionMetrics.tenant_id == tenant_id)
    
    if granularity:
        query = query.where(ConversionMetrics.granularity == granularity)
    if period_start:
        query = query.where(ConversionMetrics.period_start >= period_start)
    if period_end:
        query = query.where(ConversionMetrics.period_end <= period_end)
    
    query = query.order_by(ConversionMetrics.period_start.desc())
    
    count_query = select(func.count()).select_from(query.subquery())
    total = (await db.execute(count_query)).scalar_one()
    
    query = query.limit(limit).offset(offset)
    result = await db.execute(query)
    metrics = result.scalars().all()
    
    return ConversionMetricsListResponse(
        metrics=[ConversionMetricsRead.model_validate(m) for m in metrics],
        total=total,
        limit=limit,
        offset=offset,
    )


# =============================================================================
# Dashboard Configuration Endpoints
# =============================================================================

@router.post("/dashboard-configs", response_model=DashboardConfigRead, status_code=status.HTTP_201_CREATED)
async def create_dashboard_config(
    config: DashboardConfigCreate,
    db: AsyncSession = Depends(get_db_session),
    current_user: dict = Depends(get_current_user),
):
    """Create a dashboard configuration."""
    tenant_id = current_user["tenant_id"]
    user_id = current_user.get("sub", "unknown")
    
    # If is_default, unset other defaults
    if config.is_default:
        await db.execute(
            select(DashboardConfig).where(
                DashboardConfig.tenant_id == tenant_id,
                DashboardConfig.user_id == user_id,
                DashboardConfig.is_default == True,
            )
        )
        # Would update existing defaults to False
    
    dashboard_config = DashboardConfig(
        tenant_id=tenant_id,
        user_id=user_id,
        config_name=config.config_name,
        widgets=config.widgets,
        default_period=config.default_period,
        custom_period_start=config.custom_period_start,
        custom_period_end=config.custom_period_end,
        chart_type=config.chart_type,
        currency=config.currency,
        is_default=config.is_default,
    )
    
    db.add(dashboard_config)
    await db.commit()
    await db.refresh(dashboard_config)
    
    return dashboard_config


@router.get("/dashboard-configs", response_model=DashboardConfigListResponse)
async def list_dashboard_configs(
    limit: int = Query(20, ge=1, le=50),
    offset: int = Query(0, ge=0),
    db: AsyncSession = Depends(get_db_session),
    current_user: dict = Depends(get_current_user),
):
    """List dashboard configurations for current user."""
    tenant_id = current_user["tenant_id"]
    user_id = current_user.get("sub", "unknown")
    
    query = select(DashboardConfig).where(
        DashboardConfig.tenant_id == tenant_id,
        DashboardConfig.user_id == user_id,
    ).order_by(DashboardConfig.is_default.desc(), DashboardConfig.updated_at.desc())
    
    count_query = select(func.count()).select_from(query.subquery())
    total = (await db.execute(count_query)).scalar_one()
    
    query = query.limit(limit).offset(offset)
    result = await db.execute(query)
    configs = result.scalars().all()
    
    return DashboardConfigListResponse(
        configs=[DashboardConfigRead.model_validate(c) for c in configs],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.get("/dashboard-configs/{config_id}", response_model=DashboardConfigRead)
async def get_dashboard_config(
    config_id: str,
    db: AsyncSession = Depends(get_db_session),
    current_user: dict = Depends(get_current_user),
):
    """Get a specific dashboard configuration."""
    tenant_id = current_user["tenant_id"]
    user_id = current_user.get("sub", "unknown")
    
    result = await db.execute(
        select(DashboardConfig).where(
            DashboardConfig.id == config_id,
            DashboardConfig.tenant_id == tenant_id,
            DashboardConfig.user_id == user_id,
        )
    )
    config = result.scalar_one_or_none()
    
    if not config:
        raise HTTPException(status_code=404, detail="Dashboard config not found")
    
    return config


@router.patch("/dashboard-configs/{config_id}", response_model=DashboardConfigRead)
async def update_dashboard_config(
    config_id: str,
    update: DashboardConfigUpdate,
    db: AsyncSession = Depends(get_db_session),
    current_user: dict = Depends(get_current_user),
):
    """Update a dashboard configuration."""
    tenant_id = current_user["tenant_id"]
    user_id = current_user.get("sub", "unknown")
    
    result = await db.execute(
        select(DashboardConfig).where(
            DashboardConfig.id == config_id,
            DashboardConfig.tenant_id == tenant_id,
            DashboardConfig.user_id == user_id,
        )
    )
    config = result.scalar_one_or_none()
    
    if not config:
        raise HTTPException(status_code=404, detail="Dashboard config not found")
    
    # If setting is_default, unset others
    if update.is_default:
        # Would update other configs for this user
        pass
    
    for key, value in update.model_dump(exclude_unset=True).items():
        setattr(config, key, value)
    
    config.updated_at = datetime.now(timezone.utc)
    
    await db.commit()
    await db.refresh(config)
    
    return config


@router.delete("/dashboard-configs/{config_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_dashboard_config(
    config_id: str,
    db: AsyncSession = Depends(get_db_session),
    current_user: dict = Depends(get_current_user),
):
    """Delete a dashboard configuration."""
    tenant_id = current_user["tenant_id"]
    user_id = current_user.get("sub", "unknown")
    
    result = await db.execute(
        select(DashboardConfig).where(
            DashboardConfig.id == config_id,
            DashboardConfig.tenant_id == tenant_id,
            DashboardConfig.user_id == user_id,
        )
    )
    config = result.scalar_one_or_none()
    
    if not config:
        raise HTTPException(status_code=404, detail="Dashboard config not found")
    
    if config.is_default:
        raise HTTPException(status_code=400, detail="Cannot delete default config")
    
    await db.delete(config)
    await db.commit()


# =============================================================================
# Verification/Recomputation Endpoints
# =============================================================================

@router.post("/verify/{analytics_id}")
async def verify_analytics(
    analytics_id: str,
    db: AsyncSession = Depends(get_db_session),
    current_user: dict = Depends(get_current_user),
):
    """Verify analytics by recomputing from source records."""
    tenant_id = current_user["tenant_id"]
    
    result = await db.execute(
        select(RevenueAnalytics).where(
            RevenueAnalytics.id == analytics_id,
            RevenueAnalytics.tenant_id == tenant_id,
        )
    )
    analytics = result.scalar_one_or_none()
    
    if not analytics:
        raise HTTPException(status_code=404, detail="Analytics not found")
    
    # Recompute
    financial = await _compute_financial_summary(db, tenant_id, analytics.period_start, analytics.period_end)
    recurring = await _compute_recurring_revenue_summary(db, tenant_id, analytics.period_start, analytics.period_end)
    funnel = await _compute_conversion_funnel(db, tenant_id, analytics.period_start, analytics.period_end)
    
    mismatches = []
    
    if financial.gross_collections_cents != analytics.gross_collections_cents:
        mismatches.append({
            "field": "gross_collections_cents",
            "stored": analytics.gross_collections_cents,
            "computed": financial.gross_collections_cents,
        })
    
    if financial.refunds_cents != analytics.refunds_cents:
        mismatches.append({
            "field": "refunds_cents",
            "stored": analytics.refunds_cents,
            "computed": financial.refunds_cents,
        })
    
    if financial.net_collections_cents != analytics.net_collections_cents:
        mismatches.append({
            "field": "net_collections_cents",
            "stored": analytics.net_collections_cents,
            "computed": financial.net_collections_cents,
        })
    
    if recurring.current_mrr_cents != analytics.mrr_cents:
        mismatches.append({
            "field": "mrr_cents",
            "stored": analytics.mrr_cents,
            "computed": recurring.current_mrr_cents,
        })
    
    return {
        "analytics_id": analytics_id,
        "verified_at": datetime.now(timezone.utc).isoformat(),
        "matches": len(mismatches) == 0,
        "mismatches": mismatches,
    }