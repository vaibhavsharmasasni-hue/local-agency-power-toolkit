import json
from typing import Any, Dict, List, Optional

from sqlalchemy.orm import Session

from app.crud.base import CRUDBase
from app.models.customer_discovery import CustomerDiscovery


class CustomerDiscoveryCRUD(CRUDBase):
    def __init__(self):
        super().__init__(CustomerDiscovery)

    def get_by_id(self, db: Session, record_id: str, client_company_id: str) -> Optional[CustomerDiscovery]:
        return db.query(self.model).filter(
            self.model.id == record_id,
            self.model.client_company_id == client_company_id,
        ).first()

    def list_by_tenant(
        self, db: Session, client_company_id: str, *, limit: int = 50, offset: int = 0,
        readiness: Optional[str] = None,
    ) -> List[CustomerDiscovery]:
        q = db.query(self.model).filter(self.model.client_company_id == client_company_id)
        if readiness:
            q = q.filter(self.model.discovery_readiness == readiness)
        return q.order_by(self.model.created_at.desc()).offset(offset).limit(limit).all()

    def count_by_tenant(self, db: Session, client_company_id: str, *, readiness: Optional[str] = None) -> int:
        q = db.query(self.model).filter(self.model.client_company_id == client_company_id)
        if readiness:
            q = q.filter(self.model.discovery_readiness == readiness)
        return q.count()

    def create_record(self, db: Session, *, data: Dict[str, Any], client_company_id: str) -> CustomerDiscovery:
        import uuid
        record = CustomerDiscovery(
            id=str(uuid.uuid4()),
            client_company_id=client_company_id,
            sales_opportunity_context_id=data.get("sales_opportunity_context_id"),
            sales_preparation_session_id=data.get("sales_preparation_session_id"),
            research_candidate_id=data.get("research_candidate_id"),
            business_situation=json.dumps(data.get("business_situation", {})),
            business_problems=json.dumps(data.get("business_problems", {})),
            requirements=json.dumps(data.get("requirements", {})),
            commercial_context=json.dumps(data.get("commercial_context", {})),
            discovery_questions=json.dumps(data.get("discovery_questions", [])),
            evidence_provenance=json.dumps(data.get("evidence_provenance", [])),
            discovery_readiness=data.get("discovery_readiness", "DISCOVERY_NOT_STARTED"),
            version=1,
            version_history=json.dumps([{"version": 1, "timestamp": None, "status": "DISCOVERY_NOT_STARTED"}]),
            audit_history=json.dumps([{"action": "created", "timestamp": None}]),
        )
        db.add(record)
        db.commit()
        db.refresh(record)
        return record

    def update_record(self, db: Session, record_id: str, client_company_id: str, *, data: Dict[str, Any]) -> Optional[CustomerDiscovery]:
        record = self.get_by_id(db, record_id, client_company_id)
        if not record:
            return None
        for key in ("business_situation", "business_problems", "requirements", "commercial_context"):
            if key in data and data[key] is not None:
                setattr(record, key, json.dumps(data[key]))
        for key in ("discovery_questions", "evidence_provenance"):
            if key in data and data[key] is not None:
                setattr(record, key, json.dumps(data[key]))
        if "discovery_readiness" in data and data["discovery_readiness"] is not None:
            record.discovery_readiness = data["discovery_readiness"]
        record.version = (record.version or 1) + 1
        from datetime import datetime, timezone
        history = json.loads(record.version_history) if record.version_history else []
        history.append({"version": record.version, "status": record.discovery_readiness, "timestamp": datetime.now(timezone.utc).isoformat()})
        record.version_history = json.dumps(history)
        audit = json.loads(record.audit_history) if record.audit_history else []
        audit.append({"action": "updated", "version": record.version, "timestamp": datetime.now(timezone.utc).isoformat()})
        record.audit_history = json.dumps(audit)
        db.commit()
        db.refresh(record)
        return record


customer_discovery = CustomerDiscoveryCRUD()