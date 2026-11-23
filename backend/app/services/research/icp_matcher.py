"""Explainable ICP match engine (Lead Hunter V2 Stage 04/05, Command 018-R14-R1).

Deterministic, auditable candidate-to-ICP assessment using actual candidate
attributes and the saved job ICP snapshot. Three-valued per criterion:
MATCH / MISMATCH / UNKNOWN. UNKNOWN never becomes MATCH or MISMATCH.

This module is pure functions over plain data (candidate attributes + snapshot
dict) — no DB access, no network. It never invents buying intent, employee
counts, revenue, or outreach eligibility.
"""

from __future__ import annotations

from typing import Any, Optional

MATCH = "MATCH"
MISMATCH = "MISMATCH"
UNKNOWN = "UNKNOWN"


def _norm(v: Optional[str]) -> str:
    return (v or "").strip().lower()


def _ci_contains(haystack: Optional[str], needle: str) -> bool:
    return _norm(needle) in _norm(haystack) if needle else True


def _assess_list_condition(
    target: list[str],
    candidate_value: Optional[str],
) -> str:
    """Assess a candidate scalar against an ICP list of acceptable values.

    - Empty ICP list -> UNKNOWN (no criterion to evaluate)
    - Candidate value missing -> UNKNOWN
    - Candidate matches any (case-insensitive substring) -> MATCH
    - Otherwise -> MISMATCH
    """
    if not target:
        return UNKNOWN
    if not candidate_value:
        return UNKNOWN
    for t in target:
        if _ci_contains(candidate_value, t):
            return MATCH
    return MISMATCH


def _assess_positive_fit(target: list[str], candidate_blob: str) -> str:
    """Positive-fit criteria: all present -> MATCH; none -> UNKNOWN; some -> MISMATCH?"""
    if not target:
        return UNKNOWN
    if not candidate_blob:
        return UNKNOWN
    matched = [t for t in target if _ci_contains(candidate_blob, t)]
    if len(matched) == len(target):
        return MATCH
    if not matched:
        return UNKNOWN
    return MISMATCH


def assess_candidate(
    candidate: dict[str, Any],
    snapshot: Optional[dict[str, Any]],
) -> dict[str, Any]:
    """Assess a candidate against an ICP snapshot. Returns an explainable dict.

    The candidate dict uses ResearchCandidate attribute names (industry, region,
    city, business_description, published_services, ...). The snapshot is the
    immutable ICP snapshot captured at job creation.
    """
    if not snapshot:
        return {
            "fit": UNKNOWN,
            "criteria": {},
            "reasons": ["No ICP snapshot linked to this job."],
            "exclusions": [],
            "missing_evidence": ["No ICP configured"],
        }

    criteria: dict[str, str] = {}
    reasons: list[str] = []

    # 1. Industry fit
    industry = candidate.get("industry")
    icp_industries = snapshot.get("target_industries") or []
    criteria["industry"] = _assess_list_condition(icp_industries, industry)
    reasons.append(f"Industry '{industry or '—'}' vs ICP {icp_industries or '—'}: {criteria['industry']}")

    # 2. Geography fit (region/state/city)
    region = candidate.get("region") or candidate.get("city")
    icp_geo = snapshot.get("target_geography") or []
    criteria["geography"] = _assess_list_condition(icp_geo, region)
    reasons.append(f"Geography '{region or '—'}' vs ICP {icp_geo or '—'}: {criteria['geography']}")

    # 3. Company-size fit (size_bands) — candidate has no size field => UNKNOWN
    candidate_size = candidate.get("company_size")
    icp_sizes = snapshot.get("size_bands") or []
    criteria["size"] = _assess_list_condition(icp_sizes, candidate_size)
    if not candidate_size:
        reasons.append("Company size not available in candidate evidence: UNKNOWN")

    # 4. Business category / characteristic fit (services/description)
    candidate_blob = " ".join(
        str(x) for x in [candidate.get("business_description"), candidate.get("published_services")] if x
    )
    icp_activities = snapshot.get("business_activities") or []
    criteria["business_activity"] = _assess_list_condition(icp_activities, candidate_blob)
    reasons.append(f"Business activity match against ICP {icp_activities or '—'}: {criteria['business_activity']}")

    # 5. Positive fit
    icp_positive = snapshot.get("positive_fit") or []
    criteria["positive_fit"] = _assess_positive_fit(icp_positive, candidate_blob)
    if icp_positive:
        reasons.append(f"Positive-fit criteria {icp_positive}: {criteria['positive_fit']}")

    # 6. Negative fit / exclusions
    icp_negative = snapshot.get("negative_fit") or []
    exclusions = []
    for ex in icp_negative:
        if _ci_contains(candidate_blob, ex) or _ci_contains(industry, ex):
            exclusions.append(ex)
    criteria["negative_fit"] = MISMATCH if exclusions else (MATCH if icp_negative else UNKNOWN)
    if exclusions:
        reasons.append(f"Excluded by ICP negative criteria: {exclusions}")

    # Overall fit: MISMATCH if any criterion is MISMATCH or exclusion hit;
    # MATCH if all evaluable criteria MATCH (and none MISMATCH); else UNKNOWN.
    values = list(criteria.values())
    if exclusions or MISMATCH in values:
        overall = MISMATCH
    elif values and all(v == MATCH for v in values if v != UNKNOWN) and MATCH in values:
        overall = MATCH
    else:
        overall = UNKNOWN

    missing_evidence = [
        name for name, v in criteria.items() if v == UNKNOWN
    ]

    return {
        "fit": overall,
        "criteria": criteria,
        "reasons": reasons,
        "exclusions": exclusions,
        "missing_evidence": missing_evidence,
    }