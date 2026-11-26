import json
from typing import Any, Dict, List, Optional

from sqlalchemy.orm import Session

from app.crud.base import CRUDBase
from app.models.conversation_intelligence import ConversationSession, ConversationTurn


class ConversationSessionCRUD(CRUDBase):
    def __init__(self):
        super().__init__(ConversationSession)

    def get_by_id(self, db: Session, record_id: str, client_company_id: str) -> Optional[ConversationSession]:
        return db.query(self.model).filter(
            self.model.id == record_id,
            self.model.client_company_id == client_company_id,
        ).first()

    def list_by_tenant(self, db: Session, client_company_id: str, *, limit: int = 50, offset: int = 0) -> List[ConversationSession]:
        return db.query(self.model).filter(self.model.client_company_id == client_company_id).order_by(self.model.created_at.desc()).offset(offset).limit(limit).all()

    def count_by_tenant(self, db: Session, client_company_id: str) -> int:
        return db.query(self.model).filter(self.model.client_company_id == client_company_id).count()

    def create_session(self, db: Session, *, data: Dict[str, Any], client_company_id: str) -> ConversationSession:
        import uuid
        record = ConversationSession(
            id=str(uuid.uuid4()),
            client_company_id=client_company_id,
            sales_opportunity_context_id=data.get("sales_opportunity_context_id"),
            sales_preparation_session_id=data.get("sales_preparation_session_id"),
            customer_discovery_id=data.get("customer_discovery_id"),
            status="ACTIVE",
            conversation_policy_version=data.get("conversation_policy_version", "1.0"),
            approved_knowledge_version=data.get("approved_knowledge_version"),
            discovery_version=data.get("discovery_version"),
            audit_history=json.dumps([{"action": "created", "timestamp": None}]),
            version_history=json.dumps([{"version": "1.0", "timestamp": None}]),
        )
        db.add(record)
        db.commit()
        db.refresh(record)
        return record

    def update_status(self, db: Session, record_id: str, client_company_id: str, *, status: str) -> Optional[ConversationSession]:
        record = self.get_by_id(db, record_id, client_company_id)
        if not record:
            return None
        record.status = status
        db.commit()
        db.refresh(record)
        return record


class ConversationTurnCRUD(CRUDBase):
    def __init__(self):
        super().__init__(ConversationTurn)

    def get_by_session(self, db: Session, session_id: str, client_company_id: str) -> List[ConversationTurn]:
        return db.query(self.model).filter(
            self.model.conversation_session_id == session_id,
            self.model.client_company_id == client_company_id,
        ).order_by(self.model.turn_number.asc()).all()

    def create_turn(self, db: Session, *, data: Dict[str, Any], client_company_id: str) -> ConversationTurn:
        import uuid
        record = ConversationTurn(
            id=str(uuid.uuid4()),
            client_company_id=client_company_id,
            conversation_session_id=data["conversation_session_id"],
            turn_number=data["turn_number"],
            speaker=data["speaker"],
            role=data["role"],
            content=data["content"],
            provenance=data.get("provenance", "CUSTOMER_STATED"),
            turn_type=data.get("turn_type", "MESSAGE"),
            evidence_refs=json.dumps(data.get("evidence_refs", [])),
        )
        db.add(record)
        db.commit()
        db.refresh(record)
        return record

    def get_next_turn_number(self, db: Session, session_id: str) -> int:
        turns = db.query(self.model).filter(self.model.conversation_session_id == session_id).all()
        if not turns:
            return 1
        return max(t.turn_number for t in turns) + 1


conversation_session = ConversationSessionCRUD()
conversation_turn = ConversationTurnCRUD()