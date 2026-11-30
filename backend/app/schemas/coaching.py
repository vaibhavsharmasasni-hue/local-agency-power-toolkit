"""Pydantic schemas for P-07: AI Sales Expert Coaching Engine."""

from datetime import datetime
from typing import Optional, List, Dict, Any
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
    categories: Dict[str, float]
    strengths: List[str]
    improvements: List[str]
    key_moments: List[Dict[str, Any]]
    transcript_analysis: Dict[str, Any]
    generated_at: datetime

    class Config:
        from_attributes = True


class CallAnalysisListResponse(BaseModel):
    """Paginated list of call analyses."""
    items: List[CallAnalysisRead]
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
    example_good: Optional[str]
    example_bad: Optional[str]
    status: str
    created_at: datetime

    class Config:
        from_attributes = True


class CoachingRecommendationUpdate(BaseModel):
    """Update schema for coaching recommendation."""
    status: str = Field(..., pattern="^(PENDING|ACKNOWLEDGED|COMPLETED|DISMISSED)$")


class CoachingRecommendationListResponse(BaseModel):
    """Paginated list of coaching recommendations."""
    items: List[CoachingRecommendationRead]
    total: int
    limit: int
    offset: int


# =============================================================================
# Coaching Session Schemas
# =============================================================================

class CoachingSessionCreate(BaseModel):
    """Create a new coaching session."""
    recommendation_ids: List[str] = Field(default_factory=list)
    notes: Optional[str] = None


class CoachingSessionUpdate(BaseModel):
    """Update schema for coaching session."""
    recommendation_ids: Optional[List[str]] = None
    notes: Optional[str] = None
    completed_at: Optional[datetime] = None


class CoachingSessionRead(BaseModel):
    """Read schema for coaching session."""
    id: str
    tenant_id: str
    reviewer_id: str
    recommendations: List[str]
    notes: Optional[str]
    completed_at: Optional[datetime]
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class CoachingSessionListResponse(BaseModel):
    """Paginated list of coaching sessions."""
    items: List[CoachingSessionRead]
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