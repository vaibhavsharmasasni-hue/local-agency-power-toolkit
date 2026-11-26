"""AI Sales Expert API routes (Week 4, SE-01, Command 019-R1).

Authenticated, tenant-scoped Sales Expert intake and context endpoints.
Follows existing API conventions: reviewer auth, RBAC, CSRF, session protections.
"""

import json
from datetime import datetime, timezone
from typing import Any, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.api import deps
from app.crud import research_candidate, research_job, sales_opportunity_context, sales_preparation_session
from app.models.research_candidate import ResearchCandidate
from app.schemas.sales_expert import (
    SalesOpportunityContextRead,
    SalesOpportunityContextCreate,
    SalesPreparationSessionRead,
    SalesPreparationSessionCreate,
    SalesReadinessGate,
    SalesOpportunityIntake,
    SalesCommercialGuardrails,
    PaginatedSalesOpportunityContext,
    PaginatedSalesPreparationSession,
)
from app.services.sales.context import build_sales_opportunity_context, determine_readiness_state
from app.services.sales.readiness import assess_sales_readiness
from app.services.sales.session import create_preparation_session, get_session_state, update_session_state
from app.services.sales.guardrails import get_default_guardrails

router = APIRouter()


# ---------------------------------------------------------------------------
# Helper: build context from candidate + opportunity brief
# ---------------------------------------------------------------------------

def _build_context_from_brief(
    db: Session,
    *,
    candidate: Any,
    client_company_id: str,
    opportunity_brief: dict,
    crm_opportunity_reference: Optional[str] = None,
) -> dict:
    """Build a sales opportunity context from candidate + opportunity brief."""
    from app.services.research.opportunity_brief import OPPORTUNITY_BRIEF_POLICY_VERSION

    research_job_id = str(candidate.research_job_id)
    company_name = getattr(candidate, "company_name", "unknown")
    derived = opportunity_brief.get("derived_assessments", {}) or {}
    research_priority = derived.get("priority_disposition", None)
    brief_disposition = opportunity_brief.get("brief_disposition", "FURTHER_EVIDENCE_REQUIRED")

    # Determine human review status from brief disposition
    human_review_completed = brief_disposition in ("RESEARCH_BRIEF_AVAILABLE",)
    identity_conflict_unresolved = bool(derived.get("identity_conflict", False))

    # Determine source restricted
    source_restricted = (
        brief_disposition == "SOURCE_RESTRICTED"
        or bool((opportunity_brief.get("source_trust") or {}).get("governance", {}).get("restricted"))
    )

    # Determine explicitly excluded
    explicitly_excluded = brief_disposition == "EXCLUDED"

    readiness = assess_sales_readiness(
        candidate,
        opportunity_brief,
        human_review_completed=human_review_completed,
        identity_conflict_unresolved=identity_conflict_unresolved,
        source_restricted=source_restricted,
        explicitly_excluded=explicitly_excluded,
    )

    context_snapshot = build_sales_opportunity_context(
        db,
        candidate_id=str(candidate.id),
        client_company_id=client_company_id,
        opportunity_brief=opportunity_brief,
        crm_opportunity_reference=crm_opportunity_reference,
    )

    return {
        "candidate_id": str(candidate.id),
        "research_job_id": research_job_id,
        "company_name": company_name,
        "research_priority": research_priority,
        "readiness_state": readiness["readiness_state"],
        "authorization_level": "NOT_GRANTED",
        "context_snapshot": context_snapshot,
        "opportunity_brief": opportunity_brief,
        "readiness": readiness,
    }


# ---------------------------------------------------------------------------
# Endpoints
# ---------------------------------------------------------------------------

@router.get(
    "/opportunities",
    summary="List eligible sales opportunities (SE-01)",
)
def list_sales_opportunities(
    *,
    db: Session = Depends(deps.get_db),
    current_client_id: str = Depends(deps.get_current_client_id),
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
) -> dict:
    """List sales opportunity contexts for the current tenant. Bounded, tenant-scoped."""
    items = sales_opportunity_context.list_by_tenant(
        db, client_company_id=current_client_id, limit=limit, offset=offset
    )
    total = sales_opportunity_context.count_by_tenant(db, client_company_id=current_client_id)
    return {
        "items": [SalesOpportunityContextRead.model_validate(i) for i in items],
        "total": total,
        "limit": limit,
        "offset": offset,
    }


@router.get(
    "/opportunities/{candidate_id}/context",
    summary="Sales preparation context for a candidate (SE-01)",
)
def get_sales_context(
    *,
    db: Session = Depends(deps.get_db),
    candidate_id: str,
    current_client_id: str = Depends(deps.get_current_client_id),
) -> dict:
    """Retrieve the sales preparation context for a candidate.

    Builds context from the Lead Hunter Stage 14 Opportunity Brief if not
    already persisted. Tenant-scoped, read-only.
    """
    # Check for existing context
    existing = sales_opportunity_context.get_by_candidate(
        db, client_company_id=current_client_id, candidate_id=candidate_id
    )
    if existing:
        snapshot = json.loads(existing.context_snapshot) if existing.context_snapshot else {}
        return {
            "sales_opportunity_context": SalesOpportunityContextRead.model_validate(existing),
            "context_snapshot": snapshot,
            "readiness_state": existing.readiness_state,
            "authorization_level": existing.authorization_level,
        }

    # Build from opportunity brief
    candidate = research_candidate.get(db, id=candidate_id, client_company_id=current_client_id)
    if not candidate:
        raise HTTPException(status_code=404, detail="Research candidate not found")

    # Fetch opportunity brief (re-executes full pipeline)
    from app.api.v1.research_candidates import get_candidate_opportunity_brief
    brief = get_candidate_opportunity_brief(
        db=db, candidate_id=candidate_id, current_client_id=current_client_id
    )

    ctx_data = _build_context_from_brief(
        db, candidate=candidate, client_company_id=current_client_id,
        opportunity_brief=brief,
    )

    # Persist the context
    ctx = sales_opportunity_context.create_context(
        db,
        client_company_id=current_client_id,
        candidate_id=candidate_id,
        research_job_id=ctx_data["research_job_id"],
        crm_opportunity_reference=None,
        brief_schema_version=brief.get("brief_policy_version", "1.0"),
        research_priority=ctx_data["research_priority"],
        company_name=ctx_data["company_name"],
        readiness_state=ctx_data["readiness_state"],
        authorization_level="NOT_GRANTED",
        context_snapshot=json.dumps(ctx_data["context_snapshot"]),
    )
    db.commit()

    return {
        "sales_opportunity_context": SalesOpportunityContextRead.model_validate(ctx),
        "context_snapshot": ctx_data["context_snapshot"],
        "readiness_state": ctx_data["readiness_state"],
        "authorization_level": "NOT_GRANTED",
    }


@router.get(
    "/opportunities/{candidate_id}/intake",
    summary="Sales opportunity intake from Lead Hunter brief (SE-01)",
)
def get_sales_intake(
    *,
    db: Session = Depends(deps.get_db),
    candidate_id: str,
    current_client_id: str = Depends(deps.get_current_client_id),
) -> dict:
    """Retrieve the full sales opportunity intake from the Lead Hunter brief.

    Returns all Lead Hunter integration fields: tenant ID, candidate ID,
    research job ID, brief reference, schema version, research priority,
    company intelligence, business need hypotheses, buyer role hypotheses,
    supporting/contextual evidence IDs, discovery questions, missing info,
    identity limitations, screening restrictions, human review status,
    authorization status.
    """
    from app.api.v1.research_candidates import get_candidate_opportunity_brief

    candidate = research_candidate.get(db, id=candidate_id, client_company_id=current_client_id)
    if not candidate:
        raise HTTPException(status_code=404, detail="Research candidate not found")

    brief = get_candidate_opportunity_brief(
        db=db, candidate_id=candidate_id, current_client_id=current_client_id
    )

    derived = brief.get("derived_assessments", {}) or {}
    research_priority = derived.get("priority_disposition", None)
    brief_disposition = brief.get("brief_disposition", "FURTHER_EVIDENCE_REQUIRED")

    # Human review status from brief disposition
    if brief_disposition == "EXCLUDED":
        human_review_status = "EXCLUDED"
    elif brief_disposition == "SOURCE_RESTRICTED":
        human_review_status = "SOURCE_RESTRICTED"
    elif brief_disposition == "HUMAN_REVIEW_REQUIRED":
        human_review_status = "HUMAN_REVIEW_REQUIRED"
    elif brief_disposition == "RESEARCH_BRIEF_AVAILABLE":
        human_review_status = "READY_FOR_INTERNAL_PREPARATION"
    else:
        human_review_status = "FURTHER_RESEARCH_REQUIRED"

    # Identity limitations
    identity_limitations = []
    if derived.get("identity_conflict"):
        identity_limitations.append("Identity conflict unresolved — requires human review before outreach.")
    if derived.get("icp_fit") == "UNKNOWN":
        identity_limitations.append("ICP fit UNKNOWN — insufficient data for matching.")

    # Screening restrictions
    screening_restrictions = brief.get("blocking_factors", []) or []

    # Evidence IDs
    observed_facts = brief.get("observed_facts", []) or []
    source_claims = brief.get("source_claims", []) or []
    supporting_evidence_ids = [str(f.get("evidence_id", "")) for f in observed_facts if f.get("evidence_id")]
    contextual_evidence_ids = [str(c.get("evidence_id", "")) for c in source_claims if c.get("evidence_id")]

    # Discovery questions
    discovery_questions = brief.get("discovery_questions", []) or []
    suggested_questions = [q.get("question", str(q)) if isinstance(q, dict) else str(q) for q in discovery_questions]

    # Readiness state
    readiness = assess_sales_readiness(
        candidate,
        brief,
        human_review_completed=brief_disposition == "RESEARCH_BRIEF_AVAILABLE",
        identity_conflict_unresolved=bool(derived.get("identity_conflict", False)),
        source_restricted=brief_disposition == "SOURCE_RESTRICTED",
        explicitly_excluded=brief_disposition == "EXCLUDED",
    )

    return {
        "candidate_id": str(candidate.id),
        "research_job_id": str(candidate.research_job_id),
        "tenant_id": current_client_id,
        "crm_opportunity_reference": None,
        "opportunity_brief_reference": f"/research-candidates/{candidate_id}/opportunity-brief",
        "brief_schema_version": brief.get("brief_policy_version", "1.0"),
        "research_priority": research_priority,
        "company_name": brief.get("company_name", getattr(candidate, "company_name", "unknown")),
        "company_intelligence": brief.get("observed_facts", []),
        "business_need_hypotheses": brief.get("business_need_hypotheses", []),
        "buyer_role_hypotheses": brief.get("role_hypotheses", []),
        "supporting_evidence_ids": supporting_evidence_ids,
        "contextual_evidence_ids": contextual_evidence_ids,
        "suggested_discovery_questions": suggested_questions,
        "missing_information": brief.get("missing_information", []),
        "identity_limitations": identity_limitations,
        "screening_restrictions": screening_restrictions,
        "human_review_status": human_review_status,
        "authorization_level": "NOT_GRANTED",
        "readiness_state": readiness["readiness_state"],
        "sales_policy_version": "1.0",
        "created_at": datetime.now(timezone.utc),
    }


@router.get(
    "/opportunities/{candidate_id}/readiness",
    summary="Sales readiness gate for a candidate (SE-01)",
)
def get_sales_readiness(
    *,
    db: Session = Depends(deps.get_db),
    candidate_id: str,
    current_client_id: str = Depends(deps.get_current_client_id),
) -> dict:
    """Retrieve the sales readiness gate assessment for a candidate."""
    from app.api.v1.research_candidates import get_candidate_opportunity_brief

    candidate = research_candidate.get(db, id=candidate_id, client_company_id=current_client_id)
    if not candidate:
        raise HTTPException(status_code=404, detail="Research candidate not found")

    brief = get_candidate_opportunity_brief(
        db=db, candidate_id=candidate_id, current_client_id=current_client_id
    )
    derived = brief.get("derived_assessments", {}) or {}
    brief_disposition = brief.get("brief_disposition", "FURTHER_EVIDENCE_REQUIRED")

    readiness = assess_sales_readiness(
        candidate,
        brief,
        human_review_completed=brief_disposition == "RESEARCH_BRIEF_AVAILABLE",
        identity_conflict_unresolved=bool(derived.get("identity_conflict", False)),
        source_restricted=brief_disposition == "SOURCE_RESTRICTED",
        explicitly_excluded=brief_disposition == "EXCLUDED",
    )

    return readiness


@router.post(
    "/sessions",
    summary="Initialize sales preparation session (SE-01)",
)
def create_session(
    *,
    db: Session = Depends(deps.get_db),
    obj_in: SalesPreparationSessionCreate,
    current_client_id: str = Depends(deps.get_current_client_id),
    reviewer: dict = Depends(deps.review_permission),
    _csrf: None = Depends(deps.require_csrf),
) -> dict:
    """Initialize an authorized local sales preparation session.

    Requires reviewer authentication, REVIEW_CANDIDATE permission, and CSRF.
    Duplicate sessions for the same context are idempotent (returns existing).
    """
    ctx = sales_opportunity_context.get_by_id(
        db, id=obj_in.sales_opportunity_context_id, client_company_id=current_client_id
    )
    if not ctx:
        raise HTTPException(status_code=404, detail="Sales opportunity context not found")

    result = create_preparation_session(
        db,
        client_company_id=current_client_id,
        candidate_id=ctx.candidate_id,
        research_job_id=ctx.research_job_id,
        sales_opportunity_context_id=ctx.id,
        sales_policy_version="1.0",
    )
    return result


@router.get(
    "/sessions/{session_id}",
    summary="Retrieve sales preparation session state (SE-01)",
)
def get_session(
    *,
    db: Session = Depends(deps.get_db),
    session_id: str,
    current_client_id: str = Depends(deps.get_current_client_id),
) -> dict:
    """Retrieve session state. Tenant-scoped."""
    result = get_session_state(
        db, session_id=session_id, client_company_id=current_client_id
    )
    if result is None:
        raise HTTPException(status_code=404, detail="Sales preparation session not found")
    return result


@router.post(
    "/sessions/{session_id}/revoke",
    summary="Revoke sales preparation session (SE-01)",
)
def revoke_session(
    *,
    db: Session = Depends(deps.get_db),
    session_id: str,
    current_client_id: str = Depends(deps.get_current_client_id),
    reviewer: dict = Depends(deps.review_permission),
    _csrf: None = Depends(deps.require_csrf),
) -> dict:
    """Revoke a sales preparation session. Revoked sessions cannot be reactivated."""
    result = update_session_state(
        db, session_id=session_id, client_company_id=current_client_id, new_state="REVOKED"
    )
    if result is None:
        raise HTTPException(status_code=404, detail="Sales preparation session not found or already revoked")
    return result


@router.get(
    "/guardrails",
    summary="Sales commercial guardrails (SE-01)",
)
def get_guardrails() -> dict:
    """Retrieve the default sales commercial guardrails contract.

    Read-only. No authentication required (internal contract).
    """
    return get_default_guardrails()


@router.get(
    "/sessions",
    summary="List sales preparation sessions (SE-01)",
)
def list_sessions(
    *,
    db: Session = Depends(deps.get_db),
    current_client_id: str = Depends(deps.get_current_client_id),
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
) -> dict:
    """List sales preparation sessions for the current tenant. Bounded, tenant-scoped."""
    items = sales_preparation_session.list_by_tenant(
        db, client_company_id=current_client_id, limit=limit, offset=offset
    )
    total = sales_preparation_session.count_by_tenant(db, client_company_id=current_client_id)
    return {
        "items": [SalesPreparationSessionRead.model_validate(i) for i in items],
        "total": total,
        "limit": limit,
        "offset": offset,
    }