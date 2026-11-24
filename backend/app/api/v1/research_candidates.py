"""Research candidate API routes.

Tenant-scoped endpoints for listing and viewing research candidates.
All routes use server-resolved tenant context.
"""

from typing import Any, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.api import deps
from app.crud import research_candidate
from app.models.research_candidate import ResearchCandidate
from app.schemas.research_candidate import (
    ResearchCandidateRead,
    ResearchCandidateUpdate,
)

router = APIRouter()


@router.get(
    "/",
    response_model=list[ResearchCandidateRead],
    summary="List research candidates for the current tenant",
)
def list_research_candidates(
    *,
    db: Session = Depends(deps.get_db),
    current_client_id: str = Depends(deps.get_current_client_id),
    research_job_id: Optional[str] = Query(None, max_length=36),
    limit: int = Query(50, ge=1, le=100),
    offset: int = Query(0, ge=0),
) -> Any:
    """List research candidates for the current tenant.

    Optionally filter by research_job_id. All results are
    tenant-scoped.
    """
    from app.crud.research_candidate import research_candidate as rc

    if research_job_id:
        return rc.get_by_job(
            db,
            client_company_id=current_client_id,
            research_job_id=research_job_id,
            limit=limit,
            offset=offset,
        )
    return rc.get_multi(
        db,
        client_company_id=current_client_id,
        limit=limit,
        offset=offset,
    )


@router.get(
    "/{candidate_id}",
    response_model=ResearchCandidateRead,
    summary="View a research candidate",
)
def read_research_candidate(
    *,
    db: Session = Depends(deps.get_db),
    candidate_id: str,
    current_client_id: str = Depends(deps.get_current_client_id),
) -> Any:
    """View a research candidate — tenant-scoped."""
    candidate = research_candidate.get(
        db,
        id=candidate_id,
        client_company_id=current_client_id,
    )
    if not candidate:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Research candidate not found",
        )
    return candidate


@router.get(
    "/{candidate_id}/dossier",
    summary="Company Intelligence Dossier (Stage 05)",
)
def get_candidate_dossier(
    *,
    db: Session = Depends(deps.get_db),
    candidate_id: str,
    current_client_id: str = Depends(deps.get_current_client_id),
) -> Any:
    """Build an evidence-grounded Company Intelligence Dossier (tenant-scoped).

    Derived from stored candidate + evidence records. No network. Never
    fabricates company attributes, buying intent, or outreach permission.
    """
    from app.crud import research_candidate, research_evidence, research_job
    from app.services.research.dossier import build_dossier

    candidate = research_candidate.get(db, id=candidate_id, client_company_id=current_client_id)
    if not candidate:
        raise HTTPException(status_code=404, detail="Research candidate not found")

    evidence = research_evidence.get_by_candidate(db, client_company_id=current_client_id, candidate_id=candidate_id)
    job = research_job.get(db, id=candidate.research_job_id, client_company_id=current_client_id)
    snapshot = job.icp_snapshot if job else None

    dossier = build_dossier(candidate, evidence, job_icp_snapshot=snapshot)
    return dossier


@router.get(
    "/{candidate_id}/source-trust",
    summary="Source Trust & Freshness (Stage 06)",
)
def get_candidate_source_trust(
    *,
    db: Session = Depends(deps.get_db),
    candidate_id: str,
    current_client_id: str = Depends(deps.get_current_client_id),
) -> Any:
    """Compute Source Trust & Freshness (four separate dimensions).

    Derived from stored evidence. No network. Trust is NOT collapsed into a
    single percentage; fit, trust, quality, freshness and intent stay distinct.
    """
    from app.crud import research_candidate, research_evidence
    from app.services.research.source_trust import assess_source_trust

    candidate = research_candidate.get(db, id=candidate_id, client_company_id=current_client_id)
    if not candidate:
        raise HTTPException(status_code=404, detail="Research candidate not found")
    evidence = research_evidence.get_by_candidate(db, client_company_id=current_client_id, candidate_id=candidate_id)
    return assess_source_trust(candidate, evidence)


@router.get(
    "/{candidate_id}/signals",
    summary="Buying-Signal Watchtower (Stage 07)",
)
def get_candidate_signals(
    *,
    db: Session = Depends(deps.get_db),
    candidate_id: str,
    current_client_id: str = Depends(deps.get_current_client_id),
) -> Any:
    """Assess buying signals from stored evidence (conservative, evidence-backed).

    Derived only from stored evidence. An observed event is NOT proof of
    purchase intent; no outreach permission is granted. Pure derivation.
    """
    from app.crud import research_candidate, research_evidence
    from app.services.research.signal_watchtower import assess_signals

    candidate = research_candidate.get(db, id=candidate_id, client_company_id=current_client_id)
    if not candidate:
        raise HTTPException(status_code=404, detail="Research candidate not found")
    evidence = research_evidence.get_by_candidate(db, client_company_id=current_client_id, candidate_id=candidate_id)
    return assess_signals(candidate, evidence)


@router.get(
    "/{candidate_id}/business-need",
    summary="Business Need Hypothesis (Stage 08)",
)
def get_candidate_business_need(
    *,
    db: Session = Depends(deps.get_db),
    candidate_id: str,
    current_client_id: str = Depends(deps.get_current_client_id),
) -> Any:
    """Generate conservative business-need hypotheses from stored evidence.

    Hypotheses are grounded ONLY in stored candidate/evidence data matched
    against the client's approved services (Business DNA). Never asserts
    demand, budget, buying intent, or outreach permission. Pure derivation.
    """
    from app.crud import research_candidate, research_evidence, business_profile, research_job
    from app.services.research.business_need import assess_business_need

    candidate = research_candidate.get(db, id=candidate_id, client_company_id=current_client_id)
    if not candidate:
        raise HTTPException(status_code=404, detail="Research candidate not found")
    evidence = research_evidence.get_by_candidate(db, client_company_id=current_client_id, candidate_id=candidate_id)

    # Client services from Business DNA (product_categories + offerings).
    bp = business_profile.get_by_client(db, client_company_id=current_client_id)
    client_services: list[str] = []
    if bp:
        client_services = list(bp.product_categories or []) + list(bp.offerings or [])

    job = research_job.get(db, id=candidate.research_job_id, client_company_id=current_client_id)
    snapshot = job.icp_snapshot if job else None

    return assess_business_need(candidate, evidence, client_services=client_services, icp_snapshot=snapshot)


@router.get(
    "/{candidate_id}/buyer-roles",
    summary="Buyer Role Mapping (Stage 09)",
)
def get_candidate_buyer_roles(
    *,
    db: Session = Depends(deps.get_db),
    candidate_id: str,
    current_client_id: str = Depends(deps.get_current_client_id),
) -> Any:
    """Suggest organizational roles to investigate (Stage 09).

    Conservative, evidence-grounded ROLE mapping — NOT personal contact
    discovery. Never invents names/emails/phones, never grants outreach
    permission. Pure derivation from stored evidence + client services.
    """
    from app.crud import research_candidate, research_evidence, business_profile, research_job
    from app.services.research.buyer_role_mapping import assess_buyer_roles

    candidate = research_candidate.get(db, id=candidate_id, client_company_id=current_client_id)
    if not candidate:
        raise HTTPException(status_code=404, detail="Research candidate not found")
    evidence = research_evidence.get_by_candidate(db, client_company_id=current_client_id, candidate_id=candidate_id)

    bp = business_profile.get_by_client(db, client_company_id=current_client_id)
    client_services: list[str] = []
    if bp:
        client_services = list(bp.product_categories or []) + list(bp.offerings or [])

    job = research_job.get(db, id=candidate.research_job_id, client_company_id=current_client_id)
    snapshot = job.icp_snapshot if job else None

    return assess_buyer_roles(candidate, evidence, client_services=client_services, icp_snapshot=snapshot)


@router.put(
    "/{candidate_id}",
    response_model=ResearchCandidateRead,
    summary="Update a research candidate",
)
def update_research_candidate(
    *,
    db: Session = Depends(deps.get_db),
    candidate_id: str,
    obj_in: ResearchCandidateUpdate,
    current_client_id: str = Depends(deps.get_current_client_id),
) -> Any:
    """Update a research candidate — tenant-scoped."""
    candidate = research_candidate.get(
        db,
        id=candidate_id,
        client_company_id=current_client_id,
    )
    if not candidate:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Research candidate not found",
        )
    return research_candidate.update(
        db,
        id=candidate_id,
        client_company_id=current_client_id,
        obj_in=obj_in,
    )
