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


def _resolve_client_services(db, job, current_client_id: str):
    """Resolve client services for Stage 08/09.

    Prefers the job's IMMUTABLE service_snapshot (captured at job creation).
    Falls back to CURRENT Business DNA (labeled CURRENT_CONTEXT) for legacy
    jobs without a snapshot — never presented as historical state.
    Returns (client_services, context_label).
    """
    from app.crud import business_profile

    if job is not None and getattr(job, "service_snapshot", None):
        snap = job.service_snapshot
        services = list(snap.get("product_categories") or []) + list(snap.get("offerings") or [])
        return services, "IMMUTABLE_JOB_SNAPSHOT"

    bp = business_profile.get_by_client(db, client_company_id=current_client_id)
    if bp:
        services = list(bp.product_categories or []) + list(bp.offerings or [])
        return services, "CURRENT_CONTEXT"
    return [], "UNAVAILABLE"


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

    job = research_job.get(db, id=candidate.research_job_id, client_company_id=current_client_id)
    snapshot = job.icp_snapshot if job else None

    # Prefer the job's IMMUTABLE service snapshot; fall back to current DNA
    # (labeled CURRENT_CONTEXT) for legacy jobs without a snapshot.
    client_services, service_context = _resolve_client_services(db, job, current_client_id)

    result = assess_business_need(candidate, evidence, client_services=client_services, icp_snapshot=snapshot)
    result["service_context"] = service_context
    return result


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

    job = research_job.get(db, id=candidate.research_job_id, client_company_id=current_client_id)
    snapshot = job.icp_snapshot if job else None
    client_services, service_context = _resolve_client_services(db, job, current_client_id)

    result = assess_buyer_roles(candidate, evidence, client_services=client_services, icp_snapshot=snapshot)
    result["service_context"] = service_context
    return result


@router.get(
    "/{candidate_id}/qualification",
    summary="Multi-Dimensional Qualification (Stage 10)",
)
def get_candidate_qualification(
    *,
    db: Session = Depends(deps.get_db),
    candidate_id: str,
    current_client_id: str = Depends(deps.get_current_client_id),
) -> Any:
    """Multi-dimensional qualification assessment (Stage 10).

    Determines whether a candidate deserves further research/human review.
    NOT confirmation of buying intent. Outreach eligibility reported NOT GRANTED.
    Pure derivation from stored candidate/evidence + prior stage results.
    """
    from app.crud import research_candidate, research_evidence, research_job
    from app.services.research.qualification import qualify_candidate
    from app.services.research.business_need import assess_business_need
    from app.services.research.buyer_role_mapping import assess_buyer_roles

    candidate = research_candidate.get(db, id=candidate_id, client_company_id=current_client_id)
    if not candidate:
        raise HTTPException(status_code=404, detail="Research candidate not found")
    evidence = research_evidence.get_by_candidate(db, client_company_id=current_client_id, candidate_id=candidate_id)

    job = research_job.get(db, id=candidate.research_job_id, client_company_id=current_client_id)
    snapshot = job.icp_snapshot if job else None
    client_services, service_context = _resolve_client_services(db, job, current_client_id)

    business_need = assess_business_need(candidate, evidence, client_services=client_services, icp_snapshot=snapshot)
    buyer_roles = assess_buyer_roles(candidate, evidence, client_services=client_services, icp_snapshot=snapshot)

    result = qualify_candidate(
        candidate, evidence,
        icp_assessment=candidate.icp_assessment,
        business_need=business_need,
        buyer_roles=buyer_roles,
        icp_snapshot=snapshot,
    )
    result["service_context"] = service_context
    return result


@router.get(
    "/{candidate_id}/negative-screening",
    summary="Negative Screening (Stage 11)",
)
def get_candidate_negative_screening(
    *,
    db: Session = Depends(deps.get_db),
    candidate_id: str,
    current_client_id: str = Depends(deps.get_current_client_id),
) -> Any:
    """Evidence-grounded negative screening (Stage 11).

    Identifies candidates that should be excluded, held for review, restricted,
    or allowed to continue. UNKNOWN is NOT a rejection. No outreach permission.
    Pure derivation from stored evidence + job service snapshot.
    """
    from app.crud import research_candidate, research_evidence, research_job
    from app.services.research.negative_screening import screen_candidate

    candidate = research_candidate.get(db, id=candidate_id, client_company_id=current_client_id)
    if not candidate:
        raise HTTPException(status_code=404, detail="Research candidate not found")
    evidence = research_evidence.get_by_candidate(db, client_company_id=current_client_id, candidate_id=candidate_id)

    job = research_job.get(db, id=candidate.research_job_id, client_company_id=current_client_id)
    service_snapshot = job.service_snapshot if job else None

    result = screen_candidate(
        candidate, evidence,
        icp_assessment=candidate.icp_assessment,
        service_snapshot=service_snapshot,
    )
    result["service_context"] = "IMMUTABLE_JOB_SNAPSHOT" if service_snapshot else "CURRENT_CONTEXT"
    return result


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


@router.get(
    "/{candidate_id}/opportunity-priority",
    summary="Opportunity Prioritization (Stage 13)",
)
def get_candidate_opportunity_priority(
    *,
    db: Session = Depends(deps.get_db),
    candidate_id: str,
    current_client_id: str = Depends(deps.get_current_client_id),
) -> Any:
    """Explainable research priority for a single candidate (Stage 13).

    Derived from stored candidate/evidence + prior Lead Hunter stage results.
    Tenant-scoped, read-only. No outreach permission. No CRM writes.
    """
    from app.crud import research_candidate, research_evidence, research_job
    from app.services.research.opportunity_prioritization import prioritize_candidate

    candidate = research_candidate.get(db, id=candidate_id, client_company_id=current_client_id)
    if not candidate:
        raise HTTPException(status_code=404, detail="Research candidate not found")

    evidence = research_evidence.get_by_candidate(db, client_company_id=current_client_id, candidate_id=candidate_id)
    job = research_job.get(db, id=candidate.research_job_id, client_company_id=current_client_id)
    icp_snapshot = job.icp_snapshot if job else None
    service_snapshot = job.service_snapshot if job else None

    from app.crud import business_profile
    client_services: list[str] = []
    service_context = "UNAVAILABLE"
    if service_snapshot:
        client_services = list(service_snapshot.get("product_categories") or []) + list(service_snapshot.get("offerings") or [])
        service_context = "IMMUTABLE_JOB_SNAPSHOT"
    else:
        bp = business_profile.get_by_client(db, client_company_id=current_client_id)
        if bp:
            client_services = list(bp.product_categories or []) + list(bp.offerings or [])
            service_context = "CURRENT_CONTEXT"

    from app.services.research.entity_graph import build_entity_graph
    from app.services.research.dossier import build_dossier
    from app.services.research.source_trust import assess_source_trust
    from app.services.research.signal_watchtower import assess_signals
    from app.services.research.business_need import assess_business_need
    from app.services.research.buyer_role_mapping import assess_buyer_roles
    from app.services.research.qualification import qualify_candidate
    from app.services.research.negative_screening import screen_candidate

    icp_assessment = getattr(candidate, "icp_assessment", None) or {}
    dossier = build_dossier(candidate, evidence, job_icp_snapshot=icp_snapshot)
    st = assess_source_trust(candidate, evidence)
    sig = assess_signals(candidate, evidence)
    bn = assess_business_need(candidate, evidence, client_services=client_services, icp_snapshot=icp_snapshot)
    br = assess_buyer_roles(candidate, evidence, client_services=client_services, icp_snapshot=icp_snapshot)
    q = qualify_candidate(
        candidate, evidence,
        icp_assessment=icp_assessment,
        business_need=bn,
        buyer_roles=br,
        icp_snapshot=icp_snapshot,
    )
    sc = screen_candidate(
        candidate, evidence,
        icp_assessment=icp_assessment,
        service_snapshot=service_snapshot,
    )

    graph = build_entity_graph([candidate], {str(candidate.id): evidence})
    rels = graph.get("relationships", [])
    cid = str(candidate.id)
    entity_relationships = [
        {**r, "other_entity": r.get("entity_b") if r.get("entity_a") == cid else r.get("entity_a")}
        for r in rels
        if r.get("entity_a") == cid or r.get("entity_b") == cid
    ]

    job_context = {
        "job_id": str(candidate.research_job_id),
        "icp_snapshot": icp_snapshot,
        "service_snapshot": service_snapshot,
        "research_status": getattr(job, "research_status", None) if job else None,
        "created_at": job.created_at.isoformat() if job and getattr(job, "created_at", None) else None,
    }

    return prioritize_candidate(
        candidate, evidence,
        icp_assessment=icp_assessment,
        business_need=bn,
        buyer_roles=br,
        qualification=q,
        screening=sc,
        source_trust=st,
        entity_relationships=entity_relationships,
        dossier=dossier,
        signals=sig,
        service_context=service_context,
        job_context=job_context,
    )


@router.get(
    "/{candidate_id}/opportunity-brief",
    summary="AI Opportunity Brief (Stage 14)",
)
def get_candidate_opportunity_brief(
    *,
    db: Session = Depends(deps.get_db),
    candidate_id: str,
    current_client_id: str = Depends(deps.get_current_client_id),
) -> Any:
    """AI Opportunity Brief for a single candidate (Stage 14).

    Synthesizes a source-grounded brief from stored candidate/evidence + prior
    Lead Hunter stage results. Separates observed facts from hypotheses.
    Tenant-scoped, read-only. Authorization level: NOT_GRANTED. No outreach
    permission. No CRM writes.
    """
    from app.crud import research_candidate, research_evidence, research_job
    from app.services.research.opportunity_brief import build_opportunity_brief
    from app.services.research.entity_graph import build_entity_graph
    from app.services.research.dossier import build_dossier
    from app.services.research.source_trust import assess_source_trust
    from app.services.research.signal_watchtower import assess_signals
    from app.services.research.business_need import assess_business_need
    from app.services.research.buyer_role_mapping import assess_buyer_roles
    from app.services.research.qualification import qualify_candidate
    from app.services.research.negative_screening import screen_candidate
    from app.services.research.opportunity_prioritization import prioritize_candidate

    candidate = research_candidate.get(db, id=candidate_id, client_company_id=current_client_id)
    if not candidate:
        raise HTTPException(status_code=404, detail="Research candidate not found")

    evidence = research_evidence.get_by_candidate(db, client_company_id=current_client_id, candidate_id=candidate_id)
    job = research_job.get(db, id=candidate.research_job_id, client_company_id=current_client_id)
    icp_snapshot = job.icp_snapshot if job else None
    service_snapshot = job.service_snapshot if job else None

    from app.crud import business_profile
    client_services: list[str] = []
    service_context = "UNAVAILABLE"
    if service_snapshot:
        client_services = list(service_snapshot.get("product_categories") or []) + list(service_snapshot.get("offerings") or [])
        service_context = "IMMUTABLE_JOB_SNAPSHOT"
    else:
        bp = business_profile.get_by_client(db, client_company_id=current_client_id)
        if bp:
            client_services = list(bp.product_categories or []) + list(bp.offerings or [])
            service_context = "CURRENT_CONTEXT"

    icp_assessment = getattr(candidate, "icp_assessment", None) or {}
    dossier = build_dossier(candidate, evidence, job_icp_snapshot=icp_snapshot)
    st = assess_source_trust(candidate, evidence)
    sig = assess_signals(candidate, evidence)
    bn = assess_business_need(candidate, evidence, client_services=client_services, icp_snapshot=icp_snapshot)
    br = assess_buyer_roles(candidate, evidence, client_services=client_services, icp_snapshot=icp_snapshot)
    q = qualify_candidate(
        candidate, evidence,
        icp_assessment=icp_assessment,
        business_need=bn,
        buyer_roles=br,
        icp_snapshot=icp_snapshot,
    )
    sc = screen_candidate(
        candidate, evidence,
        icp_assessment=icp_assessment,
        service_snapshot=service_snapshot,
    )

    graph = build_entity_graph([candidate], {str(candidate.id): evidence})
    rels = graph.get("relationships", [])
    cid = str(candidate.id)
    entity_relationships = [
        {**r, "other_entity": r.get("entity_b") if r.get("entity_a") == cid else r.get("entity_a")}
        for r in rels
        if r.get("entity_a") == cid or r.get("entity_b") == cid
    ]

    prio = prioritize_candidate(
        candidate, evidence,
        icp_assessment=icp_assessment,
        business_need=bn,
        buyer_roles=br,
        qualification=q,
        screening=sc,
        source_trust=st,
        entity_relationships=entity_relationships,
        dossier=dossier,
        signals=sig,
        service_context=service_context,
        job_context={
            "job_id": str(candidate.research_job_id),
            "icp_snapshot": icp_snapshot,
            "service_snapshot": service_snapshot,
            "research_status": getattr(job, "research_status", None) if job else None,
            "created_at": job.created_at.isoformat() if job and getattr(job, "created_at", None) else None,
        },
    )

    return build_opportunity_brief(
        candidate, evidence,
        dossier=dossier,
        source_trust=st,
        signals=sig,
        business_need=bn,
        buyer_roles=br,
        qualification=q,
        screening=sc,
        prioritization=prio,
        entity_relationships=entity_relationships,
        service_context=service_context,
        job_context={
            "job_id": str(candidate.research_job_id),
            "icp_snapshot": icp_snapshot,
            "service_snapshot": service_snapshot,
            "research_status": getattr(job, "research_status", None) if job else None,
            "created_at": job.created_at.isoformat() if job and getattr(job, "created_at", None) else None,
        },
    )
