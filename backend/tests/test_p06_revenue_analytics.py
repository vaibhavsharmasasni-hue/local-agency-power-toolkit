"""P-06: Revenue Analytics Intelligence acceptance tests."""

import pytest
from datetime import datetime, timezone, timedelta
from decimal import Decimal
from unittest.mock import AsyncMock, MagicMock, patch

from sqlalchemy import select, func

from app.models.payment import (
    PaymentTransaction,
    RevenueLedgerEntry,
    RefundRequest,
    Invoice,
    CommissionCalculation,
    CustomerSubscription,
    SubscriptionPlan,
    RevenueAnalytics,
    RevenueAttribution,
    RecurringRevenueMetrics,
    ConversionMetrics,
    DashboardConfig,
)
from app.models.client_company import ClientCompany
from app.models.reviewer_account import ReviewerAccount
from app.models.lead import Lead
from app.models.deal import Deal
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
    RevenueBreakdownResponse,
    RecurringRevenueSummaryResponse,
    ConversionFunnelResponse,
    ComputeAnalyticsRequest,
)


# =============================================================================
# Fixtures
# =============================================================================

@pytest.fixture
def tenant_id():
    return "tenant_p06_test"


@pytest.fixture
def user_id():
    return "user_p06_test"


@pytest.fixture
def mock_db_session():
    """Create a mock database session that simulates flush/commit behavior."""
    from unittest.mock import AsyncMock, MagicMock
    session = AsyncMock()
    
    added_objects = []
    
    def mock_add(obj):
        added_objects.append(obj)
    
    async def mock_flush():
        for obj in added_objects:
            if hasattr(obj, 'id') and obj.id is None:
                import uuid
                obj.id = str(uuid.uuid4())
            if hasattr(obj, 'created_at') and obj.created_at is None:
                from datetime import datetime, timezone
                obj.created_at = datetime.now(timezone.utc)
            if hasattr(obj, 'payment_metadata') and obj.payment_metadata is None:
                obj.payment_metadata = {}
            if hasattr(obj, 'details') and obj.details is None:
                obj.details = {}
            if hasattr(obj, 'running_balance_cents') and obj.running_balance_cents is None:
                obj.running_balance_cents = 0
    
    async def mock_commit():
        await mock_flush()
    
    async def mock_refresh(obj):
        if hasattr(obj, 'id') and obj.id is None:
            import uuid
            obj.id = str(uuid.uuid4())
        if hasattr(obj, 'created_at') and obj.created_at is None:
            from datetime import datetime, timezone
            obj.created_at = datetime.now(timezone.utc)
    
    session.add = MagicMock(side_effect=mock_add)
    session.flush = AsyncMock(side_effect=mock_flush)
    session.commit = AsyncMock(side_effect=mock_commit)
    session.refresh = AsyncMock(side_effect=mock_refresh)
    session.rollback = AsyncMock()
    
    result = MagicMock()
    result.scalar_one_or_none.return_value = None
    result.scalars.return_value.all.return_value = []
    session.execute.return_value = result
    
    return session


@pytest.fixture
def mock_tenant(tenant_id: str):
    """Create a test tenant."""
    return ClientCompany(
        id=tenant_id,
        name="P-06 Test Company",
        industry="Technology",
        website="https://test.com",
        product_service_description="Test product",
        status="active",
        is_active=True,
        is_deleted=False,
    )


@pytest.fixture
def mock_user(user_id: str, tenant_id: str):
    """Create a test user."""
    return ReviewerAccount(
        id=user_id,
        client_company_id=tenant_id,
        username="p06user",
        password_hash="hashed_password",
        role="ADMIN",
        is_active=True,
    )


@pytest.fixture
def mock_payment(tenant_id: str):
    """Create a completed payment transaction for testing."""
    payment = PaymentTransaction(
        id="payment_001",
        tenant_id=tenant_id,
        amount_cents=10000,
        currency="INR",
        status="COMPLETED",
        provider="SIMULATED",
        provider_transaction_id="txn_p06_001",
        idempotency_key="idem_payment_001",
        completed_at=datetime.now(timezone.utc) - timedelta(days=5),
        payment_metadata={}
    )
    return payment


@pytest.fixture
def mock_refund(tenant_id: str, mock_payment):
    """Create a completed refund request."""
    refund = RefundRequest(
        id="refund_001",
        tenant_id=tenant_id,
        payment_transaction_id=mock_payment.id,
        amount_cents=2000,
        currency="INR",
        status="COMPLETED",
        refund_type="PARTIAL",
        reason="Test refund",
        idempotency_key="idem_refund_001",
        requested_by="user_001",
        requested_at=datetime.now(timezone.utc) - timedelta(days=10),
        completed_at=datetime.now(timezone.utc) - timedelta(days=3),
        payment_metadata={}
    )
    return refund


@pytest.fixture
def mock_invoice(tenant_id: str):
    """Create an open invoice."""
    invoice = Invoice(
        id="invoice_001",
        subscription_id="sub_001",
        tenant_id=tenant_id,
        amount_cents=5000,
        currency="INR",
        status="OPEN",
        invoice_number="INV-001",
        period_start=datetime.now(timezone.utc) - timedelta(days=30),
        period_end=datetime.now(timezone.utc),
        due_date=datetime.now(timezone.utc) + timedelta(days=30),
    )
    return invoice


@pytest.fixture
def mock_commission(tenant_id: str, mock_payment):
    """Create an approved commission."""
    commission = CommissionCalculation(
        id="commission_001",
        tenant_id=tenant_id,
        rule_id="rule_001",
        payment_transaction_id=mock_payment.id,
        gross_amount_cents=10000,
        commission_amount_cents=1000,
        split_details={"agent": 1000},
        status="APPROVED",
        calculated_at=datetime.now(timezone.utc) - timedelta(days=2),
    )
    return commission


@pytest.fixture
def mock_subscription(tenant_id: str):
    """Create an active subscription."""
    subscription = CustomerSubscription(
        id="sub_001",
        tenant_id=tenant_id,
        plan_id="plan_001",
        status="ACTIVE",
        current_period_start=datetime.now(timezone.utc) - timedelta(days=15),
        current_period_end=datetime.now(timezone.utc) + timedelta(days=15),
        payment_metadata={}
    )
    return subscription


@pytest.fixture
def mock_lead(tenant_id: str):
    """Create a test lead."""
    lead = Lead(
        id="lead_001",
        client_company_id=tenant_id,
        prospect_company_id="prospect_001",
        source="manual",
        lead_stage="qualified",
        created_at=datetime.now(timezone.utc) - timedelta(days=10),
    )
    return lead


@pytest.fixture
def mock_deal(tenant_id: str):
    """Create a test deal."""
    deal = Deal(
        id="deal_001",
        client_company_id=tenant_id,
        lead_id="lead_001",
        deal_stage="won",
        created_at=datetime.now(timezone.utc) - timedelta(days=20),
        updated_at=datetime.now(timezone.utc) - timedelta(days=2),
    )
    return deal


# =============================================================================
# Helper: Create current_user for auth
# =============================================================================

def create_current_user(tenant_id: str, user_id: str) -> dict:
    return {"tenant_id": tenant_id, "sub": user_id, "role": "ADMIN"}


# =============================================================================
# Helper: Mock execute result
# =============================================================================

class MockExecuteResult:
    def __init__(self, scalar_value=None, scalars_list=None):
        self._scalar_value = scalar_value
        self._scalars_list = scalars_list or []
    
    def scalar_one_or_none(self):
        return self._scalar_value
    
    def scalar_one(self):
        return self._scalar_value
    
    def one(self):
        return self._scalar_value
    
    def scalars(self):
        class MockScalars:
            def __init__(self, items):
                self._items = items
            def all(self):
                return self._items
            def first(self):
                return self._items[0] if self._items else None
        return MockScalars(self._scalars_list)


# =============================================================================
# Tests: Financial Summary
# =============================================================================

@pytest.mark.asyncio
async def test_financial_summary_computes_correctly(
    mock_db_session, mock_tenant, mock_user, mock_payment, mock_refund, mock_invoice, mock_commission
):
    """Test that financial summary correctly computes from source records."""
    from app.api.v1.analytics import _compute_financial_summary
    
    current_user = create_current_user(mock_tenant.id, mock_user.id)
    period_start = datetime.now(timezone.utc) - timedelta(days=30)
    period_end = datetime.now(timezone.utc)
    
    # Mock payments
    mock_payment.completed_at = period_start + timedelta(days=5)
    mock_db_session.execute.return_value = MockExecuteResult(scalar_value=10000)
    
    # Mock refunds
    mock_refund.completed_at = period_start + timedelta(days=10)
    mock_db_session.execute.side_effect = [
        MockExecuteResult(scalar_value=10000),  # gross collections
        MockExecuteResult(scalar_value=2000),   # refunds
        MockExecuteResult(scalar_value=5000),   # outstanding invoices
        MockExecuteResult(scalar_value=1000),   # commission liability
        MockExecuteResult(scalar_value=500),    # commission paid
    ]
    
    result = await _compute_financial_summary(mock_db_session, mock_tenant.id, period_start, period_end)
    
    assert result.gross_collections_cents == 10000
    assert result.refunds_cents == 2000
    assert result.net_collections_cents == 8000
    assert result.outstanding_invoices_cents == 5000
    assert result.commission_liability_cents == 1000
    assert result.commission_paid_cents == 500


@pytest.mark.asyncio
async def test_financial_summary_empty_period(mock_db_session, mock_tenant, mock_user):
    """Test financial summary with no data in period."""
    from app.api.v1.analytics import _compute_financial_summary
    
    current_user = create_current_user(mock_tenant.id, mock_user.id)
    period_start = datetime.now(timezone.utc) - timedelta(days=30)
    period_end = datetime.now(timezone.utc)
    
    mock_db_session.execute.return_value = MockExecuteResult(scalar_value=0)
    
    result = await _compute_financial_summary(mock_db_session, mock_tenant.id, period_start, period_end)
    
    assert result.gross_collections_cents == 0
    assert result.refunds_cents == 0
    assert result.net_collections_cents == 0
    assert result.outstanding_invoices_cents == 0
    assert result.commission_liability_cents == 0
    assert result.commission_paid_cents == 0


# =============================================================================
# Tests: Revenue Trend
# =============================================================================

@pytest.mark.asyncio
async def test_revenue_trend_daily_granularity(mock_db_session, mock_tenant, mock_user, mock_payment):
    """Test revenue trend with daily granularity."""
    from app.api.v1.analytics import _compute_revenue_trend
    
    period_start = datetime.now(timezone.utc) - timedelta(days=7)
    period_end = datetime.now(timezone.utc)
    
    mock_payment.completed_at = period_start + timedelta(days=3)
    mock_db_session.execute.return_value = MockExecuteResult(scalar_value=10000)
    
    result = await _compute_revenue_trend(mock_db_session, mock_tenant.id, period_start, period_end, "DAILY")
    
    assert result.granularity == "DAILY"
    assert len(result.trend) == 8  # 7 days + 1
    for point in result.trend:
        assert hasattr(point, 'period')
        assert hasattr(point, 'gross_collections_cents')
        assert hasattr(point, 'net_collections_cents')


@pytest.mark.asyncio
async def test_revenue_trend_monthly_granularity(mock_db_session, mock_tenant, mock_user, mock_payment):
    """Test revenue trend with monthly granularity."""
    from app.api.v1.analytics import _compute_revenue_trend
    
    period_start = datetime.now(timezone.utc) - timedelta(days=90)
    period_end = datetime.now(timezone.utc)
    
    mock_payment.completed_at = period_start + timedelta(days=30)
    mock_db_session.execute.return_value = MockExecuteResult(scalar_value=10000)
    
    result = await _compute_revenue_trend(mock_db_session, mock_tenant.id, period_start, period_end, "MONTHLY")
    
    assert result.granularity == "MONTHLY"
    assert len(result.trend) >= 3


# =============================================================================
# Tests: Recurring Revenue
# =============================================================================

@pytest.mark.asyncio
async def test_recurring_revenue_summary_computes_correctly(
    mock_db_session, mock_tenant, mock_user, mock_subscription
):
    """Test recurring revenue summary from subscriptions."""
    from app.api.v1.analytics import _compute_recurring_revenue_summary
    
    period_start = datetime.now(timezone.utc) - timedelta(days=30)
    period_end = datetime.now(timezone.utc)
    
    # Mock active subscriptions
    mock_db_session.execute.side_effect = [
        MockExecuteResult(scalar_value=(3000, 1)),  # active mrr and count
        MockExecuteResult(scalar_value=(0, 0)),     # churned
        MockExecuteResult(scalar_value=5000),       # new mrr
    ]
    
    result = await _compute_recurring_revenue_summary(mock_db_session, mock_tenant.id, period_start, period_end)
    
    assert result.current_mrr_cents == 3000
    assert result.current_arr_cents == 36000
    assert result.active_subscriptions == 1
    assert result.new_mrr_cents == 5000


@pytest.mark.asyncio
async def test_recurring_revenue_with_churn(mock_db_session, mock_tenant, mock_user, mock_subscription):
    """Test recurring revenue with churned subscriptions."""
    from app.api.v1.analytics import _compute_recurring_revenue_summary
    
    period_start = datetime.now(timezone.utc) - timedelta(days=30)
    period_end = datetime.now(timezone.utc)
    
    mock_db_session.execute.side_effect = [
        MockExecuteResult(scalar_value=(10000, 2)),  # active mrr and count
        MockExecuteResult(scalar_value=(2000, 1)),   # churned mrr and count
        MockExecuteResult(scalar_value=3000),        # new mrr
    ]
    
    result = await _compute_recurring_revenue_summary(mock_db_session, mock_tenant.id, period_start, period_end)
    
    assert result.current_mrr_cents == 10000
    assert result.churned_mrr_cents == 2000
    assert result.churned_subscriptions == 1
    assert result.net_new_mrr_cents == 1000  # 3000 new - 2000 churned


# =============================================================================
# Tests: Conversion Funnel
# =============================================================================

@pytest.mark.asyncio
async def test_conversion_funnel_computes_correctly(
    mock_db_session, mock_tenant, mock_user, mock_lead, mock_deal
):
    """Test conversion funnel from CRM data."""
    from app.api.v1.analytics import _compute_conversion_funnel
    
    period_start = datetime.now(timezone.utc) - timedelta(days=30)
    period_end = datetime.now(timezone.utc)
    
    mock_lead.created_at = period_start + timedelta(days=5)
    mock_deal.created_at = period_start + timedelta(days=10)
    mock_deal.updated_at = period_start + timedelta(days=25)
    
    mock_db_session.execute.side_effect = [
        MockExecuteResult(scalar_value=100),  # leads
        MockExecuteResult(scalar_value=30),   # mqls
        MockExecuteResult(scalar_value=20),   # sqls
        MockExecuteResult(scalar_value=15),   # opportunities
        MockExecuteResult(scalar_value=10),   # proposals
        MockExecuteResult(scalar_value=5),    # closed won
        MockExecuteResult(scalar_value=3),    # closed lost
    ]
    
    result = await _compute_conversion_funnel(mock_db_session, mock_tenant.id, period_start, period_end)
    
    assert result.leads == 100
    assert result.mqls == 30
    assert result.sqls == 20
    assert result.opportunities == 15
    assert result.proposals_sent == 10
    assert result.closed_won == 5
    assert result.closed_lost == 3
    
    # Check rates
    assert result.lead_to_mql_rate == 30.0
    assert result.mql_to_sql_rate == 66.67
    assert result.sql_to_opportunity_rate == 75.0
    assert result.opportunity_to_proposal_rate == 66.67
    assert result.proposal_to_win_rate == 50.0
    assert result.overall_conversion_rate == 5.0


# =============================================================================
# Tests: Real-time Dashboard Endpoints
# =============================================================================

@pytest.mark.asyncio
async def test_get_financial_summary_endpoint(
    mock_db_session, mock_tenant, mock_user, mock_payment, mock_refund, mock_invoice, mock_commission
):
    """Test /analytics/financial-summary endpoint."""
    from app.api.v1.analytics import get_financial_summary
    
    current_user = create_current_user(mock_tenant.id, mock_user.id)
    
    # Mock the helper function
    with patch('app.api.v1.analytics._compute_financial_summary') as mock_compute:
        mock_compute.return_value = FinancialSummaryResponse(
            gross_collections_cents=10000,
            refunds_cents=2000,
            net_collections_cents=8000,
            outstanding_invoices_cents=5000,
            commission_liability_cents=1000,
            commission_paid_cents=500,
            currency="INR",
            period_start=datetime.now(timezone.utc) - timedelta(days=30),
            period_end=datetime.now(timezone.utc),
            computed_at=datetime.now(timezone.utc),
        )
        
        result = await get_financial_summary("THIS_MONTH", None, None, mock_db_session, current_user)
        
        assert result.gross_collections_cents == 10000
        assert result.net_collections_cents == 8000
        assert result.currency == "INR"


@pytest.mark.asyncio
async def test_get_revenue_trend_endpoint(mock_db_session, mock_tenant, mock_user):
    """Test /analytics/revenue-trend endpoint."""
    from app.api.v1.analytics import get_revenue_trend
    
    current_user = create_current_user(mock_tenant.id, mock_user.id)
    
    with patch('app.api.v1.analytics._compute_revenue_trend') as mock_compute:
        mock_compute.return_value = RevenueTrendResponse(
            trend=[
                {"period": "2024-01-01", "gross_collections_cents": 5000, "refunds_cents": 0, "net_collections_cents": 5000, "mrr_cents": 10000, "arr_cents": 120000},
            ],
            period_start=datetime.now(timezone.utc) - timedelta(days=30),
            period_end=datetime.now(timezone.utc),
            granularity="DAILY",
        )
        
        result = await get_revenue_trend("THIS_MONTH", "DAILY", None, None, mock_db_session, current_user)
        
        assert result.granularity == "DAILY"
        assert len(result.trend) == 1


@pytest.mark.asyncio
async def test_get_recurring_revenue_endpoint(mock_db_session, mock_tenant, mock_user):
    """Test /analytics/recurring-revenue endpoint."""
    from app.api.v1.analytics import get_recurring_revenue
    
    current_user = create_current_user(mock_tenant.id, mock_user.id)
    
    with patch('app.api.v1.analytics._compute_recurring_revenue_summary') as mock_compute:
        mock_compute.return_value = RecurringRevenueSummaryResponse(
            current_mrr_cents=10000,
            current_arr_cents=120000,
            new_mrr_cents=2000,
            expansion_mrr_cents=500,
            contraction_mrr_cents=300,
            churned_mrr_cents=1000,
            net_new_mrr_cents=1200,
            mrr_growth_rate=12.0,
            active_subscriptions=5,
            churned_subscriptions=1,
        )
        
        result = await get_recurring_revenue("THIS_MONTH", None, None, mock_db_session, current_user)
        
        assert result.current_mrr_cents == 10000
        assert result.mrr_growth_rate == 12.0


@pytest.mark.asyncio
async def test_get_conversion_funnel_endpoint(mock_db_session, mock_tenant, mock_user):
    """Test /analytics/conversion-funnel endpoint."""
    from app.api.v1.analytics import get_conversion_funnel
    
    current_user = create_current_user(mock_tenant.id, mock_user.id)
    
    with patch('app.api.v1.analytics._compute_conversion_funnel') as mock_compute:
        mock_compute.return_value = ConversionFunnelResponse(
            visitors=1000,
            leads=100,
            mqls=30,
            sqls=20,
            opportunities=15,
            proposals_sent=10,
            closed_won=5,
            closed_lost=3,
            visitor_to_lead_rate=10.0,
            lead_to_mql_rate=30.0,
            mql_to_sql_rate=66.67,
            sql_to_opportunity_rate=75.0,
            opportunity_to_proposal_rate=66.67,
            proposal_to_win_rate=50.0,
            overall_conversion_rate=5.0,
            avg_sales_cycle_days=30.0,
            conversion_by_source=[],
            conversion_by_campaign=[],
        )
        
        result = await get_conversion_funnel("THIS_MONTH", None, None, mock_db_session, current_user)
        
        assert result.leads == 100
        assert result.overall_conversion_rate == 5.0


# =============================================================================
# Tests: Pre-computed Analytics
# =============================================================================

@pytest.mark.asyncio
async def test_compute_analytics_creates_new(mock_db_session, mock_tenant, mock_user, mock_payment, mock_refund, mock_invoice, mock_commission, mock_subscription, mock_lead, mock_deal):
    """Test /analytics/compute creates new analytics record."""
    from app.api.v1.analytics import compute_analytics
    
    current_user = create_current_user(mock_tenant.id, mock_user.id)
    
    period_start = datetime.now(timezone.utc) - timedelta(days=30)
    period_end = datetime.now(timezone.utc)
    
    request = ComputeAnalyticsRequest(
        period_start=period_start,
        period_end=period_end,
        granularity="MONTHLY",
        force_recompute=False,
    )
    
    # Mock all helper functions
    with patch('app.api.v1.analytics._compute_financial_summary') as mock_financial, \
         patch('app.api.v1.analytics._compute_recurring_revenue_summary') as mock_recurring, \
         patch('app.api.v1.analytics._compute_conversion_funnel') as mock_funnel, \
         patch('app.api.v1.analytics._compute_revenue_breakdown') as mock_breakdown:
        
        mock_financial.return_value = FinancialSummaryResponse(
            gross_collections_cents=10000, refunds_cents=2000, net_collections_cents=8000,
            outstanding_invoices_cents=5000, commission_liability_cents=1000, commission_paid_cents=500,
            currency="INR", period_start=period_start, period_end=period_end, computed_at=datetime.now(timezone.utc)
        )
        mock_recurring.return_value = RecurringRevenueSummaryResponse(
            current_mrr_cents=3000, current_arr_cents=36000, new_mrr_cents=500, expansion_mrr_cents=0,
            contraction_mrr_cents=0, churned_mrr_cents=0, net_new_mrr_cents=500, mrr_growth_rate=16.67,
            active_subscriptions=1, churned_subscriptions=0
        )
        mock_funnel.return_value = ConversionFunnelResponse(
            visitors=0, leads=10, mqls=5, sqls=3, opportunities=2, proposals_sent=1,
            closed_won=1, closed_lost=0, visitor_to_lead_rate=0, lead_to_mql_rate=50,
            mql_to_sql_rate=60, sql_to_opportunity_rate=66.67, opportunity_to_proposal_rate=50,
            proposal_to_win_rate=100, overall_conversion_rate=10, avg_sales_cycle_days=30,
            conversion_by_source=[], conversion_by_campaign=[]
        )
        mock_breakdown.return_value = RevenueBreakdownResponse(
            by_source=[], by_channel=[], by_campaign=[], by_product=[]
        )
        
        # No existing analytics
        mock_db_session.execute.return_value = MockExecuteResult(scalar_value=None)
        
        result = await compute_analytics(request, mock_db_session, current_user)
        
        assert result.gross_collections_cents == 10000
        assert result.mrr_cents == 3000
        assert result.leads_count == 10


@pytest.mark.asyncio
async def test_compute_analytics_updates_existing(mock_db_session, mock_tenant, mock_user):
    """Test /analytics/compute updates existing record when force_recompute=True."""
    from app.api.v1.analytics import compute_analytics
    
    current_user = create_current_user(mock_tenant.id, mock_user.id)
    
    period_start = datetime.now(timezone.utc) - timedelta(days=30)
    period_end = datetime.now(timezone.utc)
    
    # Existing analytics
    existing = RevenueAnalytics(
        id="analytics_001",
        tenant_id=mock_tenant.id,
        period_start=period_start,
        period_end=period_end,
        granularity="MONTHLY",
        gross_collections_cents=5000,  # Old value
        computed_at=datetime.now(timezone.utc) - timedelta(hours=1),
    )
    
    request = ComputeAnalyticsRequest(
        period_start=period_start,
        period_end=period_end,
        granularity="MONTHLY",
        force_recompute=True,
    )
    
    with patch('app.api.v1.analytics._compute_financial_summary') as mock_financial, \
         patch('app.api.v1.analytics._compute_recurring_revenue_summary') as mock_recurring, \
         patch('app.api.v1.analytics._compute_conversion_funnel') as mock_funnel, \
         patch('app.api.v1.analytics._compute_revenue_breakdown') as mock_breakdown:
        
        mock_financial.return_value = FinancialSummaryResponse(
            gross_collections_cents=10000, refunds_cents=0, net_collections_cents=10000,
            outstanding_invoices_cents=0, commission_liability_cents=0, commission_paid_cents=0,
            currency="INR", period_start=period_start, period_end=period_end, computed_at=datetime.now(timezone.utc)
        )
        mock_recurring.return_value = RecurringRevenueSummaryResponse(
            current_mrr_cents=3000, current_arr_cents=36000, new_mrr_cents=0, expansion_mrr_cents=0,
            contraction_mrr_cents=0, churned_mrr_cents=0, net_new_mrr_cents=0, mrr_growth_rate=0,
            active_subscriptions=1, churned_subscriptions=0
        )
        mock_funnel.return_value = ConversionFunnelResponse(
            visitors=0, leads=0, mqls=0, sqls=0, opportunities=0, proposals_sent=0,
            closed_won=0, closed_lost=0, visitor_to_lead_rate=0, lead_to_mql_rate=0,
            mql_to_sql_rate=0, sql_to_opportunity_rate=0, opportunity_to_proposal_rate=0,
            proposal_to_win_rate=0, overall_conversion_rate=0, avg_sales_cycle_days=0,
            conversion_by_source=[], conversion_by_campaign=[]
        )
        mock_breakdown.return_value = RevenueBreakdownResponse(
            by_source=[], by_channel=[], by_campaign=[], by_product=[]
        )
        
        mock_db_session.execute.return_value = MockExecuteResult(scalar_value=existing)
        
        result = await compute_analytics(request, mock_db_session, current_user)
        
        assert result.gross_collections_cents == 10000  # Updated value
        assert result.id == "analytics_001"


@pytest.mark.asyncio
async def test_list_analytics(mock_db_session, mock_tenant, mock_user):
    """Test /analytics/list endpoint."""
    from app.api.v1.analytics import list_analytics
    
    current_user = create_current_user(mock_tenant.id, mock_user.id)
    
    base_time = datetime.now(timezone.utc)
    mock_analytics = [
        RevenueAnalytics(
            id=f"analytics_{i}",
            tenant_id=mock_tenant.id,
            period_start=base_time - timedelta(days=30*i),
            period_end=base_time - timedelta(days=30*(i-1)),
            granularity="MONTHLY",
            gross_collections_cents=10000 * (i+1),
            refunds_cents=0,
            net_collections_cents=10000 * (i+1),
            outstanding_invoices_cents=0,
            commission_liability_cents=0,
            commission_paid_cents=0,
            revenue_by_source={},
            revenue_by_channel={},
            revenue_by_campaign={},
            revenue_by_product={},
            mrr_cents=0,
            arr_cents=0,
            new_mrr_cents=0,
            expansion_mrr_cents=0,
            contraction_mrr_cents=0,
            churned_mrr_cents=0,
            net_new_mrr_cents=0,
            leads_count=0,
            qualified_leads_count=0,
            opportunities_count=0,
            closed_won_count=0,
            closed_lost_count=0,
            lead_to_opportunity_rate=0.0,
            opportunity_to_win_rate=0.0,
            overall_conversion_rate=0.0,
            avg_deal_size_cents=0,
            avg_sales_cycle_days=0.0,
            computed_at=base_time,
            computation_metadata={}
        )
        for i in range(3)
    ]
    
    mock_db_session.execute.return_value = MockExecuteResult(scalars_list=mock_analytics, scalar_value=3)
    
    result = await list_analytics(None, None, None, 50, 0, mock_db_session, current_user)
    
    assert result.total == 3
    assert len(result.analytics) == 3


# =============================================================================
# Tests: Revenue Attribution
# =============================================================================

@pytest.mark.asyncio
async def test_list_attribution(mock_db_session, mock_tenant, mock_user):
    """Test /analytics/attribution endpoint."""
    from app.api.v1.analytics import list_attribution
    
    current_user = create_current_user(mock_tenant.id, mock_user.id)
    
    mock_attributions = [
        RevenueAttribution(
            id=f"attr_{i}",
            tenant_id=mock_tenant.id,
            payment_transaction_id=f"payment_{i}",
            attribution_source="ORGANIC" if i % 2 == 0 else "PAID_SEARCH",
            attribution_channel="INBOUND",
            campaign_id=None,
            product_service_id=None,
            amount_cents=5000 * (i+1),
            currency="INR",
            attribution_date=datetime.now(timezone.utc) - timedelta(days=i),
            touchpoints={},
            computed_at=datetime.now(timezone.utc),
        )
        for i in range(5)
    ]
    
    mock_db_session.execute.return_value = MockExecuteResult(scalars_list=mock_attributions, scalar_value=5)
    
    result = await list_attribution(None, None, None, None, None, 50, 0, mock_db_session, current_user)
    
    assert result.total == 5
    assert len(result.attributions) == 5


@pytest.mark.asyncio
async def test_list_attribution_filtered(mock_db_session, mock_tenant, mock_user):
    """Test /analytics/attribution with filters."""
    from app.api.v1.analytics import list_attribution
    
    current_user = create_current_user(mock_tenant.id, mock_user.id)
    
    mock_attributions = [
        RevenueAttribution(
            id="attr_1",
            tenant_id=mock_tenant.id,
            payment_transaction_id="payment_1",
            attribution_source="ORGANIC",
            attribution_channel="INBOUND",
            campaign_id=None,
            product_service_id=None,
            amount_cents=5000,
            currency="INR",
            attribution_date=datetime.now(timezone.utc),
            touchpoints={},
            computed_at=datetime.now(timezone.utc),
        )
    ]
    
    mock_db_session.execute.return_value = MockExecuteResult(scalars_list=mock_attributions, scalar_value=1)
    
    result = await list_attribution("ORGANIC", None, None, None, None, 50, 0, mock_db_session, current_user)
    
    assert result.total == 1
    assert result.attributions[0].attribution_source == "ORGANIC"


# =============================================================================
# Tests: Recurring Revenue Metrics
# =============================================================================

@pytest.mark.asyncio
async def test_list_recurring_revenue(mock_db_session, mock_tenant, mock_user):
    """Test /analytics/recurring-revenue/list endpoint."""
    from app.api.v1.analytics import list_recurring_revenue
    
    current_user = create_current_user(mock_tenant.id, mock_user.id)
    
    mock_metrics = [
        RecurringRevenueMetrics(
            id=f"rr_{i}",
            tenant_id=mock_tenant.id,
            subscription_id=f"sub_{i}",
            period_start=datetime.now(timezone.utc) - timedelta(days=30),
            period_end=datetime.now(timezone.utc),
            mrr_cents=3000 * (i+1),
            arr_cents=36000 * (i+1),
            status="ACTIVE",
            previous_mrr_cents=3000 * i,
            change_type="NEW" if i == 0 else "NO_CHANGE",
            change_amount_cents=3000 if i == 0 else 0,
            computed_at=datetime.now(timezone.utc),
        )
        for i in range(3)
    ]
    
    mock_db_session.execute.return_value = MockExecuteResult(scalars_list=mock_metrics, scalar_value=3)
    
    result = await list_recurring_revenue(None, None, None, None, None, 50, 0, mock_db_session, current_user)
    
    assert result.total == 3
    assert len(result.metrics) == 3


# =============================================================================
# Tests: Conversion Metrics
# =============================================================================

@pytest.mark.asyncio
async def test_list_conversion_metrics(mock_db_session, mock_tenant, mock_user):
    """Test /analytics/conversion-metrics endpoint."""
    from app.api.v1.analytics import list_conversion_metrics
    
    current_user = create_current_user(mock_tenant.id, mock_user.id)
    
    mock_metrics = [
        ConversionMetrics(
            id=f"cm_{i}",
            tenant_id=mock_tenant.id,
            period_start=datetime.now(timezone.utc) - timedelta(days=30),
            period_end=datetime.now(timezone.utc),
            granularity="MONTHLY",
            visitors_count=1000,
            leads_count=100,
            mql_count=30,
            sql_count=20,
            opportunities_count=15,
            proposals_sent_count=10,
            closed_won_count=5,
            closed_lost_count=3,
            visitor_to_lead_rate=0.1,
            lead_to_mql_rate=0.3,
            mql_to_sql_rate=0.67,
            sql_to_opportunity_rate=0.75,
            opportunity_to_proposal_rate=0.67,
            proposal_to_win_rate=0.5,
            overall_conversion_rate=0.05,
            avg_time_lead_to_mql_days=5.0,
            avg_time_mql_to_sql_days=3.0,
            avg_time_sql_to_opportunity_days=7.0,
            avg_time_opportunity_to_close_days=15.0,
            avg_sales_cycle_days=30.0,
            conversion_by_source={},
            conversion_by_campaign={},
            computed_at=datetime.now(timezone.utc),
        )
        for i in range(2)
    ]
    
    mock_db_session.execute.return_value = MockExecuteResult(scalars_list=mock_metrics, scalar_value=2)
    
    result = await list_conversion_metrics(None, None, None, 50, 0, mock_db_session, current_user)
    
    assert result.total == 2
    assert len(result.metrics) == 2


# =============================================================================
# Tests: Dashboard Configurations
# =============================================================================

@pytest.mark.asyncio
async def test_create_dashboard_config(mock_db_session, mock_tenant, mock_user):
    """Test creating a dashboard configuration."""
    from app.api.v1.analytics import create_dashboard_config
    
    current_user = create_current_user(mock_tenant.id, mock_user.id)
    
    config = DashboardConfigCreate(
        config_name="my_dashboard",
        widgets={"financial_summary": {"enabled": True, "position": 1}},
        default_period="THIS_MONTH",
        chart_type="LINE",
        currency="INR",
        is_default=True,
    )
    
    mock_db_session.execute.return_value = MockExecuteResult(scalar_value=None)
    
    result = await create_dashboard_config(config, mock_db_session, current_user)
    
    assert result.config_name == "my_dashboard"
    assert result.tenant_id == mock_tenant.id
    assert result.user_id == mock_user.id
    assert result.is_default is True


@pytest.mark.asyncio
async def test_list_dashboard_configs(mock_db_session, mock_tenant, mock_user):
    """Test listing dashboard configurations."""
    from app.api.v1.analytics import list_dashboard_configs
    
    current_user = create_current_user(mock_tenant.id, mock_user.id)
    
    mock_configs = [
        DashboardConfig(
            id=f"config_{i}",
            tenant_id=mock_tenant.id,
            user_id=mock_user.id,
            config_name=f"config_{i}",
            widgets={},
            default_period="THIS_MONTH",
            chart_type="LINE",
            currency="INR",
            is_default=(i == 0),
            created_at=datetime.now(timezone.utc),
            updated_at=datetime.now(timezone.utc),
        )
        for i in range(2)
    ]
    
    mock_db_session.execute.return_value = MockExecuteResult(scalars_list=mock_configs, scalar_value=2)
    
    result = await list_dashboard_configs(20, 0, mock_db_session, current_user)
    
    assert result.total == 2
    assert len(result.configs) == 2
    assert result.configs[0].is_default is True  # Default first


@pytest.mark.asyncio
async def test_update_dashboard_config(mock_db_session, mock_tenant, mock_user):
    """Test updating a dashboard configuration."""
    from app.api.v1.analytics import update_dashboard_config
    
    current_user = create_current_user(mock_tenant.id, mock_user.id)
    
    config = DashboardConfig(
        id="config_001",
        tenant_id=mock_tenant.id,
        user_id=mock_user.id,
        config_name="old_name",
        widgets={},
        default_period="THIS_MONTH",
        chart_type="LINE",
        currency="INR",
        is_default=False,
        created_at=datetime.now(timezone.utc),
        updated_at=datetime.now(timezone.utc),
    )
    
    mock_db_session.execute.return_value = MockExecuteResult(scalar_value=config)
    
    update = DashboardConfigUpdate(
        config_name="new_name",
        chart_type="BAR",
    )
    
    result = await update_dashboard_config("config_001", update, mock_db_session, current_user)
    
    assert result.config_name == "new_name"
    assert result.chart_type == "BAR"


@pytest.mark.asyncio
async def test_delete_dashboard_config(mock_db_session, mock_tenant, mock_user):
    """Test deleting a dashboard configuration."""
    from app.api.v1.analytics import delete_dashboard_config
    from fastapi import HTTPException
    
    current_user = create_current_user(mock_tenant.id, mock_user.id)
    
    config = DashboardConfig(
        id="config_001",
        tenant_id=mock_tenant.id,
        user_id=mock_user.id,
        config_name="test",
        widgets={},
        default_period="THIS_MONTH",
        chart_type="LINE",
        currency="INR",
        is_default=False,
    )
    
    mock_db_session.execute.return_value = MockExecuteResult(scalar_value=config)
    
    await delete_dashboard_config("config_001", mock_db_session, current_user)
    
    mock_db_session.delete.assert_called_once_with(config)
    mock_db_session.commit.assert_called_once()


@pytest.mark.asyncio
async def test_delete_default_dashboard_config_fails(mock_db_session, mock_tenant, mock_user):
    """Test that deleting default config fails."""
    from app.api.v1.analytics import delete_dashboard_config
    from fastapi import HTTPException
    
    current_user = create_current_user(mock_tenant.id, mock_user.id)
    
    config = DashboardConfig(
        id="config_001",
        tenant_id=mock_tenant.id,
        user_id=mock_user.id,
        config_name="default",
        widgets={},
        default_period="THIS_MONTH",
        chart_type="LINE",
        currency="INR",
        is_default=True,
    )
    
    mock_db_session.execute.return_value = MockExecuteResult(scalar_value=config)
    
    with pytest.raises(HTTPException) as exc_info:
        await delete_dashboard_config("config_001", mock_db_session, current_user)
    
    assert exc_info.value.status_code == 400
    assert "Cannot delete default config" in str(exc_info.value.detail)


# =============================================================================
# Tests: Verification/Recomputation
# =============================================================================

@pytest.mark.asyncio
async def test_verify_analytics_matches(mock_db_session, mock_tenant, mock_user, mock_payment, mock_refund, mock_invoice, mock_commission):
    """Test /analytics/verify/{id} when analytics match recomputation."""
    from app.api.v1.analytics import verify_analytics
    
    current_user = create_current_user(mock_tenant.id, mock_user.id)
    
    analytics = RevenueAnalytics(
        id="analytics_001",
        tenant_id=mock_tenant.id,
        period_start=datetime.now(timezone.utc) - timedelta(days=30),
        period_end=datetime.now(timezone.utc),
        granularity="MONTHLY",
        gross_collections_cents=10000,
        refunds_cents=2000,
        net_collections_cents=8000,
        mrr_cents=3000,
        computed_at=datetime.now(timezone.utc),
        computation_metadata={},
    )
    
    mock_db_session.execute.return_value = MockExecuteResult(scalar_value=analytics)
    
    with patch('app.api.v1.analytics._compute_financial_summary') as mock_financial, \
         patch('app.api.v1.analytics._compute_recurring_revenue_summary') as mock_recurring, \
         patch('app.api.v1.analytics._compute_conversion_funnel') as mock_funnel:
        
        mock_financial.return_value = FinancialSummaryResponse(
            gross_collections_cents=10000, refunds_cents=2000, net_collections_cents=8000,
            outstanding_invoices_cents=0, commission_liability_cents=0, commission_paid_cents=0,
            currency="INR", period_start=analytics.period_start, period_end=analytics.period_end,
            computed_at=datetime.now(timezone.utc)
        )
        mock_recurring.return_value = RecurringRevenueSummaryResponse(
            current_mrr_cents=3000, current_arr_cents=36000, new_mrr_cents=0, expansion_mrr_cents=0,
            contraction_mrr_cents=0, churned_mrr_cents=0, net_new_mrr_cents=0, mrr_growth_rate=0,
            active_subscriptions=1, churned_subscriptions=0
        )
        mock_funnel.return_value = ConversionFunnelResponse(
            visitors=0, leads=0, mqls=0, sqls=0, opportunities=0, proposals_sent=0,
            closed_won=0, closed_lost=0, visitor_to_lead_rate=0, lead_to_mql_rate=0,
            mql_to_sql_rate=0, sql_to_opportunity_rate=0, opportunity_to_proposal_rate=0,
            proposal_to_win_rate=0, overall_conversion_rate=0, avg_sales_cycle_days=0,
            conversion_by_source=[], conversion_by_campaign=[]
        )
        
        result = await verify_analytics("analytics_001", mock_db_session, current_user)
        
        assert result["matches"] is True
        assert result["mismatches"] == []


@pytest.mark.asyncio
async def test_verify_analytics_mismatch(mock_db_session, mock_tenant, mock_user):
    """Test /analytics/verify/{id} when analytics don't match."""
    from app.api.v1.analytics import verify_analytics
    
    current_user = create_current_user(mock_tenant.id, mock_user.id)
    
    analytics = RevenueAnalytics(
        id="analytics_001",
        tenant_id=mock_tenant.id,
        period_start=datetime.now(timezone.utc) - timedelta(days=30),
        period_end=datetime.now(timezone.utc),
        granularity="MONTHLY",
        gross_collections_cents=5000,  # Wrong value
        refunds_cents=2000,
        net_collections_cents=3000,
        mrr_cents=3000,
        computed_at=datetime.now(timezone.utc),
        computation_metadata={},
    )
    
    mock_db_session.execute.return_value = MockExecuteResult(scalar_value=analytics)
    
    with patch('app.api.v1.analytics._compute_financial_summary') as mock_financial, \
         patch('app.api.v1.analytics._compute_recurring_revenue_summary') as mock_recurring, \
         patch('app.api.v1.analytics._compute_conversion_funnel') as mock_funnel:
        
        mock_financial.return_value = FinancialSummaryResponse(
            gross_collections_cents=10000, refunds_cents=2000, net_collections_cents=8000,
            outstanding_invoices_cents=0, commission_liability_cents=0, commission_paid_cents=0,
            currency="INR", period_start=analytics.period_start, period_end=analytics.period_end,
            computed_at=datetime.now(timezone.utc)
        )
        mock_recurring.return_value = RecurringRevenueSummaryResponse(
            current_mrr_cents=3000, current_arr_cents=36000, new_mrr_cents=0, expansion_mrr_cents=0,
            contraction_mrr_cents=0, churned_mrr_cents=0, net_new_mrr_cents=0, mrr_growth_rate=0,
            active_subscriptions=1, churned_subscriptions=0
        )
        mock_funnel.return_value = ConversionFunnelResponse(
            visitors=0, leads=0, mqls=0, sqls=0, opportunities=0, proposals_sent=0,
            closed_won=0, closed_lost=0, visitor_to_lead_rate=0, lead_to_mql_rate=0,
            mql_to_sql_rate=0, sql_to_opportunity_rate=0, opportunity_to_proposal_rate=0,
            proposal_to_win_rate=0, overall_conversion_rate=0, avg_sales_cycle_days=0,
            conversion_by_source=[], conversion_by_campaign=[]
        )
        
        result = await verify_analytics("analytics_001", mock_db_session, current_user)
        
        assert result["matches"] is False
        assert len(result["mismatches"]) > 0
        # Should have gross_collections mismatch
        gross_mismatch = next((m for m in result["mismatches"] if m["field"] == "gross_collections_cents"), None)
        assert gross_mismatch is not None
        assert gross_mismatch["stored"] == 5000
        assert gross_mismatch["computed"] == 10000


# =============================================================================
# Run all tests
# =============================================================================

if __name__ == "__main__":
    pytest.main([__file__, "-v"])