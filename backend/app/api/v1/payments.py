"""Payment Verification API routes (P-01)."""

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func
from pydantic import BaseModel, Field
from typing import Optional, List
import uuid
from datetime import datetime, timezone
import hmac
import hashlib

from app.database_async import get_db_session
from app.api.deps import get_current_user
from app.models.payment import PaymentTransaction, PaymentWebhookEvent
from app.models.call_history import CallRecord

router = APIRouter(tags=["payments"])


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


def verify_webhook_signature(payload: bytes, signature: str, secret: str) -> bool:
    """Verify HMAC-SHA256 signature for webhook."""
    expected = hmac.new(
        secret.encode(),
        payload,
        hashlib.sha256
    ).hexdigest()
    return hmac.compare_digest(expected, signature)


def get_webhook_secret() -> str:
    """Get webhook secret from settings (simulation)."""
    return "simulated_webhook_secret"


@router.post("/verify", response_model=PaymentResponse, status_code=status.HTTP_201_CREATED)
async def verify_payment(
    request: PaymentVerifyRequest,
    db: AsyncSession = Depends(get_db_session),
    current_user: dict = Depends(get_current_user),
):
    """Verify payment for a completed call.
    
    - Validates call record exists and is COMPLETED
    - Enforces idempotency key uniqueness
    - Creates PENDING payment transaction
    - Simulates successful verification (COMPLETED)
    """
    tenant_id = current_user["tenant_id"]
    
    # Validate call record exists and belongs to tenant
    call_record = await db.execute(
        select(CallRecord).where(
            CallRecord.id == request.call_record_id,
            CallRecord.tenant_id == tenant_id
        )
    )
    call_record = call_record.scalar_one_or_none()
    
    if not call_record:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Call record not found"
        )
    
    if call_record.outcome != "COMPLETED":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Call record must be COMPLETED, current status: {call_record.outcome}"
        )
    
    # Check idempotency key
    existing = await db.execute(
        select(PaymentTransaction).where(
            PaymentTransaction.idempotency_key == request.idempotency_key,
            PaymentTransaction.tenant_id == tenant_id
        )
    )
    if existing.scalar_one_or_none():
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Duplicate idempotency key"
        )
    
    # Create payment transaction
    payment = PaymentTransaction(
        tenant_id=tenant_id,
        call_record_id=request.call_record_id,
        amount_cents=request.amount_cents,
        currency=request.currency,
        status="PENDING",
        provider="SIMULATED",
        idempotency_key=request.idempotency_key,
        payment_metadata=request.metadata or {},
    )
    
    db.add(payment)
    await db.flush()
    
    # Simulate successful verification
    payment.status = "COMPLETED"
    payment.completed_at = datetime.now(timezone.utc)
    payment.provider_transaction_id = f"sim_{uuid.uuid4().hex[:16]}"
    
    await db.commit()
    await db.refresh(payment)
    
    return PaymentResponse(
        id=payment.id,
        tenant_id=payment.tenant_id,
        call_record_id=payment.call_record_id,
        amount_cents=payment.amount_cents,
        currency=payment.currency,
        status=payment.status,
        provider=payment.provider,
        provider_transaction_id=payment.provider_transaction_id,
        idempotency_key=payment.idempotency_key,
        metadata=payment.metadata,
        created_at=payment.created_at.isoformat() if payment.created_at else "",
        completed_at=payment.completed_at.isoformat() if payment.completed_at else None,
    )


@router.get("/", response_model=PaymentListResponse)
async def list_payments(
    status: Optional[str] = Query(None, pattern="^(PENDING|COMPLETED|FAILED|REFUNDED)$"),
    limit: int = Query(50, ge=1, le=100),
    offset: int = Query(0, ge=0),
    db: AsyncSession = Depends(get_db_session),
    current_user: dict = Depends(get_current_user),
):
    """List payments for the current tenant with optional status filter."""
    tenant_id = current_user["tenant_id"]
    
    query = select(PaymentTransaction).where(
        PaymentTransaction.tenant_id == tenant_id
    )
    
    if status:
        query = query.where(PaymentTransaction.status == status)
    
    query = query.order_by(PaymentTransaction.created_at.desc())
    
    # Get total count
    count_query = select(func.count()).select_from(query.subquery())
    total = (await db.execute(count_query)).scalar_one()
    
    # Apply pagination
    query = query.limit(limit).offset(offset)
    
    result = await db.execute(query)
    payments = result.scalars().all()
    
    return PaymentListResponse(
        payments=[
            PaymentResponse(
                id=p.id,
                tenant_id=p.tenant_id,
                call_record_id=p.call_record_id,
                amount_cents=p.amount_cents,
                currency=p.currency,
                status=p.status,
                provider=p.provider,
                provider_transaction_id=p.provider_transaction_id,
                idempotency_key=p.idempotency_key,
                metadata=p.payment_metadata,
                created_at=p.created_at.isoformat() if p.created_at else "",
                completed_at=p.completed_at.isoformat() if p.completed_at else None,
            )
            for p in payments
        ],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.get("/{payment_id}", response_model=PaymentResponse)
async def get_payment(
    payment_id: str,
    db: AsyncSession = Depends(get_db_session),
    current_user: dict = Depends(get_current_user),
):
    """Get payment details by ID."""
    tenant_id = current_user["tenant_id"]
    
    payment = await db.execute(
        select(PaymentTransaction).where(
            PaymentTransaction.id == payment_id,
            PaymentTransaction.tenant_id == tenant_id
        )
    )
    payment = payment.scalar_one_or_none()
    
    if not payment:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Payment not found"
        )
    
    return PaymentResponse(
        id=payment.id,
        tenant_id=payment.tenant_id,
        call_record_id=payment.call_record_id,
        amount_cents=payment.amount_cents,
        currency=payment.currency,
        status=payment.status,
        provider=payment.provider,
        provider_transaction_id=payment.provider_transaction_id,
        idempotency_key=payment.idempotency_key,
        metadata=payment.payment_metadata,
        created_at=payment.created_at.isoformat() if payment.created_at else "",
        completed_at=payment.completed_at.isoformat() if payment.completed_at else None,
    )


@router.post("/webhook", status_code=status.HTTP_200_OK)
async def payment_webhook(
    request: Request,
    db: AsyncSession = Depends(get_db_session),
):
    """Handle simulated payment provider webhook.
    
    Verifies HMAC signature, processes event, updates payment status.
    """
    # Get raw body for signature verification
    body = await request.body()
    
    # Get signature from header
    signature = request.headers.get("X-Signature", "")
    
    # Verify signature (simulation)
    secret = get_webhook_secret()
    if not verify_webhook_signature(body, signature, secret):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid webhook signature"
        )
    
    # Parse payload
    import json
    payload = json.loads(body)
    
    # Create webhook event record
    webhook_event = PaymentWebhookEvent(
        transaction_id=payload.get("transaction_id", ""),
        event_type=payload.get("event_type", "unknown"),
        payload=payload,
        signature_verified=True,
    )
    
    db.add(webhook_event)
    
    # Process event based on type
    event_type = payload.get("event_type")
    transaction_id = payload.get("transaction_id")
    
    if event_type in ("payment.captured", "payment.completed"):
        payment = await db.execute(
            select(PaymentTransaction).where(
                PaymentTransaction.id == transaction_id
            )
        )
        payment = payment.scalar_one_or_none()
        if payment:
            payment.status = "COMPLETED"
            payment.completed_at = datetime.now(timezone.utc)
            payment.provider_transaction_id = payload.get("provider_transaction_id")
    
    elif event_type == "payment.failed":
        payment = await db.execute(
            select(PaymentTransaction).where(
                PaymentTransaction.id == transaction_id
            )
        )
        payment = payment.scalar_one_or_none()
        if payment:
            payment.status = "FAILED"
    
    elif event_type == "refund.processed":
        payment = await db.execute(
            select(PaymentTransaction).where(
                PaymentTransaction.id == transaction_id
            )
        )
        payment = payment.scalar_one_or_none()
        if payment:
            payment.status = "REFUNDED"
    
    await db.commit()
    
    return {"status": "processed", "event_type": event_type}