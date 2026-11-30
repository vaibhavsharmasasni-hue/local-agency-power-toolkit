"""Schemas for Business DNA (Stage 01) and ICP (Stage 02)."""

from datetime import datetime

from pydantic import BaseModel, Field


def _str_list(v) -> list:
    if v is None:
        return []
    if isinstance(v, list):
        return [str(x) for x in v]
    return [str(v)]


class BusinessProfileBase(BaseModel):
    business_name: str | None = Field(None, max_length=255)
    product_categories: list = Field(default_factory=list)
    offerings: list = Field(default_factory=list)
    problems_solved: list = Field(default_factory=list)
    target_markets: list = Field(default_factory=list)
    target_geography: list = Field(default_factory=list)
    positioning: str | None = None
    value_propositions: list = Field(default_factory=list)
    exclusions: list = Field(default_factory=list)
    delivery_constraints: list = Field(default_factory=list)
    differentiators: list = Field(default_factory=list)
    required_qualifications: list = Field(default_factory=list)
    missing_fields: list = Field(default_factory=list)


class BusinessProfileCreate(BusinessProfileBase):
    pass


class BusinessProfileUpdate(BaseModel):
    business_name: str | None = Field(None, max_length=255)
    product_categories: list | None = None
    offerings: list | None = None
    problems_solved: list | None = None
    target_markets: list | None = None
    target_geography: list | None = None
    positioning: str | None = None
    value_propositions: list | None = None
    exclusions: list | None = None
    delivery_constraints: list | None = None
    differentiators: list | None = None
    required_qualifications: list | None = None
    missing_fields: list | None = None


class BusinessProfileRead(BusinessProfileBase):
    id: str
    client_company_id: str
    version: int
    created_at: datetime
    updated_at: datetime | None = None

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
    min_evidence: str | None = Field(None, max_length=255)


class IdealCustomerProfileCreate(IdealCustomerProfileBase):
    business_profile_id: str


class IdealCustomerProfileUpdate(BaseModel):
    name: str | None = Field(None, min_length=1, max_length=255)
    target_industries: list | None = None
    target_geography: list | None = None
    size_bands: list | None = None
    business_activities: list | None = None
    legal_status: list | None = None
    company_types: list | None = None
    buyer_roles: list | None = None
    positive_fit: list | None = None
    negative_fit: list | None = None
    required_criteria: list | None = None
    min_evidence: str | None = Field(None, max_length=255)


class IdealCustomerProfileRead(IdealCustomerProfileBase):
    id: str
    client_company_id: str
    business_profile_id: str
    version: int
    created_at: datetime
    updated_at: datetime | None = None

    class Config:
        from_attributes = True