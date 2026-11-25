"""Research job API routes.

Tenant-scoped endpoints for creating and listing research jobs.
All routes use server-resolved tenant context — X-Client-Id is
never read or trusted.
"""

from typing import Any, Optional
from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.api import deps
from app.crud import research_job
from app.models.research_job import ResearchJob
from app.schemas.research_job import (
    ResearchJobCreate,
    ResearchJobRead,
    ResearchJobUpdate,
)

from app.services.research.opportunity_prioritization import DEFAULT_CANDIDATE_LIMIT

router = APIRouter()


@router.post(
    "/",
    response_model=ResearchJobRead,
    status_code=status.HTTP_201_CREATED,
    summary="Create a research job",
)
def create_research_job(
    *,
    db: Session = Depends(deps.get_db),
    obj_in: ResearchJobCreate,
    current_client_id: str = Depends(deps.get_current_client_id),
) -> Any:
    """Create a new research job.

    The job is owned by the server-resolved tenant. No arbitrary
    request header can grant access to another tenant's jobs.

    If ``business_profile_id`` / ``icp_id`` are provided, ownership is
    validated and an IMMUTABLE snapshot of the ICP is captured so later
    edits to the live ICP never rewrite historical research jobs.
    """
    from app.crud import business_profile, ideal_customer_profile

    snapshot = None
    business_profile_id = obj_in.business_profile_id
    icp_id = obj_in.icp_id

    if icp_id:
        icp = ideal_customer_profile.get(db, id=icp_id, client_company_id=current_client_id)
        if icp is None:
            raise HTTPException(status_code=400, detail="ICP not found for tenant")
        if business_profile_id and icp.business_profile_id != business_profile_id:
            raise HTTPException(status_code=400, detail="ICP does not belong to the given business profile")
        business_profile_id = icp.business_profile_id
        snapshot = {
            "icp_id": icp.id,
            "icp_name": icp.name,
            "icp_version": icp.version,
            "business_profile_id": icp.business_profile_id,
            "target_industries": icp.target_industries,
            "target_geography": icp.target_geography,
            "size_bands": icp.size_bands,
            "business_activities": icp.business_activities,
            "legal_status": icp.legal_status,
            "company_types": icp.company_types,
            "buyer_roles": icp.buyer_roles,
            "positive_fit": icp.positive_fit,
            "negative_fit": icp.negative_fit,
            "required_criteria": getattr(icp, "required_criteria", []) or [],
            "min_evidence": icp.min_evidence,
        }
    elif business_profile_id:
        bp = business_profile.get(db, id=business_profile_id, client_company_id=current_client_id)
        if bp is None:
            raise HTTPException(status_code=400, detail="Business profile not found for tenant")

    data = obj_in.model_dump(exclude={"business_profile_id", "icp_id"})

    # Capture an IMMUTABLE service context snapshot from Business DNA so
    # historical jobs remain reproducible even if Business DNA changes later.
    service_snapshot = None
    if business_profile_id:
        bp = business_profile.get(db, id=business_profile_id, client_company_id=current_client_id)
        if bp is not None:
            service_snapshot = {
                "schema_version": 1,
                "business_profile_id": bp.id,
                "business_name": bp.business_name,
                "product_categories": list(bp.product_categories or []),
                "offerings": list(bp.offerings or []),
                "exclusions": list(bp.exclusions or []),
                "captured_at": datetime.now(timezone.utc).isoformat(),
            }

    job = research_job.create(
        db,
        obj_in=ResearchJobCreate(**data),
        client_company_id=current_client_id,
        extra={
            "business_profile_id": business_profile_id,
            "icp_id": icp_id,
            "icp_snapshot": snapshot,
            "service_snapshot": service_snapshot,
        },
    )
    db.commit()
    db.refresh(job)
    return job


@router.get(
    "/",
    response_model=list[ResearchJobRead],
    summary="List research jobs for the current tenant",
)
def list_research_jobs(
    *,
    db: Session = Depends(deps.get_db),
    current_client_id: str = Depends(deps.get_current_client_id),
    limit: int = Query(50, ge=1, le=100),
    offset: int = Query(0, ge=0),
) -> Any:
    """List research jobs for the current tenant only."""
    return research_job.get_multi(
        db,
        client_company_id=current_client_id,
        limit=limit,
        offset=offset,
    )


@router.post(
    "/{job_id}/run",
    summary="Run a research job offline using bundled fixtures",
)
def run_research_job(
    *,
    db: Session = Depends(deps.get_db),
    job_id: str,
    fixture_set: str = "default",
    current_client_id: str = Depends(deps.get_current_client_id),
    _authorized: str = Depends(deps.require_research_execution),
) -> Any:
    """Execute a research job using ONLY bundled synthetic fixtures.

    SECURITY (Command 018-R7):
    - Fixture execution is an OFFLINE, synthetic-data path that performs no
      network access. It requires the server-configured fixture mode to be
      enabled (research_fixture_mode_enabled) AND a trusted execution
      authorization resolved server-side by ``require_research_execution``.
    - ``fixture_set`` must be in the configured allowlist; arbitrary paths /
      URLs are rejected.
    - Bounded by research_max_candidates_per_job.
    - Tenant ownership is always enforced.
    """
    from app.services.research.fixture_adapter import get_fixture_set
    from app.services.research.orchestrator import ResearchOrchestrator
    from app.core.config import settings

    if fixture_set not in settings.fixture_allowlist:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Fixture set '{fixture_set}' is not allowlisted",
        )

    job = research_job.get(
        db,
        id=job_id,
        client_company_id=current_client_id,
    )
    if not job:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Research job not found",
        )

    if job.research_status == "completed":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Job already completed; cannot re-run",
        )

    # Allow re-run for pending, failed, or interrupted intermediate states
    # (discovery..review_ready). An interrupted job must not stay stuck
    # forever; re-running restarts from a clean pending state.
    resumable = {
        "pending",
        "failed",
        "discovery",
        "validation",
        "extraction",
        "verification",
        "deduplication",
        "qualification",
        "review_ready",
    }
    if job.research_status not in resumable:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                "Job is not in a runnable state; "
                f"current status is '{job.research_status}'"
            ),
        )

    # Reset an interrupted/intermediate job back to pending for a clean restart.
    if job.research_status != "pending":
        from app.schemas.research_job import ResearchJobUpdate

        research_job.update(
            db,
            id=job_id,
            client_company_id=current_client_id,
            obj_in=ResearchJobUpdate(research_status="pending"),
        )
        job = research_job.get(db, id=job_id, client_company_id=current_client_id)

    # Bound candidate count to configured maximum.
    effective_max = min(
        job.max_candidates, settings.research_max_candidates_per_job
    )

    orchestrator = ResearchOrchestrator(db, current_client_id)
    summary = orchestrator.run_offline(
        job, fixture_set=fixture_set, max_candidates=effective_max
    )
    return summary


@router.post(
    "/{job_id}/discover",
    summary="Run job-bound multi-source discovery (Stage 04)",
)
def run_job_discovery(
    *,
    db: Session = Depends(deps.get_db),
    job_id: str,
    source_ids: list[str] | None = None,
    current_client_id: str = Depends(deps.get_current_client_id),
    _authorized: str = Depends(deps.require_research_execution),
) -> Any:
    """Execute multi-source discovery INSIDE an authorized research job.

    SECURITY: requires trusted execution authorization (fail-closed). Only
    offline synthetic fixtures are allowed; live external access is denied.
    Persists candidates + evidence, deduplicates, and assesses against the
    job's immutable ICP snapshot.
    """
    from app.services.research.discovery import is_source_available
    from app.services.research.orchestrator import ResearchOrchestrator
    from app.core.config import settings

    job = research_job.get(db, id=job_id, client_company_id=current_client_id)
    if not job:
        raise HTTPException(status_code=404, detail="Research job not found")
    if job.research_status == "completed":
        raise HTTPException(status_code=400, detail="Job already completed")

    selected = source_ids or ["synthetic-alpha", "synthetic-beta"]
    for sid in selected:
        if not is_source_available(sid):
            raise HTTPException(
                status_code=400, detail=f"Unknown or unavailable source: {sid}"
            )

    resumable = {"pending", "failed", "discovery", "validation", "extraction",
                 "verification", "deduplication", "qualification", "review_ready"}
    if job.research_status not in resumable:
        raise HTTPException(status_code=400, detail="Job not in a runnable state")

    effective_max = min(job.max_candidates, settings.research_max_candidates_per_job)
    orchestrator = ResearchOrchestrator(db, current_client_id)
    return orchestrator.run_multi_source(
        job, source_ids=selected, max_records=effective_max
    )


@router.get(
    "/market-opportunities",
    summary="Observed market opportunity segments (Stage 03)",
)
def market_opportunities(
    *,
    db: Session = Depends(deps.get_db),
    industry: Optional[str] = Query(None),
    geography: Optional[str] = Query(None),
    current_client_id: str = Depends(deps.get_current_client_id),
) -> Any:
    """Return evidence-grounded segment intelligence from stored candidates.

    Uses ONLY persisted research candidates for the tenant. Produces an
    observed sample, cautious hypotheses, and explicit limitations — never a
    verified market-size estimate or buying-intent claim.
    """
    from app.services.research.market_mapping import compute_segments, compare_segments

    segments = compute_segments(
        db,
        client_company_id=current_client_id,
        industry=industry,
        geography=geography,
    )
    comparison = compare_segments(segments)
    return {"segments": segments, "comparison": comparison}


@router.get(
    "/market-opportunities/candidates",
    summary="Candidate drilldown for a segment (Stage 03)",
)
def market_segment_candidates(
    *,
    db: Session = Depends(deps.get_db),
    industry: str = Query(...),
    geography: str = Query(...),
    job_id: Optional[str] = Query(None),
    current_client_id: str = Depends(deps.get_current_client_id),
) -> Any:
    """Return the actual persisted candidates in a segment (tenant-scoped).

    Reconciles with the segment unique count: duplicates are excluded from
    the returned set. ``job_id`` narrows to a single research cohort.
    """
    from app.models.research_candidate import ResearchCandidate

    q = db.query(ResearchCandidate).filter(
        ResearchCandidate.client_company_id == current_client_id,
        getattr(ResearchCandidate, "is_deleted") == False,  # noqa: E712
    )
    if job_id:
        q = q.filter(ResearchCandidate.research_job_id == job_id)
    rows = q.all()

    def _norm(v):
        return (v or "").strip().lower()

    ind = _norm(industry)
    geo = _norm(geography)
    matched = [
        r for r in rows
        if (not r.is_duplicate)
        and (_norm(r.industry) or "unknown") == ind
        and ((_norm(r.region) or _norm(r.city) or "unknown") == geo)
    ]
    return [
        {
            "id": r.id,
            "company_name": r.company_name,
            "industry": r.industry,
            "region": r.region,
            "city": r.city,
            "research_status": r.research_status,
            "icp_assessment": r.icp_assessment,
            "source_url": r.source_url,
            "observation_timestamp": r.created_at.isoformat() if r.created_at else None,
        }
        for r in matched
    ]


@router.get(
    "/discovery/sources",
    summary="List research sources and their approval state (Stage 04)",
)
def discovery_sources(
    *,
    current_client_id: str = Depends(deps.get_current_client_id),
) -> Any:
    """Return the source registry with approval/authorization state.

    Default-deny: no source is approved for LIVE access. Only offline
    synthetic fixtures are available.
    """
    from app.services.research.discovery import list_sources

    return {"sources": list_sources(), "live_fetch_enabled": False}


@router.post(
    "/discovery/execute",
    summary="Run bounded offline multi-source discovery (Stage 04)",
)
def discovery_run(
    *,
    db: Session = Depends(deps.get_db),
    source_ids: list[str] | None = None,
    max_records: int = Query(100, ge=1, le=500),
    current_client_id: str = Depends(deps.get_current_client_id),
) -> Any:
    """Run OFFLINE multi-source discovery over synthetic fixtures.

    No network. Only registry-known offline sources are allowed. Returns
    normalized records with duplicate classification and provenance.
    """
    from app.services.research.discovery import discover_from_sources, is_source_available

    selected = source_ids or ["synthetic-alpha", "synthetic-beta"]
    for sid in selected:
        if not is_source_available(sid):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Unknown or unavailable source: {sid}",
            )

    return discover_from_sources(selected, max_records=max_records)


@router.get(
    "/{job_id}/signals",
    summary="Batch buying-signal watchtower for a job (Stage 07)",
)
def job_signals(
    *,
    db: Session = Depends(deps.get_db),
    job_id: str,
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    current_client_id: str = Depends(deps.get_current_client_id),
) -> Any:
    """Return event-level signals for ALL candidates in a job (bounded, paginated).

    Avoids N+1 per-candidate HTTP requests from the Watchtower UI. Tenant-scoped.
    Reuses the existing signal engine — no duplicated event-generation logic.

    Pagination unit: candidates. limit/offset are applied AFTER filtering to the
    selected job, so each page returns a stable slice of that job's candidates.
    event_count is the number of events on the current page only — not a job total.
    """
    from app.crud import research_candidate, research_evidence
    from app.models.research_candidate import ResearchCandidate
    from app.services.research.signal_watchtower import assess_signals

    job = research_job.get(db, id=job_id, client_company_id=current_client_id)
    if not job:
        raise HTTPException(status_code=404, detail="Research job not found")

    # Filter by job FIRST, then paginate (correct order).
    job_candidates = research_candidate.get_by_job(
        db, client_company_id=current_client_id, research_job_id=job_id, limit=limit, offset=offset
    )
    total_candidates = (
        db.query(ResearchCandidate)
        .filter(
            ResearchCandidate.client_company_id == current_client_id,
            ResearchCandidate.research_job_id == job_id,
            ResearchCandidate.is_deleted == False,  # noqa: E712
        )
        .count()
    )

    events_out = []
    for c in job_candidates:
        evidence = research_evidence.get_by_candidate(db, client_company_id=current_client_id, candidate_id=c.id)
        assessment = assess_signals(c, evidence)
        for ev in assessment.get("events", []):
            ev_out = dict(ev)
            ev_out["company_name"] = c.company_name
            events_out.append(ev_out)

    return {
        "job_id": job_id,
        "candidate_count": len(job_candidates),
        "total_candidates": total_candidates,
        "event_count": len(events_out),
        "limit": limit,
        "offset": offset,
        "events": events_out,
        "note": "Signals are derived from stored evidence only. An observed event is NOT proof of purchase intent. Synthetic fixtures are NOT real market data.",
    }


@router.get(
    "/{job_id}/entity-graph",
    summary="Entity graph and deduplication for a job (Stage 12)",
)
def job_entity_graph(
    *,
    db: Session = Depends(deps.get_db),
    job_id: str,
    current_client_id: str = Depends(deps.get_current_client_id),
) -> Any:
    """Return an evidence-grounded entity graph for a job's candidates (Stage 12).

    Tenant-scoped. Pure derivation from stored candidates + evidence. No
    fabricated ownership/subsidiary relationships. No CRM mutations.

    Candidate filtering (tenant + job) occurs BEFORE the 200-candidate cap.
    Response includes completeness metadata so the graph is never presented
    as complete when truncated.
    """
    from app.crud import research_candidate, research_evidence
    from app.services.research.entity_graph import build_entity_graph

    job = research_job.get(db, id=job_id, client_company_id=current_client_id)
    if not job:
        raise HTTPException(status_code=404, detail="Research job not found")

    CANDIDATE_LIMIT = 200

    # Total candidates for this job (tenant-scoped, no limit) for metadata.
    total_candidates = db.query(research_candidate.model).filter(
        research_candidate.model.client_company_id == current_client_id,
        research_candidate.model.research_job_id == job_id,
        research_candidate.model.is_deleted == False,  # noqa: E712
    ).count()

    # Deterministic ordering by company_name, then limit after job filtering.
    job_candidates = (
        db.query(research_candidate.model)
        .filter(
            research_candidate.model.client_company_id == current_client_id,
            research_candidate.model.research_job_id == job_id,
            research_candidate.model.is_deleted == False,  # noqa: E712
        )
        .order_by(research_candidate.model.company_name.asc())
        .limit(CANDIDATE_LIMIT)
        .offset(0)
        .all()
    )

    processed_candidates = len(job_candidates)
    omitted_candidates = max(0, total_candidates - processed_candidates)
    is_truncated = omitted_candidates > 0

    evidence_by_candidate: dict[str, list] = {}
    for c in job_candidates:
        evidence_by_candidate[str(c.id)] = research_evidence.get_by_candidate(
            db, client_company_id=current_client_id, candidate_id=c.id
        )

    graph = build_entity_graph(job_candidates, evidence_by_candidate)

    # Attach completeness metadata.
    graph["total_candidates"] = total_candidates
    graph["processed_candidates"] = processed_candidates
    graph["omitted_candidates"] = omitted_candidates
    graph["is_truncated"] = is_truncated
    graph["candidate_limit"] = CANDIDATE_LIMIT

    return graph


@router.get(
    "/{job_id}/opportunity-priorities",
    summary="Job-wide opportunity priorities (Stage 13)",
)
def job_opportunity_priorities(
    *,
    db: Session = Depends(deps.get_db),
    job_id: str,
    limit: int = Query(DEFAULT_CANDIDATE_LIMIT, ge=1, le=DEFAULT_CANDIDATE_LIMIT),
    offset: int = Query(0, ge=0),
    current_client_id: str = Depends(deps.get_current_client_id),
) -> Any:
    """Return explainable research priorities for all candidates in a job.

    Tenant-scoped, read-only, bounded cohort. Filter by tenant + job BEFORE
    limits. Deterministic ordering within tiers. Restricted and excluded
    records are visible in separate outcomes, not ranked as actionable.
    """
    from app.services.research.opportunity_prioritization import prioritize_job

    job = research_job.get(db, id=job_id, client_company_id=current_client_id)
    if not job:
        raise HTTPException(status_code=404, detail="Research job not found")

    effective_limit = min(limit, DEFAULT_CANDIDATE_LIMIT)
    return prioritize_job(
        db,
        job_id=job_id,
        client_company_id=current_client_id,
        limit=effective_limit,
        offset=offset,
    )


@router.get(
    "/{job_id}",
    response_model=ResearchJobRead,
    summary="View a research job",
)
def read_research_job(
    *,
    db: Session = Depends(deps.get_db),
    job_id: str,
    current_client_id: str = Depends(deps.get_current_client_id),
) -> Any:
    """View a research job — tenant-scoped."""
    job = research_job.get(
        db,
        id=job_id,
        client_company_id=current_client_id,
    )
    if not job:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Research job not found",
        )
    return job


@router.put(
    "/{job_id}",
    response_model=ResearchJobRead,
    summary="Update a research job",
)
def update_research_job(
    *,
    db: Session = Depends(deps.get_db),
    job_id: str,
    obj_in: ResearchJobUpdate,
    current_client_id: str = Depends(deps.get_current_client_id),
) -> Any:
    """Update a research job — tenant-scoped."""
    job = research_job.get(
        db,
        id=job_id,
        client_company_id=current_client_id,
    )
    if not job:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Research job not found",
        )
    return research_job.update(
        db,
        id=job_id,
        client_company_id=current_client_id,
        obj_in=obj_in,
    )
