import json
from typing import Any, Dict, List, Optional

from sqlalchemy.orm import Session

from app.crud.base import CRUDBase
from app.models.client_product_service import ClientProductServiceCatalog


class ClientProductServiceCRUD(CRUDBase):
    def __init__(self):
        super().__init__(ClientProductServiceCatalog)

    def get_by_id(self, db: Session, record_id: str, client_company_id: str) -> Optional[ClientProductServiceCatalog]:
        return db.query(self.model).filter(
            self.model.id == record_id,
            self.model.client_company_id == client_company_id,
        ).first()

    def get_by_name(self, db: Session, name: str, client_company_id: str) -> Optional[ClientProductServiceCatalog]:
        return db.query(self.model).filter(
            self.model.name == name,
            self.model.client_company_id == client_company_id,
        ).first()

    def list_by_tenant(
        self, db: Session, client_company_id: str, *, limit: int = 50, offset: int = 0,
        approval_status: Optional[str] = None, knowledge_lifecycle: Optional[str] = None,
        category: Optional[str] = None,
    ) -> List[ClientProductServiceCatalog]:
        q = db.query(self.model).filter(self.model.client_company_id == client_company_id)
        if approval_status:
            q = q.filter(self.model.approval_status == approval_status)
        if knowledge_lifecycle:
            q = q.filter(self.model.knowledge_lifecycle == knowledge_lifecycle)
        if category:
            q = q.filter(self.model.category == category)
        return q.order_by(self.model.created_at.desc()).offset(offset).limit(limit).all()

    def count_by_tenant(
        self, db: Session, client_company_id: str, *, approval_status: Optional[str] = None,
        knowledge_lifecycle: Optional[str] = None,
    ) -> int:
        q = db.query(self.model).filter(self.model.client_company_id == client_company_id)
        if approval_status:
            q = q.filter(self.model.approval_status == approval_status)
        if knowledge_lifecycle:
            q = q.filter(self.model.knowledge_lifecycle == knowledge_lifecycle)
        return q.count()

    def create_record(self, db: Session, *, data: Dict[str, Any], client_company_id: str) -> ClientProductServiceCatalog:
        import uuid
        record = ClientProductServiceCatalog(
            id=str(uuid.uuid4()),
            client_company_id=client_company_id,
            name=data.get("name", ""),
            category=data.get("category", "general"),
            description=data.get("description", ""),
            version=data.get("version", "1.0"),
            features=json.dumps(data.get("features", [])),
            approved_benefits=json.dumps(data.get("approved_benefits", [])),
            target_customers=json.dumps(data.get("target_customers", [])),
            suitable_use_cases=json.dumps(data.get("suitable_use_cases", [])),
            eligibility_criteria=json.dumps(data.get("eligibility_criteria", [])),
            deliverables=json.dumps(data.get("deliverables", [])),
            exclusions=json.dumps(data.get("exclusions", [])),
            limitations=json.dumps(data.get("limitations", [])),
            dependencies=json.dumps(data.get("dependencies", [])),
            approved_differentiators=json.dumps(data.get("approved_differentiators", [])),
            approved_faqs=json.dumps(data.get("approved_faqs", [])),
            supporting_evidence=json.dumps(data.get("supporting_evidence", [])),
            approval_status="DRAFT",
            approved_pricing=data.get("approved_pricing"),
            currency=data.get("currency", "USD"),
            pricing_model=data.get("pricing_model"),
            pricing_conditions=json.dumps(data.get("pricing_conditions", [])),
            package_inclusions=json.dumps(data.get("package_inclusions", [])),
            package_exclusions=json.dumps(data.get("package_exclusions", [])),
            minimum_commitment=data.get("minimum_commitment"),
            payment_terms=data.get("payment_terms"),
            cancellation_terms=data.get("cancellation_terms"),
            tax_information=data.get("tax_information"),
            discount_authority=data.get("discount_authority"),
            escalation_rules=json.dumps(data.get("escalation_rules", [])),
            knowledge_lifecycle="DRAFT",
            approval_history=json.dumps([{"action": "created", "status": "DRAFT", "timestamp": None}]),
            version_history=json.dumps([{"version": data.get("version", "1.0"), "timestamp": None, "status": "DRAFT"}]),
            audit_history=json.dumps([{"action": "created", "by": "system", "timestamp": None}]),
        )
        db.add(record)
        db.commit()
        db.refresh(record)
        return record

    def update_approval_status(
        self, db: Session, record_id: str, client_company_id: str, *,
        new_status: str, approved_by: Optional[str] = None, approval_entry: Optional[Dict] = None,
    ) -> Optional[ClientProductServiceCatalog]:
        record = self.get_by_id(db, record_id, client_company_id)
        if not record:
            return None
        record.approval_status = new_status
        if approved_by:
            record.approved_by = approved_by
        if new_status == "APPROVED":
            from datetime import datetime, timezone
            record.approved_at = datetime.now(timezone.utc).isoformat()
            record.knowledge_lifecycle = "APPROVED"
        elif new_status == "ARCHIVED":
            record.knowledge_lifecycle = "ARCHIVED"
        elif new_status == "REVIEW_REQUIRED":
            record.knowledge_lifecycle = "REVIEW_REQUIRED"
        # Update approval history
        history = json.loads(record.approval_history) if record.approval_history else []
        if approval_entry:
            history.append(approval_entry)
        record.approval_history = json.dumps(history)
        # Update version history
        vhistory = json.loads(record.version_history) if record.version_history else []
        vhistory.append({"version": record.version, "status": new_status, "timestamp": record.approved_at})
        record.version_history = json.dumps(vhistory)
        db.commit()
        db.refresh(record)
        return record

    def revoke_approval(self, db: Session, record_id: str, client_company_id: str, *, revoked_by: str) -> Optional[ClientProductServiceCatalog]:
        record = self.get_by_id(db, record_id, client_company_id)
        if not record:
            return None
        old_status = record.approval_status
        record.approval_status = "REVIEW_REQUIRED"
        record.knowledge_lifecycle = "REVIEW_REQUIRED"
        record.approved_by = None
        record.approved_at = None
        from datetime import datetime, timezone
        history = json.loads(record.approval_history) if record.approval_history else []
        history.append({"action": "revoked", "previous_status": old_status, "revoked_by": revoked_by, "timestamp": datetime.now(timezone.utc).isoformat()})
        record.approval_history = json.dumps(history)
        db.commit()
        db.refresh(record)
        return record


client_product_service_catalog = ClientProductServiceCRUD()