"""CRUD operations for leads."""

from typing import Optional
from sqlalchemy.orm import Session

from app.crud.base import CRUDBase
from app.models.lead import Lead
from app.schemas import LeadCreate, LeadUpdate


class CRUDLead(CRUDBase[Lead, LeadCreate, LeadUpdate]):
    def get_multi_by_stage(
        self,
        db: Session,
        client_company_id: str,
        *,
        lead_stage: str,
        limit: int = 50,
        offset: int = 0,
    ) -> list[Lead]:
        return (
            db.query(Lead)
            .filter(
                Lead.client_company_id == client_company_id,
                Lead.lead_stage == lead_stage,
            )
            .offset(offset)
            .limit(limit)
            .all()
        )


lead = CRUDLead(Lead)
