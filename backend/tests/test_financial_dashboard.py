"""Tests for Financial Command Center dashboard endpoints."""

import pytest
import tempfile
import os
from datetime import datetime, timezone, timedelta
from decimal import Decimal
from sqlalchemy import create_engine, event
from sqlalchemy.orm import Session, sessionmaker

# Import all models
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
)
from app.models.client_company import ClientCompany
from app.models.reviewer_account import ReviewerAccount
from app.models.base import Base
from app.crud import dashboard as dashboard_crud


# =============================================================================
# Test Database Setup
# =============================================================================

class TestDatabase:
    """Isolated test database with full migration support."""
    
    def __init__(self, db_path: str):
        self.db_path = db_path
        self.sync_url = f"sqlite:///{db_path}"
        
        # Sync engine for migrations
        self.sync_engine = create_engine(
            self.sync_url,
            echo=False,
            future=True,
            connect_args={"check_same_thread": False},
        )
        
        @event.listens_for(self.sync_engine, "connect")
        def _set_pragma(dbapi_connection, connection_record):
            cursor = dbapi_connection.cursor()
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.close()
        
        self.SessionLocal = sessionmaker(
            bind=self.sync_engine,
            class_=Session,
            autoflush=False,
            expire_on_commit=False,
        )
    
    def create_all(self):
        Base.metadata.create_all(bind=self.sync_engine)
    
    def drop_all(self):
        Base.metadata.drop_all(bind=self.sync_engine)
    
    def get_session(self) -> Session:
        return self.SessionLocal()
    
    def close(self):
        self.sync_engine.dispose()
        if os.path.exists(self.db_path):
            os.unlink(self.db_path)


@pytest.fixture(scope="function")
def test_db():
    """Create a fresh test database for each test."""
    with tempfile.NamedTemporaryFile(suffix=".db", delete=False) as f:
        db_path = f.name
    
    db = TestDatabase(db_path)
    db.create_all()
    try:
        yield db
    finally:
        db.close()


@pytest.fixture
def db_session(test_db: TestDatabase):
    """Get a database session."""
    session = test_db.get_session()
    try:
        yield session
    finally:
        session.close()


@pytest.fixture
def test_tenant(db_session: Session) -> ClientCompany:
    """Create a test tenant."""
    tenant = ClientCompany(name="Test Tenant")
    db_session.add(tenant)
    db_session.commit()
    db_session.refresh(tenant)
    return tenant


@pytest.fixture
def test_data(db_session: Session, test_tenant: ClientCompany) -> dict:
    """Create test financial data."""
    tenant_id = str(test_tenant.id)
    now = datetime.now(timezone.utc)
    
    # Create reviewer account for refund requests
    reviewer = ReviewerAccount(
        client_company_id=tenant_id,
        username="test_reviewer",
        password_hash="$2b$12$testhash",  # bcrypt hash placeholder
        role="reviewer",
        is_active=True,
    )
    db_session.add(reviewer)
    db_session.commit()
    db_session.refresh(reviewer)
    
    # Create subscription plan
    plan = SubscriptionPlan(
        tenant_id=tenant_id,
        name="Pro Plan",
        description="Professional plan",
        amount_cents=100000,
        currency="INR",
        billing_cycle="MONTHLY",
    )
    db_session.add(plan)
    db_session.commit()
    db_session.refresh(plan)
    
    # Create subscription
    subscription = CustomerSubscription(
        tenant_id=tenant_id,
        plan_id=plan.id,
        status="ACTIVE",
        current_period_start=now - timedelta(days=15),
        current_period_end=now + timedelta(days=15),
    )
    db_session.add(subscription)
    db_session.commit()
    db_session.refresh(subscription)
    
    # Create completed payment
    payment = PaymentTransaction(
        tenant_id=tenant_id,
        provider_transaction_id="pi_test123",
        idempotency_key="idem_test123",
        amount_cents=500000,
        currency="INR",
        status="COMPLETED",
        completed_at=now - timedelta(days=5),
    )
    db_session.add(payment)
    db_session.commit()
    db_session.refresh(payment)
    
    # Create refund
    refund = RefundRequest(
        tenant_id=tenant_id,
        payment_transaction_id=payment.id,
        idempotency_key="idem_refund123",
        amount_cents=50000,
        currency="INR",
        status="COMPLETED",
        refund_type="PARTIAL",
        reason="Customer request",
        requested_by=reviewer.id,
        completed_at=now - timedelta(days=3),
    )
    db_session.add(refund)
    
    # Create invoice
    invoice = Invoice(
        subscription_id=subscription.id,
        tenant_id=tenant_id,
        amount_cents=1000000,
        currency="INR",
        status="OPEN",
        invoice_number="INV-001",
        period_start=now - timedelta(days=30),
        period_end=now,
        due_date=now - timedelta(days=5),  # Overdue so it counts as outstanding
    )
    db_session.add(invoice)
    
    # Create commission rule
    rule = CommissionRule(
        tenant_id=tenant_id,
        name="Standard 10%",
        rule_type="FLAT_RATE",
        config={"flat_rate_percent": 10.0},
        is_active=True,
        effective_from=now - timedelta(days=1),
    )
    db_session.add(rule)
    db_session.commit()
    db_session.refresh(rule)
    
    # Create commission calculation
    commission = CommissionCalculation(
        tenant_id=tenant_id,
        rule_id=rule.id,
        payment_transaction_id=payment.id,
        gross_amount_cents=500000,
        commission_amount_cents=50000,
        status="APPROVED",
    )
    db_session.add(commission)
    
    # Create revenue ledger entry for commission
    ledger = RevenueLedgerEntry(
        tenant_id=tenant_id,
        entry_type="COMMISSION",
        amount_cents=-50000,
        running_balance_cents=-50000,
        description="Commission for payment",
        correlation_id="test_correlation_123",
    )
    db_session.add(ledger)
    
    # Create analytics snapshot
    analytics = RevenueAnalytics(
        tenant_id=tenant_id,
        period_start=now - timedelta(days=30),
        period_end=now,
        granularity="MONTHLY",
        gross_collections_cents=500000,
        refunds_cents=50000,
        net_collections_cents=450000,
        outstanding_invoices_cents=1000000,
        commission_liability_cents=50000,
        commission_paid_cents=0,
        mrr_cents=100000,
        arr_cents=1200000,
    )
    db_session.add(analytics)
    
    db_session.commit()
    
    return {
        "tenant_id": tenant_id,
        "plan_id": str(plan.id),
        "subscription_id": str(subscription.id),
        "payment_id": str(payment.id),
        "refund_id": str(refund.id),
        "invoice_id": str(invoice.id),
        "rule_id": str(rule.id),
        "commission_id": str(commission.id),
    }


class TestFinancialSummary:
    """Test financial summary endpoint."""
    
    def test_financial_summary_returns_correct_structure(self, db_session: Session, test_data: dict):
        """Test financial summary returns expected fields."""
        result = dashboard_crud.get_financial_summary(db_session, test_data["tenant_id"], period_days=30)
        
        assert "period_start" in result
        assert "period_end" in result
        assert "gross_collections_cents" in result
        assert "refunds_cents" in result
        assert "net_collections_cents" in result
        assert "outstanding_invoices_cents" in result
        assert "commission_liability_cents" in result
        assert "commission_paid_cents" in result
        assert "currency" in result
        
        # Verify amounts
        assert result["gross_collections_cents"] == 500000
        assert result["refunds_cents"] == 50000
        assert result["net_collections_cents"] == 450000
        assert result["outstanding_invoices_cents"] == 1000000
        assert result["commission_liability_cents"] == 50000
        assert result["currency"] == "INR"


class TestRevenueTrend:
    """Test revenue trend endpoint."""
    
    def test_revenue_trend_daily_granularity(self, db_session: Session, test_data: dict):
        """Test revenue trend with DAILY granularity."""
        result = dashboard_crud.get_revenue_trend(db_session, test_data["tenant_id"], period_days=30, granularity="DAILY")
        
        assert isinstance(result, list)
        assert len(result) > 0
        for point in result:
            assert "period" in point
            assert "gross_collections_cents" in point
            assert "refunds_cents" in point
            assert "net_collections_cents" in point
            assert "mrr_cents" in point
            assert "arr_cents" in point
    
    def test_revenue_trend_weekly_granularity(self, db_session: Session, test_data: dict):
        """Test revenue trend with WEEKLY granularity."""
        result = dashboard_crud.get_revenue_trend(db_session, test_data["tenant_id"], period_days=30, granularity="WEEKLY")
        
        assert isinstance(result, list)
        assert len(result) > 0
    
    def test_revenue_trend_monthly_granularity(self, db_session: Session, test_data: dict):
        """Test revenue trend with MONTHLY granularity."""
        result = dashboard_crud.get_revenue_trend(db_session, test_data["tenant_id"], period_days=60, granularity="MONTHLY")
        
        assert isinstance(result, list)
        assert len(result) > 0


class TestPaymentMetrics:
    """Test payment metrics endpoint."""
    
    def test_payment_metrics_returns_correct_structure(self, db_session: Session, test_data: dict):
        """Test payment metrics returns expected fields."""
        result = dashboard_crud.get_payment_metrics(db_session, test_data["tenant_id"], period_days=30)
        
        assert "completed" in result
        assert "failed" in result
        assert "pending" in result
        
        for status_key in ["completed", "failed", "pending"]:
            assert "count" in result[status_key]
            assert "amount_cents" in result[status_key]
        
        assert result["completed"]["count"] == 1
        assert result["completed"]["amount_cents"] == 500000


class TestInvoiceMetrics:
    """Test invoice metrics endpoint."""
    
    def test_invoice_metrics_returns_correct_structure(self, db_session: Session, test_data: dict):
        """Test invoice metrics returns expected fields."""
        result = dashboard_crud.get_invoice_metrics(db_session, test_data["tenant_id"], period_days=30)
        
        assert "open" in result
        assert "paid" in result
        assert "overdue" in result
        
        for status_key in ["open", "paid", "overdue"]:
            assert "count" in result[status_key]
            assert "amount_cents" in result[status_key]
        
        assert result["open"]["count"] == 1
        assert result["open"]["amount_cents"] == 1000000


class TestCommissionMetrics:
    """Test commission metrics endpoint."""
    
    def test_commission_metrics_returns_correct_structure(self, db_session: Session, test_data: dict):
        """Test commission metrics returns expected fields."""
        result = dashboard_crud.get_commission_metrics(db_session, test_data["tenant_id"], period_days=30)
        
        assert "pending" in result
        assert "approved" in result
        assert "paid" in result
        assert "clawbacks" in result
        
        for status_key in ["pending", "approved", "paid", "clawbacks"]:
            assert "count" in result[status_key]
            assert "amount_cents" in result[status_key]
        
        assert result["approved"]["count"] == 1
        assert result["approved"]["amount_cents"] == 50000
        assert result["clawbacks"]["count"] == 1
        assert result["clawbacks"]["amount_cents"] == -50000


class TestRecentTransactions:
    """Test recent transactions endpoint."""
    
    def test_recent_transactions_returns_payments_and_refunds(self, db_session: Session, test_data: dict):
        """Test recent transactions includes both payments and refunds."""
        result = dashboard_crud.get_recent_transactions(db_session, test_data["tenant_id"], limit=20)
        
        assert isinstance(result, list)
        assert len(result) >= 2  # at least 1 payment + 1 refund
        
        types = {txn["type"] for txn in result}
        assert "payment" in types
        assert "refund" in types
        
        for txn in result:
            assert "id" in txn
            assert "type" in txn
            assert "status" in txn
            assert "amount_cents" in txn
            assert "currency" in txn
            assert "created_at" in txn


class TestAnalyticsSnapshots:
    """Test analytics snapshots endpoint."""
    
    def test_analytics_snapshots_returns_precomputed_data(self, db_session: Session, test_data: dict):
        """Test analytics snapshots returns pre-computed RevenueAnalytics data."""
        result = dashboard_crud.get_analytics_snapshots(db_session, test_data["tenant_id"], limit=10)
        
        assert isinstance(result, list)
        assert len(result) >= 1
        
        snapshot = result[0]
        assert "id" in snapshot
        assert "period_start" in snapshot
        assert "period_end" in snapshot
        assert "granularity" in snapshot
        assert "gross_collections_cents" in snapshot
        assert "refunds_cents" in snapshot
        assert "net_collections_cents" in snapshot
        assert "outstanding_invoices_cents" in snapshot
        assert "commission_liability_cents" in snapshot
        assert "commission_paid_cents" in snapshot
        assert "mrr_cents" in snapshot
        assert "arr_cents" in snapshot
        assert "computed_at" in snapshot
        
        assert snapshot["gross_collections_cents"] == 500000
        assert snapshot["refunds_cents"] == 50000
        assert snapshot["net_collections_cents"] == 450000
        assert snapshot["mrr_cents"] == 100000
        assert snapshot["arr_cents"] == 1200000


class TestTenantIsolation:
    """Test that financial dashboard respects tenant isolation."""
    
    def test_tenant_a_cannot_see_tenant_b_data(self, db_session: Session, test_data: dict):
        """Test tenant A cannot see tenant B's financial data."""
        # Create second tenant
        tenant_b = ClientCompany(name="Tenant B")
        db_session.add(tenant_b)
        db_session.commit()
        db_session.refresh(tenant_b)
        tenant_b_id = str(tenant_b.id)
        
        # Query tenant B's data - should be empty
        result = dashboard_crud.get_financial_summary(db_session, tenant_b_id, period_days=30)
        
        assert result["gross_collections_cents"] == 0
        assert result["refunds_cents"] == 0
        assert result["net_collections_cents"] == 0
        assert result["outstanding_invoices_cents"] == 0
        assert result["commission_liability_cents"] == 0


if __name__ == "__main__":
    pytest.main([__file__, "-v"])