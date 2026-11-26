import json
from typing import Any, Dict, List, Optional

from sqlalchemy.orm import Session

from app.crud.base import CRUDBase
from app.models.negotiation_intelligence import NegotiationPolicy, NegotiationRecord


class NegotiationPolicyCRUD(CRUDBase):
    def __init__(self):
        super().__init__(NegotiationPolicy)

    def get_by_id(self, db: Session, record_id: str, client_company_id: str) -> Optional[NegotiationPolicy]:
        return db.query(self.model).filter(
            self.model.id == record_id,
            self.model.client_company_id == client_company_id,
        ).first()

    def list_by_tenant(self, db: Session, client_company_id: str, *, limit: int = 50, offset: int = 0) -> List[NegotiationPolicy]:
        return db.query(self.model).filter(self.model.client_company_id == client_company_id).order_by(self.model.created_at.desc()).offset(offset).limit(limit).all()

    def create_policy(self, db: Session, *, data: Dict[str, Any], client_company_id: str) -> NegotiationPolicy:
        import uuid
        record = NegotiationPolicy(
            id=str(uuid.uuid4()),
            client_company_id=client_company_id,
            product_service_catalog_id=data.get("product_service_catalog_id"),
            base_price_paise=data.get("base_price_paise", 0),
            currency=data.get("currency", "INR"),
            pricing_unit=data.get("pricing_unit"),
            max_discount_percent=data.get("max_discount_percent", 0.0),
            min_approved_price_paise=data.get("min_approved_price_paise", 0),
            approved_payment_terms=data.get("approved_payment_terms"),
            contract_duration_months=data.get("contract_duration_months"),
            offer_validity_days=data.get("offer_validity_days"),
            approved_concessions=json.dumps(data.get("approved_concessions", [])),
            commercial_restrictions=json.dumps(data.get("commercial_restrictions", [])),
            human_approval_threshold=data.get("human_approval_threshold"),
            knowledge_version=data.get("knowledge_version"),
            status=data.get("status", "APPROVED"),
            audit_history=json.dumps([{"action": "created", "timestamp": None}]),
            version_history=json.dumps([{"version": "1.0", "timestamp": None}]),
        )
        db.add(record)
        db.commit()
        db.refresh(record)
        return record


class NegotiationRecordCRUD(CRUDBase):
    def __init__(self):
        super().__init__(NegotiationRecord)

    def get_by_id(self, db: Session, record_id: str, client_company_id: str) -> Optional[NegotiationRecord]:
        return db.query(self.model).filter(
            self.model.id == record_id,
            self.model.client_company_id == client_company_id,
        ).first()

    def list_by_tenant(self, db: Session, client_company_id: str, *, limit: int = 50, offset: int = 0) -> List[NegotiationRecord]:
        return db.query(self.model).filter(self.model.client_company_id == client_company_id).order_by(self.model.created_at.desc()).offset(offset).limit(limit).all()

    def count_by_tenant(self, db: Session, client_company_id: str) -> int:
        return db.query(self.model).filter(self.model.client_company_id == client_company_id).count()

    def create_record(self, db: Session, *, data: Dict[str, Any], client_company_id: str) -> NegotiationRecord:
        import uuid
        record = NegotiationRecord(
            id=str(uuid.uuid4()),
            client_company_id=client_company_id,
            negotiation_policy_id=data.get("negotiation_policy_id"),
            conversation_session_id=data.get("conversation_session_id"),
            conversation_turn_id=data.get("conversation_turn_id"),
            objection_record_id=data.get("objection_record_id"),
            request_type=data.get("request_type", "UNKNOWN"),
            customer_request=data.get("customer_request", ""),
            requested_price_paise=data.get("requested_price_paise"),
            requested_discount_percent=data.get("requested_discount_percent"),
            calculated_price_paise=data.get("calculated_price_paise"),
            calculated_discount_percent=data.get("calculated_discount_percent"),
            disposition=data.get("disposition", "INSUFFICIENT_INFORMATION"),
            suggested_alternative=data.get("suggested_alternative"),
            required_approvals=json.dumps(data.get("required_approvals", [])),
            supporting_evidence=json.dumps(data.get("supporting_evidence", [])),
            missing_information=json.dumps(data.get("missing_information", [])),
            recommended_action=data.get("recommended_action"),
            status=data.get("status", "CUSTOMER_REQUEST"),
            knowledge_version=data.get("knowledge_version"),
            policy_version=data.get("policy_version"),
            audit_history=json.dumps([{"action": "created", "timestamp": None}]),
            version_history=json.dumps([{"version": "1.0", "timestamp": None}]),
        )
        db.add(record)
        db.commit()
        db.refresh(record)
        return record

    def update_status(self, db: Session, record_id: str, client_company_id: str, *, status: str, approved_by: Optional[str] = None) -> Optional[NegotiationRecord]:
        record = self.get_by_id(db, record_id, client_company_id)
        if not record:
            return None
        record.status = status
        if approved_by:
            record.approval_actor = approved_by
            from datetime import datetime, timezone
            record.approval_timestamp = datetime.now(timezone.utc).isoformat()
        db.commit()
        db.refresh(record)
        return record


negotiation_policy = NegotiationPolicyCRUD()
negotiation_record = NegotiationRecordCRUD()