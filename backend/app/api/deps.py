"""FastAPI route dependencies (synchronous).

Provides the database session and tenant context.

SECURITY MODEL (development):

Tenant identity is resolved by the backend from a server-configured
development tenant id. The X-Client-Id request header is NOT read and
NOT trusted — an arbitrary caller-supplied header must NEVER grant
access to a client company's records.

In development mode (dev_mode=True), get_current_client_id() returns the
server-configured dev_tenant_id. All requests are scoped to that single
trusted tenant.

In production (dev_mode=False), get_current_client_id() raises HTTP 501
because full authentication and authorization are not yet implemented.
The API is NOT PRODUCTION READY.

Tests may override get_current_client_id via FastAPI dependency overrides
to simulate different authenticated tenants for cross-tenant isolation testing.
"""

from fastapi import Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.core.config import settings
from app.database import SessionLocal, get_db as _get_db


def get_db() -> Session:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def get_current_client_id() -> str:
    """Resolve the current client company id.

    Development-only: returns the server-configured dev_tenant_id.
    The X-Client-Id header is intentionally NOT read — tenant identity
    is backend-controlled, never caller-supplied.

    Production: raises 501 — full authentication not yet implemented.
    """
    if settings.dev_mode:
        return settings.dev_tenant_id
    raise HTTPException(
        status_code=status.HTTP_501_NOT_IMPLEMENTED,
        detail="Tenant authentication not implemented for production",
    )
