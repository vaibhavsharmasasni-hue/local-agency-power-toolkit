"""Sales opportunity context service (Week 4, SE-01, Command 019-R1).

Builds a versioned internal sales opportunity context from the Lead Hunter
Stage 14 AI Opportunity Brief. Separates verified company information,
source claims, research hypotheses, customer-confirmed information, missing
information, proposed sales actions, and authorized sales actions.

A research hypothesis must never become a customer-confirmed requirement.
A high research priority does not mean a customer intends to buy.
Default customer-confirmed information remains empty or UNKNOWN.
"""

import json
from datetime import datetime, timezone
from typing import Any, Optional, Dict, List

from sqlalchemy.orm import Session

from app.crud import research_candidate, research_job, sales_opportunity_context
from app.services.research.opportunity_brief import (
    OPPORTUNITY_BRIEF_POLICY_VERSION,
    NOT_GRANTED,
)


# ---------------------------------------------------------------------------
# Policy version
# ---------------------------------------------------------------------------

SALES_CONTEXT_POLICY_VERSION = "1.0"


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def build_sales_opportunity_context(
    db: Session,
    *,
    candidate_id: str,
    client_company_id: str,
    opportunity_brief: dict,
    crm_opportunity_reference: Optional[str] = None,
) -> dict:
    """Build a versioned sales opportunity context from the Stage 14 brief.

    Returns a dict that is both the context snapshot and the basis for
    SalesOpportunityContext persistence. Does not mutate the brief.
    """
    cid = opportunity_brief.get("candidate_id", candidate_id)
    research_job_id = opportunity_brief.get("research_job_id", "")
    company_name = opportunity_brief.get("company_name", "unknown")

    # Research priority from the brief's derived assessments
    derived = opportunity_brief.get("derived_assessments", {}) or {}
    research_priority = derived.get("priority_disposition", None)

    # Extract immutable job context from the brief
    job_context = opportunity_brief.get("immutable_job_context", {}) or {}
    if not job_context:
        job_context = {
            "job_id": research_job_id,
            "icp_snapshot": (opportunity_brief.get("immutable_job_context") or {}).get("icp_snapshot"),
            "service_snapshot": (opportunity_brief.get("immutable_job_context") or {}).get("service_snapshot"),
            "research_status": (opportunity_brief.get("immutable_job_context") or {}).get("research_status"),
            "created_at": (opportunity_brief.get("immutable_job_context") or {}).get("created_at"),
        }
        # Fallback to direct job_context if present
        if opportunity_brief.get("job_context"):
            job_context = opportunity_brief.get("job_context")

    brief_disposition = opportunity_brief.get("brief_disposition", "FURTHER_EVIDENCE_REQUIRED")

    # Extract service context from brief
    service_context = opportunity_brief.get("service_context", "UNAVAILABLE")
    if service_context == "UNAVAILABLE":
        if opportunity_brief.get("immutable_job_context", {}).get("service_snapshot"):
            service_context = "IMMUTABLE_JOB_SNAPSHOT"

    observed_facts = opportunity_brief.get("observed_facts", []) or []
    source_claims = opportunity_brief.get("source_claims", []) or []
    need_hypotheses = opportunity_brief.get("business_need_hypotheses", []) or []
    role_hypotheses = opportunity_brief.get("role_hypotheses", []) or []
    discovery_questions = opportunity_brief.get("discovery_questions", []) or []
    missing_info = opportunity_brief.get("missing_information", []) or []
    blocking = opportunity_brief.get("blocking_factors", []) or []
    evidence_lineage = opportunity_brief.get("evidence_lineage", []) or []
    brief_disposition = opportunity_brief.get("brief_disposition", "FURTHER_EVIDENCE_REQUIRED")

    supporting_evidence_ids = [str(f.get("evidence_id", "")) for f in observed_facts if f.get("evidence_id")]
    contextual_evidence_ids = [str(c.get("evidence_id", "")) for c in source_claims if c.get("evidence_id")]

    # Verified company information (from observed facts only — never hypotheses)
    verified_company_info = []
    for fact in observed_facts:
        if fact.get("fact_type") == "OBSERVED_FACT":
            verified_company_info.append({
                "fact": fact.get("fact", ""),
                "evidence_id": fact.get("evidence_id", ""),
                "source_id": fact.get("source_id", ""),
                "source_url": fact.get("source_url", ""),
                "observation_timestamp": fact.get("observation_timestamp"),
                "verification_outcome": fact.get("verification_outcome"),
            })

    # Source claims (unverified — NOT confirmed)
    source_claim_entries = []
    for claim in source_claims:
        source_claim_entries.append({
            "claim": claim.get("claim", claim.get("fact", "")),
            "evidence_id": claim.get("evidence_id", ""),
            "source_id": claim.get("source_id", ""),
            "verification_outcome": claim.get("verification_outcome", "UNVERIFIED"),
            "note": "Source claim — NOT confirmed company fact. Requires verification.",
        })

    # Research hypotheses (from business need + buyer role — NOT confirmed requirements)
    research_hypotheses = []
    for h in need_hypotheses:
        research_hypotheses.append({
            "type": "BUSINESS_NEED_HYPOTHESIS",
            "hypothesis": h.get("hypothesis", h.get("proposed_need", "")),
            "client_service": h.get("client_service", ""),
            "basis": h.get("basis", ""),
            "status": "HYPOTHESIS — NOT confirmed customer requirement",
        })
    for r in role_hypotheses:
        research_hypotheses.append({
            "type": "ROLE_HYPOTHESIS",
            "hypothesis": r.get("role", r.get("role_hypothesis", "")),
            "category": r.get("category", ""),
            "basis": r.get("rationale", r.get("basis", "")),
            "status": "HYPOTHESIS — NOT confirmed buyer identity",
        })

    # Customer-confirmed information (always empty/UNKNOWN in SE-01)
    customer_confirmed_info = []

    # Missing information (from brief)
    missing_information = list(missing_info)

    # Proposed sales actions (internal only — NOT authorized)
    proposed_sales_actions = []
    if brief_disposition == "RESEARCH_BRIEF_AVAILABLE":
        proposed_sales_actions.append("Review opportunity brief and investigate buyer roles.")
    if discovery_questions:
        proposed_sales_actions.append("Prepare discovery questions from research hypotheses.")
    if missing_info:
        proposed_sales_actions.append("Gather missing information during discovery.")

    # Authorized sales actions (empty — NOT_GRANTED)
    authorized_sales_actions = []

    # Identity limitations (from derived assessments)
    identity_limitations = []
    if derived.get("identity_conflict"):
        identity_limitations.append("Identity conflict unresolved — requires human review before outreach.")
    if derived.get("icp_fit") == "UNKNOWN":
        identity_limitations.append("ICP fit UNKNOWN — insufficient data for matching.")

    # Screening restrictions (from brief blocking factors + screening)
    screening_restrictions = list(blocking)

    # Human review status (from brief disposition)
    human_review_status = "PENDING"
    if brief_disposition == "EXCLUDED":
        human_review_status = "EXCLUDED"
    elif brief_disposition == "SOURCE_RESTRICTED":
        human_review_status = "SOURCE_RESTRICTED"
    elif brief_disposition == "HUMAN_REVIEW_REQUIRED":
        human_review_status = "HUMAN_REVIEW_REQUIRED"
    elif brief_disposition == "RESEARCH_BRIEF_AVAILABLE":
        human_review_status = "READY_FOR_INTERNAL_PREPARATION"

    # Authorization status (always NOT_GRANTED in SE-01)
    authorization_level = NOT_GRANTED

    # Determine readiness state
    readiness_state = determine_readiness_state(opportunity_brief)

    snapshot = {
        "policy_version": SALES_CONTEXT_POLICY_VERSION,
        "created_at": _now_iso(),
        "candidate_id": cid,
        "research_job_id": research_job_id,
        "company_name": company_name,
        "brief_disposition": brief_disposition,
        "brief_schema_version": OPPORTUNITY_BRIEF_POLICY_VERSION,
        "research_priority": research_priority,
        "readiness_state": readiness_state,
        "verified_company_information": verified_company_info,
        "source_claims": source_claim_entries,
        "research_hypotheses": research_hypotheses,
        "customer_confirmed_information": customer_confirmed_info,
        "missing_information": missing_information,
        "proposed_sales_actions": proposed_sales_actions,
        "authorized_sales_actions": authorized_sales_actions,
        "supporting_evidence_ids": supporting_evidence_ids,
        "contextual_evidence_ids": contextual_evidence_ids,
        "suggested_discovery_questions": [q.get("question", str(q)) if isinstance(q, dict) else str(q) for q in discovery_questions],
        "identity_limitations": identity_limitations,
        "screening_restrictions": screening_restrictions,
        "human_review_status": human_review_status,
        "authorization_level": authorization_level,
        "evidence_lineage": evidence_lineage,
        "service_context": service_context,
        "immutable_job_context": job_context if job_context else {},
        "note": (
            "Sales opportunity context — derived from Lead Hunter Stage 14 Opportunity Brief. "
            "Research hypotheses are NOT confirmed customer requirements. "
            "Customer-confirmed information is empty (no customer interaction yet). "
            "Authorization level: NOT_GRANTED. No outreach permission. "
            "Synthetic fixtures are NOT real market data."
        ),
    }

    return snapshot


def determine_readiness_state(
    opportunity_brief: dict,
    *,
    human_review_completed: bool = False,
    identity_conflict_unresolved: bool = False,
    source_restricted: bool = False,
    explicitly_excluded: bool = False,
    crm_import_approved: bool = False,
) -> str:
    """Determine the sales readiness state from the opportunity brief and flags.

    Returns one of: RESEARCH_CONTEXT_AVAILABLE, FURTHER_RESEARCH_REQUIRED,
    HUMAN_REVIEW_REQUIRED, INTERNAL_PREPARATION_ALLOWED, SOURCE_RESTRICTED, EXCLUDED.
    """
    brief_disposition = opportunity_brief.get("brief_disposition", "FURTHER_EVIDENCE_REQUIRED")

    if explicitly_excluded or brief_disposition == "EXCLUDED":
        return "EXCLUDED"
    if source_restricted or brief_disposition == "SOURCE_RESTRICTED":
        return "SOURCE_RESTRICTED"
    if identity_conflict_unresolved or brief_disposition == "HUMAN_REVIEW_REQUIRED":
        return "HUMAN_REVIEW_REQUIRED"
    if brief_disposition == "FURTHER_EVIDENCE_REQUIRED":
        return "FURTHER_RESEARCH_REQUIRED"
    if brief_disposition == "RESEARCH_BRIEF_AVAILABLE":
        if human_review_completed:
            return "INTERNAL_PREPARATION_ALLOWED"
        return "RESEARCH_CONTEXT_AVAILABLE"
    return "RESEARCH_CONTEXT_AVAILABLE"