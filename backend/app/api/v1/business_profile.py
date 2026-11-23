"""Business DNA (Stage 01) + ICP (Stage 02) API routes (Command 018-R14).

Tenant-scoped. Business DNA is one-per-tenant (GET/PUT). ICP supports
list/create/update/delete per business profile. No outreach permission.
"""

from typing import Any

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.api import deps
from app.crud import business_profile, ideal_customer_profile
from app.schemas import (
    BusinessProfileCreate,
    BusinessProfileRead,
    BusinessProfileUpdate,
    IdealCustomerProfileCreate,
    IdealCustomerProfileRead,
    IdealCustomerProfileUpdate,
)

router = APIRouter()


# ---------------------------------------------------------------------------
# Business DNA (Stage 01)
# ---------------------------------------------------------------------------
@router.get("/business-profile", response_model=BusinessProfileRead, summary="Get Business DNA")
def get_business_profile(
    *,
    db: Session = Depends(deps.get_db),
    current_client_id: str = Depends(deps.get_current_client_id),
) -> Any:
    profile = business_profile.get_by_client(db, client_company_id=current_client_id)
    if profile is None:
        raise HTTPException(status_code=404, detail="Business profile not configured")
    return profile


@router.put("/business-profile", response_model=BusinessProfileRead, summary="Upsert Business DNA")
def upsert_business_profile(
    *,
    db: Session = Depends(deps.get_db),
    obj_in: BusinessProfileUpdate,
    current_client_id: str = Depends(deps.get_current_client_id),
) -> Any:
    data = obj_in.model_dump(exclude_unset=True)
    profile = business_profile.upsert(db, client_company_id=current_client_id, data=data)
    db.commit()
    db.refresh(profile)
    return profile


@router.post("/business-profile", response_model=BusinessProfileRead, summary="Create Business DNA")
def create_business_profile(
    *,
    db: Session = Depends(deps.get_db),
    obj_in: BusinessProfileCreate,
    current_client_id: str = Depends(deps.get_current_client_id),
) -> Any:
    if business_profile.get_by_client(db, client_company_id=current_client_id) is not None:
        raise HTTPException(status_code=400, detail="Business profile already exists; use PUT")
    data = obj_in.model_dump()
    profile = business_profile.upsert(db, client_company_id=current_client_id, data=data)
    db.commit()
    db.refresh(profile)
    return profile


# ---------------------------------------------------------------------------
# ICP (Stage 02)
# ---------------------------------------------------------------------------
@router.get("/icp", response_model=list[IdealCustomerProfileRead], summary="List ICPs")
def list_icps(
    *,
    db: Session = Depends(deps.get_db),
    business_profile_id: str | None = None,
    current_client_id: str = Depends(deps.get_current_client_id),
) -> Any:
    if business_profile_id:
        return ideal_customer_profile.get_by_business(
            db, client_company_id=current_client_id, business_profile_id=business_profile_id
        )
    return ideal_customer_profile.get_multi(db, client_company_id=current_client_id, limit=100, offset=0)


@router.post("/icp", response_model=IdealCustomerProfileRead, status_code=201, summary="Create ICP")
def create_icp(
    *,
    db: Session = Depends(deps.get_db),
    obj_in: IdealCustomerProfileCreate,
    current_client_id: str = Depends(deps.get_current_client_id),
) -> Any:
    # Validate business profile belongs to tenant.
    bp = business_profile.get(db, id=obj_in.business_profile_id, client_company_id=current_client_id)
    if bp is None:
        raise HTTPException(status_code=400, detail="Business profile not found for tenant")
    data = obj_in.model_dump(exclude={"business_profile_id"})
    icp = ideal_customer_profile.create(
        db,
        obj_in=IdealCustomerProfileCreate(**data, business_profile_id=obj_in.business_profile_id),
        client_company_id=current_client_id,
        extra={"business_profile_id": obj_in.business_profile_id},
    )
    db.commit()
    db.refresh(icp)
    return icp


@router.get("/icp/{icp_id}", response_model=IdealCustomerProfileRead, summary="Get ICP")
def get_icp(
    *,
    db: Session = Depends(deps.get_db),
    icp_id: str,
    current_client_id: str = Depends(deps.get_current_client_id),
) -> Any:
    icp = ideal_customer_profile.get(db, id=icp_id, client_company_id=current_client_id)
    if icp is None:
        raise HTTPException(status_code=404, detail="ICP not found")
    return icp


@router.put("/icp/{icp_id}", response_model=IdealCustomerProfileRead, summary="Update ICP")
def update_icp(
    *,
    db: Session = Depends(deps.get_db),
    icp_id: str,
    obj_in: IdealCustomerProfileUpdate,
    current_client_id: str = Depends(deps.get_current_client_id),
) -> Any:
    icp = ideal_customer_profile.get(db, id=icp_id, client_company_id=current_client_id)
    if icp is None:
        raise HTTPException(status_code=404, detail="ICP not found")
    data = obj_in.model_dump(exclude_unset=True)
    for k, v in data.items():
        if v is not None:
            setattr(icp, k, v)
    icp.version = (icp.version or 0) + 1
    db.add(icp)
    db.commit()
    db.refresh(icp)
    return icp


@router.delete("/icp/{icp_id}", status_code=204, summary="Delete ICP")
def delete_icp(
    *,
    db: Session = Depends(deps.get_db),
    icp_id: str,
    current_client_id: str = Depends(deps.get_current_client_id),
) -> None:
    icp = ideal_customer_profile.get(db, id=icp_id, client_company_id=current_client_id)
    if icp is None:
        raise HTTPException(status_code=404, detail="ICP not found")
    ideal_customer_profile.remove(db, id=icp_id, client_company_id=current_client_id)
    db.commit()