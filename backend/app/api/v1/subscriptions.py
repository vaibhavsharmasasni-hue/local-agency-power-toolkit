"""P-03: Subscription & Invoice Management API endpoints."""

import uuid
from datetime import datetime, timezone, timedelta
from typing import Optional, List
from fastapi import APIRouter, Depends, Query, status, HTTPException
from sqlalchemy import select, desc, func, or_
from sqlalchemy.ext.asyncio import AsyncSession

from app.database_async import get_db_session
from app.api.deps import get_current_user
from app.models.payment import (
    SubscriptionPlan,
    CustomerSubscription,
    Invoice,
    PaymentTransaction,
)
from app.schemas.payment import (
    SubscriptionPlanCreate,
    SubscriptionPlanRead,
    SubscriptionPlanListResponse,
    CustomerSubscriptionCreate,
    CustomerSubscriptionRead,
    CustomerSubscriptionUpdate,
    CustomerSubscriptionListResponse,
    InvoiceCreate,
    InvoiceRead,
    InvoicePayRequest,
    InvoiceListResponse,
)

router = APIRouter(prefix="/subscriptions", tags=["subscriptions"])


# =============================================================================
# Subscription Plans
# =============================================================================

@router.post("/plans", response_model=SubscriptionPlanRead, status_code=status.HTTP_201_CREATED)
async def create_subscription_plan(
    plan_data: SubscriptionPlanCreate,
    db: AsyncSession = Depends(get_db_session),
    current_user: dict = Depends(get_current_user),
):
    """Create a new subscription plan."""
    tenant_id = current_user["tenant_id"]
    
    plan = SubscriptionPlan(
        tenant_id=tenant_id,
        name=plan_data.name,
        description=plan_data.description,
        amount_cents=plan_data.amount_cents,
        currency=plan_data.currency,
        billing_cycle=plan_data.billing_cycle,
        features=plan_data.features,
        is_active=plan_data.is_active,
    )
    
    db.add(plan)
    await db.commit()
    await db.refresh(plan)
    
    return plan


@router.get("/plans", response_model=SubscriptionPlanListResponse)
async def list_subscription_plans(
    is_active: Optional[bool] = Query(None),
    limit: int = Query(50, ge=1, le=100),
    offset: int = Query(0, ge=0),
    db: AsyncSession = Depends(get_db_session),
    current_user: dict = Depends(get_current_user),
):
    """List subscription plans for the current tenant."""
    tenant_id = current_user["tenant_id"]
    
    query = select(SubscriptionPlan).where(SubscriptionPlan.tenant_id == tenant_id)
    
    if is_active is not None:
        query = query.where(SubscriptionPlan.is_active == is_active)
    
    query = query.order_by(desc(SubscriptionPlan.created_at))
    
    # Get total count
    count_query = select(func.count()).select_from(query.subquery())
    total = (await db.execute(count_query)).scalar_one()
    
    # Apply pagination
    query = query.limit(limit).offset(offset)
    
    result = await db.execute(query)
    plans = result.scalars().all()
    
    return SubscriptionPlanListResponse(
        plans=[SubscriptionPlanRead.model_validate(p) for p in plans],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.get("/plans/{plan_id}", response_model=SubscriptionPlanRead)
async def get_subscription_plan(
    plan_id: str,
    db: AsyncSession = Depends(get_db_session),
    current_user: dict = Depends(get_current_user),
):
    """Get a specific subscription plan."""
    tenant_id = current_user["tenant_id"]
    
    result = await db.execute(
        select(SubscriptionPlan).where(
            SubscriptionPlan.id == plan_id,
            SubscriptionPlan.tenant_id == tenant_id
        )
    )
    plan = result.scalar_one_or_none()
    
    if not plan:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Subscription plan not found"
        )
    
    return plan


# =============================================================================
# Customer Subscriptions
# =============================================================================

@router.post("", response_model=CustomerSubscriptionRead, status_code=status.HTTP_201_CREATED)
async def create_customer_subscription(
    sub_data: CustomerSubscriptionCreate,
    db: AsyncSession = Depends(get_db_session),
    current_user: dict = Depends(get_current_user),
):
    """Create a new customer subscription."""
    tenant_id = current_user["tenant_id"]
    
    # Verify plan exists and belongs to tenant
    plan_result = await db.execute(
        select(SubscriptionPlan).where(
            SubscriptionPlan.id == sub_data.plan_id,
            SubscriptionPlan.tenant_id == tenant_id,
            SubscriptionPlan.is_active == True
        )
    )
    plan = plan_result.scalar_one_or_none()
    
    if not plan:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Subscription plan not found or inactive"
        )
    
    # Calculate billing period
    now = datetime.now(timezone.utc)
    if plan.billing_cycle == "MONTHLY":
        period_end = now + timedelta(days=30)
    elif plan.billing_cycle == "QUARTERLY":
        period_end = now + timedelta(days=90)
    elif plan.billing_cycle == "ANNUAL":
        period_end = now + timedelta(days=365)
    else:
        period_end = now + timedelta(days=30)
    
    subscription = CustomerSubscription(
        tenant_id=tenant_id,
        plan_id=sub_data.plan_id,
        status="ACTIVE",
        current_period_start=now,
        current_period_end=period_end,
        cancel_at_period_end=False,
        payment_metadata=sub_data.payment_metadata or {},
    )
    
    db.add(subscription)
    await db.commit()
    await db.refresh(subscription)
    
    # Generate initial invoice
    invoice_number = f"INV-{tenant_id[:8]}-{subscription.id[:8]}-{int(now.timestamp())}"
    invoice = Invoice(
        subscription_id=subscription.id,
        amount_cents=plan.amount_cents,
        currency=plan.currency,
        status="OPEN",
        invoice_number=invoice_number,
        period_start=now,
        period_end=period_end,
        due_date=now + timedelta(days=14),
        payment_metadata={},
    )
    
    db.add(invoice)
    await db.commit()
    await db.refresh(invoice)
    
    return subscription


@router.get("", response_model=CustomerSubscriptionListResponse)
async def list_customer_subscriptions(
    status: Optional[str] = Query(None, pattern="^(ACTIVE|PAUSED|CANCELLED|PAST_DUE)$"),
    limit: int = Query(50, ge=1, le=100),
    offset: int = Query(0, ge=0),
    db: AsyncSession = Depends(get_db_session),
    current_user: dict = Depends(get_current_user),
):
    """List customer subscriptions for the current tenant."""
    tenant_id = current_user["tenant_id"]
    
    query = select(CustomerSubscription).where(CustomerSubscription.tenant_id == tenant_id)
    
    if status:
        query = query.where(CustomerSubscription.status == status)
    
    query = query.order_by(desc(CustomerSubscription.created_at))
    
    # Get total count
    count_query = select(func.count()).select_from(query.subquery())
    total = (await db.execute(count_query)).scalar_one()
    
    # Apply pagination
    query = query.limit(limit).offset(offset)
    
    result = await db.execute(query)
    subscriptions = result.scalars().all()
    
    return CustomerSubscriptionListResponse(
        subscriptions=[CustomerSubscriptionRead.model_validate(s) for s in subscriptions],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.get("/{subscription_id}", response_model=CustomerSubscriptionRead)
async def get_customer_subscription(
    subscription_id: str,
    db: AsyncSession = Depends(get_db_session),
    current_user: dict = Depends(get_current_user),
):
    """Get a specific customer subscription."""
    tenant_id = current_user["tenant_id"]
    
    result = await db.execute(
        select(CustomerSubscription).where(
            CustomerSubscription.id == subscription_id,
            CustomerSubscription.tenant_id == tenant_id
        )
    )
    subscription = result.scalar_one_or_none()
    
    if not subscription:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Subscription not found"
        )
    
    return subscription


@router.patch("/{subscription_id}", response_model=CustomerSubscriptionRead)
async def update_customer_subscription(
    subscription_id: str,
    update_data: CustomerSubscriptionUpdate,
    db: AsyncSession = Depends(get_db_session),
    current_user: dict = Depends(get_current_user),
):
    """Update a customer subscription (pause, cancel, change plan)."""
    tenant_id = current_user["tenant_id"]
    
    result = await db.execute(
        select(CustomerSubscription).where(
            CustomerSubscription.id == subscription_id,
            CustomerSubscription.tenant_id == tenant_id
        )
    )
    subscription = result.scalar_one_or_none()
    
    if not subscription:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Subscription not found"
        )
    
    # Handle plan change
    if update_data.plan_id and update_data.plan_id != subscription.plan_id:
        plan_result = await db.execute(
            select(SubscriptionPlan).where(
                SubscriptionPlan.id == update_data.plan_id,
                SubscriptionPlan.tenant_id == tenant_id,
                SubscriptionPlan.is_active == True
            )
        )
        new_plan = plan_result.scalar_one_or_none()
        
        if not new_plan:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="New plan not found or inactive"
            )
        
        subscription.plan_id = new_plan.id
    
    # Handle status changes
    if update_data.status:
        if update_data.status not in ["ACTIVE", "PAUSED", "CANCELLED", "PAST_DUE"]:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid status"
            )
        
        if update_data.status == "CANCELLED":
            subscription.cancel_at_period_end = True
            subscription.status = "CANCELLED"
        else:
            subscription.status = update_data.status
    
    if update_data.cancel_at_period_end is not None:
        subscription.cancel_at_period_end = update_data.cancel_at_period_end
        if update_data.cancel_at_period_end and subscription.status == "ACTIVE":
            subscription.status = "CANCELLED"
    
    if update_data.payment_metadata is not None:
        subscription.payment_metadata = update_data.payment_metadata
    
    subscription.updated_at = datetime.now(timezone.utc)
    
    await db.commit()
    await db.refresh(subscription)
    
    return subscription


# =============================================================================
# Invoices
# =============================================================================

@router.post("/invoices", response_model=InvoiceRead, status_code=status.HTTP_201_CREATED)
async def create_invoice(
    invoice_data: InvoiceCreate,
    db: AsyncSession = Depends(get_db_session),
    current_user: dict = Depends(get_current_user),
):
    """Generate an invoice for a subscription."""
    tenant_id = current_user["tenant_id"]
    
    # Verify subscription belongs to tenant
    sub_result = await db.execute(
        select(CustomerSubscription).where(
            CustomerSubscription.id == invoice_data.subscription_id,
            CustomerSubscription.tenant_id == tenant_id
        )
    )
    subscription = sub_result.scalar_one_or_none()
    
    if not subscription:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Subscription not found"
        )
    
    # Generate invoice number
    now = datetime.now(timezone.utc)
    invoice_number = f"INV-{tenant_id[:8]}-{subscription.id[:8]}-{int(now.timestamp())}"
    
    # Check for duplicate invoice number
    existing = await db.execute(
        select(Invoice).where(
            Invoice.invoice_number == invoice_number,
            Invoice.tenant_id == tenant_id
        )
    )
    if existing.scalar_one_or_none():
        invoice_number = f"{invoice_number}-{uuid.uuid4().hex[:4]}"
    
    invoice = Invoice(
        subscription_id=invoice_data.subscription_id,
        amount_cents=invoice_data.amount_cents,
        currency=invoice_data.currency,
        status="DRAFT" if invoice_data.draft else "OPEN",
        invoice_number=invoice_number,
        period_start=invoice_data.period_start,
        period_end=invoice_data.period_end,
        due_date=invoice_data.due_date,
        payment_metadata=invoice_data.payment_metadata or {},
    )
    
    db.add(invoice)
    await db.commit()
    await db.refresh(invoice)
    
    return invoice


@router.get("/invoices", response_model=InvoiceListResponse)
async def list_invoices(
    status: Optional[str] = Query(None, pattern="^(DRAFT|OPEN|PAID|VOID|UNCOLLECTIBLE)$"),
    subscription_id: Optional[str] = Query(None),
    limit: int = Query(50, ge=1, le=100),
    offset: int = Query(0, ge=0),
    db: AsyncSession = Depends(get_db_session),
    current_user: dict = Depends(get_current_user),
):
    """List invoices for the current tenant."""
    tenant_id = current_user["tenant_id"]
    
    # Join with subscription to filter by tenant
    query = select(Invoice).join(CustomerSubscription).where(
        CustomerSubscription.tenant_id == tenant_id
    )
    
    if status:
        query = query.where(Invoice.status == status)
    
    if subscription_id:
        query = query.where(Invoice.subscription_id == subscription_id)
    
    query = query.order_by(desc(Invoice.created_at))
    
    # Get total count
    count_query = select(func.count()).select_from(query.subquery())
    total = (await db.execute(count_query)).scalar_one()
    
    # Apply pagination
    query = query.limit(limit).offset(offset)
    
    result = await db.execute(query)
    invoices = result.scalars().all()
    
    return InvoiceListResponse(
        invoices=[InvoiceRead.model_validate(i) for i in invoices],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.get("/invoices/{invoice_id}", response_model=InvoiceRead)
async def get_invoice(
    invoice_id: str,
    db: AsyncSession = Depends(get_db_session),
    current_user: dict = Depends(get_current_user),
):
    """Get a specific invoice."""
    tenant_id = current_user["tenant_id"]
    
    result = await db.execute(
        select(Invoice).join(CustomerSubscription).where(
            Invoice.id == invoice_id,
            CustomerSubscription.tenant_id == tenant_id
        )
    )
    invoice = result.scalar_one_or_none()
    
    if not invoice:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Invoice not found"
        )
    
    return invoice


@router.post("/invoices/{invoice_id}/pay", response_model=InvoiceRead)
async def pay_invoice(
    invoice_id: str,
    pay_data: InvoicePayRequest,
    db: AsyncSession = Depends(get_db_session),
    current_user: dict = Depends(get_current_user),
):
    """Mark an invoice as paid (simulated payment)."""
    tenant_id = current_user["tenant_id"]
    
    result = await db.execute(
        select(Invoice).join(CustomerSubscription).where(
            Invoice.id == invoice_id,
            CustomerSubscription.tenant_id == tenant_id
        )
    )
    invoice = result.scalar_one_or_none()
    
    if not invoice:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Invoice not found"
        )
    
    if invoice.status == "PAID":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invoice already paid"
        )
    
    if invoice.status == "VOID":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot pay voided invoice"
        )
    
    # Create simulated payment transaction
    payment = PaymentTransaction(
        tenant_id=tenant_id,
        call_record_id=None,
        amount_cents=invoice.amount_cents,
        currency=invoice.currency,
        status="COMPLETED",
        provider="SIMULATED",
        provider_transaction_id=f"sim_{uuid.uuid4().hex[:16]}",
        idempotency_key=f"invoice_{invoice.id}_{int(datetime.now(timezone.utc).timestamp())}",
        payment_metadata={"invoice_id": invoice.id, "source": "subscription_invoice"},
        completed_at=datetime.now(timezone.utc),
    )
    
    db.add(payment)
    await db.flush()
    
    # Update invoice
    invoice.status = "PAID"
    invoice.payment_transaction_id = payment.id
    invoice.paid_at = datetime.now(timezone.utc)
    invoice.payment_metadata.update({"payment_id": payment.id})
    
    # Create revenue ledger entry
    from app.models.payment import RevenueLedgerEntry
    from app.api.v1.revenue import _create_ledger_entry
    
    await _create_ledger_entry(
        db=db,
        tenant_id=tenant_id,
        entry_type="REVENUE",
        amount_cents=invoice.amount_cents,
        description=f"Subscription invoice {invoice.invoice_number}",
        correlation_id=f"invoice_{invoice.id}",
        transaction_id=payment.id,
    )
    
    await db.commit()
    await db.refresh(invoice)
    
    return invoice