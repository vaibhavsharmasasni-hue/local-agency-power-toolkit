"""Pydantic schemas for research candidates."""

from datetime import datetime
from typing import Generic, TypeVar

from pydantic import BaseModel, Field


class ResearchCandidateBase(BaseModel):
    company_name: str = Field(..., min_length=1, max_length=255)
    website: str | None = Field(None, max_length=255)
    domain: str | None = Field(None, max_length=100)
    industry: str | None = Field(None, max_length=100)
    city: str | None = Field(None, max_length=100)
    region: str | None = Field(None, max_length=100)
    business_description: str | None = None
    published_services: str | None = None
    data_source: str | None = Field(None, max_length=100)
    source_url: str | None = Field(None, max_length=255)
    registration_id: str | None = Field(None, max_length=255)
    registration_namespace: str | None = Field(None, max_length=255)


class ResearchCandidateCreate(ResearchCandidateBase):
    pass


class ResearchCandidateUpdate(BaseModel):
    company_name: str | None = Field(None, min_length=1, max_length=255)
    website: str | None = Field(None, max_length=255)
    domain: str | None = Field(None, max_length=100)
    industry: str | None = Field(None, max_length=100)
    city: str | None = Field(None, max_length=100)
    region: str | None = Field(None, max_length=100)
    business_description: str | None = None
    published_services: str | None = None
    data_source: str | None = Field(None, max_length=100)
    source_url: str | None = Field(None, max_length=255)
    research_status: str | None = Field(None, max_length=50)
    verification_status: str | None = Field(None, max_length=50)
    qualification_score: int | None = Field(None, ge=0, le=100)
    qualification_explanation: str | None = None
    qualification_confidence: str | None = Field(None, max_length=50)
    is_duplicate: bool | None = None
    duplicate_of: str | None = Field(None, max_length=36)


class ResearchCandidateRead(ResearchCandidateBase):
    id: str
    client_company_id: str
    research_job_id: str
    normalized_name: str
    research_status: str
    verification_status: str
    qualification_score: int
    qualification_explanation: str | None
    qualification_confidence: str
    icp_assessment: dict | None = None
    is_duplicate: bool
    duplicate_of: str | None
    is_imported_to_crm: bool
    crm_prospect_id: str | None
    is_deleted: bool
    deleted_at: datetime | None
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
