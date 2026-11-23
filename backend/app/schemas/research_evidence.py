"""Pydantic schemas for research evidence."""

from datetime import datetime
from typing import Optional, Generic, TypeVar
from pydantic import BaseModel, Field


class ResearchEvidenceBase(BaseModel):
    source_url: str = Field(..., max_length=255)
    source_title: Optional[str] = Field(None, max_length=255)
    source_classification: Optional[str] = Field(None, max_length=50)
    fact_supported: str = Field(..., min_length=1)
    confidence: Optional[str] = Field(None, max_length=50)
    verification_outcome: Optional[str] = Field(None, max_length=50)


class ResearchEvidenceCreate(ResearchEvidenceBase):
    pass


class ResearchEvidenceUpdate(BaseModel):
    source_title: Optional[str] = Field(None, max_length=255)
    source_classification: Optional[str] = Field(None, max_length=50)
    fact_supported: Optional[str] = Field(None, min_length=1)
    confidence: Optional[str] = Field(None, max_length=50)
    verification_outcome: Optional[str] = Field(None, max_length=50)


class ResearchEvidenceRead(ResearchEvidenceBase):
    id: str
    client_company_id: str
    candidate_id: str
    observation_timestamp: datetime
    is_deleted: bool
    deleted_at: Optional[datetime]
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


T = TypeVar("T")


class PaginatedResearchEvidence(BaseModel, Generic[T]):
    items: list[T]
    total: int
    limit: int
    offset: int
