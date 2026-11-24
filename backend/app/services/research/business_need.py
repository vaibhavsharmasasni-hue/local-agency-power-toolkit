"""Business Need Hypothesis engine (Lead Hunter V2 Stage 08, Command 018-R20).

Conservative, evidence-grounded hypotheses about whether available company
evidence suggests a potential business need relevant to the CLIENT'S ACTUAL
APPROVED SERVICES (from Business DNA). Pure derivation — no network, no
fabrication. Never claims confirmed demand, budget, buyer intent, or outreach
permission.

Keeps SEPARATE: company fact, observed event, business need hypothesis,
buyer role, buying intent, outreach permission. When evidence is insufficient,
ABSTAIN (INSUFFICIENT_EVIDENCE). UNKNOWN is a valid output.
"""

from __future__ import annotations

import hashlib
from datetime import datetime, timezone
from typing import Any, Optional

from app.models.research_candidate import ResearchCandidate
from app.models.research_evidence import ResearchEvidence
from app.services.research.evidence_refs import evidence_refs

# Hypothesis statuses
SUPPORTED_HYPOTHESIS = "SUPPORTED_HYPOTHESIS"
WEAK_HYPOTHESIS = "WEAK_HYPOTHESIS"
INSUFFICIENT_EVIDENCE = "INSUFFICIENT_EVIDENCE"
CONFLICTED_EVIDENCE = "CONFLICTED_EVIDENCE"
NOT_APPLICABLE = "NOT_APPLICABLE"


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _norm(v: Optional[str]) -> str:
    return (v or "").strip().lower()


def _hypothesis_id(candidate_id: str, service: str) -> str:
    raw = f"{candidate_id}|{service}"
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:32]


def _candidate_services(candidate: ResearchCandidate, evidence_rows: list[ResearchEvidence]) -> str:
    """Aggregate candidate business activities/services from stored data."""
    blob_parts = [
        candidate.industry or "",
        candidate.business_description or "",
        candidate.published_services or "",
    ]
    for ev in evidence_rows:
        blob_parts.append(ev.fact_supported or "")
    return " ".join(p for p in blob_parts if p).lower()


_GENERIC_TOKENS = {"services", "service", "company", "solutions", "solution", "business", "the", "and", "for", "with"}


def _match_service(client_services: list[str], candidate_blob: str) -> list[str]:
    """Return client services whose meaningful keywords appear in the candidate blob."""
    matched = []
    for svc in client_services:
        svc_l = _norm(svc)
        if not svc_l:
            continue
        # Keyword match: any meaningful (non-generic) token of the service present.
        tokens = [t for t in svc_l.replace(",", " ").split() if len(t) > 3 and t not in _GENERIC_TOKENS]
        if any(t in candidate_blob for t in tokens):
            matched.append(svc)
    return matched


def assess_business_need(
    candidate: ResearchCandidate,
    evidence_rows: list[ResearchEvidence],
    *,
    client_services: list[str],
    icp_snapshot: Optional[dict] = None,
) -> dict[str, Any]:
    """Generate conservative business-need hypotheses for a candidate.

    Hypotheses are grounded ONLY in stored candidate/evidence data matched
    against the client's approved services. Never asserts demand, budget,
    buyer intent, or outreach permission.
    """
    candidate_blob = _candidate_services(candidate, evidence_rows)
    matched_services = _match_service(client_services, candidate_blob)

    hypotheses: list[dict[str, Any]] = []

    if not client_services:
        status = INSUFFICIENT_EVIDENCE
        reason = "No client services configured (Business DNA missing); cannot form a need hypothesis."
        matched_services = []
    elif not candidate_blob:
        status = INSUFFICIENT_EVIDENCE
        reason = "No candidate business evidence available; cannot form a need hypothesis."
    else:
        status = SUPPORTED_HYPOTHESIS if matched_services else NOT_APPLICABLE
        reason = (
            f"Candidate evidence references client-relevant services: {matched_services}."
            if matched_services
            else "No client-relevant service keywords found in candidate evidence."
        )

    for svc in matched_services:
        hypotheses.append({
            "hypothesis_id": _hypothesis_id(str(candidate.id), svc),
            "candidate_id": str(candidate.id),
            "research_job_id": candidate.research_job_id,
            "client_service": svc,
            "proposed_need": f"Candidate evidence suggests possible relevance to {svc}.",
            "supporting_evidence": [ev.source_url for ev in evidence_rows],
            "evidence_refs": evidence_refs(evidence_rows),
            "status": status,
            "reasoning": reason,
            "counter_evidence": "No evidence confirms active demand or budget.",
            "missing_information": ["Buying intent", "Budget", "Decision timeline", "Contact authority"],
            "verification_questions": [
                f"Does the company currently use or need {svc}?",
                "Who owns this decision?",
            ],
            "note": "Hypothesis only — NOT confirmed demand, buying intent, or outreach permission.",
        })

    return {
        "candidate_id": str(candidate.id),
        "company_name": candidate.company_name,
        "client_services": client_services,
        "matched_services": matched_services,
        "hypotheses": hypotheses,
        "hypothesis_count": len(hypotheses),
        "status": status if not hypotheses else hypotheses[0]["status"],
        "assessed_at": _now().isoformat(),
        "distinctions": {
            "company_fact": "Resolved candidate attributes",
            "observed_event": "From Stage 07 signals",
            "business_need_hypothesis": "Possibility grounded in evidence",
            "buyer_intent": "UNKNOWN — never inferred",
            "outreach_permission": "NOT GRANTED",
        },
        "note": (
            "Hypotheses are derived from stored evidence matched to client services. "
            "No demand, budget, buying intent, or outreach permission is asserted. "
            "Synthetic fixtures are NOT real market data."
        ),
    }