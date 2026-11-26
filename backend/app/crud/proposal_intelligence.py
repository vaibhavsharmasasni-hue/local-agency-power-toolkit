import json
from typing import Any, Dict, List, Optional

from sqlalchemy.orm import Session

from app.crud.base import CRUDBase
from app.models.proposal_intelligence import Proposal


class ProposalCRUD(CRUDBase):
    def __init__(self):
        super().__init__(Proposal)

    def get_by_id(self, db: Session, record_id: str, client_company_id: str) -> Optional[Proposal]:
        return db.query(self.model).filter(
            self.model.id == record_id,
            self.model.client_company_id == client_company_id,
        ).first()

    def list_by_tenant(self, db: Session, client_company_id: str, *, limit: int = 50, offset: int = 0, status: Optional[str] = None) -> List[Proposal]:
        q = db.query(self.model).filter(self.model.client_company_id == client_company_id)
        if status:
            q = q.filter(self.model.status == status)
        return q.order_by(self.model.created_at.desc()).offset(offset).limit(limit).all()

    def count_by_tenant(self, db: Session, client_company_id: str, *, status: Optional[str] = None) -> int:
        q = db.query(self.model).filter(self.model.client_company_id == client_company_id)
        if status:
            q = q.filter(self.model.status == status)
        return q.count()

    def create_proposal(self, db: Session, *, data: Dict[str, Any], client_company_id: str) -> Proposal:
        import uuid
        record = Proposal(
            id=str(uuid.uuid4()),
            client_company_id=client_company_id,
            sales_opportunity_context_id=data.get("sales_opportunity_context_id"),
            customer_discovery_id=data.get("customer_discovery_id"),
            negotiation_record_id=data.get("negotiation_record_id"),
            title=data.get("title", "Untitled Proposal"),
            version=1,
            status=data.get("status", "DRAFT"),
            currency=data.get("currency", "INR"),
            line_items=json.dumps(data.get("line_items", [])),
            subtotal_paise=data.get("subtotal_paise"),
            discount_paise=data.get("discount_paise"),
            tax_paise=data.get("tax_paise"),
            total_paise=data.get("total_paise"),
            scope_of_work=data.get("scope_of_work"),
            deliverables=json.dumps(data.get("deliverables", [])),
            exclusions=json.dumps(data.get("exclusions", [])),
            approved_payment_terms=data.get("approved_payment_terms"),
            validity_days=data.get("validity_days"),
            supporting_evidence=json.dumps(data.get("supporting_evidence", [])),
            approval_history=json.dumps([{"action": "created", "timestamp": None}]),
            version_history=json.dumps([{"version": 1, "timestamp": None}]),
            audit_history=json.dumps([{"action": "created", "timestamp": None}]),
        )
        db.add(record)
        db.commit()
        db.refresh(record)
        return record

    def update_status(self, db: Session, record_id: str, client_company_id: str, *, status: str, approved_by: Optional[str] = None) -> Optional[Proposal]:
        record = self.get_by_id(db, record_id, client_company_id)
        if not record:
            return None
        record.status = status
        record.version = (record.version or 1) + 1
        from datetime import datetime, timezone
        history = json.loads(record.version_history) if record.version_history else []
        history.append({"version": record.version, "status": status, "timestamp": datetime.now(timezone.utc).isoformat()})
        record.version_history = json.dumps(history)
        if approved_by:
            ah = json.loads(record.approval_history) if record.approval_history else []
            ah.append({"action": "approved", "by": approved_by, "timestamp": datetime.now(timezone.utc).isoformat()})
            record.approval_history = json.dumps(ah)
        db.commit()
        db.refresh(record)
        return record


proposal = ProposalCRUD()