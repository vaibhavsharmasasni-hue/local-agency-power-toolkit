import json
import uuid
from datetime import datetime, timezone
from typing import List, Optional

from sqlalchemy.orm import Session

from app.models.sales_progression import SalesProgression


VALID_TRANSITIONS = {
    "DISCOVERY_PENDING": ["DISCOVERY_ACTIVE", "DISQUALIFIED"],
    "DISCOVERY_ACTIVE": ["REQUIREMENTS_CONFIRMED", "DISQUALIFIED", "ON_HOLD"],
    "REQUIREMENTS_CONFIRMED": ["SOLUTION_MATCHED", "ON_HOLD"],
    "SOLUTION_MATCHED": ["COMMERCIAL_DISCUSSION", "ON_HOLD"],
    "COMMERCIAL_DISCUSSION": ["PROPOSAL_DRAFT", "ON_HOLD"],
    "PROPOSAL_DRAFT": ["INTERNAL_REVIEW_REQUIRED", "ON_HOLD"],
    "INTERNAL_REVIEW_REQUIRED": ["CUSTOMER_DECISION_PENDING", "ON_HOLD"],
    "CUSTOMER_DECISION_PENDING": ["NEGOTIATION_ACTIVE", "CLOSING_READY", "LOST", "ON_HOLD"],
    "NEGOTIATION_ACTIVE": ["CLOSING_READY", "LOST", "ON_HOLD"],
    "CLOSING_READY": ["WON", "LOST", "ON_HOLD"],
    "ON_HOLD": ["DISCOVERY_ACTIVE", "DISQUALIFIED"],
}


class SalesProgressionCRUD:
    def create(self, db: Session, *, data: dict) -> SalesProgression:
        record = SalesProgression(
            id=str(uuid.uuid4()),
            client_company_id=data["client_company_id"],
            opportunity_id=data["opportunity_id"],
            current_stage=data["current_stage"],
            previous_stage=data.get("previous_stage"),
            transition_reason=data.get("transition_reason"),
            supporting_evidence=json.dumps(data.get("supporting_evidence", [])),
            blocking_conditions=json.dumps(data.get("blocking_conditions", [])),
            readiness_status=data.get("readiness_status"),
            recommended_action=data.get("recommended_action"),
            authorized_by=data.get("authorized_by"),
            created_at=datetime.now(timezone.utc).isoformat(),
            is_archived=0,
        )
        db.add(record)
        db.commit()
        db.refresh(record)
        return record

    def list_by_opportunity(self, db: Session, client_company_id: str, opportunity_id: str) -> List[SalesProgression]:
        return db.query(SalesProgression).filter(
            SalesProgression.client_company_id == client_company_id,
            SalesProgression.opportunity_id == opportunity_id,
            SalesProgression.is_archived == 0,
        ).order_by(SalesProgression.created_at.asc()).all()

    def latest(self, db: Session, client_company_id: str, opportunity_id: str) -> Optional[SalesProgression]:
        records = self.list_by_opportunity(db, client_company_id, opportunity_id)
        return records[-1] if records else None


sales_progression = SalesProgressionCRUD()
