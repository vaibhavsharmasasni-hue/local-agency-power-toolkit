"""Research monitoring & feedback API routes (Stage 16, Command 018-R30).

Tenant-scoped, authenticated endpoints for research quality monitoring,
human feedback capture, and learning recommendations.

All state-changing operations require reviewer authentication +
CSRF + appropriate permissions. Read-only monitoring endpoints require
tenant scope only (server-resolved).
"""

from typing import Any, Optional, List
from datetime import datetime
from fastapi import APIRouter, Depends, HTTPException, Query, status, Request
from sqlalchemy.orm import Session

from app.api import deps
from app.core.config import settings
from app.services.research.research_monitoring import (
    get_research_monitoring,
    ResearchMonitoring,
    RESEARCH_MONITORING_POLICY_VERSION,
)
from app.services.research.research_feedback import (
    get_research_feedback_service,
    ResearchFeedbackService,
    FEEDBACK_REASONS,
)
from app.schemas.research_monitoring import (
    ResearchMonitoringSummary,
    MetricResult,
    ResearchQualityMetrics,
    QualityMetric,
    ResearchFeedbackSummary,
    FeedbackReasonCount,
    LearningRecommendations,
    LearningRecommendation,
    ResearchHealthAlerts,
    HealthAlert,
    FeedbackQuery,
    MonitoringQuery,
    ResearchFeedbackCreate,
    ResearchFeedbackRead,
    PaginatedResearchFeedback,
)

router = APIRouter()


# ---------------------------------------------------------------------------
# Monitoring summary (read-only, tenant-scoped)
# ---------------------------------------------------------------------------

@router.get(
    "/research/monitoring/summary",
    response_model=ResearchMonitoringSummary,
    summary="Research monitoring summary (Stage 16)",
)
def get_monitoring_summary(
    *,
    db: Session = Depends(deps.get_db),
    current_client_id: str = Depends(deps.get_current_client_id),
    period_start: Optional[datetime] = Query(None),
    period_end: Optional[datetime] = Query(None),
    job_id: Optional[str] = Query(None),
) -> Any:
    """Return aggregated monitoring metrics for the current tenant.

    Read-only. Computed from actual stored research events (jobs,
    candidates, evidence, reviews). No live fetch, no autonomous changes.
    """
    monitor = get_research_monitoring(db, current_client_id)
    query = MonitoringQuery(
        period_start=period_start,
        period_end=period_end,
        job_id=job_id,
    )
    return monitor.get_summary(query)


# ---------------------------------------------------------------------------
# Quality metrics (read-only, tenant-scoped)
# ---------------------------------------------------------------------------

@router.get(
    "/research/monitoring/quality-metrics",
    response_model=ResearchQualityMetrics,
    summary="Research quality metrics (Stage 16)",
)
def get_quality_metrics(
    *,
    db: Session = Depends(deps.get_db),
    current_client_id: str = Depends(deps.get_current_client_id),
    period_start: Optional[datetime] = Query(None),
    period_end: Optional[datetime] = Query(None),
) -> Any:
    """Return transparent quality metrics with documented denominators.

    Zero denominators return NOT_AVAILABLE rather than fabricated
    percentages.
    """
    monitor = get_research_monitoring(db, current_client_id)
    query = MonitoringQuery(
        period_start=period_start,
        period_end=period_end,
    )
    return monitor.get_quality_metrics(query)


# ---------------------------------------------------------------------------
# Feedback summary (read-only, tenant-scoped)
# ---------------------------------------------------------------------------

@router.get(
    "/research/feedback/summary",
    response_model=ResearchFeedbackSummary,
    summary="Human feedback summary (Stage 16)",
)
def get_feedback_summary(
    *,
    db: Session = Depends(deps.get_db),
    current_client_id: str = Depends(deps.get_current_client_id),
    period_start: Optional[datetime] = Query(None),
    period_end: Optional[datetime] = Query(None),
) -> Any:
    """Return summary of human feedback for the current tenant."""
    monitor = get_research_monitoring(db, current_client_id)
    query = MonitoringQuery(
        period_start=period_start,
        period_end=period_end,
    )
    return monitor.get_feedback_summary(query)


# ---------------------------------------------------------------------------
# Learning recommendations (read-only, tenant-scoped)
# ---------------------------------------------------------------------------

@router.get(
    "/research/learning/recommendations",
    response_model=LearningRecommendations,
    summary="Learning recommendations (Stage 16)",
)
def get_learning_recommendations(
    *,
    db: Session = Depends(deps.get_db),
    current_client_id: str = Depends(deps.get_current_client_id),
    period_start: Optional[datetime] = Query(None),
    period_end: Optional[datetime] = Query(None),
) -> Any:
    """Return evidence-derived learning recommendations.

    Recommendations are REVIEW_REQUIRED by default — they do NOT
    automatically modify research policies.
    """
    monitor = get_research_monitoring(db, current_client_id)
    query = MonitoringQuery(
        period_start=period_start,
        period_end=period_end,
    )
    return monitor.get_learning_recommendations(query)


# ---------------------------------------------------------------------------
# Health alerts (read-only, tenant-scoped)
# ---------------------------------------------------------------------------

@router.get(
    "/research/monitoring/health-alerts",
    response_model=ResearchHealthAlerts,
    summary="Research health alerts (Stage 16)",
)
def get_health_alerts(
    *,
    db: Session = Depends(deps.get_db),
    current_client_id: str = Depends(deps.get_current_client_id),
    period_start: Optional[datetime] = Query(None),
    period_end: Optional[datetime] = Query(None),
) -> Any:
    """Return local health alerts based on measured conditions."""
    monitor = get_research_monitoring(db, current_client_id)
    query = MonitoringQuery(
        period_start=period_start,
        period_end=period_end,
    )
    return monitor.get_health_alerts(query)


# ---------------------------------------------------------------------------
# Feedback catalog (read-only)
# ---------------------------------------------------------------------------

@router.get(
    "/research/feedback/reasons",
    response_model=dict[str, str],
    summary="Valid feedback reason catalog (Stage 16)",
)
def get_feedback_reasons() -> Any:
    """Return the catalog of valid structured feedback reasons."""
    return dict(FEEDBACK_REASONS)


# ---------------------------------------------------------------------------
# Submit feedback (requires reviewer auth + CSRF)
# ---------------------------------------------------------------------------

@router.post(
    "/research/feedback/",
    response_model=ResearchFeedbackRead,
    status_code=status.HTTP_201_CREATED,
    summary="Submit human research feedback (Stage 16)",
)
def submit_feedback(
    *,
    db: Session = Depends(deps.get_db),
    request: Request,
    obj_in: ResearchFeedbackCreate,
    current_client_id: str = Depends(deps.get_current_client_id),
    reviewer: dict = Depends(deps.require_permission("REVIEW_CANDIDATE")),
    _csrf: None = Depends(deps.require_csrf),
) -> Any:
    """Submit structured human feedback on research quality.

    Requires authenticated reviewer with REVIEW_CANDIDATE permission
    and a valid CSRF token. Server-resolved reviewer identity overrides
    any client-supplied actor. Append-only — historical records are
    never overwritten.
    """
    from app.models.research_candidate import ResearchCandidate
    from app.models.research_job import ResearchJob

    # Verify candidate exists in tenant
    candidate = (
        db.query(ResearchCandidate)
        .filter(
            ResearchCandidate.id == obj_in.candidate_id,
            ResearchCandidate.client_company_id == current_client_id,
        )
        .first()
    )
    if not candidate:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Research candidate not found",
        )

    # Verify job exists in tenant
    job = (
        db.query(ResearchJob)
        .filter(
            ResearchJob.id == obj_in.research_job_id,
            ResearchJob.client_company_id == current_client_id,
        )
        .first()
    )
    if not job:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Research job not found",
        )

    service = get_research_feedback_service(db, current_client_id)
    fb = service.submit_feedback(
        candidate_id=obj_in.candidate_id,
        research_job_id=obj_in.research_job_id,
        reviewer_id=reviewer["reviewer_id"],
        reviewer_actor=reviewer["username"],
        feedback_reason=obj_in.feedback_reason,
        review_decision=obj_in.review_decision,
        policy_version=obj_in.policy_version or RESEARCH_MONITORING_POLICY_VERSION,
        evidence_references=obj_in.evidence_references,
        feedback_reason_other=obj_in.feedback_reason_other,
        job_context={
            "job_id": str(job.id),
            "job_status": job.research_status,
            "candidate_id": str(candidate.id),
            "candidate_name": candidate.company_name,
        },
    )
    return fb


# ---------------------------------------------------------------------------
# List feedback (requires reviewer auth)
# ---------------------------------------------------------------------------

@router.get(
    "/research/feedback/",
    response_model=PaginatedResearchFeedback,
    summary="List human feedback records (Stage 16)",
)
def list_feedback(
    *,
    db: Session = Depends(deps.get_db),
    request: Request,
    current_client_id: str = Depends(deps.get_current_client_id),
    reviewer: dict = Depends(deps.require_permission("REVIEW_CANDIDATE")),
    candidate_id: Optional[str] = Query(None),
    research_job_id: Optional[str] = Query(None),
    feedback_reason: Optional[str] = Query(None),
    limit: int = Query(50, ge=1, le=100),
    offset: int = Query(0, ge=0),
) -> Any:
    """List feedback records for the current tenant.

    Requires reviewer authentication. Tenant-scoped.
    """
    service = get_research_feedback_service(db, current_client_id)

    if candidate_id:
        items = service.get_feedback_by_candidate(
            candidate_id=candidate_id, limit=limit, offset=offset
        )
        total = service.count_all()
    elif research_job_id:
        items = service.get_feedback_by_job(
            research_job_id=research_job_id, limit=limit, offset=offset
        )
        total = service.count_by_job_and_reason(
            research_job_id=research_job_id,
            feedback_reason=feedback_reason,
        )
    else:
        items = service.list_recent(limit=limit, offset=offset)
        total = service.count_all()

    return PaginatedResearchFeedback(
        items=items,
        total=total,
        limit=limit,
        offset=offset,
    )


# ---------------------------------------------------------------------------
# Policy version (read-only)
# ---------------------------------------------------------------------------

@router.get(
    "/research/monitoring/policy-version",
    response_model=dict[str, str],
    summary="Research monitoring policy version (Stage 16)",
)
def get_policy_version() -> Any:
    """Return the current research monitoring policy version."""
    return {"policy_version": RESEARCH_MONITORING_POLICY_VERSION}
