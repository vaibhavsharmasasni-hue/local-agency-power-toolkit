"""CRUD operations for deals."""

from typing import Optional
from sqlalchemy.orm import Session

from app.crud.base import CRUDBase
from app.models.deal import Deal
from app.schemas import DealCreate, DealUpdate


class CRUDDeal(CRUDBase[Deal, DealCreate, DealUpdate]):
    def get_multi_by_stage(
        self,
        db: Session,
        client_company_id: str,
        *,
        deal_stage: str,
        limit: int = 50,
        offset: int = 0,
    ) -> list[Deal]:
        return (
            db.query(Deal)
            .filter(
                Deal.client_company_id == client_company_id,
                Deal.deal_stage == deal_stage,
            )
            .offset(offset)
            .limit(limit)
            .all()
        )


deal = CRUDDeal(Deal)
