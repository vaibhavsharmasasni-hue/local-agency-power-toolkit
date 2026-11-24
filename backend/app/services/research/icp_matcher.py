"""Explainable ICP match engine (Lead Hunter V2, Command 018-R14-R3).

Deterministic, auditable candidate-to-ICP assessment using actual candidate
attributes and the saved job ICP snapshot. Three-valued per criterion:
MATCH / MISMATCH / UNKNOWN.

Configurable requirements (per-ICP ``required_criteria`` list):
- A criterion listed as required: UNKNOWN blocks overall confirmed MATCH;
  MISMATCH is a mismatch.
- A criterion NOT listed (optional): UNKNOWN is a visible warning only and
  does not block MATCH.

Exclusion clearance (independent of fit):
- BLOCKED: a configured negative-fit exclusion is positively detected.
- UNVERIFIED: available evidence does not establish whether exclusions apply.
- CLEAR: no negative criteria configured, OR evidence adequately supports
  non-applicability (conservative: only CLEAR when there are no negative
  criteria to evaluate).

Research decision (internal classification only, NOT contact permission):
- REJECT if fit MISMATCH or exclusion BLOCKED
- READY_FOR_REVIEW if fit MATCH and exclusion CLEAR
- NEEDS_RESEARCH otherwise (UNKNOWN fit or UNVERIFIED exclusion)

Pure functions over plain data — no DB, no network. Never invents buying
intent, employee counts, revenue, or outreach eligibility.
"""

from __future__ import annotations

from typing import Any, Optional

MATCH = "MATCH"
MISMATCH = "MISMATCH"
UNKNOWN = "UNKNOWN"

CLEAR = "CLEAR"
BLOCKED = "BLOCKED"
UNVERIFIED = "UNVERIFIED"

READY_FOR_REVIEW = "READY_FOR_REVIEW"
NEEDS_RESEARCH = "NEEDS_RESEARCH"
REJECT = "REJECT"

# Default: which criteria are required if the ICP does not specify.
DEFAULT_REQUIRED = {"industry", "geography"}

VALID_REQUIRED = {"industry", "geography", "size", "business_activity", "positive_fit"}


def _norm(v: Optional[str]) -> str:
    return (v or "").strip().lower()


def _ci_contains(haystack: Optional[str], needle: str) -> bool:
    return _norm(needle) in _norm(haystack) if needle else True


def _assess_list_condition(target: list[str], candidate_value: Optional[str]) -> str:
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


def _assess_exclusion(target: list[str], candidate_blob: str, industry: Optional[str]) -> tuple[str, list[str]]:
    """Return (clearance, detected_exclusions).

    - No negative criteria -> CLEAR (nothing to exclude).
    - Detected exclusion -> BLOCKED.
    - Evidence present but not detected -> UNVERIFIED (absence not proven).
    - No evidence -> UNVERIFIED.
    """
    if not target:
        return CLEAR, []
    if not candidate_blob and not industry:
        return UNVERIFIED, []
    detected = [
        ex for ex in target
        if _ci_contains(candidate_blob, ex) or _ci_contains(industry, ex)
    ]
    if detected:
        return BLOCKED, detected
    return UNVERIFIED, []


def _derive_decision(fit: str, clearance: str) -> str:
    if fit == MISMATCH or clearance == BLOCKED:
        return REJECT
    if fit == MATCH and clearance == CLEAR:
        return READY_FOR_REVIEW
    return NEEDS_RESEARCH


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
            "exclusion": UNVERIFIED,
            "exclusions": [],
            "missing_evidence": ["No ICP configured"],
            "warnings": [],
            "decision": NEEDS_RESEARCH,
        }

    # Determine required set: explicit ICP required_criteria, else default.
    required_cfg = snapshot.get("required_criteria")
    if required_cfg:
        required_set = {c for c in required_cfg if c in VALID_REQUIRED}
    else:
        required_set = set(DEFAULT_REQUIRED)

    criteria: dict[str, str] = {}
    reasons: list[str] = []
    warnings: list[str] = []

    industry = candidate.get("industry")
    region = candidate.get("region") or candidate.get("city")
    candidate_blob = " ".join(
        str(x) for x in [candidate.get("business_description"), candidate.get("published_services")] if x
    )

    # 1. Industry
    icp_industries = snapshot.get("target_industries") or []
    criteria["industry"] = _assess_list_condition(icp_industries, industry)
    reasons.append(f"Industry '{industry or '—'}' vs ICP {icp_industries or '—'}: {criteria['industry']}")

    # 2. Geography
    icp_geo = snapshot.get("target_geography") or []
    criteria["geography"] = _assess_list_condition(icp_geo, region)
    reasons.append(f"Geography '{region or '—'}' vs ICP {icp_geo or '—'}: {criteria['geography']}")

    # 3. Size
    candidate_size = candidate.get("company_size")
    icp_sizes = snapshot.get("size_bands") or []
    criteria["size"] = _assess_list_condition(icp_sizes, candidate_size)
    if criteria["size"] == UNKNOWN and "size" not in required_set:
        warnings.append("Company size not available in candidate evidence (optional criterion).")

    # 4. Business activity
    icp_activities = snapshot.get("business_activities") or []
    criteria["business_activity"] = _assess_list_condition(icp_activities, candidate_blob)
    if criteria["business_activity"] == UNKNOWN and "business_activity" not in required_set:
        warnings.append("Business activity not matched in available evidence (optional criterion).")

    # 5. Positive fit
    icp_positive = snapshot.get("positive_fit") or []
    criteria["positive_fit"] = _assess_positive_fit(icp_positive, candidate_blob)
    if icp_positive and criteria["positive_fit"] == UNKNOWN and "positive_fit" not in required_set:
        warnings.append("Positive-fit criteria not confirmed (optional criterion).")

    # 6. Exclusion clearance (independent of fit)
    icp_negative = snapshot.get("negative_fit") or []
    exclusion, exclusions = _assess_exclusion(icp_negative, candidate_blob, industry)
    if exclusion == BLOCKED:
        reasons.append(f"Excluded by ICP negative criteria: {exclusions}")
    elif icp_negative:
        reasons.append("No exclusion detected in available evidence (absence NOT proven).")

    # Overall fit: MISMATCH if any criterion MISMATCH; UNKNOWN if any REQUIRED
    # criterion is UNKNOWN; MATCH only if all required criteria MATCH.
    # A criterion is REQUIRED only if it is in the required set AND the ICP
    # actually specifies target values for that dimension.
    specified = {
        "industry": bool(snapshot.get("target_industries")),
        "geography": bool(snapshot.get("target_geography")),
        "size": bool(snapshot.get("size_bands")),
        "business_activity": bool(snapshot.get("business_activities")),
        "positive_fit": bool(snapshot.get("positive_fit")),
    }
    values = list(criteria.values())
    required_status = {
        k: criteria[k] for k in required_set if k in criteria and specified.get(k)
    }

    if MISMATCH in values or exclusion == BLOCKED:
        fit = MISMATCH
    elif any(v == UNKNOWN for v in required_status.values()):
        fit = UNKNOWN
    elif required_status and all(v == MATCH for v in required_status.values()):
        fit = MATCH
    else:
        fit = MATCH if MATCH in values and MISMATCH not in values else UNKNOWN

    decision = _derive_decision(fit, exclusion)
    missing_evidence = [k for k, v in criteria.items() if v == UNKNOWN]

    return {
        "fit": fit,
        "criteria": criteria,
        "required": required_status,
        "reasons": reasons,
        "exclusion": exclusion,
        "exclusions": exclusions,
        "missing_evidence": missing_evidence,
        "warnings": warnings,
        "decision": decision,
    }