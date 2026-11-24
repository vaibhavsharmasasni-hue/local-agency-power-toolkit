"""Buyer Role Mapping engine (Lead Hunter V2 Stage 09, Command 018-R21).

Conservative, evidence-grounded ROLE mapping — NOT personal contact discovery.
Suggests which ORGANIZATIONAL ROLES may need consulting based on client
services + candidate context. Never infers a real person exists, never invents
names/emails/phones, never grants outreach permission.

Keeps SEPARATE: organizational relevance vs person identification vs buying
authority vs outreach permission. Abstains when evidence is insufficient.
"""

from __future__ import annotations

import hashlib
from datetime import datetime, timezone
from typing import Any, Optional

from app.models.research_candidate import ResearchCandidate
from app.models.research_evidence import ResearchEvidence
from app.services.research.evidence_refs import evidence_refs

# Role statuses
ROLE_TO_INVESTIGATE = "ROLE_TO_INVESTIGATE"
ROLE_SUPPORTED_BY_EVIDENCE = "ROLE_SUPPORTED_BY_EVIDENCE"
ROLE_NOT_ESTABLISHED = "ROLE_NOT_ESTABLISHED"
INSUFFICIENT_INFORMATION = "INSUFFICIENT_INFORMATION"

# Role categories
ROLE_OWNER = "Potential business owner/sponsor"
ROLE_FUNCTIONAL = "Potential functional decision role"
ROLE_OPERATIONAL = "Potential operational evaluator"
ROLE_FINANCE = "Potential finance/procurement reviewer"
ROLE_TECHNICAL = "Potential technical evaluator"
ROLE_UNKNOWN = "Unknown / needs verification"

# Service → candidate organizational roles to investigate (conservative).
SERVICE_ROLE_RULES: dict[str, list[dict[str, str]]] = {
    "payroll": [
        {"role": "HR leadership", "category": ROLE_FUNCTIONAL, "rationale": "Payroll is typically owned by HR leadership."},
        {"role": "Finance leadership", "category": ROLE_FINANCE, "rationale": "Payroll has a finance/budget dimension."},
    ],
    "staffing": [
        {"role": "Talent Acquisition leadership", "category": ROLE_FUNCTIONAL, "rationale": "Staffing relates to talent acquisition."},
        {"role": "HR leadership", "category": ROLE_FUNCTIONAL, "rationale": "Staffing is an HR concern."},
    ],
    "crm": [
        {"role": "Sales leadership", "category": ROLE_FUNCTIONAL, "rationale": "CRM is typically owned by sales leadership."},
        {"role": "IT leadership", "category": ROLE_TECHNICAL, "rationale": "CRM involves IT/technical evaluation."},
    ],
    "software": [
        {"role": "IT leadership", "category": ROLE_TECHNICAL, "rationale": "Software adoption involves IT evaluation."},
    ],
}

_GENERIC_TOKENS = {"services", "service", "company", "solutions", "business", "the", "and", "for", "with", "systems"}


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _norm(v: Optional[str]) -> str:
    return (v or "").strip().lower()


def _role_id(candidate_id: str, role: str) -> str:
    return hashlib.sha256(f"{candidate_id}|{role}".encode("utf-8")).hexdigest()[:32]


def _match_services(client_services: list[str], candidate_blob: str) -> list[str]:
    matched = []
    for svc in client_services:
        tokens = [t for t in _norm(svc).replace(",", " ").split() if len(t) > 3 and t not in _GENERIC_TOKENS]
        if any(t in candidate_blob for t in tokens):
            matched.append(svc)
    return matched


def _roles_for_services(services: list[str]) -> list[dict[str, str]]:
    """Map matched services to candidate organizational roles to investigate."""
    roles: list[dict[str, str]] = []
    seen: set[str] = set()
    for svc in services:
        key = _norm(svc)
        for rule_key, rule_roles in SERVICE_ROLE_RULES.items():
            if rule_key in key:
                for r in rule_roles:
                    if r["role"] not in seen:
                        seen.add(r["role"])
                        roles.append(r)
    return roles


def assess_buyer_roles(
    candidate: ResearchCandidate,
    evidence_rows: list[ResearchEvidence],
    *,
    client_services: list[str],
    icp_snapshot: Optional[dict] = None,
) -> dict[str, Any]:
    """Suggest organizational roles to investigate for a candidate.

    Conservative, deterministic, evidence-grounded. Never identifies a real
    person, never invents contacts, never grants outreach permission.
    """
    blob_parts = [
        candidate.industry or "",
        candidate.business_description or "",
        candidate.published_services or "",
    ]
    for ev in evidence_rows:
        blob_parts.append(ev.fact_supported or "")
    candidate_blob = " ".join(p for p in blob_parts if p).lower()

    matched_services = _match_services(client_services, candidate_blob)
    role_rules = _roles_for_services(matched_services)

    roles_out: list[dict[str, Any]] = []
    for r in role_rules:
        roles_out.append({
            "role_id": _role_id(str(candidate.id), r["role"]),
            "candidate_id": str(candidate.id),
            "research_job_id": candidate.research_job_id,
            "role_category": r["category"],
            "suggested_role": r["role"],
            "rationale": r["rationale"],
            "supporting_evidence": [ev.source_url for ev in evidence_rows],
            "evidence_refs": evidence_refs(evidence_rows),
            "verification_status": ROLE_TO_INVESTIGATE,
            "missing_information": ["Org structure", "Role holder identity", "Decision authority"],
            "note": "Role hypothesis only — NOT a verified person, contact, or buying authority. No outreach permission.",
        })

    if not client_services:
        status = INSUFFICIENT_INFORMATION
    elif not candidate_blob:
        status = INSUFFICIENT_INFORMATION
    elif roles_out:
        status = ROLE_TO_INVESTIGATE
    else:
        status = ROLE_NOT_ESTABLISHED

    return {
        "candidate_id": str(candidate.id),
        "company_name": candidate.company_name,
        "client_services": client_services,
        "matched_services": matched_services,
        "roles": roles_out,
        "role_count": len(roles_out),
        "status": status,
        "assessed_at": _now().isoformat(),
        "distinctions": {
            "organizational_relevance": "Roles that MAY be relevant",
            "person_identification": "NOT performed — no names/emails/phones",
            "buying_authority": "NOT established",
            "outreach_permission": "NOT GRANTED",
        },
        "note": "Role hypotheses are derived from stored evidence matched to client services. No real person, contact, or buying authority is asserted. Synthetic fixtures are NOT real market data.",
    }