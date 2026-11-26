"""CRUD operations for contacts."""

from typing import Optional
from sqlalchemy.orm import Session

from app.crud.base import CRUDBase
from app.models.contact import Contact
from app.schemas import ContactCreate, ContactUpdate


class CRUDContact(CRUDBase[Contact, ContactCreate, ContactUpdate]):
    def get_by_email(
        self, db: Session, *, email: str, client_company_id: str
    ) -> Optional[Contact]:
        return db.query(Contact).filter(
            Contact.email == email,
            Contact.client_company_id == client_company_id,
        ).first()

    def get_multi_by_eligibility(
        self,
        db: Session,
        client_company_id: str,
        *,
        outreach_eligibility: str,
        limit: int = 50,
        offset: int = 0,
    ) -> list[Contact]:
        return (
            db.query(Contact)
            .filter(
                Contact.client_company_id == client_company_id,
                Contact.outreach_eligibility == outreach_eligibility,
            )
            .offset(offset)
            .limit(limit)
            .all()
        )


contact = CRUDContact(Contact)
