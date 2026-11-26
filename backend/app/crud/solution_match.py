import json
from typing import Any, Dict, List, Optional

from sqlalchemy.orm import Session

from app.crud.base import CRUDBase
from app.models.solution_match import SolutionMatch


class SolutionMatchCRUD(CRUDBase):
    def __init__(self):
        super().__init__(SolutionMatch)

    def get_by_id(self, db: Session, record_id: str, client_company_id: str) -> Optional[SolutionMatch]:
        return db.query(self.model).filter(
            self.model.id == record_id,
            self.model.client_company_id == client_company_id,
        ).first()

    def list_by_tenant(
        self, db: Session, client_company_id: str, *, limit: int = 50, offset: int = 0,
        disposition: Optional[str] = None,
    ) -> List[SolutionMatch]:
        q = db.query(self.model).filter(self.model.client_company_id == client_company_id)
        if disposition:
            q = q.filter(self.model.disposition == disposition)
        return q.order_by(self.model.created_at.desc()).offset(offset).limit(limit).all()

    def count_by_tenant(self, db: Session, client_company_id: str, *, disposition: Optional[str] = None) -> int:
        q = db.query(self.model).filter(self.model.client_company_id == client_company_id)
        if disposition:
            q = q.filter(self.model.disposition == disposition)
        return q.count()

    def create_record(self, db: Session, *, data: Dict[str, Any], client_company_id: str) -> SolutionMatch:
        import uuid
        record = SolutionMatch(
            id=str(uuid.uuid4()),
            client_company_id=client_company_id,
            customer_discovery_id=data.get("customer_discovery_id"),
            sales_opportunity_context_id=data.get("sales_opportunity_context_id"),
            sales_preparation_session_id=data.get("sales_preparation_session_id"),
            product_service_catalog_id=data.get("product_service_catalog_id"),
            disposition=data.get("disposition", "INSUFFICIENT_INFORMATION"),
            matched_requirements=json.dumps(data.get("matched_requirements", [])),
            unmatched_requirements=json.dumps(data.get("unmatched_requirements", [])),
            supporting_evidence=json.dumps(data.get("supporting_evidence", [])),
            proposed_benefit=data.get("proposed_benefit"),
            known_limitations=json.dumps(data.get("known_limitations", [])),
            unresolved_dependencies=json.dumps(data.get("unresolved_dependencies", [])),
            clarification_questions=json.dumps(data.get("clarification_questions", [])),
            human_approval_required=data.get("human_approval_required", True),
            match_score=data.get("match_score", 0.0),
            is_stale=data.get("is_stale", False),
            stale_reason=data.get("stale_reason"),
            product_version=data.get("product_version"),
            discovery_version=data.get("discovery_version"),
            matching_policy_version=data.get("matching_policy_version", "1.0"),
            audit_history=json.dumps([{"action": "created", "timestamp": None}]),
            version_history=json.dumps([{"version": "1.0", "timestamp": None}]),
        )
        db.add(record)
        db.commit()
        db.refresh(record)
        return record


solution_match = SolutionMatchCRUD()