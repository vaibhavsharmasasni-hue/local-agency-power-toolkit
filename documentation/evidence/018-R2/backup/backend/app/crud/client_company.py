"""CRUD operations for client companies.

ClientCompany is the tenant root — it has no parent client_company_id.
All read/write operations are keyed by its internal UUID primary key.

Soft-delete: removed clients are marked is_deleted=True and excluded
from reads. Audit history is preserved because audit_events uses
ON DELETE RESTRICT.
"""

from datetime import datetime, timezone
from typing import Optional
from sqlalchemy.orm import Session

from app.crud.base import CRUDBase, _has_column
from app.models.client_company import ClientCompany
from app.schemas import ClientCompanyCreate, ClientCompanyUpdate


class CRUDClientCompany(CRUDBase[ClientCompany, ClientCompanyCreate, ClientCompanyUpdate]):
    def get(
        self, db: Session, id: str
    ) -> Optional[ClientCompany]:
        return (
            db.query(ClientCompany)
            .filter(
                ClientCompany.id == id,
                ClientCompany.is_deleted == False,  # noqa: E712
            )
            .first()
        )

    def get_by_name(
        self, db: Session, *, name: str
    ) -> Optional[ClientCompany]:
        return (
            db.query(ClientCompany)
            .filter(
                ClientCompany.name == name,
                ClientCompany.is_deleted == False,  # noqa: E712
            )
            .first()
        )

    def get_multi(
        self,
        db: Session,
        *,
        limit: int = 50,
        offset: int = 0,
    ) -> list[ClientCompany]:
        return (
            db.query(ClientCompany)
            .filter(ClientCompany.is_deleted == False)  # noqa: E712
            .offset(offset)
            .limit(limit)
            .all()
        )

    def count(self, db: Session) -> int:
        return db.query(ClientCompany).filter(
            ClientCompany.is_deleted == False  # noqa: E712
        ).count()

    def update(
        self,
        db: Session,
        *,
        id: str,
        obj_in: ClientCompanyUpdate,
    ) -> Optional[ClientCompany]:
        db_obj = self.get(db, id=id)
        if db_obj is None:
            return None
        update_data = obj_in.model_dump(exclude_unset=True) if hasattr(obj_in, "model_dump") else dict(obj_in)
        for field, value in update_data.items():
            setattr(db_obj, field, value)
        db.flush()
        db.refresh(db_obj)
        return db_obj

    def remove(
        self, db: Session, *, id: str
    ) -> Optional[ClientCompany]:
        """Soft-delete: set is_deleted=True and deleted_at=now."""
        db_obj = self.get(db, id=id)
        if db_obj is None:
            return None
        if _has_column(db_obj, "is_deleted"):
            db_obj.is_deleted = True
            db_obj.deleted_at = datetime.now(timezone.utc)
        else:
            db.delete(db_obj)
        db.flush()
        return db_obj


client_company = CRUDClientCompany(ClientCompany)
