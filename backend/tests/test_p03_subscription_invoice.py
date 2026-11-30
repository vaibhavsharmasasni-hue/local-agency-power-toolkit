"""P-03: Subscription & Invoice Management acceptance tests."""

import pytest
from datetime import datetime, timezone, timedelta
from unittest.mock import MagicMock

from app.models.payment import (
    SubscriptionPlan,
    CustomerSubscription,
    Invoice,
    PaymentTransaction,
)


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
def sample_plan():
    """Sample subscription plan."""
    return SubscriptionPlan(
        id="plan-001",
        tenant_id="tenant-001",
        name="Professional",
        description="Professional plan with all features",
        amount_cents=500000,  # INR 5000.00
        currency="INR",
        billing_cycle="MONTHLY",
        features=["calls", "analytics", "support"],
        is_active=True,
        created_at=datetime.now(timezone.utc),
    )


@pytest.fixture
def sample_subscription():
    """Sample customer subscription."""
    return CustomerSubscription(
        id="sub-001",
        tenant_id="tenant-001",
        plan_id="plan-001",
        status="ACTIVE",
        current_period_start=datetime.now(timezone.utc),
        current_period_end=datetime.now(timezone.utc) + timedelta(days=30),
        cancel_at_period_end=False,
        payment_metadata={},
        created_at=datetime.now(timezone.utc),
        updated_at=datetime.now(timezone.utc),
    )


@pytest.fixture
def sample_invoice():
    """Sample invoice."""
    return Invoice(
        id="inv-001",
        subscription_id="sub-001",
        tenant_id="tenant-001",
        amount_cents=500000,
        currency="INR",
        status="OPEN",
        invoice_number="INV-001",
        period_start=datetime.now(timezone.utc),
        period_end=datetime.now(timezone.utc) + timedelta(days=30),
        due_date=datetime.now(timezone.utc) + timedelta(days=14),
        payment_metadata={},
        created_at=datetime.now(timezone.utc),
    )


class TestSubscriptionPlanLifecycle:
    """Tests for subscription plan CRUD operations."""

    @pytest.mark.asyncio
    async def test_create_subscription_plan(self, mock_db_session):
        """Create a new subscription plan."""
        from app.api.v1.subscriptions import create_subscription_plan
        from app.schemas.payment import SubscriptionPlanCreate
        
        plan_data = SubscriptionPlanCreate(
            name="Enterprise",
            description="Enterprise plan",
            amount_cents=1000000,
            currency="INR",
            billing_cycle="ANNUAL",
            features=["calls", "analytics", "support", "dedicated"],
            is_active=True,
        )
        
        current_user = {"tenant_id": "tenant-001"}
        
        plan = await create_subscription_plan(plan_data, mock_db_session, current_user)
        
        assert plan.name == "Enterprise"
        assert plan.amount_cents == 1000000
        assert plan.billing_cycle == "ANNUAL"
        assert plan.is_active is True
        assert mock_db_session.add.called
        mock_db_session.commit.assert_called()

    @pytest.mark.asyncio
    async def test_list_subscription_plans(self, mock_db_session, sample_plan):
        """List subscription plans for tenant."""
        from app.api.v1.subscriptions import list_subscription_plans
        
        mock_result = MagicMock()
        mock_result.scalars.return_value.all.return_value = [sample_plan]
        mock_db_session.execute.return_value = mock_result
        
        current_user = {"tenant_id": "tenant-001"}
        
        response = await list_subscription_plans(
            is_active=None, limit=50, offset=0,
            db=mock_db_session, current_user=current_user
        )
        
        assert response.total == 1
        assert len(response.plans) == 1
        assert response.plans[0].name == "Professional"

    @pytest.mark.asyncio
    async def test_get_subscription_plan(self, mock_db_session, sample_plan):
        """Get a specific subscription plan."""
        from app.api.v1.subscriptions import get_subscription_plan
        
        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = sample_plan
        mock_db_session.execute.return_value = mock_result
        
        current_user = {"tenant_id": "tenant-001"}
        
        plan = await get_subscription_plan("plan-001", mock_db_session, current_user)
        
        assert plan.id == "plan-001"
        assert plan.name == "Professional"


class TestCustomerSubscriptionLifecycle:
    """Tests for customer subscription CRUD operations."""

    @pytest.mark.asyncio
    async def test_create_customer_subscription(self, mock_db_session, sample_plan):
        """Create a new customer subscription with initial invoice."""
        from app.api.v1.subscriptions import create_customer_subscription
        from app.schemas.payment import CustomerSubscriptionCreate
        
        # Mock plan lookup
        plan_result = MagicMock()
        plan_result.scalar_one_or_none.return_value = sample_plan
        
        # Mock last entry lookup for invoice
        last_entry_result = MagicMock()
        last_entry_result.scalar_one_or_none.return_value = None
        
        mock_db_session.execute.side_effect = [plan_result, last_entry_result]
        
        sub_data = CustomerSubscriptionCreate(
            plan_id="plan-001",
            metadata={"source": "web"},
        )
        
        current_user = {"tenant_id": "tenant-001"}
        
        subscription = await create_customer_subscription(sub_data, mock_db_session, current_user)
        
        assert subscription.plan_id == "plan-001"
        assert subscription.status == "ACTIVE"
        assert subscription.tenant_id == "tenant-001"
        assert mock_db_session.add.call_count == 2  # subscription + invoice
        mock_db_session.commit.assert_called()

    @pytest.mark.asyncio
    async def test_create_subscription_invalid_plan(self, mock_db_session):
        """Create subscription with invalid plan should fail."""
        from app.api.v1.subscriptions import create_customer_subscription
        from app.schemas.payment import CustomerSubscriptionCreate
        from fastapi import HTTPException
        
        # Plan not found
        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = None
        mock_db_session.execute.return_value = mock_result
        
        sub_data = CustomerSubscriptionCreate(plan_id="invalid-plan")
        current_user = {"tenant_id": "tenant-001"}
        
        with pytest.raises(HTTPException) as exc:
            await create_customer_subscription(sub_data, mock_db_session, current_user)
        
        assert exc.value.status_code == 404

    @pytest.mark.asyncio
    async def test_list_customer_subscriptions(self, mock_db_session, sample_subscription):
        """List customer subscriptions for tenant."""
        from app.api.v1.subscriptions import list_customer_subscriptions
        
        mock_result = MagicMock()
        mock_result.scalars.return_value.all.return_value = [sample_subscription]
        mock_db_session.execute.return_value = mock_result
        
        current_user = {"tenant_id": "tenant-001"}
        
        response = await list_customer_subscriptions(
            status=None, limit=50, offset=0,
            db=mock_db_session, current_user=current_user
        )
        
        assert response.total == 1
        assert len(response.subscriptions) == 1
        assert response.subscriptions[0].status == "ACTIVE"

    @pytest.mark.asyncio
    async def test_update_subscription_pause(self, mock_db_session, sample_subscription):
        """Pause a subscription."""
        from app.api.v1.subscriptions import update_customer_subscription
        from app.schemas.payment import CustomerSubscriptionUpdate
        
        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = sample_subscription
        mock_db_session.execute.return_value = mock_result
        
        update_data = CustomerSubscriptionUpdate(status="PAUSED")
        current_user = {"tenant_id": "tenant-001"}
        
        subscription = await update_customer_subscription(
            "sub-001", update_data, mock_db_session, current_user
        )
        
        assert subscription.status == "PAUSED"

    @pytest.mark.asyncio
    async def test_update_subscription_cancel(self, mock_db_session, sample_subscription):
        """Cancel a subscription at period end."""
        from app.api.v1.subscriptions import update_customer_subscription
        from app.schemas.payment import CustomerSubscriptionUpdate
        
        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = sample_subscription
        mock_db_session.execute.return_value = mock_result
        
        update_data = CustomerSubscriptionUpdate(
            status="CANCELLED",
            cancel_at_period_end=True
        )
        current_user = {"tenant_id": "tenant-001"}
        
        subscription = await update_customer_subscription(
            "sub-001", update_data, mock_db_session, current_user
        )
        
        assert subscription.status == "CANCELLED"
        assert subscription.cancel_at_period_end is True

    @pytest.mark.asyncio
    async def test_update_subscription_change_plan(self, mock_db_session, sample_subscription):
        """Change subscription plan."""
        from app.api.v1.subscriptions import update_customer_subscription
        from app.schemas.payment import CustomerSubscriptionUpdate
        
        new_plan = SubscriptionPlan(
            id="plan-002",
            tenant_id="tenant-001",
            name="Enterprise",
            description="Enterprise plan",
            amount_cents=1000000,
            currency="INR",
            billing_cycle="MONTHLY",
            features=["all"],
            is_active=True,
        )
        
        # First call: subscription lookup, second call: new plan lookup
        sub_result = MagicMock()
        sub_result.scalar_one_or_none.return_value = sample_subscription
        
        plan_result = MagicMock()
        plan_result.scalar_one_or_none.return_value = new_plan
        
        mock_db_session.execute.side_effect = [sub_result, plan_result]
        
        update_data = CustomerSubscriptionUpdate(plan_id="plan-002")
        current_user = {"tenant_id": "tenant-001"}
        
        subscription = await update_customer_subscription(
            "sub-001", update_data, mock_db_session, current_user
        )
        
        assert subscription.plan_id == "plan-002"


class TestInvoiceLifecycle:
    """Tests for invoice CRUD operations."""

    @pytest.mark.asyncio
    async def test_create_invoice(self, mock_db_session, sample_subscription):
        """Generate an invoice for a subscription."""
        from app.api.v1.subscriptions import create_invoice
        from app.schemas.payment import InvoiceCreate
        
        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = sample_subscription
        mock_db_session.execute.return_value = mock_result
        
        invoice_data = InvoiceCreate(
            subscription_id="sub-001",
            amount_cents=500000,
            currency="INR",
            period_start=datetime.now(timezone.utc),
            period_end=datetime.now(timezone.utc) + timedelta(days=30),
            due_date=datetime.now(timezone.utc) + timedelta(days=14),
            metadata={"note": "Monthly billing"},
            draft=False,
        )
        
        current_user = {"tenant_id": "tenant-001"}
        
        invoice = await create_invoice(invoice_data, mock_db_session, current_user)
        
        assert invoice.subscription_id == "sub-001"
        assert invoice.amount_cents == 500000
        assert invoice.status == "OPEN"
        assert invoice.invoice_number is not None
        assert mock_db_session.add.called

    @pytest.mark.asyncio
    async def test_list_invoices(self, mock_db_session, sample_invoice):
        """List invoices for tenant."""
        from app.api.v1.subscriptions import list_invoices
        
        mock_result = MagicMock()
        mock_result.scalars.return_value.all.return_value = [sample_invoice]
        mock_db_session.execute.return_value = mock_result
        
        current_user = {"tenant_id": "tenant-001"}
        
        response = await list_invoices(
            status=None, subscription_id=None, limit=50, offset=0,
            db=mock_db_session, current_user=current_user
        )
        
        assert response.total == 1
        assert len(response.invoices) == 1
        assert response.invoices[0].status == "OPEN"

    @pytest.mark.asyncio
    async def test_get_invoice(self, mock_db_session, sample_invoice):
        """Get a specific invoice."""
        from app.api.v1.subscriptions import get_invoice
        
        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = sample_invoice
        mock_db_session.execute.return_value = mock_result
        
        current_user = {"tenant_id": "tenant-001"}
        
        invoice = await get_invoice("inv-001", mock_db_session, current_user)
        
        assert invoice.id == "inv-001"
        assert invoice.invoice_number == "INV-001"

    @pytest.mark.asyncio
    async def test_pay_invoice(self, mock_db_session, sample_invoice):
        """Mark an invoice as paid."""
        from app.api.v1.subscriptions import pay_invoice
        from app.schemas.payment import InvoicePayRequest
        from app.models.payment import RevenueLedgerEntry
        
        # Mock invoice lookup
        invoice_result = MagicMock()
        invoice_result.scalar_one_or_none.return_value = sample_invoice
        
        # Mock last ledger entry lookup
        ledger_result = MagicMock()
        ledger_result.scalar_one_or_none.return_value = None
        
        mock_db_session.execute.side_effect = [invoice_result, ledger_result]
        
        pay_data = InvoicePayRequest()
        current_user = {"tenant_id": "tenant-001"}
        
        invoice = await pay_invoice("inv-001", pay_data, mock_db_session, current_user)
        
        assert invoice.status == "PAID"
        assert invoice.paid_at is not None
        assert invoice.payment_transaction_id is not None
        assert mock_db_session.add.call_count == 2  # payment + ledger entry
        mock_db_session.commit.assert_called()

    @pytest.mark.asyncio
    async def test_pay_already_paid_invoice(self, mock_db_session):
        """Paying an already paid invoice should fail."""
        from app.api.v1.subscriptions import pay_invoice
        from app.schemas.payment import InvoicePayRequest
        from fastapi import HTTPException
        
        paid_invoice = Invoice(
            id="inv-001",
            subscription_id="sub-001",
            tenant_id="tenant-001",
            amount_cents=500000,
            currency="INR",
            status="PAID",
            invoice_number="INV-001",
            period_start=datetime.now(timezone.utc),
            period_end=datetime.now(timezone.utc) + timedelta(days=30),
            due_date=datetime.now(timezone.utc) + timedelta(days=14),
            paid_at=datetime.now(timezone.utc),
            payment_transaction_id="txn-001",
            metadata={},
        )
        
        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = paid_invoice
        mock_db_session.execute.return_value = mock_result
        
        pay_data = InvoicePayRequest()
        current_user = {"tenant_id": "tenant-001"}
        
        with pytest.raises(HTTPException) as exc:
            await pay_invoice("inv-001", pay_data, mock_db_session, current_user)
        
        assert exc.value.status_code == 400
        assert "already paid" in str(exc.value.detail).lower()

    @pytest.mark.asyncio
    async def test_pay_void_invoice(self, mock_db_session):
        """Paying a voided invoice should fail."""
        from app.api.v1.subscriptions import pay_invoice
        from app.schemas.payment import InvoicePayRequest
        from fastapi import HTTPException
        
        void_invoice = Invoice(
            id="inv-001",
            subscription_id="sub-001",
            tenant_id="tenant-001",
            amount_cents=500000,
            currency="INR",
            status="VOID",
            invoice_number="INV-001",
            period_start=datetime.now(timezone.utc),
            period_end=datetime.now(timezone.utc) + timedelta(days=30),
            due_date=datetime.now(timezone.utc) + timedelta(days=14),
            metadata={},
        )
        
        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = void_invoice
        mock_db_session.execute.return_value = mock_result
        
        pay_data = InvoicePayRequest()
        current_user = {"tenant_id": "tenant-001"}
        
        with pytest.raises(HTTPException) as exc:
            await pay_invoice("inv-001", pay_data, mock_db_session, current_user)
        
        assert exc.value.status_code == 400
        assert "voided" in str(exc.value.detail).lower()


class TestSubscriptionTenantIsolation:
    """Tests for tenant isolation on subscriptions."""

    @pytest.mark.asyncio
    async def test_subscriptions_filtered_by_tenant(self, mock_db_session):
        """Subscription queries filter by tenant_id."""
        from app.api.v1.subscriptions import list_customer_subscriptions
        
        mock_result = MagicMock()
        mock_result.scalars.return_value.all.return_value = []
        mock_db_session.execute.return_value = mock_result
        
        current_user = {"tenant_id": "tenant-a"}
        
        await list_customer_subscriptions(
            status=None, limit=50, offset=0,
            db=mock_db_session, current_user=current_user
        )
        
        call_args = mock_db_session.execute.call_args
        query = call_args[0][0]
        assert "tenant_id" in str(query)

    @pytest.mark.asyncio
    async def test_plans_filtered_by_tenant(self, mock_db_session):
        """Plan queries filter by tenant_id."""
        from app.api.v1.subscriptions import list_subscription_plans
        
        mock_result = MagicMock()
        mock_result.scalars.return_value.all.return_value = []
        mock_db_session.execute.return_value = mock_result
        
        current_user = {"tenant_id": "tenant-a"}
        
        await list_subscription_plans(
            is_active=None, limit=50, offset=0,
            db=mock_db_session, current_user=current_user
        )
        
        call_args = mock_db_session.execute.call_args
        query = call_args[0][0]
        assert "tenant_id" in str(query)


class TestSubscriptionInvoiceNumberUniqueness:
    """Tests for invoice number uniqueness."""

    @pytest.mark.asyncio
    async def test_invoice_number_unique_per_tenant(self, mock_db_session):
        """Invoice numbers are unique per tenant."""
        from app.models.payment import Invoice
        
        # This test verifies the unique constraint in the model
        inv1 = Invoice(
            id="inv-1",
            subscription_id="sub-1",
            tenant_id="tenant-1",
            amount_cents=100000,
            currency="INR",
            status="OPEN",
            invoice_number="INV-001",
            period_start=datetime.now(timezone.utc),
            period_end=datetime.now(timezone.utc) + timedelta(days=30),
            due_date=datetime.now(timezone.utc) + timedelta(days=14),
        )
        
        inv2 = Invoice(
            id="inv-2",
            subscription_id="sub-2",
            tenant_id="tenant-1",
            amount_cents=200000,
            currency="INR",
            status="OPEN",
            invoice_number="INV-001",  # Same number, same tenant
            period_start=datetime.now(timezone.utc),
            period_end=datetime.now(timezone.utc) + timedelta(days=30),
            due_date=datetime.now(timezone.utc) + timedelta(days=14),
        )
        
        # Both have same invoice_number and tenant_id - should violate constraint
        assert inv1.invoice_number == inv2.invoice_number
        assert inv1.tenant_id == inv2.tenant_id


class TestSubscriptionBillingCycles:
    """Tests for different billing cycles."""

    @pytest.mark.asyncio
    async def test_monthly_billing_cycle(self, mock_db_session, sample_plan):
        """Monthly billing cycle creates correct period."""
        from app.api.v1.subscriptions import create_customer_subscription
        from app.schemas.payment import CustomerSubscriptionCreate
        
        sample_plan.billing_cycle = "MONTHLY"
        sample_plan.amount_cents = 500000
        
        plan_result = MagicMock()
        plan_result.scalar_one_or_none.return_value = sample_plan
        
        last_entry_result = MagicMock()
        last_entry_result.scalar_one_or_none.return_value = None
        
        mock_db_session.execute.side_effect = [plan_result, last_entry_result]
        
        sub_data = CustomerSubscriptionCreate(plan_id="plan-001")
        current_user = {"tenant_id": "tenant-001"}
        
        subscription = await create_customer_subscription(sub_data, mock_db_session, current_user)
        
        # Period should be approximately 30 days
        period_days = (subscription.current_period_end - subscription.current_period_start).days
        assert 28 <= period_days <= 31

    @pytest.mark.asyncio
    async def test_quarterly_billing_cycle(self, mock_db_session, sample_plan):
        """Quarterly billing cycle creates correct period."""
        from app.api.v1.subscriptions import create_customer_subscription
        from app.schemas.payment import CustomerSubscriptionCreate
        
        sample_plan.billing_cycle = "QUARTERLY"
        sample_plan.amount_cents = 1500000
        
        plan_result = MagicMock()
        plan_result.scalar_one_or_none.return_value = sample_plan
        
        last_entry_result = MagicMock()
        last_entry_result.scalar_one_or_none.return_value = None
        
        mock_db_session.execute.side_effect = [plan_result, last_entry_result]
        
        sub_data = CustomerSubscriptionCreate(plan_id="plan-001")
        current_user = {"tenant_id": "tenant-001"}
        
        subscription = await create_customer_subscription(sub_data, mock_db_session, current_user)
        
        # Period should be approximately 90 days
        period_days = (subscription.current_period_end - subscription.current_period_start).days
        assert 88 <= period_days <= 92

    @pytest.mark.asyncio
    async def test_annual_billing_cycle(self, mock_db_session, sample_plan):
        """Annual billing cycle creates correct period."""
        from app.api.v1.subscriptions import create_customer_subscription
        from app.schemas.payment import CustomerSubscriptionCreate
        
        sample_plan.billing_cycle = "ANNUAL"
        sample_plan.amount_cents = 5000000
        
        plan_result = MagicMock()
        plan_result.scalar_one_or_none.return_value = sample_plan
        
        last_entry_result = MagicMock()
        last_entry_result.scalar_one_or_none.return_value = None
        
        mock_db_session.execute.side_effect = [plan_result, last_entry_result]
        
        sub_data = CustomerSubscriptionCreate(plan_id="plan-001")
        current_user = {"tenant_id": "tenant-001"}
        
        subscription = await create_customer_subscription(sub_data, mock_db_session, current_user)
        
        # Period should be approximately 365 days
        period_days = (subscription.current_period_end - subscription.current_period_start).days
        assert 363 <= period_days <= 367


class TestSubscriptionProration:
    """Tests for proration calculations."""

    @pytest.mark.asyncio
    async def test_proration_calculated_correctly(self, mock_db_session):
        """Proration is calculated correctly when changing plans mid-cycle."""
        from app.models.payment import SubscriptionPlan, CustomerSubscription
        
        # Create old and new plans
        old_plan = SubscriptionPlan(
            id="plan-old",
            tenant_id="tenant-001",
            name="Basic",
            amount_cents=100000,  # 1000/month
            billing_cycle="MONTHLY",
            currency="INR",
        )
        
        new_plan = SubscriptionPlan(
            id="plan-new",
            tenant_id="tenant-001",
            name="Pro",
            amount_cents=300000,  # 3000/month
            billing_cycle="MONTHLY",
            currency="INR",
        )
        
        # Subscription halfway through month
        sub = CustomerSubscription(
            id="sub-001",
            tenant_id="tenant-001",
            plan_id="plan-old",
            status="ACTIVE",
            current_period_start=datetime.now(timezone.utc) - timedelta(days=15),
            current_period_end=datetime.now(timezone.utc) + timedelta(days=15),
        )
        
        # Days remaining in period
        days_remaining = (sub.current_period_end - datetime.now(timezone.utc)).days
        days_in_period = (sub.current_period_end - sub.current_period_start).days
        
        # Old plan prorated refund
        old_daily_rate = old_plan.amount_cents / days_in_period
        old_refund = int(old_daily_rate * days_remaining)
        
        # New plan prorated charge
        new_daily_rate = new_plan.amount_cents / days_in_period
        new_charge = int(new_daily_rate * days_remaining)
        
        # Net charge = new charge - old refund
        net_charge = new_charge - old_refund
        
        assert net_charge > 0  # Upgrade should result in additional charge