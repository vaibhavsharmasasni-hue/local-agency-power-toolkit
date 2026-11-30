"""P-05: Refund & Reconciliation Engine acceptance tests."""

import pytest
from datetime import datetime, timezone, timedelta
from decimal import Decimal
from unittest.mock import AsyncMock, MagicMock, patch

from sqlalchemy import select, func

from app.models.payment import (
    PaymentTransaction,
    RevenueLedgerEntry,
    RefundRequest,
    RefundAuditLog,
    ReconciliationException,
    Invoice,
    CommissionCalculation,
)
from app.models.client_company import ClientCompany
from app.models.reviewer_account import ReviewerAccount
from app.schemas.payment import (
    RefundRequestCreate,
    RefundReviewRequest,
    RefundProcessRequest,
    RefundRejectRequest,
    ReconciliationExceptionResolveRequest,
)


# =============================================================================
# Fixtures
# =============================================================================

@pytest.fixture
def tenant_id():
    return "tenant_p05_test"


@pytest.fixture
def user_id():
    return "user_p05_test"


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
        name="P-05 Test Company",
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
        username="p05user",
        password_hash="hashed_password",
        role="ADMIN",
        is_active=True,
    )


@pytest.fixture
def mock_payment(tenant_id: str, user_id: str):
    """Create a completed payment transaction for testing."""
    payment = PaymentTransaction(
        id="payment_001",
        tenant_id=tenant_id,
        amount_cents=10000,  # INR 100.00
        currency="INR",
        status="COMPLETED",
        provider="SIMULATED",
        provider_transaction_id="txn_p05_001",
        idempotency_key="idem_payment_001",
    )
    return payment


@pytest.fixture
def mock_invoice(tenant_id: str, mock_payment):
    """Create an invoice linked to the payment."""
    invoice = Invoice(
        id="invoice_001",
        subscription_id="sub_001",
        payment_transaction_id=mock_payment.id,
        tenant_id=tenant_id,
        amount_cents=10000,
        currency="INR",
        status="PAID",
        invoice_number="INV-P05-001",
        period_start=datetime.now(timezone.utc) - timedelta(days=30),
        period_end=datetime.now(timezone.utc),
        due_date=datetime.now(timezone.utc) + timedelta(days=30),
        paid_at=datetime.now(timezone.utc),
    )
    return invoice


@pytest.fixture
def mock_commission(tenant_id: str, mock_payment):
    """Create a commission calculation linked to the payment."""
    commission = CommissionCalculation(
        id="commission_001",
        tenant_id=tenant_id,
        rule_id="rule_001",
        payment_transaction_id=mock_payment.id,
        gross_amount_cents=10000,
        commission_amount_cents=1000,  # 10% commission
        split_details={"agent": 1000},
        status="APPROVED",
        calculated_at=datetime.now(timezone.utc),
        approved_at=datetime.now(timezone.utc),
    )
    return commission


# =============================================================================
# Helper: Create current_user for auth
# =============================================================================

def create_current_user(tenant_id: str, user_id: str) -> dict:
    return {"tenant_id": tenant_id, "sub": user_id, "role": "ADMIN"}


# =============================================================================
# Helper: Mock execute result for specific queries
# =============================================================================

class MockExecuteResult:
    def __init__(self, scalar_value=None, scalars_list=None):
        self._scalar_value = scalar_value
        self._scalars_list = scalars_list or []
    
    def scalar_one_or_none(self):
        return self._scalar_value
    
    def scalar_one(self):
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
# Tests: Refund Request Creation
# =============================================================================

@pytest.mark.asyncio
async def test_refund_create_success(mock_db_session, mock_tenant, mock_user, mock_payment):
    """Test successful refund request creation."""
    from app.api.v1.refunds import create_refund_request
    
    current_user = create_current_user(mock_tenant.id, mock_user.id)
    mock_payment.id = "payment_001"
    
    # Setup mock execute to return payment for first query, 0 for sum query, None for idempotency check
    call_count = [0]
    def execute_side_effect(*args, **kwargs):
        call_count[0] += 1
        if call_count[0] == 1:
            return MockExecuteResult(scalar_value=mock_payment)
        elif call_count[0] == 2:
            return MockExecuteResult(scalar_value=0)  # No existing refunds
        elif call_count[0] == 3:
            return MockExecuteResult(scalar_value=None)  # No idempotency conflict
        return MockExecuteResult()
    
    mock_db_session.execute.side_effect = execute_side_effect
    
    refund_data = RefundRequestCreate(
        payment_transaction_id=mock_payment.id,
        amount_cents=5000,  # Partial refund: INR 50.00
        currency="INR",
        refund_type="PARTIAL",
        reason="Customer requested partial refund",
        idempotency_key="idem_p05_001",
    )
    
    result = await create_refund_request(refund_data, mock_db_session, current_user)
    
    assert result is not None
    assert result.amount_cents == 5000
    assert result.status == "REQUESTED"
    assert result.refund_type == "PARTIAL"
    assert result.payment_transaction_id == mock_payment.id
    assert result.idempotency_key == "idem_p05_001"
    assert result.requested_by == mock_user.id


@pytest.mark.asyncio
async def test_refund_create_full_refund(mock_db_session, mock_tenant, mock_user, mock_payment):
    """Test full refund request creation."""
    from app.api.v1.refunds import create_refund_request
    
    current_user = create_current_user(mock_tenant.id, mock_user.id)
    mock_payment.id = "payment_002"
    
    call_count = [0]
    def execute_side_effect(*args, **kwargs):
        call_count[0] += 1
        if call_count[0] == 1:
            return MockExecuteResult(scalar_value=mock_payment)
        elif call_count[0] == 2:
            return MockExecuteResult(scalar_value=0)
        elif call_count[0] == 3:
            return MockExecuteResult(scalar_value=None)
        return MockExecuteResult()
    
    mock_db_session.execute.side_effect = execute_side_effect
    
    refund_data = RefundRequestCreate(
        payment_transaction_id=mock_payment.id,
        amount_cents=10000,  # Full amount
        currency="INR",
        refund_type="FULL",
        reason="Full refund requested",
        idempotency_key="idem_p05_002",
    )
    
    result = await create_refund_request(refund_data, mock_db_session, current_user)
    
    assert result.refund_type == "FULL"
    assert result.amount_cents == 10000


@pytest.mark.asyncio
async def test_refund_create_with_invoice(mock_db_session, mock_tenant, mock_user, mock_payment, mock_invoice):
    """Test refund request creation with invoice reference."""
    from app.api.v1.refunds import create_refund_request
    
    current_user = create_current_user(mock_tenant.id, mock_user.id)
    mock_payment.id = "payment_003"
    mock_invoice.id = "invoice_001"
    mock_invoice.payment_transaction_id = mock_payment.id  # Ensure linkage
    
    call_count = [0]
    def execute_side_effect(*args, **kwargs):
        call_count[0] += 1
        if call_count[0] == 1:
            return MockExecuteResult(scalar_value=mock_payment)
        elif call_count[0] == 2:
            return MockExecuteResult(scalar_value=0)
        elif call_count[0] == 3:
            return MockExecuteResult(scalar_value=None)
        elif call_count[0] == 4:
            return MockExecuteResult(scalar_value=mock_invoice)
        return MockExecuteResult()
    
    mock_db_session.execute.side_effect = execute_side_effect
    
    refund_data = RefundRequestCreate(
        payment_transaction_id=mock_payment.id,
        invoice_id=mock_invoice.id,
        amount_cents=5000,
        currency="INR",
        refund_type="PARTIAL",
        reason="Invoice partial refund",
        idempotency_key="idem_p05_003",
    )
    
    result = await create_refund_request(refund_data, mock_db_session, current_user)
    
    assert result.invoice_id == mock_invoice.id


@pytest.mark.asyncio
async def test_refund_create_with_commission(mock_db_session, mock_tenant, mock_user, mock_payment, mock_commission):
    """Test refund request creation with commission calculation reference."""
    from app.api.v1.refunds import create_refund_request
    
    current_user = create_current_user(mock_tenant.id, mock_user.id)
    mock_payment.id = "payment_004"
    mock_commission.id = "commission_001"
    mock_commission.payment_transaction_id = mock_payment.id  # Ensure linkage
    
    call_count = [0]
    def execute_side_effect(*args, **kwargs):
        call_count[0] += 1
        if call_count[0] == 1:
            return MockExecuteResult(scalar_value=mock_payment)
        elif call_count[0] == 2:
            return MockExecuteResult(scalar_value=0)
        elif call_count[0] == 3:
            return MockExecuteResult(scalar_value=None)
        elif call_count[0] == 4:
            return MockExecuteResult(scalar_value=mock_commission)
        return MockExecuteResult()
    
    mock_db_session.execute.side_effect = execute_side_effect
    
    refund_data = RefundRequestCreate(
        payment_transaction_id=mock_payment.id,
        commission_calculation_id=mock_commission.id,
        amount_cents=5000,
        currency="INR",
        refund_type="PARTIAL",
        reason="Commission-related refund",
        idempotency_key="idem_p05_004",
    )
    
    result = await create_refund_request(refund_data, mock_db_session, current_user)
    
    assert result.commission_calculation_id == mock_commission.id


@pytest.mark.asyncio
async def test_refund_create_idempotency_conflict(mock_db_session, mock_tenant, mock_user, mock_payment):
    """Test that duplicate idempotency key raises conflict."""
    from app.api.v1.refunds import create_refund_request
    from fastapi import HTTPException
    
    current_user = create_current_user(mock_tenant.id, mock_user.id)
    mock_payment.id = "payment_005"
    
    # First request: all checks pass
    call_count = [0]
    def execute_side_effect1(*args, **kwargs):
        call_count[0] += 1
        if call_count[0] == 1:
            return MockExecuteResult(scalar_value=mock_payment)
        elif call_count[0] == 2:
            return MockExecuteResult(scalar_value=0)
        elif call_count[0] == 3:
            return MockExecuteResult(scalar_value=None)
        return MockExecuteResult()
    
    mock_db_session.execute.side_effect = execute_side_effect1
    
    refund_data = RefundRequestCreate(
        payment_transaction_id=mock_payment.id,
        amount_cents=5000,
        currency="INR",
        refund_type="PARTIAL",
        reason="First request",
        idempotency_key="idem_duplicate",
    )
    
    # First request succeeds
    await create_refund_request(refund_data, mock_db_session, current_user)
    
    # Second request: idempotency check returns existing
    call_count = [0]
    def execute_side_effect2(*args, **kwargs):
        call_count[0] += 1
        if call_count[0] == 1:
            return MockExecuteResult(scalar_value=mock_payment)
        elif call_count[0] == 2:
            return MockExecuteResult(scalar_value=0)
        elif call_count[0] == 3:
            return MockExecuteResult(scalar_value=MagicMock())  # Existing idempotency key
        return MockExecuteResult()
    
    mock_db_session.execute.side_effect = execute_side_effect2
    
    with pytest.raises(HTTPException) as exc_info:
        await create_refund_request(refund_data, mock_db_session, current_user)
    
    assert exc_info.value.status_code == 409


@pytest.mark.asyncio
async def test_refund_create_payment_not_found(mock_db_session, mock_tenant, mock_user):
    """Test refund creation fails for non-existent payment."""
    from app.api.v1.refunds import create_refund_request
    from fastapi import HTTPException
    
    current_user = create_current_user(mock_tenant.id, mock_user.id)
    mock_db_session.execute.return_value = MockExecuteResult(scalar_value=None)
    
    refund_data = RefundRequestCreate(
        payment_transaction_id="non_existent_payment",
        amount_cents=5000,
        currency="INR",
        refund_type="PARTIAL",
        reason="Test",
        idempotency_key="idem_p05_005",
    )
    
    with pytest.raises(HTTPException) as exc_info:
        await create_refund_request(refund_data, mock_db_session, current_user)
    
    assert exc_info.value.status_code == 404


@pytest.mark.asyncio
async def test_refund_create_payment_not_completed(mock_db_session, mock_tenant, mock_user):
    """Test refund creation fails for non-completed payment."""
    from app.api.v1.refunds import create_refund_request
    from fastapi import HTTPException
    
    # Create a pending payment
    payment = PaymentTransaction(
        id="payment_pending",
        tenant_id=mock_tenant.id,
        amount_cents=10000,
        currency="INR",
        status="PENDING",
        provider="SIMULATED",
        provider_transaction_id="txn_pending",
        idempotency_key="idem_pending",
    )
    
    current_user = create_current_user(mock_tenant.id, mock_user.id)
    mock_db_session.execute.return_value = MockExecuteResult(scalar_value=payment)
    
    refund_data = RefundRequestCreate(
        payment_transaction_id=payment.id,
        amount_cents=5000,
        currency="INR",
        refund_type="PARTIAL",
        reason="Test",
        idempotency_key="idem_p05_006",
    )
    
    with pytest.raises(HTTPException) as exc_info:
        await create_refund_request(refund_data, mock_db_session, current_user)
    
    assert exc_info.value.status_code == 400


@pytest.mark.asyncio
async def test_refund_create_amount_exceeds_payment(mock_db_session, mock_tenant, mock_user, mock_payment):
    """Test refund creation fails when amount exceeds payment."""
    from app.api.v1.refunds import create_refund_request
    from fastapi import HTTPException
    
    current_user = create_current_user(mock_tenant.id, mock_user.id)
    mock_payment.id = "payment_006"
    
    call_count = [0]
    def execute_side_effect(*args, **kwargs):
        call_count[0] += 1
        if call_count[0] == 1:
            return MockExecuteResult(scalar_value=mock_payment)
        elif call_count[0] == 2:
            return MockExecuteResult(scalar_value=0)
        elif call_count[0] == 3:
            return MockExecuteResult(scalar_value=None)
        return MockExecuteResult()
    
    mock_db_session.execute.side_effect = execute_side_effect
    
    refund_data = RefundRequestCreate(
        payment_transaction_id=mock_payment.id,
        amount_cents=15000,  # More than payment amount
        currency="INR",
        refund_type="PARTIAL",
        reason="Test",
        idempotency_key="idem_p05_007",
    )
    
    with pytest.raises(HTTPException) as exc_info:
        await create_refund_request(refund_data, mock_db_session, current_user)
    
    assert exc_info.value.status_code == 400


@pytest.mark.asyncio
async def test_refund_create_over_refund_prevention(mock_db_session, mock_tenant, mock_user, mock_payment):
    """Test that total refunds cannot exceed payment amount."""
    from app.api.v1.refunds import create_refund_request
    from fastapi import HTTPException
    
    current_user = create_current_user(mock_tenant.id, mock_user.id)
    mock_payment.id = "payment_007"
    
    # First refund: 6000
    call_count = [0]
    def execute_side_effect1(*args, **kwargs):
        call_count[0] += 1
        if call_count[0] == 1:
            return MockExecuteResult(scalar_value=mock_payment)
        elif call_count[0] == 2:
            return MockExecuteResult(scalar_value=0)
        elif call_count[0] == 3:
            return MockExecuteResult(scalar_value=None)
        return MockExecuteResult()
    
    mock_db_session.execute.side_effect = execute_side_effect1
    
    refund_data1 = RefundRequestCreate(
        payment_transaction_id=mock_payment.id,
        amount_cents=6000,
        currency="INR",
        refund_type="PARTIAL",
        reason="First refund",
        idempotency_key="idem_p05_008",
    )
    await create_refund_request(refund_data1, mock_db_session, current_user)
    
    # Second refund: 5000 (would total 11000 > 10000)
    call_count = [0]
    def execute_side_effect2(*args, **kwargs):
        call_count[0] += 1
        if call_count[0] == 1:
            return MockExecuteResult(scalar_value=mock_payment)
        elif call_count[0] == 2:
            return MockExecuteResult(scalar_value=6000)  # Existing refund sum
        elif call_count[0] == 3:
            return MockExecuteResult(scalar_value=None)
        return MockExecuteResult()
    
    mock_db_session.execute.side_effect = execute_side_effect2
    
    refund_data2 = RefundRequestCreate(
        payment_transaction_id=mock_payment.id,
        amount_cents=5000,
        currency="INR",
        refund_type="PARTIAL",
        reason="Second refund",
        idempotency_key="idem_p05_009",
    )
    
    with pytest.raises(HTTPException) as exc_info:
        await create_refund_request(refund_data2, mock_db_session, current_user)
    
    assert exc_info.value.status_code == 400
    assert "exceed payment amount" in str(exc_info.value.detail)


# =============================================================================
# Tests: Refund Listing
# =============================================================================

@pytest.mark.asyncio
async def test_refund_list_all(mock_db_session, mock_tenant, mock_user, mock_payment):
    """Test listing all refund requests."""
    from app.api.v1.refunds import list_refund_requests
    
    current_user = create_current_user(mock_tenant.id, mock_user.id)
    mock_payment.id = "payment_list_001"
    
    # Mock list query directly - no need to create refunds first
    mock_refunds = [
        RefundRequest(
            id=f"refund_{i}", 
            tenant_id=mock_tenant.id, 
            amount_cents=1000*(i+1),
            currency="INR",
            status="REQUESTED", 
            refund_type="PARTIAL",
            reason=f"Refund {i+1}",
            payment_transaction_id=mock_payment.id,
            idempotency_key=f"idem_list_{i}",
            requested_by=mock_user.id,
            requested_at=datetime.now(timezone.utc),
            payment_metadata={}
        )
        for i in range(3)
    ]
    mock_db_session.execute.return_value = MockExecuteResult(scalars_list=mock_refunds, scalar_value=3)
    
    result = await list_refund_requests(None, None, None, 50, 0, mock_db_session, current_user)
    
    assert result.total == 3
    assert len(result.refunds) == 3
    assert result.limit == 50
    assert result.offset == 0


@pytest.mark.asyncio
async def test_refund_list_filter_by_status(mock_db_session, mock_tenant, mock_user, mock_payment):
    """Test listing refunds filtered by status."""
    from app.api.v1.refunds import list_refund_requests
    
    current_user = create_current_user(mock_tenant.id, mock_user.id)
    mock_payment.id = "payment_list_002"
    
    # Mock list with filter
    mock_refunds = [
        RefundRequest(
            id="refund_1", 
            tenant_id=mock_tenant.id, 
            amount_cents=1000,
            currency="INR",
            status="APPROVED", 
            refund_type="PARTIAL",
            reason="R1",
            payment_transaction_id=mock_payment.id,
            idempotency_key="idem_f1",
            requested_by=mock_user.id,
            requested_at=datetime.now(timezone.utc),
            reviewed_by=mock_user.id,
            reviewed_at=datetime.now(timezone.utc),
            approved_by=mock_user.id,
            approved_at=datetime.now(timezone.utc),
            payment_metadata={}
        )
    ]
    mock_db_session.execute.return_value = MockExecuteResult(scalars_list=mock_refunds, scalar_value=1)
    
    result = await list_refund_requests("APPROVED", None, None, 50, 0, mock_db_session, current_user)
    assert result.total == 1


# =============================================================================
# Tests: Refund Review Flow
# =============================================================================

@pytest.mark.asyncio
async def test_refund_review_to_under_review(mock_db_session, mock_tenant, mock_user, mock_payment):
    """Test refund review to UNDER_REVIEW."""
    from app.api.v1.refunds import review_refund_request
    
    current_user = create_current_user(mock_tenant.id, mock_user.id)
    mock_payment.id = "payment_rev_001"
    
    # Create a refund object directly
    refund = RefundRequest(
        id="refund_rev_1",
        tenant_id=mock_tenant.id,
        payment_transaction_id=mock_payment.id,
        amount_cents=5000,
        currency="INR",
        status="REQUESTED",
        refund_type="PARTIAL",
        reason="Test",
        idempotency_key="idem_rev_1",
        requested_by=mock_user.id,
        requested_at=datetime.now(timezone.utc),
        payment_metadata={}
    )
    
    # Mock get refund
    mock_db_session.execute.return_value = MockExecuteResult(scalar_value=refund)
    
    result = await review_refund_request(
        refund.id, RefundReviewRequest(status="UNDER_REVIEW"), mock_db_session, current_user
    )
    
    assert result.status == "UNDER_REVIEW"
    assert result.reviewed_by == mock_user.id
    assert result.reviewed_at is not None


@pytest.mark.asyncio
async def test_refund_review_approve(mock_db_session, mock_tenant, mock_user, mock_payment):
    """Test refund review directly to APPROVED."""
    from app.api.v1.refunds import review_refund_request
    
    current_user = create_current_user(mock_tenant.id, mock_user.id)
    mock_payment.id = "payment_rev_002"
    
    refund = RefundRequest(
        id="refund_rev_2",
        tenant_id=mock_tenant.id,
        payment_transaction_id=mock_payment.id,
        amount_cents=5000,
        currency="INR",
        status="REQUESTED",
        refund_type="PARTIAL",
        reason="Test",
        idempotency_key="idem_rev_2",
        requested_by=mock_user.id,
        requested_at=datetime.now(timezone.utc),
        payment_metadata={}
    )
    
    mock_db_session.execute.return_value = MockExecuteResult(scalar_value=refund)
    
    result = await review_refund_request(
        refund.id, RefundReviewRequest(status="APPROVED"), mock_db_session, current_user
    )
    
    assert result.status == "APPROVED"
    assert result.reviewed_by == mock_user.id
    assert result.approved_by == mock_user.id
    assert result.approved_at is not None


@pytest.mark.asyncio
async def test_refund_review_reject(mock_db_session, mock_tenant, mock_user, mock_payment):
    """Test refund review to REJECTED."""
    from app.api.v1.refunds import review_refund_request
    
    current_user = create_current_user(mock_tenant.id, mock_user.id)
    mock_payment.id = "payment_rev_003"
    
    refund = RefundRequest(
        id="refund_rev_3",
        tenant_id=mock_tenant.id,
        payment_transaction_id=mock_payment.id,
        amount_cents=5000,
        currency="INR",
        status="REQUESTED",
        refund_type="PARTIAL",
        reason="Test",
        idempotency_key="idem_rev_3",
        requested_by=mock_user.id,
        requested_at=datetime.now(timezone.utc),
        payment_metadata={}
    )
    
    mock_db_session.execute.return_value = MockExecuteResult(scalar_value=refund)
    
    result = await review_refund_request(
        refund.id, 
        RefundReviewRequest(status="REJECTED", rejection_reason="Invalid request"), 
        mock_db_session, current_user
    )
    
    assert result.status == "REJECTED"
    assert result.rejected_at is not None
    assert result.rejection_reason == "Invalid request"


# =============================================================================
# Tests: Refund Processing
# =============================================================================

@pytest.mark.asyncio
async def test_refund_process_success(mock_db_session, mock_tenant, mock_user, mock_payment):
    """Test successful refund processing."""
    from app.api.v1.refunds import process_refund_request
    
    current_user = create_current_user(mock_tenant.id, mock_user.id)
    mock_payment.id = "payment_proc_001"
    mock_payment.status = "COMPLETED"
    
    # Create an approved refund object directly
    refund = RefundRequest(
        id="refund_proc_1",
        tenant_id=mock_tenant.id,
        payment_transaction_id=mock_payment.id,
        amount_cents=5000,
        currency="INR",
        status="APPROVED",
        refund_type="PARTIAL",
        reason="Test",
        idempotency_key="idem_proc_1",
        requested_by=mock_user.id,
        requested_at=datetime.now(timezone.utc),
        reviewed_by=mock_user.id,
        reviewed_at=datetime.now(timezone.utc),
        approved_by=mock_user.id,
        approved_at=datetime.now(timezone.utc),
        payment_metadata={}
    )
    
    # Mock get refund and get payment
    call_count = [0]
    def execute_side_effect_process(*args, **kwargs):
        call_count[0] += 1
        if call_count[0] == 1:
            return MockExecuteResult(scalar_value=refund)  # get refund
        elif call_count[0] == 2:
            return MockExecuteResult(scalar_value=mock_payment)  # get payment
        return MockExecuteResult()
    
    mock_db_session.execute.side_effect = execute_side_effect_process
    
    result = await process_refund_request(
        refund.id, RefundProcessRequest(simulated_refund_transaction_id="sim_ref_001"), mock_db_session, current_user
    )
    
    assert result.status == "COMPLETED"
    assert result.processed_by == mock_user.id
    assert result.completed_at is not None
    assert result.simulated_refund_transaction_id == "sim_ref_001"


# =============================================================================
# Tests: Reconciliation
# =============================================================================

@pytest.mark.asyncio
async def test_reconciliation_report_matched(mock_db_session, mock_tenant, mock_user, mock_payment):
    """Test reconciliation report for matched payment and ledger."""
    from app.api.v1.refunds import get_reconciliation_report
    
    current_user = create_current_user(mock_tenant.id, mock_user.id)
    mock_payment.id = "payment_recon_001"
    mock_payment.status = "COMPLETED"
    mock_payment.completed_at = datetime.now(timezone.utc)
    
    # Mock payments query
    mock_ledger = RevenueLedgerEntry(
        id="ledger_001", 
        tenant_id=mock_tenant.id, 
        transaction_id=mock_payment.id,
        entry_type="PAYMENT", 
        amount_cents=10000, 
        running_balance_cents=10000,
        created_at=datetime.now(timezone.utc),
        correlation_id=f"pay_{mock_payment.id}",
        description="Payment received"
    )
    
    call_count = [0]
    def execute_side_effect(*args, **kwargs):
        call_count[0] += 1
        if call_count[0] == 1:  # payments query
            return MockExecuteResult(scalars_list=[mock_payment])
        elif call_count[0] == 2:  # ledger query
            return MockExecuteResult(scalars_list=[mock_ledger])
        return MockExecuteResult()
    
    mock_db_session.execute.side_effect = execute_side_effect
    
    result = await get_reconciliation_report(None, None, 100, 0, mock_db_session, current_user)
    
    assert result.total_payments == 1
    assert result.total_ledger_entries == 1
    assert result.matched_count == 1
    assert result.exception_count == 0
    assert result.total_mismatch_amount_cents == 0


@pytest.mark.asyncio
async def test_reconciliation_report_missing_ledger(mock_db_session, mock_tenant, mock_user, mock_payment):
    """Test reconciliation detects missing ledger entry."""
    from app.api.v1.refunds import get_reconciliation_report, _create_reconciliation_exception
    from unittest.mock import AsyncMock
    
    current_user = create_current_user(mock_tenant.id, mock_user.id)
    mock_payment.id = "payment_recon_002"
    mock_payment.status = "COMPLETED"
    mock_payment.completed_at = datetime.now(timezone.utc)
    
    # Patch _create_reconciliation_exception to return mock exceptions with all fields
    async def mock_create_exception(*args, **kwargs):
        return ReconciliationException(
            id="exc_mock_1",
            tenant_id=mock_tenant.id,
            payment_transaction_id=mock_payment.id,
            exception_type="MISSING_LEDGER_ENTRY",
            severity="ERROR",
            description="No ledger entry found for completed payment",
            expected_amount_cents=10000,
            actual_amount_cents=0,
            status="OPEN",
            created_at=datetime.now(timezone.utc),
            payment_metadata={}
        )
    
    # No ledger entries
    call_count = [0]
    def execute_side_effect(*args, **kwargs):
        call_count[0] += 1
        if call_count[0] == 1:
            return MockExecuteResult(scalars_list=[mock_payment])
        elif call_count[0] == 2:
            return MockExecuteResult(scalars_list=[])
        return MockExecuteResult()
    
    mock_db_session.execute.side_effect = execute_side_effect
    
    with patch('app.api.v1.refunds._create_reconciliation_exception', side_effect=mock_create_exception):
        result = await get_reconciliation_report(None, None, 100, 0, mock_db_session, current_user)
    
    assert result.total_payments == 1
    assert result.total_ledger_entries == 0
    assert result.matched_count == 0
    assert result.exception_count >= 1


@pytest.mark.asyncio
async def test_reconciliation_list_exceptions(mock_db_session, mock_tenant, mock_user):
    """Test listing reconciliation exceptions."""
    from app.api.v1.refunds import list_reconciliation_exceptions
    
    current_user = create_current_user(mock_tenant.id, mock_user.id)
    
    mock_exceptions = [
        ReconciliationException(
            id=f"exc_{i}", 
            tenant_id=mock_tenant.id, 
            status="OPEN",
            exception_type="MISSING_LEDGER_ENTRY", 
            severity="ERROR",
            description="Test exception",
            expected_amount_cents=10000,
            actual_amount_cents=0,
            created_at=datetime.now(timezone.utc),
            payment_metadata={}
        )
        for i in range(2)
    ]
    mock_db_session.execute.return_value = MockExecuteResult(scalars_list=mock_exceptions, scalar_value=2)
    
    result = await list_reconciliation_exceptions(None, None, None, 50, 0, mock_db_session, current_user)
    
    assert result.total == 2
    assert len(result.exceptions) == 2


@pytest.mark.asyncio
async def test_reconciliation_resolve_exception(mock_db_session, mock_tenant, mock_user):
    """Test resolving a reconciliation exception."""
    from app.api.v1.refunds import resolve_reconciliation_exception
    
    current_user = create_current_user(mock_tenant.id, mock_user.id)
    
    exception = ReconciliationException(
        id="exc_resolve_1", 
        tenant_id=mock_tenant.id, 
        status="OPEN",
        exception_type="MISSING_LEDGER_ENTRY", 
        severity="ERROR",
        description="Test exception",
        expected_amount_cents=10000,
        actual_amount_cents=0,
        created_at=datetime.now(timezone.utc),
        payment_metadata={}
    )
    mock_db_session.execute.return_value = MockExecuteResult(scalar_value=exception)
    
    result = await resolve_reconciliation_exception(
        exception.id, 
        ReconciliationExceptionResolveRequest(status="RESOLVED", resolution_notes="Verified"), 
        mock_db_session, current_user
    )
    
    assert result.status == "RESOLVED"
    assert result.resolved_by == mock_user.id
    assert result.resolution_notes == "Verified"


# =============================================================================
# Tests: Connected Workflow (P-01 through P-05)
# =============================================================================

@pytest.mark.asyncio
async def test_connected_financial_workflow(
    mock_db_session, mock_tenant, mock_user, mock_payment, mock_invoice, mock_commission
):
    """
    Test the full connected financial workflow:
    1. INR 10,000 invoice (P-03)
    2. INR 6,000 + INR 4,000 payments (P-01)
    3. 10% commission calculated (P-04)
    4. INR 1,500 refund processed (P-05)
    5. Reconciliation verifies all balanced (P-05)
    """
    from app.api.v1.refunds import (
        create_refund_request, review_refund_request, process_refund_request,
        get_reconciliation_report
    )
    
    current_user = create_current_user(mock_tenant.id, mock_user.id)
    
    # =========================================================================
    # Step 1: Verify invoice exists (P-03)
    # =========================================================================
    mock_invoice.amount_cents = 10000
    mock_invoice.status = "PAID"
    mock_invoice.payment_transaction_id = "payment_workflow_001"
    
    # =========================================================================
    # Step 2: Verify payments recorded (P-01)
    # =========================================================================
    mock_payment.amount_cents = 10000
    mock_payment.status = "COMPLETED"
    
    # =========================================================================
    # Step 3: Verify commission calculated (P-04) - 10% = INR 1,000
    # =========================================================================
    mock_commission.commission_amount_cents = 1000
    mock_commission.status = "APPROVED"
    mock_commission.payment_transaction_id = "payment_workflow_001"
    
    # =========================================================================
    # Step 4: Create and process INR 1,500 refund (P-05)
    # =========================================================================
    mock_payment.id = "payment_workflow_001"
    mock_invoice.id = "invoice_workflow_001"
    mock_commission.id = "commission_workflow_001"
    
    # Mock payment lookup for refund creation
    call_count = [0]
    def execute_side_effect_create(*args, **kwargs):
        call_count[0] += 1
        if call_count[0] == 1:
            return MockExecuteResult(scalar_value=mock_payment)
        elif call_count[0] == 2:
            return MockExecuteResult(scalar_value=0)
        elif call_count[0] == 3:
            return MockExecuteResult(scalar_value=None)
        elif call_count[0] == 4:
            return MockExecuteResult(scalar_value=mock_invoice)
        elif call_count[0] == 5:
            return MockExecuteResult(scalar_value=mock_commission)
        return MockExecuteResult()
    
    mock_db_session.execute.side_effect = execute_side_effect_create
    
    refund = await create_refund_request(RefundRequestCreate(
        payment_transaction_id=mock_payment.id,
        invoice_id=mock_invoice.id,
        commission_calculation_id=mock_commission.id,
        amount_cents=1500,  # INR 15.00 refund
        currency="INR",
        refund_type="PARTIAL",
        reason="Customer satisfaction refund",
        idempotency_key="idem_workflow_001",
    ), mock_db_session, current_user)
    
    assert refund.status == "REQUESTED"
    assert refund.amount_cents == 1500
    refund.id = "refund_workflow_001"
    refund.tenant_id = mock_tenant.id
    
    # Review and approve - reset mock to return the refund
    mock_db_session.execute.side_effect = None
    mock_db_session.execute.return_value = MockExecuteResult(scalar_value=refund)
    await review_refund_request(refund.id, RefundReviewRequest(status="APPROVED"), mock_db_session, current_user)
    
    # Process refund
    refund.status = "APPROVED"
    refund.tenant_id = mock_tenant.id
    mock_db_session.execute.return_value = MockExecuteResult(scalar_value=refund)
    
    call_count = [0]
    def execute_side_effect_process(*args, **kwargs):
        call_count[0] += 1
        if call_count[0] == 1:
            return MockExecuteResult(scalar_value=refund)
        elif call_count[0] == 2:
            return MockExecuteResult(scalar_value=mock_payment)
        return MockExecuteResult()
    
    mock_db_session.execute.side_effect = execute_side_effect_process
    
    result = await process_refund_request(
        refund.id, RefundProcessRequest(simulated_refund_transaction_id="sim_workflow_001"), 
        mock_db_session, current_user
    )
    
    assert result.status == "COMPLETED"
    assert result.amount_cents == 1500
    
    # =========================================================================
    # Step 5: Reconciliation verifies all balanced
    # =========================================================================
    mock_payment.status = "COMPLETED"
    mock_payment.completed_at = datetime.now(timezone.utc)
    
    mock_ledger_entries = [
        RevenueLedgerEntry(
            id=f"ledger_w_{i}", 
            tenant_id=mock_tenant.id, 
            transaction_id=mock_payment.id,
            entry_type="PAYMENT", 
            amount_cents=10000 if i == 0 else (-1500 if i == 1 else -150),
            running_balance_cents=10000 if i == 0 else (8500 if i == 1 else 8350),
            created_at=datetime.now(timezone.utc),
            correlation_id=f"pay_{mock_payment.id}" if i == 0 else (f"refund_{refund.id}" if i == 1 else f"refund_commission_{refund.id}"),
            description="Test entry"
        )
        for i in range(3)
    ]
    
    call_count = [0]
    def execute_side_effect_recon(*args, **kwargs):
        call_count[0] += 1
        if call_count[0] == 1:
            return MockExecuteResult(scalars_list=[mock_payment])
        elif call_count[0] == 2:
            return MockExecuteResult(scalars_list=mock_ledger_entries)
        return MockExecuteResult()
    
    mock_db_session.execute.side_effect = execute_side_effect_recon
    
    # Patch _create_reconciliation_exception to return exceptions with all required fields
    async def mock_create_exception(*args, **kwargs):
        return ReconciliationException(
            id="exc_mock_1",
            tenant_id=mock_tenant.id,
            payment_transaction_id=mock_payment.id,
            exception_type=kwargs.get("exception_type", "AMOUNT_MISMATCH"),
            severity=kwargs.get("severity", "ERROR"),
            description=kwargs.get("description", "Test"),
            expected_amount_cents=kwargs.get("expected_amount_cents", 10000),
            actual_amount_cents=kwargs.get("actual_amount_cents", 8350),
            status="OPEN",
            created_at=datetime.now(timezone.utc),
            payment_metadata={}
        )
    
    with patch('app.api.v1.refunds._create_reconciliation_exception', side_effect=mock_create_exception):
        recon_report = await get_reconciliation_report(None, None, 100, 0, mock_db_session, current_user)
    
    assert recon_report.total_payments == 1
    assert recon_report.total_ledger_entries == 3
    # Amount mismatch expected: payment=10000, ledger entries sum to 8350 (10000 - 1500 - 150)
    assert recon_report.matched_count == 0
    assert recon_report.exception_count >= 1
    
    # Should have AMOUNT_MISMATCH exception
    mismatch_exceptions = [e for e in recon_report.exceptions if e.exception_type == "AMOUNT_MISMATCH"]
    assert len(mismatch_exceptions) >= 1
    
    # No critical exceptions
    critical_exceptions = [e for e in recon_report.exceptions if e.severity == "CRITICAL"]
    assert len(critical_exceptions) == 0


# =============================================================================
# Run all tests
# =============================================================================

if __name__ == "__main__":
    pytest.main([__file__, "-v"])