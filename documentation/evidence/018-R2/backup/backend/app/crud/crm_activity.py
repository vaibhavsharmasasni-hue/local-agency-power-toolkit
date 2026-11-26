"""CRUD operations for CRM activities."""

from typing import Optional
from sqlalchemy.orm import Session

from app.crud.base import CRUDBase
from app.models.crm_activity import CrmActivity
from app.schemas import CrmActivityCreate


class CRUDCrmActivity(CRUDBase[CrmActivity, CrmActivityCreate, None]):
    def get_multi_by_lead(
        self,
        db: Session,
        client_company_id: str,
        lead_id: str,
        *,
        limit: int = 50,
        offset: int = 0,
    ) -> list[CrmActivity]:
        return (
            db.query(CrmActivity)
            .filter(
                CrmActivity.client_company_id == client_company_id,
                CrmActivity.lead_id == lead_id,
            )
            .offset(offset)
            .limit(limit)
            .all()
        )


crm_activity = CRUDCrmActivity(CrmActivity)
