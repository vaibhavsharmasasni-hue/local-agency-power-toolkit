"""Ideal Customer Profile CRUD (Lead Hunter V2 Stage 02).

Multiple ICPs per tenant/business profile. Version increments on update.
"""

from app.crud.base import CRUDBase
from app.models.ideal_customer_profile import IdealCustomerProfile


class IdealCustomerProfileCRUD(CRUDBase[IdealCustomerProfile, dict, dict]):
    def get_by_business(
        self, db, *, client_company_id: str, business_profile_id: str
    ):
        return (
            db.query(IdealCustomerProfile)
            .filter(
                IdealCustomerProfile.client_company_id == client_company_id,
                IdealCustomerProfile.business_profile_id == business_profile_id,
            )
            .all()
        )


ideal_customer_profile = IdealCustomerProfileCRUD(IdealCustomerProfile)