"""CRUD operations for audit events."""

from typing import Optional
from sqlalchemy.orm import Session

from app.crud.base import CRUDBase
from app.models.audit_event import AuditEvent
from app.schemas import AuditEventBase


class CRUDAuditEvent(CRUDBase[AuditEvent, AuditEventBase, None]):
    def get_multi_by_entity(
        self,
        db: Session,
        client_company_id: str,
        entity_type: str,
        entity_id: str,
        *,
        limit: int = 50,
        offset: int = 0,
    ) -> list[AuditEvent]:
        return (
            db.query(AuditEvent)
            .filter(
                AuditEvent.client_company_id == client_company_id,
                AuditEvent.entity_type == entity_type,
                AuditEvent.entity_id == entity_id,
            )
            .offset(offset)
            .limit(limit)
            .all()
        )

    def get_multi(
        self,
        db: Session,
        client_company_id: str,
        *,
        limit: int = 50,
        offset: int = 0,
    ) -> list[AuditEvent]:
        return (
            db.query(AuditEvent)
            .filter(AuditEvent.client_company_id == client_company_id)
            .offset(offset)
            .limit(limit)
            .all()
        )


audit_event = CRUDAuditEvent(AuditEvent)
