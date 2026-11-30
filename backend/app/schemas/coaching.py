"""Pydantic schemas for P-07: AI Sales Expert Coaching Engine."""

from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field

# =============================================================================
# Call Analysis Schemas
# =============================================================================

class CallAnalysisCreate(BaseModel):
    """Create a new call analysis (async job trigger)."""
    call_record_id: str = Field(..., max_length=36)
    force_reanalyze: bool = False


class CallAnalysisRead(BaseModel):
    """Read schema for call analysis."""
    id: str
    call_record_id: str
    tenant_id: str
    overall_score: float
    categories: dict[str, float]
    strengths: list[str]
    improvements: list[str]
    key_moments: list[dict[str, Any]]
    transcript_analysis: dict[str, Any]
    generated_at: datetime

    class Config:
        from_attributes = True


class CallAnalysisListResponse(BaseModel):
    """Paginated list of call analyses."""
    items: list[CallAnalysisRead]
    total: int
    limit: int
    offset: int


# =============================================================================
# Coaching Recommendation Schemas
# =============================================================================

class CoachingRecommendationRead(BaseModel):
    """Read schema for coaching recommendation."""
    id: str
    tenant_id: str
    call_analysis_id: str
    category: str
    priority: str
    title: str
    description: str
    example_good: str | None
    example_bad: str | None
    status: str
    created_at: datetime

    class Config:
        from_attributes = True


class CoachingRecommendationUpdate(BaseModel):
    """Update schema for coaching recommendation."""
    status: str = Field(..., pattern="^(PENDING|ACKNOWLEDGED|COMPLETED|DISMISSED)$")


class CoachingRecommendationListResponse(BaseModel):
    """Paginated list of coaching recommendations."""
    items: list[CoachingRecommendationRead]
    total: int
    limit: int
    offset: int


# =============================================================================
# Coaching Session Schemas
# =============================================================================

class CoachingSessionCreate(BaseModel):
    """Create a new coaching session."""
    recommendation_ids: list[str] = Field(default_factory=list)
    notes: str | None = None


class CoachingSessionUpdate(BaseModel):
    """Update schema for coaching session."""
    recommendation_ids: list[str] | None = None
    notes: str | None = None
    completed_at: datetime | None = None


class CoachingSessionRead(BaseModel):
    """Read schema for coaching session."""
    id: str
    tenant_id: str
    reviewer_id: str
    recommendations: list[str]
    notes: str | None
    completed_at: datetime | None
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class CoachingSessionListResponse(BaseModel):
    """Paginated list of coaching sessions."""
    items: list[CoachingSessionRead]
    total: int
    limit: int
    offset: int


# =============================================================================
# Analysis Job Response
# =============================================================================

class AnalyzeCallResponse(BaseModel):
    """Response when triggering call analysis."""
    analysis_id: str
    status: str  # QUEUED, PROCESSING, COMPLETED, FAILED
    message: str