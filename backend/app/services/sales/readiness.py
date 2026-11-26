"""Sales readiness gate service (Week 4, SE-01, Command 019-R1).

Server-side eligibility assessment for Sales Expert intake. Restricted or
excluded opportunities must not receive actionable sales plans. Unresolved
identity conflicts remain subject to appropriate review.
"""

from datetime import datetime, timezone
from typing import Any, Optional, List

from app.services.sales.context import determine_readiness_state


def _now() -> datetime:
    return datetime.now(timezone.utc)


def assess_sales_readiness(
    candidate: Any,
    opportunity_brief: dict,
    *,
    human_review_completed: bool = False,
    identity_conflict_unresolved: bool = False,
    source_restricted: bool = False,
    explicitly_excluded: bool = False,
    crm_import_approved: bool = False,
) -> dict:
    """Assess sales readiness for a candidate based on the opportunity brief.

    Returns a SalesReadinessGate-compatible dict.
    """
    candidate_id = str(getattr(candidate, "id", ""))
    research_job_id = str(getattr(candidate, "research_job_id", ""))
    brief_disposition = opportunity_brief.get("brief_disposition", "FURTHER_EVIDENCE_REQUIRED")
    derived = opportunity_brief.get("derived_assessments", {}) or {}
    blocking = opportunity_brief.get("blocking_factors", []) or []
    missing = opportunity_brief.get("missing_information", []) or []

    # Determine identity conflict from derived assessments
    if not identity_conflict_unresolved:
        identity_conflict_unresolved = bool(derived.get("identity_conflict", False))

    # Determine source restricted
    if not source_restricted:
        source_restricted = (
            brief_disposition == "SOURCE_RESTRICTED"
            or bool((opportunity_brief.get("source_trust") or {}).get("governance", {}).get("restricted"))
        )

    # Determine explicitly excluded
    if not explicitly_excluded:
        explicitly_excluded = brief_disposition == "EXCLUDED"

    readiness_state = determine_readiness_state(
        opportunity_brief,
        human_review_completed=human_review_completed,
        identity_conflict_unresolved=identity_conflict_unresolved,
        source_restricted=source_restricted,
        explicitly_excluded=explicitly_excluded,
        crm_import_approved=crm_import_approved,
    )

    # Build blocking reasons
    blocking_reasons = list(blocking)
    if identity_conflict_unresolved and "Identity conflict unresolved" not in blocking_reasons:
        blocking_reasons.append("Identity conflict unresolved — requires human review before outreach.")
    if source_restricted and "Source restricted" not in blocking_reasons:
        blocking_reasons.append("Source restricted — unapproved/unverified source evidence.")
    if explicitly_excluded and "Explicitly excluded" not in blocking_reasons:
        blocking_reasons.append("Explicitly excluded by client screening rule.")

    # Missing prerequisites
    missing_prerequisites = list(missing)
    if not human_review_completed and readiness_state not in ("EXCLUDED", "SOURCE_RESTRICTED"):
        missing_prerequisites.append("Human review not completed.")

    # Evidence IDs preserved check
    evidence_ids_preserved = True
    observed_facts = opportunity_brief.get("observed_facts", []) or []
    for fact in observed_facts:
        if not fact.get("evidence_id"):
            evidence_ids_preserved = False
            break

    return {
        "candidate_id": candidate_id,
        "research_job_id": research_job_id,
        "readiness_state": readiness_state,
        "authorization_level": "NOT_GRANTED",
        "blocking_reasons": blocking_reasons,
        "missing_prerequisites": missing_prerequisites,
        "evidence_ids_preserved": evidence_ids_preserved,
        "human_review_completed": human_review_completed,
        "identity_conflict_unresolved": identity_conflict_unresolved,
        "source_restricted": source_restricted,
        "explicitly_excluded": explicitly_excluded,
        "crm_import_approved": crm_import_approved,
        "crm_import_grants_outreach": False,
        "evaluated_at": _now(),
    }