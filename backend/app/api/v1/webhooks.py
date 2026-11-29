"""Webhook management API routes."""

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from pydantic import BaseModel
from typing import Optional, List
import uuid
from datetime import datetime
import base64

from app.database_async import get_db_session
from app.api.deps import get_current_user
from app.models.webhook import WebhookEndpoint, WebhookDelivery
from app.core.rate_limit import limiter

router = APIRouter(prefix="/webhooks", tags=["webhooks"])


def encrypt_secret(secret: str) -> str:
    """Simple encryption for webhook secrets (base64 encoding for testing).
    In production, use proper encryption like Fernet or AES-GCM.
    """
    return base64.b64encode(secret.encode()).decode()


def decrypt_secret(encrypted: str) -> str:
    """Decrypt webhook secret."""
    try:
        return base64.b64decode(encrypted.encode()).decode()
    except Exception:
        return encrypted


class WebhookEndpointCreate(BaseModel):
    name: str
    url: str
    events: List[str]
    secret: str
    active: bool = True
    retry_policy: Optional[dict] = None


class WebhookEndpointResponse(BaseModel):
    id: str
    name: str
    url: str
    events: List[str]
    active: bool
    retry_policy: dict
    tenant_id: str
    created_at: Optional[str] = None


class WebhookDeliveryResponse(BaseModel):
    id: str
    webhook_id: str
    event_type: str
    payload: dict
    response_status: Optional[int] = None
    response_body: Optional[str] = None
    attempt: int
    status: str
    created_at: Optional[str] = None


@router.get("", response_model=List[WebhookEndpointResponse])
async def list_webhook_endpoints(
    active: Optional[bool] = None,
    limit: int = 50,
    offset: int = 0,
    db: AsyncSession = Depends(get_db_session),
    current_user: dict = Depends(get_current_user),
):
    """List webhook endpoints for the current tenant."""
    tenant_id = current_user["tenant_id"]

    query = select(WebhookEndpoint).where(WebhookEndpoint.tenant_id == tenant_id)

    if active is not None:
        query = query.where(WebhookEndpoint.active == active)

    query = query.order_by(WebhookEndpoint.created_at.desc()).limit(limit).offset(offset)
    result = await db.execute(query)
    webhooks = result.scalars().all()

    import json
    return [
        WebhookEndpointResponse(
            id=str(w.id),
            name=w.name,
            url=w.url,
            events=w.events,
            active=w.active,
            retry_policy=json.loads(w.retry_policy) if w.retry_policy else {},
            tenant_id=str(w.tenant_id),
            created_at=w.created_at.isoformat() if w.created_at else None,
        )
        for w in webhooks
    ]


@router.post("", response_model=WebhookEndpointResponse, status_code=status.HTTP_201_CREATED)
@limiter.limit("20/minute")
async def create_webhook_endpoint(
    request: Request,
    payload: WebhookEndpointCreate,
    db: AsyncSession = Depends(get_db_session),
    current_user: dict = Depends(get_current_user),
):
    """Create a new webhook endpoint."""
    tenant_id = current_user["tenant_id"]

    import json
    # Encrypt the secret
    webhook = WebhookEndpoint(
        id=str(uuid.uuid4()),
        tenant_id=tenant_id,
        name=payload.name,
        url=payload.url,
        events=payload.events,
        secret_encrypted=encrypt_secret(payload.secret),
        active=payload.active,
        retry_policy=json.dumps(payload.retry_policy or {"max_attempts": 3, "backoff_seconds": 60}),
        created_by=current_user["user_id"],
    )

    db.add(webhook)
    await db.commit()
    await db.refresh(webhook)

    import json
    return WebhookEndpointResponse(
        id=str(webhook.id),
        name=webhook.name,
        url=webhook.url,
        events=webhook.events,
        active=webhook.active,
        retry_policy=json.loads(webhook.retry_policy) if webhook.retry_policy else {},
        tenant_id=str(webhook.tenant_id),
        created_at=webhook.created_at.isoformat() if webhook.created_at else None,
    )


@router.get("/{webhook_id}/deliveries", response_model=List[WebhookDeliveryResponse])
async def list_webhook_deliveries(
    webhook_id: str,
    status_filter: Optional[str] = None,
    limit: int = 50,
    offset: int = 0,
    db: AsyncSession = Depends(get_db_session),
    current_user: dict = Depends(get_current_user),
):
    """List webhook deliveries for a webhook."""
    tenant_id = current_user["tenant_id"]

    # Verify webhook belongs to tenant
    result = await db.execute(
        select(WebhookEndpoint).where(
            WebhookEndpoint.id == webhook_id,
            WebhookEndpoint.tenant_id == tenant_id,
        )
    )
    webhook = result.scalar_one_or_none()
    if not webhook:
        raise HTTPException(status_code=404, detail="Webhook not found")

    query = select(WebhookDelivery).where(WebhookDelivery.webhook_id == webhook_id)

    if status_filter:
        query = query.where(WebhookDelivery.status == status_filter)

    query = query.order_by(WebhookDelivery.created_at.desc()).limit(limit).offset(offset)
    result = await db.execute(query)
    deliveries = result.scalars().all()

    import json
    return [
        WebhookDeliveryResponse(
            id=str(d.id),
            webhook_id=str(d.webhook_id),
            event_type=d.event_type,
            payload=json.loads(d.payload) if isinstance(d.payload, str) else d.payload,
            response_status=d.response_status,
            response_body=d.response_body,
            attempt=d.attempt,
            status=d.status,
            created_at=d.created_at.isoformat() if d.created_at else None,
        )
        for d in deliveries
    ]


@router.post("/{webhook_id}/receive", status_code=status.HTTP_200_OK)
async def receive_webhook(
    webhook_id: str,
    request: Request,
    payload: dict,
    x_webhook_signature: Optional[str] = None,
    db: AsyncSession = Depends(get_db_session),
):
    """Receive webhook payload from external service."""
    import hmac, hashlib, json
    from fastapi import Header

    # Also try to get signature from header directly
    if x_webhook_signature is None:
        x_webhook_signature = request.headers.get("X-Webhook-Signature")

    # Verify webhook exists
    result = await db.execute(
        select(WebhookEndpoint).where(WebhookEndpoint.id == webhook_id)
    )
    webhook = result.scalar_one_or_none()
    if not webhook:
        raise HTTPException(status_code=404, detail="Webhook not found")

    if not webhook.active:
        raise HTTPException(status_code=400, detail="Webhook is inactive")

    # Verify signature if provided - decrypt secret first
    if webhook.secret_encrypted and x_webhook_signature:
        secret = decrypt_secret(webhook.secret_encrypted)
        expected_signature = hmac.new(
            secret.encode(),
            json.dumps(payload).encode(),
            hashlib.sha256
        ).hexdigest()
        if not hmac.compare_digest(expected_signature, x_webhook_signature):
            raise HTTPException(status_code=401, detail="Invalid signature")

    # Create delivery record
    import uuid
    from datetime import datetime
    delivery = WebhookDelivery(
        id=str(uuid.uuid4()),
        tenant_id=webhook.tenant_id,
        webhook_id=webhook_id,
        event_type=payload.get("event", "unknown"),
        event_id=payload.get("idempotency_key", str(uuid.uuid4())),
        payload=json.dumps(payload),
        status="RECEIVED",
        attempt=1,
        max_attempts=3,
    )
    db.add(delivery)
    await db.commit()

    return {"status": "received", "delivery_id": str(delivery.id)}


@router.post("/{webhook_id}/test", status_code=status.HTTP_200_OK)
async def test_webhook(
    webhook_id: str,
    db: AsyncSession = Depends(get_db_session),
    current_user: dict = Depends(get_current_user),
):
    """Test webhook endpoint."""
    tenant_id = current_user["tenant_id"]

    # Verify webhook belongs to tenant
    result = await db.execute(
        select(WebhookEndpoint).where(
            WebhookEndpoint.id == webhook_id,
            WebhookEndpoint.tenant_id == tenant_id,
        )
    )
    webhook = result.scalar_one_or_none()
    if not webhook:
        raise HTTPException(status_code=404, detail="Webhook not found")

    # Create a test delivery
    import uuid
    from datetime import datetime
    import json
    delivery = WebhookDelivery(
        id=str(uuid.uuid4()),
        tenant_id=tenant_id,
        webhook_id=webhook_id,
        event_type="test.event",
        event_id=str(uuid.uuid4()),
        payload=json.dumps({"test": True, "timestamp": datetime.utcnow().isoformat()}),
        status="SENT",
        attempt=1,
        max_attempts=3,
    )
    db.add(delivery)
    await db.commit()
    await db.refresh(delivery)

    return {
        "status": "sent",
        "delivery_id": str(delivery.id),
        "idempotency_key": delivery.event_id,
    }