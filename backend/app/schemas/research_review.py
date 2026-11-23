"""Pydantic schemas for research reviews."""

from datetime import datetime
from typing import Optional, Generic, TypeVar
from pydantic import BaseModel, Field


class ResearchReviewBase(BaseModel):
    # reviewer_actor is supplied by the server from the authenticated session;
    # it is optional on input and must never be trusted from the client.
    reviewer_actor: Optional[str] = Field(None, max_length=255)
    decision: str = Field(..., min_length=1, max_length=50)
    reason: Optional[str] = None
    crm_import_reference: Optional[str] = Field(None, max_length=36)


class ResearchReviewCreate(ResearchReviewBase):
    pass


class ResearchReviewUpdate(BaseModel):
    decision: Optional[str] = Field(None, min_length=1, max_length=50)
    reason: Optional[str] = None
    crm_import_reference: Optional[str] = Field(None, max_length=36)


class ResearchReviewRead(BaseModel):
    id: str
    client_company_id: str
    candidate_id: str
    reviewer_actor: str
    decision: str
    reason: Optional[str] = None
    crm_import_reference: Optional[str] = None
    created_at: datetime

    class Config:
        from_attributes = True


T = TypeVar("T")


class PaginatedResearchReviews(BaseModel, Generic[T]):
    items: list[T]
    total: int
    limit: int
    offset: int
