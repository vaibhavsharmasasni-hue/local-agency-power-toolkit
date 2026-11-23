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
    current_client_id: str = Depends(deps.get_current_client_id),
) -> Any:
    """Execute a research job using ONLY bundled synthetic fixtures.

    This is an OFFLINE execution path: it performs no network access and
    uses clearly-marked synthetic (example.com) fixtures. It drives the
    job through every pipeline stage and persists each status transition.
    Results are synthetic and must not be treated as real company research.
    """
    from app.services.research.orchestrator import ResearchOrchestrator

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

    if job.research_status not in ("pending", "failed"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                "Job must be in pending or failed state to run; "
                f"current status is '{job.research_status}'"
            ),
        )

    orchestrator = ResearchOrchestrator(db, current_client_id)
    summary = orchestrator.run_offline(job)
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
