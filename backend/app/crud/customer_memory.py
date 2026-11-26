import json
import uuid
from datetime import datetime, timezone
from typing import List, Optional

from sqlalchemy.orm import Session

from app.models.customer_memory import CustomerMemory


class CustomerMemoryCRUD:
    def create(self, db: Session, *, data: dict) -> CustomerMemory:
        record = CustomerMemory(
            id=str(uuid.uuid4()),
            client_company_id=data["client_company_id"],
            customer_id=data["customer_id"],
            contact_id=data.get("contact_id"),
            opportunity_id=data.get("opportunity_id"),
            memory_category=data["memory_category"],
            memory_content=data["memory_content"],
            source_type=data["source_type"],
            source_record_id=data.get("source_record_id"),
            supporting_evidence=json.dumps(data.get("supporting_evidence", [])),
            verification_status=data.get("verification_status", "HYPOTHESIS"),
            created_at=datetime.now(timezone.utc).isoformat(),
            last_verified_at=data.get("last_verified_at"),
            validity_expires_at=data.get("validity_expires_at"),
            revision_history=json.dumps([]),
            superseded_by=None,
            is_archived=0,
        )
        db.add(record)
        db.commit()
        db.refresh(record)
        return record

    def get_by_id(self, db: Session, record_id: str, client_company_id: str) -> Optional[CustomerMemory]:
        return db.query(CustomerMemory).filter(
            CustomerMemory.id == record_id,
            CustomerMemory.client_company_id == client_company_id,
        ).first()

    def list_by_customer(self, db: Session, client_company_id: str, customer_id: str) -> List[CustomerMemory]:
        return db.query(CustomerMemory).filter(
            CustomerMemory.client_company_id == client_company_id,
            CustomerMemory.customer_id == customer_id,
            CustomerMemory.is_archived == 0,
        ).order_by(CustomerMemory.created_at.desc()).all()

    def supersede(self, db: Session, old_id: str, new_id: str, client_company_id: str) -> Optional[CustomerMemory]:
        old = self.get_by_id(db, old_id, client_company_id)
        if not old:
            return None
        old.superseded_by = new_id
        old.verification_status = "SUPERSEDED"
        db.commit()
        db.refresh(old)
        return old

    def find_conflicts(self, db: Session, client_company_id: str, customer_id: str, category: str, content: str) -> list:
        existing = self.list_by_customer(db, client_company_id, customer_id)
        conflicts = []
        for r in existing:
            if r.memory_category == category and r.memory_content != content and r.verification_status in ("CONFIRMED_FACT", "CUSTOMER_STATED"):
                conflicts.append(r)
        return conflicts


customer_memory = CustomerMemoryCRUD()
