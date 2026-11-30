import json
from datetime import datetime, timezone
from typing import Any

from sqlalchemy.orm import Session

from app.crud.base import CRUDBase
from app.models.objection_handling import ObjectionRecord


class ObjectionRecordCRUD(CRUDBase):
    def __init__(self):
        super().__init__(ObjectionRecord)

    def get_by_id(self, db: Session, record_id: str, client_company_id: str) -> ObjectionRecord | None:
        return db.query(self.model).filter(
            self.model.id == record_id,
            self.model.client_company_id == client_company_id,
        ).first()

    def list_by_tenant(
        self, db: Session, client_company_id: str, *, limit: int = 50, offset: int = 0,
        category: str | None = None, status: str | None = None,
        session_id: str | None = None,
    ) -> list[ObjectionRecord]:
        q = db.query(self.model).filter(self.model.client_company_id == client_company_id)
        if category:
            q = q.filter(self.model.category == category)
        if status:
            q = q.filter(self.model.status == status)
        if session_id:
            q = q.filter(self.model.conversation_session_id == session_id)
        return q.order_by(self.model.created_at.desc()).offset(offset).limit(limit).all()

    def count_by_tenant(self, db: Session, client_company_id: str) -> int:
        return db.query(self.model).filter(self.model.client_company_id == client_company_id).count()

    def create_record(self, db: Session, *, data: dict[str, Any], client_company_id: str) -> ObjectionRecord:
        import uuid
        record = ObjectionRecord(
            id=str(uuid.uuid4()),
            client_company_id=client_company_id,
            conversation_session_id=data.get("conversation_session_id"),
            conversation_turn_id=data.get("conversation_turn_id"),
            category=data.get("category", "UNKNOWN"),
            customer_statement=data.get("customer_statement", ""),
            classification_basis=data.get("classification_basis"),
            supporting_evidence=json.dumps(data.get("supporting_evidence", [])),
            response_proposal=data.get("response_proposal"),
            clarification_question=data.get("clarification_question"),
            known_limitations=json.dumps(data.get("known_limitations", [])),
            recommended_action=data.get("recommended_action"),
            status=data.get("status", "DETECTED"),
            knowledge_version=data.get("knowledge_version"),
            discovery_version=data.get("discovery_version"),
            audit_history=json.dumps([{"action": "created", "timestamp": None}]),
            version_history=json.dumps([{"version": "1.0", "timestamp": None}]),
        )
        db.add(record)
        db.commit()
        db.refresh(record)
        return record

    def update_status(self, db: Session, record_id: str, client_company_id: str, *, status: str, confirmed_by: str | None = None) -> ObjectionRecord | None:
        record = self.get_by_id(db, record_id, client_company_id)
        if not record:
            return None
        record.status = status
        if confirmed_by and status == "CUSTOMER_CONFIRMED_RESOLVED":
            record.resolution_confirmed_by = confirmed_by
            from datetime import datetime
            record.resolution_confirmed_at = datetime.now(timezone.utc).isoformat()
        db.commit()
        db.refresh(record)
        return record


objection_record = ObjectionRecordCRUD()