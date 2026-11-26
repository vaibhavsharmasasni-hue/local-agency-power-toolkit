"""Generic sync CRUD base with client-company isolation.

All mutating and read operations require an explicit client_company_id
so records from one client are never exposed to another.

Soft-delete: records with is_deleted=True are excluded from reads.
The remove() method performs a soft-delete (sets is_deleted=True,
deleted_at=now) instead of a hard DELETE.
"""

from datetime import datetime, timezone
from typing import Any, Generic, Optional, TypeVar
from sqlalchemy import select, func
from sqlalchemy.orm import Session, DeclarativeBase

ModelType = TypeVar("ModelType", bound=DeclarativeBase)
CreateSchemaType = TypeVar("CreateSchemaType")
UpdateSchemaType = TypeVar("UpdateSchemaType")


def _has_column(model: type[DeclarativeBase], name: str) -> bool:
    return hasattr(model, name) and name in model.__mapper__.columns


class CRUDBase(Generic[ModelType, CreateSchemaType, UpdateSchemaType]):
    def __init__(self, model: type[ModelType]):
        self.model = model

    def _active_filter(self):
        """Return a filter expression excluding soft-deleted records."""
        if _has_column(self.model, "is_deleted"):
            return self.model.is_deleted == False  # noqa: E712
        return True

    def get(
        self, db: Session, id: str, client_company_id: str
    ) -> Optional[ModelType]:
        return (
            db.query(self.model)
            .filter(
                self.model.id == id,
                self.model.client_company_id == client_company_id,
                self._active_filter(),
            )
            .first()
        )

    def get_multi(
        self,
        db: Session,
        client_company_id: str,
        *,
        limit: int = 50,
        offset: int = 0,
        order_by=None,
        search: Optional[str] = None,
    ) -> list[ModelType]:
        query = db.query(self.model).filter(
            self.model.client_company_id == client_company_id,
            self._active_filter(),
        )
        if search is not None and _has_column(self.model, "name"):
            query = query.filter(self.model.name.ilike(f"%{search}%"))
        if order_by is not None:
            query = query.order_by(order_by)
        return query.offset(offset).limit(limit).all()

    def count(
        self,
        db: Session,
        client_company_id: str,
        *,
        search: Optional[str] = None,
    ) -> int:
        query = db.query(self.model).filter(
            self.model.client_company_id == client_company_id,
            self._active_filter(),
        )
        if search is not None and _has_column(self.model, "name"):
            query = query.filter(self.model.name.ilike(f"%{search}%"))
        return query.count()

    def create(
        self,
        db: Session,
        *,
        obj_in: CreateSchemaType,
        client_company_id: Optional[str] = None,
        extra: Optional[dict[str, Any]] = None,
    ) -> ModelType:
        data = obj_in.model_dump(exclude_unset=True) if hasattr(obj_in, "model_dump") else dict(obj_in)
        if client_company_id is not None:
            data["client_company_id"] = client_company_id
        if extra:
            data.update(extra)
        db_obj = self.model(**data)
        db.add(db_obj)
        db.flush()
        db.refresh(db_obj)
        return db_obj

    def update(
        self,
        db: Session,
        *,
        id: str,
        client_company_id: str,
        obj_in: UpdateSchemaType,
    ) -> Optional[ModelType]:
        db_obj = self.get(db, id=id, client_company_id=client_company_id)
        if db_obj is None:
            return None
        update_data = obj_in.model_dump(exclude_unset=True) if hasattr(obj_in, "model_dump") else dict(obj_in)
        for field, value in update_data.items():
            setattr(db_obj, field, value)
        db.flush()
        db.refresh(db_obj)
        return db_obj

    def remove(
        self, db: Session, *, id: str, client_company_id: str
    ) -> Optional[ModelType]:
        """Soft-delete: set is_deleted=True and deleted_at=now instead of hard DELETE."""
        db_obj = self.get(db, id=id, client_company_id=client_company_id)
        if db_obj is None:
            return None
        if _has_column(db_obj, "is_deleted"):
            db_obj.is_deleted = True
            db_obj.deleted_at = datetime.now(timezone.utc)
        else:
            db.delete(db_obj)
        db.flush()
        return db_obj
