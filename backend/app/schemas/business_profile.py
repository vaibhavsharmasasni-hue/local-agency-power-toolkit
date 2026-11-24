"""Schemas for Business DNA (Stage 01) and ICP (Stage 02)."""

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, Field


def _str_list(v) -> list:
    if v is None:
        return []
    if isinstance(v, list):
        return [str(x) for x in v]
    return [str(v)]


class BusinessProfileBase(BaseModel):
    business_name: Optional[str] = Field(None, max_length=255)
    product_categories: list = Field(default_factory=list)
    offerings: list = Field(default_factory=list)
    problems_solved: list = Field(default_factory=list)
    target_markets: list = Field(default_factory=list)
    target_geography: list = Field(default_factory=list)
    positioning: Optional[str] = None
    value_propositions: list = Field(default_factory=list)
    exclusions: list = Field(default_factory=list)
    delivery_constraints: list = Field(default_factory=list)
    differentiators: list = Field(default_factory=list)
    required_qualifications: list = Field(default_factory=list)
    missing_fields: list = Field(default_factory=list)


class BusinessProfileCreate(BusinessProfileBase):
    pass


class BusinessProfileUpdate(BaseModel):
    business_name: Optional[str] = Field(None, max_length=255)
    product_categories: Optional[list] = None
    offerings: Optional[list] = None
    problems_solved: Optional[list] = None
    target_markets: Optional[list] = None
    target_geography: Optional[list] = None
    positioning: Optional[str] = None
    value_propositions: Optional[list] = None
    exclusions: Optional[list] = None
    delivery_constraints: Optional[list] = None
    differentiators: Optional[list] = None
    required_qualifications: Optional[list] = None
    missing_fields: Optional[list] = None


class BusinessProfileRead(BusinessProfileBase):
    id: str
    client_company_id: str
    version: int
    created_at: datetime
    updated_at: Optional[datetime] = None

    class Config:
        from_attributes = True


class IdealCustomerProfileBase(BaseModel):
    name: str = Field(..., min_length=1, max_length=255)
    target_industries: list = Field(default_factory=list)
    target_geography: list = Field(default_factory=list)
    size_bands: list = Field(default_factory=list)
    business_activities: list = Field(default_factory=list)
    legal_status: list = Field(default_factory=list)
    company_types: list = Field(default_factory=list)
    buyer_roles: list = Field(default_factory=list)
    positive_fit: list = Field(default_factory=list)
    negative_fit: list = Field(default_factory=list)
    required_criteria: list = Field(default_factory=list)
    min_evidence: Optional[str] = Field(None, max_length=255)


class IdealCustomerProfileCreate(IdealCustomerProfileBase):
    business_profile_id: str


class IdealCustomerProfileUpdate(BaseModel):
    name: Optional[str] = Field(None, min_length=1, max_length=255)
    target_industries: Optional[list] = None
    target_geography: Optional[list] = None
    size_bands: Optional[list] = None
    business_activities: Optional[list] = None
    legal_status: Optional[list] = None
    company_types: Optional[list] = None
    buyer_roles: Optional[list] = None
    positive_fit: Optional[list] = None
    negative_fit: Optional[list] = None
    required_criteria: Optional[list] = None
    min_evidence: Optional[str] = Field(None, max_length=255)


class IdealCustomerProfileRead(IdealCustomerProfileBase):
    id: str
    client_company_id: str
    business_profile_id: str
    version: int
    created_at: datetime
    updated_at: Optional[datetime] = None

    class Config:
        from_attributes = True