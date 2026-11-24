"""Negative Screening engine (Lead Hunter V2 Stage 11, Command 018-R23).

Evidence-grounded screening to identify candidates that should be excluded,
held for manual verification, restricted, or allowed to continue.

UNKNOWN IS NOT A REJECTION. Conservative, deterministic, client-specific.
No network, no outreach, no CRM import, no fabricated facts.

Categories: CLIENT_EXCLUSION, ICP_HARD_MISMATCH, ENTITY_INTEGRITY,
EVIDENCE_INTEGRITY, SOURCE_GOVERNANCE, OTHER_RULES.

Outcomes: NO_CONFIRMED_EXCLUSIONS / EXCLUDED_BY_EXPLICIT_RULE /
REQUIRES_HUMAN_REVIEW / INSUFFICIENT_INFORMATION / SOURCE_RESTRICTED.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Optional

from app.models.research_candidate import ResearchCandidate
from app.models.research_evidence import ResearchEvidence
from app.services.research.evidence_refs import evidence_refs

NO_CONFIRMED_EXCLUSIONS = "NO_CONFIRMED_EXCLUSIONS"
EXCLUDED_BY_EXPLICIT_RULE = "EXCLUDED_BY_EXPLICIT_RULE"
REQUIRES_HUMAN_REVIEW = "REQUIRES_HUMAN_REVIEW"
INSUFFICIENT_INFORMATION = "INSUFFICIENT_INFORMATION"
SOURCE_RESTRICTED = "SOURCE_RESTRICTED"

MATCH = "MATCH"
MISMATCH = "MISMATCH"
UNKNOWN = "UNKNOWN"


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _norm(v: Optional[str]) -> str:
    return (v or "").strip().lower()


def screen_candidate(
    candidate: ResearchCandidate,
    evidence_rows: list[ResearchEvidence],
    *,
    icp_assessment: Optional[dict] = None,
    service_snapshot: Optional[dict] = None,
) -> dict[str, Any]:
    """Run negative screening. UNKNOWN is NOT a rejection.

    Returns a structured result with disposition, triggered rules, evidence
    references, and explicit limitations. Never infers outreach permission.
    """
    icp_assessment = icp_assessment or {}
    service_snapshot = service_snapshot or {}

    rules = []
    disposition = NO_CONFIRMED_EXCLUSIONS

    # A. CLIENT EXCLUSIONS (from service snapshot exclusions)
    exclusions = [ _norm(x) for x in (service_snapshot.get("exclusions") or []) ]
    blob = " ".join(
        str(x) for x in [candidate.industry, candidate.business_description, candidate.published_services] if x
    ).lower()
    for ex in exclusions:
        if ex and ex in blob:
            rules.append({
                "rule_id": f"client_exclusion:{ex}",
                "category": "CLIENT_EXCLUSION",
                "severity": "EXCLUDED",
                "fact": f"Candidate matches client exclusion '{ex}'",
                "status": "CONFIRMED_RULE_MATCH",
                # Rule-based conclusion from service snapshot exclusions;
                # no direct supporting observation -> no evidence_refs.
                "evidence_refs": [],
                "evidence_basis": "rule_based_no_direct_observation",
            })
            disposition = EXCLUDED_BY_EXPLICIT_RULE

    # B. ICP HARD MISMATCH (only when reliable evidence supports contradiction)
    icp_fit = icp_assessment.get("fit", UNKNOWN)
    if icp_fit == MISMATCH:
        rules.append({
            "rule_id": "icp_hard_mismatch",
            "category": "ICP_HARD_MISMATCH",
            "severity": "REVIEW",
            "fact": "ICP fit assessment is MISMATCH",
            "status": "UNVERIFIED_CONDITION",
            # Rule-based conclusion from ICP assessment; no direct supporting
            # observation -> no evidence_refs.
            "evidence_refs": [],
            "evidence_basis": "rule_based_no_direct_observation",
        })
        if disposition == NO_CONFIRMED_EXCLUSIONS:
            disposition = REQUIRES_HUMAN_REVIEW

    # D. EVIDENCE INTEGRITY
    if not evidence_rows:
        rules.append({
            "rule_id": "no_evidence",
            "category": "EVIDENCE_INTEGRITY",
            "severity": "REVIEW",
            "fact": "No source evidence available",
            "status": "INSUFFICIENT_DATA",
            "evidence_refs": [],
            "evidence_basis": "absence_of_observation",
        })
        if disposition == NO_CONFIRMED_EXCLUSIONS:
            disposition = INSUFFICIENT_INFORMATION
    else:
        outcomes = {ev.verification_outcome for ev in evidence_rows}
        if "conflicted" in outcomes or "disputed" in outcomes:
            rules.append({
                "rule_id": "conflicting_evidence",
                "category": "EVIDENCE_INTEGRITY",
                "severity": "REVIEW",
                "fact": "Conflicting material claims across sources",
                "status": "UNVERIFIED_CONDITION",
                "evidence_refs": evidence_refs(evidence_rows),
                "evidence_basis": "direct_observation",
            })
            if disposition == NO_CONFIRMED_EXCLUSIONS:
                disposition = REQUIRES_HUMAN_REVIEW

    # E. SOURCE GOVERNANCE
    for ev in evidence_rows:
        prov = (ev.source_classification or "").lower()
        if prov and "unapproved" in prov:
            rules.append({
                "rule_id": f"source_restricted:{ev.source_url}",
                "category": "SOURCE_GOVERNANCE",
                "severity": "RESTRICTED",
                "fact": "Evidence from unapproved source",
                "status": "SOURCE_RESTRICTION",
                "evidence_refs": evidence_refs([ev]),
                "evidence_basis": "direct_observation",
            })
            if disposition in (NO_CONFIRMED_EXCLUSIONS, INSUFFICIENT_INFORMATION):
                disposition = SOURCE_RESTRICTED

    return {
        "candidate_id": str(candidate.id),
        "research_job_id": candidate.research_job_id,
        "company_name": candidate.company_name,
        "evaluated_at": _now().isoformat(),
        "disposition": disposition,
        "rules": rules,
        "rule_count": len(rules),
        "note": (
            "Research screening only. UNKNOWN is not a rejection. No outreach permission. "
            "Synthetic fixtures are NOT real market data."
        ),
    }