"""Multi-Dimensional Qualification engine (Lead Hunter V2 Stage 10, Command 018-R22).

Determines whether a candidate deserves further research or human review.
This is NOT confirmation that the company wants to buy.

Produces SEPARATE, explainable dimensions (never a single false certainty):
- ICP FIT (from snapshot-based fit)
- EVIDENCE QUALITY
- SOURCE FRESHNESS
- BUSINESS NEED RELEVANCE (Stage 08)
- BUYER ROLE READINESS (Stage 09)
- PRELIMINARY RISK FACTORS

Outreach eligibility is reported separately as NOT GRANTED. No fabricated
intent, budget, contacts, or probabilities.

Research dispositions: RESEARCH_READY_FOR_REVIEW / FURTHER_VERIFICATION_REQUIRED /
INSUFFICIENT_INFORMATION / KNOWN_ICP_MISMATCH / RESEARCH_RESTRICTED.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Optional

from app.models.research_candidate import ResearchCandidate
from app.models.research_evidence import ResearchEvidence
from app.services.research.evidence_refs import evidence_refs

MATCH = "MATCH"
MISMATCH = "MISMATCH"
UNKNOWN = "UNKNOWN"

CLEAR = "CLEAR"
BLOCKED = "BLOCKED"
UNVERIFIED = "UNVERIFIED"

READY_FOR_REVIEW = "READY_FOR_REVIEW"
FURTHER_VERIFICATION_REQUIRED = "FURTHER_VERIFICATION_REQUIRED"
INSUFFICIENT_INFORMATION = "INSUFFICIENT_INFORMATION"
KNOWN_ICP_MISMATCH = "KNOWN_ICP_MISMATCH"
RESEARCH_RESTRICTED = "RESEARCH_RESTRICTED"


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _as_dt(v) -> Optional[datetime]:
    if v is None:
        return None
    if isinstance(v, datetime):
        return v if v.tzinfo else v.replace(tzinfo=timezone.utc)
    if isinstance(v, str):
        try:
            dt = datetime.fromisoformat(v.replace("Z", "+00:00"))
            return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)
        except ValueError:
            return None
    return None


def qualify_candidate(
    candidate: ResearchCandidate,
    evidence_rows: list[ResearchEvidence],
    *,
    icp_assessment: Optional[dict] = None,
    business_need: Optional[dict] = None,
    buyer_roles: Optional[dict] = None,
    icp_snapshot: Optional[dict] = None,
) -> dict[str, Any]:
    """Produce a multi-dimensional qualification assessment.

    Each dimension is separate and explainable. No single false certainty.
    Outreach eligibility is NOT GRANTED.
    """
    icp_assessment = icp_assessment or {}
    business_need = business_need or {}
    buyer_roles = buyer_roles or {}

    # A. ICP FIT
    icp_fit = icp_assessment.get("fit", UNKNOWN)
    icp_reasons = icp_assessment.get("reasons", [])

    # B. EVIDENCE QUALITY
    sources = {ev.source_url for ev in evidence_rows if ev.source_url}
    outcomes = {ev.verification_outcome for ev in evidence_rows}
    if not evidence_rows:
        evidence_quality = UNKNOWN
    elif "conflicted" in outcomes or "disputed" in outcomes:
        evidence_quality = "CONFLICTED"
    elif len(sources) >= 2:
        evidence_quality = "CORROBORATED"
    else:
        evidence_quality = "UNVERIFIED"

    # C. SOURCE FRESHNESS
    obs = [_as_dt(ev.observation_timestamp) for ev in evidence_rows if ev.observation_timestamp]
    obs = [d for d in obs if d]
    if not obs:
        freshness = UNKNOWN
    else:
        age = (_now() - max(obs)).days
        freshness = "CURRENT" if age <= 180 else "STALE"

    # D. BUSINESS NEED RELEVANCE
    need_status = business_need.get("status", UNKNOWN)
    need_hypotheses = business_need.get("hypothesis_count", 0)

    # E. BUYER ROLE READINESS
    role_status = buyer_roles.get("status", UNKNOWN)
    role_count = buyer_roles.get("role_count", 0)

    # F. PRELIMINARY RISK FACTORS
    risks = []
    if icp_assessment.get("exclusions"):
        risks.append("ICP exclusions detected")
    if evidence_quality in (UNKNOWN, "CONFLICTED"):
        risks.append("Evidence incomplete or conflicting")
    if freshness == UNKNOWN:
        risks.append("Observation date unknown")

    # Overall research disposition (categorical, not a fake certainty score).
    if icp_fit == MISMATCH:
        disposition = KNOWN_ICP_MISMATCH
    elif icp_fit == UNKNOWN and evidence_quality in (UNKNOWN, "UNVERIFIED"):
        disposition = INSUFFICIENT_INFORMATION
    elif risks and icp_fit != MATCH:
        disposition = FURTHER_VERIFICATION_REQUIRED
    elif icp_fit == MATCH and evidence_quality in ("CORROBORATED", "UNVERIFIED"):
        disposition = READY_FOR_REVIEW
    else:
        disposition = FURTHER_VERIFICATION_REQUIRED

    return {
        "candidate_id": str(candidate.id),
        "research_job_id": candidate.research_job_id,
        "company_name": candidate.company_name,
        "evidence_refs": evidence_refs(evidence_rows),
        "evaluated_at": _now().isoformat(),
        "dimensions": {
            "icp_fit": {"status": icp_fit, "reasons": icp_reasons},
            "evidence_quality": {"status": evidence_quality, "sources": len(sources)},
            "source_freshness": {"status": freshness},
            "business_need": {"status": need_status, "hypothesis_count": need_hypotheses},
            "buyer_role_readiness": {"status": role_status, "role_count": role_count},
            "preliminary_risk": {"factors": risks},
        },
        "disposition": disposition,
        "outreach_eligibility": "NOT GRANTED",
        "note": (
            "Research qualification only — NOT verified buying intent. "
            "ICP fit, evidence quality, freshness, need, and role evidence are separate dimensions. "
            "No outreach permission is granted. Synthetic fixtures are NOT real market data."
        ),
    }