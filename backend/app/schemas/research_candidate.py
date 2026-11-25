"""Pydantic schemas for research candidates."""

from datetime import datetime
from typing import Optional, Generic, TypeVar
from pydantic import BaseModel, Field


class ResearchCandidateBase(BaseModel):
    company_name: str = Field(..., min_length=1, max_length=255)
    website: Optional[str] = Field(None, max_length=255)
    domain: Optional[str] = Field(None, max_length=100)
    industry: Optional[str] = Field(None, max_length=100)
    city: Optional[str] = Field(None, max_length=100)
    region: Optional[str] = Field(None, max_length=100)
    business_description: Optional[str] = None
    published_services: Optional[str] = None
    data_source: Optional[str] = Field(None, max_length=100)
    source_url: Optional[str] = Field(None, max_length=255)
    registration_id: Optional[str] = Field(None, max_length=255)
    registration_namespace: Optional[str] = Field(None, max_length=255)


class ResearchCandidateCreate(ResearchCandidateBase):
    pass


class ResearchCandidateUpdate(BaseModel):
    company_name: Optional[str] = Field(None, min_length=1, max_length=255)
    website: Optional[str] = Field(None, max_length=255)
    domain: Optional[str] = Field(None, max_length=100)
    industry: Optional[str] = Field(None, max_length=100)
    city: Optional[str] = Field(None, max_length=100)
    region: Optional[str] = Field(None, max_length=100)
    business_description: Optional[str] = None
    published_services: Optional[str] = None
    data_source: Optional[str] = Field(None, max_length=100)
    source_url: Optional[str] = Field(None, max_length=255)
    research_status: Optional[str] = Field(None, max_length=50)
    verification_status: Optional[str] = Field(None, max_length=50)
    qualification_score: Optional[int] = Field(None, ge=0, le=100)
    qualification_explanation: Optional[str] = None
    qualification_confidence: Optional[str] = Field(None, max_length=50)
    is_duplicate: Optional[bool] = None
    duplicate_of: Optional[str] = Field(None, max_length=36)


class ResearchCandidateRead(ResearchCandidateBase):
    id: str
    client_company_id: str
    research_job_id: str
    normalized_name: str
    research_status: str
    verification_status: str
    qualification_score: int
    qualification_explanation: Optional[str]
    qualification_confidence: str
    icp_assessment: Optional[dict] = None
    is_duplicate: bool
    duplicate_of: Optional[str]
    is_imported_to_crm: bool
    crm_prospect_id: Optional[str]
    is_deleted: bool
    deleted_at: Optional[datetime]
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


T = TypeVar("T")


class PaginatedResearchCandidates(BaseModel, Generic[T]):
    items: list[T]
    total: int
    limit: int
    offset: int
