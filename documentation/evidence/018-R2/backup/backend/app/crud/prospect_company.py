"""CRUD operations for prospect companies."""

from typing import Optional
from sqlalchemy.orm import Session

from app.crud.base import CRUDBase
from app.models.prospect_company import ProspectCompany
from app.schemas import ProspectCompanyCreate


class CRUDProspectCompany(CRUDBase[ProspectCompany, ProspectCompanyCreate, None]):
    def get_by_name(
        self, db: Session, *, name: str, client_company_id: str
    ) -> Optional[ProspectCompany]:
        return db.query(ProspectCompany).filter(
            ProspectCompany.name == name,
            ProspectCompany.client_company_id == client_company_id,
        ).first()


prospect_company = CRUDProspectCompany(ProspectCompany)
