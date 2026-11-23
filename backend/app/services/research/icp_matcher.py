"""Explainable ICP match engine (Lead Hunter V2, Command 018-R14-R2).

Deterministic, auditable candidate-to-ICP assessment using actual candidate
attributes and the saved job ICP snapshot. Three-valued per criterion:
MATCH / MISMATCH / UNKNOWN. UNKNOWN never becomes MATCH or MISMATCH.

Semantics (tightened per R14-R2):
- REQUIRED criteria (ICP target_industries / target_geography when specified):
  a candidate must genuinely satisfy them. A required UNKNOWN prevents an
  overall confirmed MATCH (it becomes UNKNOWN, not MATCH).
- OPTIONAL criteria (size, business activity, positive-fit): UNKNOWN is an
  informational warning only and does not block a MATCH.
- Negative-fit: an actually-detected exclusion => MISMATCH. No exclusion
  found in available evidence => NOT proven absent (UNKNOWN, "not detected in
  available evidence"), never a clean "cleared".

This module is pure functions over plain data — no DB, no network. It never
invents buying intent, employee counts, revenue, or outreach eligibility.
"""

from __future__ import annotations

from typing import Any, Optional

MATCH = "MATCH"
MISMATCH = "MISMATCH"
UNKNOWN = "UNKNOWN"

# Criteria that, when specified by the ICP, are REQUIRED for a confirmed match.
REQUIRED_KEYS = {"industry", "geography"}
OPTIONAL_KEYS = {"size", "business_activity", "positive_fit"}


def _norm(v: Optional[str]) -> str:
    return (v or "").strip().lower()


def _ci_contains(haystack: Optional[str], needle: str) -> bool:
    return _norm(needle) in _norm(haystack) if needle else True


def _assess_list_condition(target: list[str], candidate_value: Optional[str]) -> str:
    """Candidate scalar vs ICP list of acceptable values.

    - Empty ICP list -> UNKNOWN (no criterion to evaluate)
    - Candidate value missing -> UNKNOWN
    - Matches any (case-insensitive substring) -> MATCH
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


def _assess_negative_fit(
    target: list[str], candidate_blob: str, industry: Optional[str]
) -> tuple[str, list[str]]:
    """Three-valued negative-fit assessment.

    Returns (status, detected_exclusions):
    - Empty ICP negative list -> UNKNOWN (no exclusion criterion)
    - No candidate evidence -> UNKNOWN (cannot evaluate)
    - Exclusion detected in evidence -> MISMATCH + list
    - Evidence present, no exclusion detected -> UNKNOWN (absence NOT proven)
    """
    if not target:
        return UNKNOWN, []
    if not candidate_blob and not industry:
        return UNKNOWN, []
    detected = [
        ex for ex in target
        if _ci_contains(candidate_blob, ex) or _ci_contains(industry, ex)
    ]
    if detected:
        return MISMATCH, detected
    # Evidence available but exclusion not found -> absence not proven.
    return UNKNOWN, []


def assess_candidate(
    candidate: dict[str, Any],
    snapshot: Optional[dict[str, Any]],
) -> dict[str, Any]:
    """Assess a candidate against an ICP snapshot. Returns an explainable dict."""
    if not snapshot:
        return {
            "fit": UNKNOWN,
            "criteria": {},
            "required": {},
            "reasons": ["No ICP snapshot linked to this job."],
            "exclusions": [],
            "missing_evidence": ["No ICP configured"],
            "warnings": [],
        }

    criteria: dict[str, str] = {}
    reasons: list[str] = []
    warnings: list[str] = []

    industry = candidate.get("industry")
    region = candidate.get("region") or candidate.get("city")
    candidate_blob = " ".join(
        str(x) for x in [candidate.get("business_description"), candidate.get("published_services")] if x
    )

    # 1. Industry (REQUIRED if ICP specifies)
    icp_industries = snapshot.get("target_industries") or []
    criteria["industry"] = _assess_list_condition(icp_industries, industry)
    reasons.append(f"Industry '{industry or '—'}' vs ICP {icp_industries or '—'}: {criteria['industry']}")

    # 2. Geography (REQUIRED if ICP specifies)
    icp_geo = snapshot.get("target_geography") or []
    criteria["geography"] = _assess_list_condition(icp_geo, region)
    reasons.append(f"Geography '{region or '—'}' vs ICP {icp_geo or '—'}: {criteria['geography']}")

    # 3. Size (OPTIONAL) — candidate has no size field => UNKNOWN (warning only)
    candidate_size = candidate.get("company_size")
    icp_sizes = snapshot.get("size_bands") or []
    criteria["size"] = _assess_list_condition(icp_sizes, candidate_size)
    if criteria["size"] == UNKNOWN:
        warnings.append("Company size not available in candidate evidence (optional criterion).")

    # 4. Business activity (OPTIONAL)
    icp_activities = snapshot.get("business_activities") or []
    criteria["business_activity"] = _assess_list_condition(icp_activities, candidate_blob)
    if criteria["business_activity"] == UNKNOWN:
        warnings.append("Business activity not matched in available evidence (optional criterion).")

    # 5. Positive fit (OPTIONAL)
    icp_positive = snapshot.get("positive_fit") or []
    criteria["positive_fit"] = _assess_positive_fit(icp_positive, candidate_blob)
    if icp_positive and criteria["positive_fit"] == UNKNOWN:
        warnings.append("Positive-fit criteria not confirmed in available evidence (optional).")

    # 6. Negative fit (three-valued)
    icp_negative = snapshot.get("negative_fit") or []
    criteria["negative_fit"], exclusions = _assess_negative_fit(icp_negative, candidate_blob, industry)
    if exclusions:
        reasons.append(f"Excluded by ICP negative criteria: {exclusions}")
    elif icp_negative:
        reasons.append("No exclusion detected in available evidence (absence NOT proven).")

    # Required criteria = those the ICP actually specifies.
    required_keys = [
        k for k in REQUIRED_KEYS
        if (snapshot.get("target_industries") if k == "industry" else snapshot.get("target_geography"))
    ]

    # Overall derivation:
    # - MISMATCH if any criterion MISMATCH or exclusion detected
    # - UNKNOWN if any REQUIRED criterion is UNKNOWN (cannot confirm)
    # - MATCH only if all REQUIRED criteria MATCH (and none MISMATCH/UNKNOWN)
    values = list(criteria.values())
    required_status = {k: criteria[k] for k in required_keys}

    if exclusions or MISMATCH in values:
        overall = MISMATCH
    elif any(v == UNKNOWN for v in required_status.values()):
        overall = UNKNOWN
    elif required_keys and all(required_status[k] == MATCH for k in required_keys):
        overall = MATCH
    else:
        # No required criteria specified; fall back to any positive MATCH.
        overall = MATCH if MATCH in values and MISMATCH not in values else UNKNOWN

    missing_evidence = [k for k, v in criteria.items() if v == UNKNOWN]

    return {
        "fit": overall,
        "criteria": criteria,
        "required": required_status,
        "reasons": reasons,
        "exclusions": exclusions,
        "missing_evidence": missing_evidence,
        "warnings": warnings,
    }