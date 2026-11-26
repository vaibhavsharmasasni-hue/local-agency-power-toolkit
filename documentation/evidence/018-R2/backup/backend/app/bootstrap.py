"""Local development client bootstrap.

Provides a controlled mechanism to create the initial development tenant.
This is NOT a public API — it is intended for local administrative use only.

In production, bootstrap_enabled must remain False and tenant creation is
handled by a separate authenticated administrative process.
"""

from uuid import uuid4

from sqlalchemy.orm import Session

from app.core.config import settings
from app.crud import client_company, audit_event
from app.models.client_company import ClientCompany
from app.schemas import AuditEventBase


def bootstrap_dev_tenant(db: Session) -> str:
    """Create the development tenant if it does not already exist.

    The dev tenant is created with the server-configured dev_tenant_id so
    that get_current_client_id() can resolve it without a request header.

    Returns the client company id of the dev tenant.
    Raises RuntimeError if bootstrap mode is not enabled.
    """
    if not settings.bootstrap_enabled:
        raise RuntimeError(
            "Client bootstrap is disabled. Set BOOTSTRAP_ENABLED=true "
            "in local development only."
        )

    existing = client_company.get(db, id=settings.dev_tenant_id)
    if existing:
        return existing.id

    db_obj = ClientCompany(
        id=settings.dev_tenant_id,
        name=f"Development Tenant ({settings.dev_tenant_id[:8]})",
        industry="Development",
        status="active",
    )
    db.add(db_obj)
    db.flush()
    db.refresh(db_obj)
    audit_event.create(
        db,
        obj_in=AuditEventBase(
            entity_type="client_company",
            entity_id=db_obj.id,
            event_type="created",
            actor="bootstrap",
            correlation_id=None,
            event_payload=None,
        ),
        client_company_id=db_obj.id,
    )
    db.commit()
    return db_obj.id


def ensure_dev_tenant(db: Session) -> str:
    """Ensure the dev tenant exists, creating it via bootstrap if needed.

    This is called during application startup in development mode when
    bootstrap_enabled is True. If bootstrap is disabled and the dev tenant
    does not exist, the application will fail closed — no CRM operations
    can proceed without a tenant context.
    """
    if settings.bootstrap_enabled:
        return bootstrap_dev_tenant(db)

    # Bootstrap disabled: verify dev tenant exists, otherwise fail closed
    existing = client_company.get(db, id=settings.dev_tenant_id)
    if existing is None:
        raise RuntimeError(
            f"Development tenant {settings.dev_tenant_id} not found and "
            "bootstrap is disabled. Enable bootstrap or create the tenant "
            "via the administrative bootstrap process."
        )
    return existing.id
