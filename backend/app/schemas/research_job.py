"""Pydantic schemas for research jobs."""

from datetime import datetime
from typing import Optional, Generic, TypeVar
from pydantic import BaseModel, Field


class ResearchJobBase(BaseModel):
    target_industry: Optional[str] = Field(None, max_length=100)
    target_geography: Optional[str] = Field(None, max_length=100)
    target_product_service: Optional[str] = Field(None, max_length=255)
    max_candidates: int = Field(25, ge=1, le=500)
    research_status: Optional[str] = Field(None, max_length=50)
    error_details: Optional[str] = None
    business_profile_id: Optional[str] = Field(None, max_length=36)
    icp_id: Optional[str] = Field(None, max_length=36)


class ResearchJobCreate(ResearchJobBase):
    pass


class ResearchJobUpdate(BaseModel):
    target_industry: Optional[str] = Field(None, max_length=100)
    target_geography: Optional[str] = Field(None, max_length=100)
    target_product_service: Optional[str] = Field(None, max_length=255)
    max_candidates: Optional[int] = Field(None, ge=1, le=500)
    research_status: Optional[str] = Field(None, max_length=50)
    error_details: Optional[str] = None


class ResearchJobRead(ResearchJobBase):
    id: str
    client_company_id: str
    icp_snapshot: Optional[dict] = None
    is_deleted: bool
    deleted_at: Optional[datetime] = None
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


T = TypeVar("T")


class PaginatedResearchJobs(BaseModel, Generic[T]):
    items: list[T]
    total: int
    limit: int
    offset: int
