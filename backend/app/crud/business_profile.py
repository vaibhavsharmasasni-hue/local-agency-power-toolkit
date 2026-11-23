"""Business DNA profile CRUD (Lead Hunter V2 Stage 01).

One profile per tenant. Supports create and upsert with version increment.
"""

from typing import Optional

from sqlalchemy.orm import Session

from app.crud.base import CRUDBase
from app.models.business_profile import BusinessProfile


class BusinessProfileCRUD(CRUDBase[BusinessProfile, dict, dict]):
    def get_by_client(
        self, db: Session, *, client_company_id: str
    ) -> Optional[BusinessProfile]:
        return (
            db.query(BusinessProfile)
            .filter(BusinessProfile.client_company_id == client_company_id)
            .first()
        )

    def upsert(
        self,
        db: Session,
        *,
        client_company_id: str,
        data: dict,
    ) -> BusinessProfile:
        existing = self.get_by_client(db, client_company_id=client_company_id)
        if existing is None:
            obj = BusinessProfile(
                client_company_id=client_company_id,
                version=1,
                **{k: v for k, v in data.items()},
            )
            # Ensure JSON fields default to lists.
            for f in (
                "product_categories", "offerings", "problems_solved",
                "target_markets", "target_geography", "value_propositions",
                "exclusions", "delivery_constraints", "differentiators",
                "required_qualifications", "missing_fields",
            ):
                if getattr(obj, f, None) is None:
                    setattr(obj, f, [])
            db.add(obj)
            db.flush()
            db.refresh(obj)
            return obj
        # Update + increment version.
        for k, v in data.items():
            if v is not None:
                setattr(existing, k, v)
        existing.version = (existing.version or 0) + 1
        db.add(existing)
        db.flush()
        db.refresh(existing)
        return existing


business_profile = BusinessProfileCRUD(BusinessProfile)