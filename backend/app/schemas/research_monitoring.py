"""Pydantic schemas for research monitoring and feedback (Stage 16, Command 018-R30)."""

import json
from datetime import datetime
from typing import Optional, List, Generic, TypeVar
from pydantic import BaseModel, Field, field_validator


# ---------------------------------------------------------------------------
# Feedback schemas
# ---------------------------------------------------------------------------

class ResearchFeedbackBase(BaseModel):
    candidate_id: str = Field(..., max_length=36)
    research_job_id: str = Field(..., max_length=36)
    feedback_reason: str = Field(..., max_length=100)
    feedback_reason_other: Optional[str] = Field(None, max_length=255)
    evidence_references: Optional[List[str]] = Field(None)
    review_decision: str = Field(..., max_length=50)
    policy_version: Optional[str] = Field("1.0", max_length=50)
    job_context: Optional[dict] = Field(None)


class ResearchFeedbackCreate(ResearchFeedbackBase):
    pass


class ResearchFeedbackRead(ResearchFeedbackBase):
    id: str
    client_company_id: str
    reviewer_id: str
    reviewer_actor: str
    created_at: datetime

    class Config:
        from_attributes = True

    @field_validator("job_context", mode="before")
    @classmethod
    def _parse_job_context(cls, v):
        if isinstance(v, str):
            try:
                return json.loads(v)
            except Exception:
                return None
        return v

    @field_validator("evidence_references", mode="before")
    @classmethod
    def _parse_evidence_references(cls, v):
        if isinstance(v, str):
            try:
                parsed = json.loads(v)
                if isinstance(parsed, list):
                    return parsed
            except Exception:
                pass
        return v


class PaginatedResearchFeedback(BaseModel):
    items: List[ResearchFeedbackRead]
    total: int
    limit: int
    offset: int


# ---------------------------------------------------------------------------
# Monitoring summary schemas
# ---------------------------------------------------------------------------

class MetricResult(BaseModel):
    """A single measured metric with full denominator transparency."""

    metric_name: str
    metric_value: float
    numerator: int
    denominator: int
    sample_size: int
    period_start: datetime
    period_end: datetime
    limitations: Optional[str] = None


class ResearchMonitoringSummary(BaseModel):
    """Aggregated monitoring view for the current tenant."""

    tenant_id: str
    period_start: datetime
    period_end: datetime
    jobs_created: int
    jobs_completed: int
    jobs_failed: int
    source_observations: int
    unique_candidates: int
    duplicate_observations: int
    identity_conflicts: int
    missing_evidence: int
    stale_evidence: int
    source_restrictions: int
    qualification_dispositions: dict[str, int]
    priority_distributions: dict[str, int]
    brief_generation_outcomes: dict[str, int]
    human_review_decisions: dict[str, int]
    authorized_handoff_outcomes: dict[str, int]
    metrics: List[MetricResult]
    generated_at: datetime


# ---------------------------------------------------------------------------
# Quality metrics schemas
# ---------------------------------------------------------------------------

class QualityMetric(BaseModel):
    """A quality metric with documented denominator."""

    name: str
    value: Optional[float] = None  # None = NOT_AVAILABLE
    numerator: int
    denominator: int
    sample_size: int
    period_start: datetime
    period_end: datetime
    limitations: Optional[str] = None


class ResearchQualityMetrics(BaseModel):
    """Transparent quality metrics for the current tenant."""

    tenant_id: str
    period_start: datetime
    period_end: datetime
    evidence_coverage_rate: QualityMetric
    missing_information_rate: QualityMetric
    identity_conflict_rate: QualityMetric
    duplicate_observation_rate: QualityMetric
    research_job_failure_rate: QualityMetric
    human_review_rejection_rate: QualityMetric
    further_research_requirement_rate: QualityMetric
    authorized_handoff_failure_rate: QualityMetric


# ---------------------------------------------------------------------------
# Feedback summary schemas
# ---------------------------------------------------------------------------

class FeedbackReasonCount(BaseModel):
    reason: str
    count: int


class ResearchFeedbackSummary(BaseModel):
    """Summary of human feedback for the current tenant."""

    tenant_id: str
    period_start: datetime
    period_end: datetime
    total_feedback: int
    feedback_by_reason: List[FeedbackReasonCount]
    feedback_by_decision: dict[str, int]
    recent_feedback: List[ResearchFeedbackRead]
    generated_at: datetime


# ---------------------------------------------------------------------------
# Learning recommendation schemas
# ---------------------------------------------------------------------------

class LearningRecommendation(BaseModel):
    """A learning recommendation derived from feedback evidence."""

    recommendation_id: str
    problem_category: str
    supporting_feedback_records: List[str]  # feedback IDs
    relevant_evidence_ids: List[str]
    sample_size: int
    affected_research_scope: str
    current_policy_version: str
    proposed_improvement: str
    expected_validation_method: str
    limitations_and_uncertainty: str
    status: str = "REVIEW_REQUIRED"  # REVIEW_REQUIRED | APPROVED | REJECTED
    generated_at: datetime


class LearningRecommendations(BaseModel):
    """List of learning recommendations for the current tenant."""

    tenant_id: str
    period_start: datetime
    period_end: datetime
    recommendations: List[LearningRecommendation]
    generated_at: datetime


# ---------------------------------------------------------------------------
# Health alert schemas
# ---------------------------------------------------------------------------

class HealthAlert(BaseModel):
    """A local health alert based on measured conditions."""

    alert_id: str
    alert_type: str  # failed_job | incomplete_job | missing_evidence | stale_source | identity_conflict | rejection_pattern | handoff_failure | unreviewed_item
    severity: str  # info | warning | critical
    description: str
    affected_resources: List[str]
    detected_at: datetime
    requires_action: bool


class ResearchHealthAlerts(BaseModel):
    """Local health alerts for the current tenant."""

    tenant_id: str
    period_start: datetime
    period_end: datetime
    alerts: List[HealthAlert]
    generated_at: datetime


# ---------------------------------------------------------------------------
# Request schemas
# ---------------------------------------------------------------------------

class FeedbackQuery(BaseModel):
    limit: int = Field(50, ge=1, le=100)
    offset: int = Field(0, ge=0)
    candidate_id: Optional[str] = None
    research_job_id: Optional[str] = None
    feedback_reason: Optional[str] = None


class MonitoringQuery(BaseModel):
    period_start: Optional[datetime] = None
    period_end: Optional[datetime] = None
    job_id: Optional[str] = None
