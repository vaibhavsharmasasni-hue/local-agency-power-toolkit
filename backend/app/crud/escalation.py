import json
import uuid
from datetime import datetime, timezone
from typing import List, Optional

from sqlalchemy.orm import Session

from app.models.escalation import EscalationRecord


VALID_TRANSITIONS = {
    "OPEN": ["PENDING_REVIEW", "CANCELLED"],
    "PENDING_REVIEW": ["INFORMATION_REQUIRED", "APPROVED", "REJECTED", "CANCELLED"],
    "INFORMATION_REQUIRED": ["PENDING_REVIEW", "CANCELLED"],
    "APPROVED": ["RESOLVED"],
    "REJECTED": ["RESOLVED"],
    "RESOLVED": [],
    "EXPIRED": [],
    "REVOKED": [],
    "CANCELLED": [],
}


class EscalationCRUD:
    def create(self, db: Session, *, data: dict) -> EscalationRecord:
        record = EscalationRecord(
            id=str(uuid.uuid4()),
            client_company_id=data["client_company_id"],
            customer_id=data.get("customer_id"),
            opportunity_id=data.get("opportunity_id"),
            originating_workflow=data["originating_workflow"],
            escalation_category=data["escalation_category"],
            priority=data.get("priority", "MEDIUM"),
            reason=data["reason"],
            supporting_evidence=json.dumps(data.get("supporting_evidence", [])),
            blocking_conditions=json.dumps(data.get("blocking_conditions", [])),
            requested_action=data["requested_action"],
            required_permission=data["required_permission"],
            assigned_reviewer=data.get("assigned_reviewer"),
            status=data.get("status", "OPEN"),
            created_at=datetime.now(timezone.utc).isoformat(),
            resolution_history=json.dumps([]),
            is_archived=0,
        )
        db.add(record)
        db.commit()
        db.refresh(record)
        return record

    def get_by_id(self, db: Session, record_id: str, client_company_id: str) -> Optional[EscalationRecord]:
        return db.query(EscalationRecord).filter(
            EscalationRecord.id == record_id,
            EscalationRecord.client_company_id == client_company_id,
        ).first()

    def list_pending(self, db: Session, client_company_id: str) -> List[EscalationRecord]:
        return db.query(EscalationRecord).filter(
            EscalationRecord.client_company_id == client_company_id,
            EscalationRecord.status.in_(["OPEN", "PENDING_REVIEW", "INFORMATION_REQUIRED"]),
            EscalationRecord.is_archived == 0,
        ).order_by(EscalationRecord.created_at.desc()).all()

    def update_status(self, db: Session, record_id: str, client_company_id: str, *, status: str, actor: str) -> Optional[EscalationRecord]:
        record = self.get_by_id(db, record_id, client_company_id)
        if not record:
            return None
        if status not in VALID_TRANSITIONS.get(record.status, []):
            return None
        record.status = status
        if status in ("RESOLVED", "APPROVED", "REJECTED"):
            record.resolved_at = datetime.now(timezone.utc).isoformat()
        history = json.loads(record.resolution_history) if record.resolution_history else []
        history.append({"status": status, "by": actor, "timestamp": datetime.now(timezone.utc).isoformat()})
        record.resolution_history = json.dumps(history)
        db.commit()
        db.refresh(record)
        return record


escalation = EscalationCRUD()
VALID_ESCALATION_TRANSITIONS = VALID_TRANSITIONS
