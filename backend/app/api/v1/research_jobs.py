"""Research job API routes.

Tenant-scoped endpoints for creating and listing research jobs.
All routes use server-resolved tenant context — X-Client-Id is
never read or trusted.
"""

from typing import Any, Optional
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
    """
    job = research_job.create(
        db,
        obj_in=obj_in,
        client_company_id=current_client_id,
    )
    db.commit()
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
