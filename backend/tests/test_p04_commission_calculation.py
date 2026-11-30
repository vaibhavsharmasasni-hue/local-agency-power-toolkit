"""P-04: Commission Calculation acceptance tests."""

import pytest
from datetime import datetime, timezone, timedelta
from unittest.mock import MagicMock

from app.models.payment import (
    CommissionRule,
    CommissionCalculation,
    PaymentTransaction,
)
from app.models.call_history import CallRecord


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
            if hasattr(obj, 'calculated_at') and obj.calculated_at is None:
                from datetime import datetime, timezone
                obj.calculated_at = datetime.now(timezone.utc)
    
    async def mock_commit():
        await mock_flush()
    
    async def mock_refresh(obj):
        if hasattr(obj, 'id') and obj.id is None:
            import uuid
            obj.id = str(uuid.uuid4())
        if hasattr(obj, 'created_at') and obj.created_at is None:
            from datetime import datetime, timezone
            obj.created_at = datetime.now(timezone.utc)
        if hasattr(obj, 'calculated_at') and obj.calculated_at is None:
            from datetime import datetime, timezone
            obj.calculated_at = datetime.now(timezone.utc)
    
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
def flat_rate_rule():
    """Flat rate commission rule (10%)."""
    return CommissionRule(
        id="rule-flat",
        tenant_id="tenant-001",
        name="Flat 10%",
        rule_type="FLAT_RATE",
        config={"rate_percent": 10},
        is_active=True,
        effective_from=datetime.now(timezone.utc) - timedelta(days=30),
        effective_to=None,
        created_at=datetime.now(timezone.utc),
        updated_at=datetime.now(timezone.utc),
    )


@pytest.fixture
def tiered_rule():
    """Tiered commission rule."""
    return CommissionRule(
        id="rule-tiered",
        tenant_id="tenant-001",
        name="Tiered Commission",
        rule_type="TIERED",
        config={
            "tiers": [
                {"threshold": 100000, "rate_percent": 5},   # First 1000: 5%
                {"threshold": 500000, "rate_percent": 10},  # Next 5000: 10%
                {"threshold": 0, "rate_percent": 15},       # Rest: 15%
            ]
        },
        is_active=True,
        effective_from=datetime.now(timezone.utc) - timedelta(days=30),
        effective_to=None,
        created_at=datetime.now(timezone.utc),
        updated_at=datetime.now(timezone.utc),
    )


@pytest.fixture
def volume_based_rule():
    """Volume-based commission rule."""
    return CommissionRule(
        id="rule-volume",
        tenant_id="tenant-001",
        name="Volume Based",
        rule_type="VOLUME_BASED",
        config={
            "base_rate_percent": 5,
            "thresholds": [
                {"min_amount": 1000000, "rate_percent": 8},
                {"min_amount": 5000000, "rate_percent": 12},
            ]
        },
        is_active=True,
        effective_from=datetime.now(timezone.utc) - timedelta(days=30),
        effective_to=None,
        created_at=datetime.now(timezone.utc),
        updated_at=datetime.now(timezone.utc),
    )


@pytest.fixture
def split_rule():
    """Split commission rule."""
    return CommissionRule(
        id="rule-split",
        tenant_id="tenant-001",
        name="Split Commission",
        rule_type="SPLIT",
        config={
            "total_rate_percent": 10,
            "split_ratios": {
                "agent_1": 0.6,
                "agent_2": 0.4,
            }
        },
        is_active=True,
        effective_from=datetime.now(timezone.utc) - timedelta(days=30),
        effective_to=None,
        created_at=datetime.now(timezone.utc),
        updated_at=datetime.now(timezone.utc),
    )


@pytest.fixture
def sample_payment():
    """Sample completed payment."""
    return PaymentTransaction(
        id="txn-001",
        tenant_id="tenant-001",
        call_record_id="call-001",
        amount_cents=500000,  # INR 5000
        currency="INR",
        status="COMPLETED",
        provider="SIMULATED",
        provider_transaction_id="sim_abc123",
        idempotency_key="idem-001",
        completed_at=datetime.now(timezone.utc),
    )


class TestCommissionRuleLifecycle:
    """Tests for commission rule CRUD operations."""

    @pytest.mark.asyncio
    async def test_create_commission_rule(self, mock_db_session):
        """Create a new commission rule."""
        from app.api.v1.commissions import create_commission_rule
        from app.schemas.payment import CommissionRuleCreate
        
        rule_data = CommissionRuleCreate(
            name="Test Rule",
            rule_type="FLAT_RATE",
            config={"rate_percent": 15},
            is_active=True,
            effective_from=datetime.now(timezone.utc),
            effective_to=None,
        )
        
        current_user = {"tenant_id": "tenant-001"}
        
        rule = await create_commission_rule(rule_data, mock_db_session, current_user)
        
        assert rule.name == "Test Rule"
        assert rule.rule_type == "FLAT_RATE"
        assert rule.config["rate_percent"] == 15
        assert rule.is_active is True
        assert mock_db_session.add.called
        mock_db_session.commit.assert_called()

    @pytest.mark.asyncio
    async def test_list_commission_rules(self, mock_db_session, flat_rate_rule):
        """List commission rules for tenant."""
        from app.api.v1.commissions import list_commission_rules
        
        mock_result = MagicMock()
        mock_result.scalars.return_value.all.return_value = [flat_rate_rule]
        mock_db_session.execute.return_value = mock_result
        
        current_user = {"tenant_id": "tenant-001"}
        
        response = await list_commission_rules(
            is_active=None, rule_type=None, limit=50, offset=0,
            db=mock_db_session, current_user=current_user
        )
        
        assert response.total == 1
        assert len(response.rules) == 1
        assert response.rules[0].rule_type == "FLAT_RATE"

    @pytest.mark.asyncio
    async def test_get_commission_rule(self, mock_db_session, flat_rate_rule):
        """Get a specific commission rule."""
        from app.api.v1.commissions import get_commission_rule
        
        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = flat_rate_rule
        mock_db_session.execute.return_value = mock_result
        
        current_user = {"tenant_id": "tenant-001"}
        
        rule = await get_commission_rule("rule-flat", mock_db_session, current_user)
        
        assert rule.id == "rule-flat"
        assert rule.name == "Flat 10%"


class TestCommissionCalculation:
    """Tests for commission calculation logic."""

    @pytest.mark.asyncio
    async def test_calculate_flat_rate_commission(self, mock_db_session, flat_rate_rule, sample_payment):
        """Calculate flat rate commission correctly."""
        from app.api.v1.commissions import calculate_commissions
        from app.schemas.payment import CommissionCalculateRequest
        
        # Mock rules lookup
        rules_result = MagicMock()
        rules_result.scalars.return_value.all.return_value = [flat_rate_rule]
        
        # Mock payments lookup
        payments_result = MagicMock()
        payments_result.scalars.return_value.all.return_value = [sample_payment]
        
        # Mock call records lookup
        calls_result = MagicMock()
        calls_result.scalars.return_value.all.return_value = []
        
        # Mock existing commission check (returns None - not calculated yet)
        existing_result = MagicMock()
        existing_result.scalar_one_or_none.return_value = None
        
        mock_db_session.execute.side_effect = [rules_result, payments_result, calls_result, existing_result]
        
        calc_request = CommissionCalculateRequest()
        current_user = {"tenant_id": "tenant-001"}
        
        calculations = await calculate_commissions(calc_request, mock_db_session, current_user)
        
        assert len(calculations) == 1
        calc = calculations[0]
        assert calc.gross_amount_cents == 500000
        assert calc.commission_amount_cents == 50000  # 10% of 500000
        assert calc.split_details == {"default": 50000}

    @pytest.mark.asyncio
    async def test_calculate_tiered_commission(self, mock_db_session, tiered_rule, sample_payment):
        """Calculate tiered commission correctly."""
        from app.api.v1.commissions import calculate_commissions
        from app.schemas.payment import CommissionCalculateRequest
        
        # 500000 amount:
        # Tier 1: 100000 * 5% = 5000
        # Tier 2: 400000 * 10% = 40000
        # Total: 45000
        
        existing_result = MagicMock()
        existing_result.scalar_one_or_none.return_value = None
        
        mock_db_session.execute.side_effect = [
            MagicMock(scalars=MagicMock(return_value=MagicMock(all=MagicMock(return_value=[tiered_rule])))),
            MagicMock(scalars=MagicMock(return_value=MagicMock(all=MagicMock(return_value=[sample_payment])))),
            MagicMock(scalars=MagicMock(return_value=MagicMock(all=MagicMock(return_value=[])))),
            existing_result,
        ]
        
        calc_request = CommissionCalculateRequest()
        current_user = {"tenant_id": "tenant-001"}
        
        calculations = await calculate_commissions(calc_request, mock_db_session, current_user)
        
        assert len(calculations) == 1
        calc = calculations[0]
        assert calc.gross_amount_cents == 500000
        assert calc.commission_amount_cents == 45000
        assert "tier_1" in calc.split_details
        assert "tier_2" in calc.split_details
        assert calc.split_details["tier_1"] == 5000
        assert calc.split_details["tier_2"] == 40000

    @pytest.mark.asyncio
    async def test_calculate_volume_based_commission(self, mock_db_session, volume_based_rule, sample_payment):
        """Calculate volume-based commission correctly."""
        from app.api.v1.commissions import calculate_commissions
        from app.schemas.payment import CommissionCalculateRequest
        
        # 500000 < 1000000, so base rate 5%
        # Commission = 500000 * 5% = 25000
        
        existing_result = MagicMock()
        existing_result.scalar_one_or_none.return_value = None
        
        mock_db_session.execute.side_effect = [
            MagicMock(scalars=MagicMock(return_value=MagicMock(all=MagicMock(return_value=[volume_based_rule])))),
            MagicMock(scalars=MagicMock(return_value=MagicMock(all=MagicMock(return_value=[sample_payment])))),
            MagicMock(scalars=MagicMock(return_value=MagicMock(all=MagicMock(return_value=[])))),
            existing_result,
        ]
        
        calc_request = CommissionCalculateRequest()
        current_user = {"tenant_id": "tenant-001"}
        
        calculations = await calculate_commissions(calc_request, mock_db_session, current_user)
        
        assert len(calculations) == 1
        calc = calculations[0]
        assert calc.commission_amount_cents == 25000

    @pytest.mark.asyncio
    async def test_calculate_volume_based_commission_high_volume(self, mock_db_session, volume_based_rule):
        """Calculate volume-based commission at high volume tier."""
        from app.api.v1.commissions import calculate_commissions
        from app.schemas.payment import CommissionCalculateRequest
        
        high_payment = PaymentTransaction(
            id="txn-high",
            tenant_id="tenant-001",
            call_record_id="call-002",
            amount_cents=6000000,  # 60000 - qualifies for 12% tier
            currency="INR",
            status="COMPLETED",
            provider="SIMULATED",
            provider_transaction_id="sim_high",
            idempotency_key="idem-high",
            completed_at=datetime.now(timezone.utc),
        )
        
        # 6000000 >= 5000000, so rate = 12%
        # Commission = 6000000 * 12% = 720000
        
        existing_result = MagicMock()
        existing_result.scalar_one_or_none.return_value = None
        
        mock_db_session.execute.side_effect = [
            MagicMock(scalars=MagicMock(return_value=MagicMock(all=MagicMock(return_value=[volume_based_rule])))),
            MagicMock(scalars=MagicMock(return_value=MagicMock(all=MagicMock(return_value=[high_payment])))),
            MagicMock(scalars=MagicMock(return_value=MagicMock(all=MagicMock(return_value=[])))),
            existing_result,
        ]
        
        calc_request = CommissionCalculateRequest()
        current_user = {"tenant_id": "tenant-001"}
        
        calculations = await calculate_commissions(calc_request, mock_db_session, current_user)
        
        assert len(calculations) == 1
        calc = calculations[0]
        assert calc.commission_amount_cents == 720000

    @pytest.mark.asyncio
    async def test_calculate_split_commission(self, mock_db_session, split_rule, sample_payment):
        """Calculate split commission correctly."""
        from app.api.v1.commissions import calculate_commissions
        from app.schemas.payment import CommissionCalculateRequest
        
        # 500000 * 10% = 50000 total
        # agent_1: 50000 * 0.6/1.0 = 30000
        # agent_2: 50000 * 0.4/1.0 = 20000
        
        existing_result = MagicMock()
        existing_result.scalar_one_or_none.return_value = None
        
        mock_db_session.execute.side_effect = [
            MagicMock(scalars=MagicMock(return_value=MagicMock(all=MagicMock(return_value=[split_rule])))),
            MagicMock(scalars=MagicMock(return_value=MagicMock(all=MagicMock(return_value=[sample_payment])))),
            MagicMock(scalars=MagicMock(return_value=MagicMock(all=MagicMock(return_value=[])))),
            existing_result,
        ]
        
        calc_request = CommissionCalculateRequest()
        current_user = {"tenant_id": "tenant-001"}
        
        calculations = await calculate_commissions(calc_request, mock_db_session, current_user)
        
        assert len(calculations) == 1
        calc = calculations[0]
        assert calc.commission_amount_cents == 50000
        assert calc.split_details["agent_1"] == 30000
        assert calc.split_details["agent_2"] == 20000

    @pytest.mark.asyncio
    async def test_calculate_commissions_for_period(self, mock_db_session, flat_rate_rule, sample_payment):
        """Calculate commissions for a specific period."""
        from app.api.v1.commissions import calculate_commissions
        from app.schemas.payment import CommissionCalculateRequest
        
        period_start = datetime.now(timezone.utc) - timedelta(days=30)
        period_end = datetime.now(timezone.utc)
        
        existing_result = MagicMock()
        existing_result.scalar_one_or_none.return_value = None
        
        mock_db_session.execute.side_effect = [
            MagicMock(scalars=MagicMock(return_value=MagicMock(all=MagicMock(return_value=[flat_rate_rule])))),
            MagicMock(scalars=MagicMock(return_value=MagicMock(all=MagicMock(return_value=[sample_payment])))),
            MagicMock(scalars=MagicMock(return_value=MagicMock(all=MagicMock(return_value=[])))),
            existing_result,
        ]
        
        calc_request = CommissionCalculateRequest(
            period_start=period_start,
            period_end=period_end,
        )
        current_user = {"tenant_id": "tenant-001"}
        
        calculations = await calculate_commissions(calc_request, mock_db_session, current_user)
        
        assert len(calculations) == 1


class TestCommissionCalculationWorkflow:
    """Tests for commission calculation workflow."""

    @pytest.mark.asyncio
    async def test_skip_already_calculated_payment(self, mock_db_session, flat_rate_rule, sample_payment):
        """Skip payments that already have commission calculated."""
        from app.api.v1.commissions import calculate_commissions
        from app.schemas.payment import CommissionCalculateRequest
        from app.models.payment import CommissionCalculation
        
        # Existing calculation for this payment
        existing_calc = CommissionCalculation(
            id="calc-existing",
            tenant_id="tenant-001",
            rule_id="rule-flat",
            payment_transaction_id="txn-001",
            gross_amount_cents=500000,
            commission_amount_cents=50000,
            status="PENDING",
        )
        
        # First execute: rules, second: payments, third: existing calc check
        rules_result = MagicMock()
        rules_result.scalars.return_value.all.return_value = [flat_rate_rule]
        
        payments_result = MagicMock()
        payments_result.scalars.return_value.all.return_value = [sample_payment]
        
        calc_check_result = MagicMock()
        calc_check_result.scalar_one_or_none.return_value = existing_calc
        
        calls_result = MagicMock()
        calls_result.scalars.return_value.all.return_value = []
        
        mock_db_session.execute.side_effect = [
            rules_result, payments_result, calc_check_result, calls_result
        ]
        
        calc_request = CommissionCalculateRequest()
        current_user = {"tenant_id": "tenant-001"}
        
        calculations = await calculate_commissions(calc_request, mock_db_session, current_user)
        
        # Should skip already calculated payment
        assert len(calculations) == 0

    @pytest.mark.asyncio
    async def test_list_commission_calculations(self, mock_db_session):
        """List commission calculations."""
        from app.api.v1.commissions import list_commission_calculations
        from app.models.payment import CommissionCalculation
        
        calc = CommissionCalculation(
            id="calc-001",
            tenant_id="tenant-001",
            rule_id="rule-flat",
            payment_transaction_id="txn-001",
            gross_amount_cents=500000,
            commission_amount_cents=50000,
            split_details={"default": 50000},
            status="PENDING",
            calculated_at=datetime.now(timezone.utc),
        )
        
        mock_result = MagicMock()
        mock_result.scalars.return_value.all.return_value = [calc]
        mock_db_session.execute.return_value = mock_result
        
        current_user = {"tenant_id": "tenant-001"}
        
        response = await list_commission_calculations(
            status=None, rule_id=None, payment_transaction_id=None,
            limit=50, offset=0, db=mock_db_session, current_user=current_user
        )
        
        assert response.total == 1
        assert len(response.calculations) == 1
        assert response.calculations[0].status == "PENDING"

    @pytest.mark.asyncio
    async def test_approve_commission(self, mock_db_session):
        """Approve a commission for payout."""
        from app.api.v1.commissions import approve_commission
        from app.models.payment import CommissionCalculation
        from fastapi import HTTPException
        
        calc = CommissionCalculation(
            id="calc-001",
            tenant_id="tenant-001",
            rule_id="rule-flat",
            payment_transaction_id="txn-001",
            gross_amount_cents=500000,
            commission_amount_cents=50000,
            status="PENDING",
        )
        
        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = calc
        mock_db_session.execute.return_value = mock_result
        
        current_user = {"tenant_id": "tenant-001", "sub": "reviewer-001"}
        
        approved = await approve_commission("calc-001", {}, mock_db_session, current_user)
        
        assert approved.status == "APPROVED"
        assert approved.approved_at is not None
        assert approved.approved_by == "reviewer-001"

    @pytest.mark.asyncio
    async def test_approve_already_approved_commission(self, mock_db_session):
        """Approving an already approved commission should fail."""
        from app.api.v1.commissions import approve_commission
        from app.models.payment import CommissionCalculation
        from fastapi import HTTPException
        
        calc = CommissionCalculation(
            id="calc-001",
            tenant_id="tenant-001",
            rule_id="rule-flat",
            payment_transaction_id="txn-001",
            gross_amount_cents=500000,
            commission_amount_cents=50000,
            status="APPROVED",
        )
        
        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = calc
        mock_db_session.execute.return_value = mock_result
        
        current_user = {"tenant_id": "tenant-001"}
        
        with pytest.raises(HTTPException) as exc:
            await approve_commission("calc-001", {}, mock_db_session, current_user)
        
        assert exc.value.status_code == 400


class TestCommissionPayoutWorkflow:
    """Tests for commission payout workflow."""

    @pytest.mark.asyncio
    async def test_mark_commission_paid(self, mock_db_session):
        """Mark a commission as paid out."""
        from app.api.v1.commissions import mark_commission_paid
        from app.models.payment import CommissionCalculation
        
        calc = CommissionCalculation(
            id="calc-001",
            tenant_id="tenant-001",
            rule_id="rule-flat",
            payment_transaction_id="txn-001",
            gross_amount_cents=500000,
            commission_amount_cents=50000,
            status="APPROVED",
            approved_at=datetime.now(timezone.utc) - timedelta(days=1),
        )
        
        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = calc
        mock_db_session.execute.return_value = mock_result
        
        current_user = {"tenant_id": "tenant-001"}
        
        paid = await mark_commission_paid("calc-001", mock_db_session, current_user)
        
        assert paid.status == "PAID"
        assert paid.paid_at is not None

    @pytest.mark.asyncio
    async def test_clawback_commission(self, mock_db_session):
        """Clawback a commission (e.g., due to refund)."""
        from app.api.v1.commissions import clawback_commission
        from app.models.payment import CommissionCalculation
        
        calc = CommissionCalculation(
            id="calc-001",
            tenant_id="tenant-001",
            rule_id="rule-flat",
            payment_transaction_id="txn-001",
            gross_amount_cents=500000,
            commission_amount_cents=50000,
            status="PAID",
            paid_at=datetime.now(timezone.utc) - timedelta(days=1),
        )
        
        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = calc
        mock_db_session.execute.return_value = mock_result
        
        current_user = {"tenant_id": "tenant-001"}
        
        clawed_back = await clawback_commission(
            "calc-001", "Customer refund requested", mock_db_session, current_user
        )
        
        assert clawed_back.status == "CLAWED_BACK"
        assert "clawback_reason" in clawed_back.payment_metadata
        assert clawed_back.payment_metadata["clawback_reason"] == "Customer refund requested"

    @pytest.mark.asyncio
    async def test_payout_schedule(self, mock_db_session):
        """Get commission payout schedule."""
        from app.api.v1.commissions import get_payout_schedule
        from app.models.payment import CommissionCalculation
        
        calc1 = CommissionCalculation(
            id="calc-1",
            tenant_id="tenant-001",
            rule_id="rule-1",
            payment_transaction_id="txn-1",
            gross_amount_cents=500000,
            commission_amount_cents=50000,
            status="APPROVED",
            calculated_at=datetime.now(timezone.utc),
            split_details={"default": 50000},
        )
        
        calc2 = CommissionCalculation(
            id="calc-2",
            tenant_id="tenant-001",
            rule_id="rule-1",
            payment_transaction_id="txn-2",
            gross_amount_cents=300000,
            commission_amount_cents=30000,
            status="APPROVED",
            calculated_at=datetime.now(timezone.utc),
            split_details={"default": 30000},
        )
        
        # Mock count query result
        count_result = MagicMock()
        count_result.scalar_one.return_value = 2
        
        # Mock data query result
        data_result = MagicMock()
        data_result.scalars.return_value.all.return_value = [calc1, calc2]
        
        mock_db_session.execute.side_effect = [count_result, data_result]
        
        current_user = {"tenant_id": "tenant-001"}
        
        schedule = await get_payout_schedule(
            status="APPROVED", limit=50, offset=0,
            db=mock_db_session, current_user=current_user
        )
        
        assert schedule.total == 2
        assert schedule.total_amount_cents == 80000
        assert len(schedule.payouts) == 2


class TestCommissionTenantIsolation:
    """Tests for tenant isolation on commissions."""

    @pytest.mark.asyncio
    async def test_rules_filtered_by_tenant(self, mock_db_session):
        """Commission rule queries filter by tenant_id."""
        from app.api.v1.commissions import list_commission_rules
        
        mock_result = MagicMock()
        mock_result.scalars.return_value.all.return_value = []
        mock_db_session.execute.return_value = mock_result
        
        current_user = {"tenant_id": "tenant-a"}
        
        await list_commission_rules(
            is_active=None, rule_type=None, limit=50, offset=0,
            db=mock_db_session, current_user=current_user
        )
        
        call_args = mock_db_session.execute.call_args
        query = call_args[0][0]
        assert "tenant_id" in str(query)

    @pytest.mark.asyncio
    async def test_calculations_filtered_by_tenant(self, mock_db_session):
        """Commission calculation queries filter by tenant_id."""
        from app.api.v1.commissions import list_commission_calculations
        
        mock_result = MagicMock()
        mock_result.scalars.return_value.all.return_value = []
        mock_db_session.execute.return_value = mock_result
        
        current_user = {"tenant_id": "tenant-a"}
        
        await list_commission_calculations(
            status=None, rule_id=None, payment_transaction_id=None,
            limit=50, offset=0, db=mock_db_session, current_user=current_user
        )
        
        call_args = mock_db_session.execute.call_args
        query = call_args[0][0]
        assert "tenant_id" in str(query)


class TestCommissionRuleEffectiveDates:
    """Tests for commission rule effective date logic."""

    @pytest.mark.asyncio
    async def test_only_active_rules_in_period_used(self, mock_db_session):
        """Only rules effective in the period are used for calculation."""
        from app.api.v1.commissions import calculate_commissions
        from app.schemas.payment import CommissionCalculateRequest
        from app.models.payment import CommissionRule, PaymentTransaction
        
        # Rule not yet effective
        future_rule = CommissionRule(
            id="rule-future",
            tenant_id="tenant-001",
            name="Future Rule",
            rule_type="FLAT_RATE",
            config={"rate_percent": 20},
            is_active=True,
            effective_from=datetime.now(timezone.utc) + timedelta(days=30),  # Future
            effective_to=None,
            created_at=datetime.now(timezone.utc),
            updated_at=datetime.now(timezone.utc),
        )
        
        # Rule expired
        expired_rule = CommissionRule(
            id="rule-expired",
            tenant_id="tenant-001",
            name="Expired Rule",
            rule_type="FLAT_RATE",
            config={"rate_percent": 5},
            is_active=True,
            effective_from=datetime.now(timezone.utc) - timedelta(days=60),
            effective_to=datetime.now(timezone.utc) - timedelta(days=1),  # Past
            created_at=datetime.now(timezone.utc),
            updated_at=datetime.now(timezone.utc),
        )
        
        # Active rule
        active_rule = CommissionRule(
            id="rule-active",
            tenant_id="tenant-001",
            name="Active Rule",
            rule_type="FLAT_RATE",
            config={"rate_percent": 10},
            is_active=True,
            effective_from=datetime.now(timezone.utc) - timedelta(days=30),
            effective_to=None,
            created_at=datetime.now(timezone.utc),
            updated_at=datetime.now(timezone.utc),
        )
        
        payment = PaymentTransaction(
            id="txn-001",
            tenant_id="tenant-001",
            amount_cents=500000,
            currency="INR",
            status="COMPLETED",
            provider="SIMULATED",
            provider_transaction_id="sim_001",
            idempotency_key="idem-001",
            completed_at=datetime.now(timezone.utc),
        )
        
        # Only active rule should be returned
        rules_result = MagicMock()
        rules_result.scalars.return_value.all.return_value = [active_rule]
        
        payments_result = MagicMock()
        payments_result.scalars.return_value.all.return_value = [payment]
        
        calls_result = MagicMock()
        calls_result.scalars.return_value.all.return_value = []
        
        existing_result = MagicMock()
        existing_result.scalar_one_or_none.return_value = None
        
        mock_db_session.execute.side_effect = [
            rules_result, payments_result, calls_result, existing_result
        ]
        
        calc_request = CommissionCalculateRequest()
        current_user = {"tenant_id": "tenant-001"}
        
        calculations = await calculate_commissions(calc_request, mock_db_session, current_user)
        
        assert len(calculations) == 1
        assert calculations[0].rule_id == "rule-active"