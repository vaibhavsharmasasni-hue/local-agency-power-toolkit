"""Explainable opportunity prioritization service (Lead Hunter V2 Stage 13, Command 018-R27).

Produces a transparent, categorical research priority for each candidate by
independently evaluating research dimensions derived ONLY from stored
candidate/evidence data and prior Lead Hunter stage results.

No network. No LLM. No buying-intent inference. No outreach permission.
No CRM writes. Pure derivation over existing stage outputs.

Policy version: 1.0 (documented below; scores are NOT probabilities).

Dispositions (ordered by precedence, highest first):
  EXCLUDED_BY_EXPLICIT_RULE   - explicit client exclusion (cannot be overridden)
  SOURCE_RESTRICTED           - unapproved/restricted source evidence (cannot become HIGH)
  HUMAN_REVIEW_REQUIRED       - material identity conflict / unresolved identity
  FURTHER_EVIDENCE_REQUIRED   - insufficient evidence to support a priority
  HIGH_RESEARCH_PRIORITY      - all high-priority conditions satisfied
  STANDARD_RESEARCH_PRIORITY  - default actionable research target
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Optional

# ---------------------------------------------------------------------------
# Policy version
# ---------------------------------------------------------------------------

PRIORITY_POLICY_VERSION = "1.0"

# ---------------------------------------------------------------------------
# Disposition constants (repository-compatible naming)
# ---------------------------------------------------------------------------

HIGH_RESEARCH_PRIORITY = "HIGH_RESEARCH_PRIORITY"
STANDARD_RESEARCH_PRIORITY = "STANDARD_RESEARCH_PRIORITY"
FURTHER_EVIDENCE_REQUIRED = "FURTHER_EVIDENCE_REQUIRED"
HUMAN_REVIEW_REQUIRED = "HUMAN_REVIEW_REQUIRED"
EXCLUDED_BY_EXPLICIT_RULE = "EXCLUDED_BY_EXPLICIT_RULE"
SOURCE_RESTRICTED = "SOURCE_RESTRICTED"

# ---------------------------------------------------------------------------
# Dimension value constants (three-valued where appropriate)
# ---------------------------------------------------------------------------

MATCH = "MATCH"
MISMATCH = "MISMATCH"
UNKNOWN = "UNKNOWN"

CLEAR = "CLEAR"
BLOCKED = "BLOCKED"
UNVERIFIED = "UNVERIFIED"

CORROBORATED = "CORROBORATED"
CONFLICTED = "CONFLICTED"

CURRENT = "CURRENT"
STALE = "STALE"
FRESHNESS_UNKNOWN = "FRESHNESS_UNKNOWN"
REQUIRES_HUMAN_REVIEW = "REQUIRES_HUMAN_REVIEW"

SUPPORTED_HYPOTHESIS = "SUPPORTED_HYPOTHESIS"
WEAK_HYPOTHESIS = "WEAK_HYPOTHESIS"
INSUFFICIENT_EVIDENCE = "INSUFFICIENT_EVIDENCE"
CONFLICTED_EVIDENCE = "CONFLICTED_EVIDENCE"
NOT_APPLICABLE = "NOT_APPLICABLE"

ROLE_TO_INVESTIGATE = "ROLE_TO_INVESTIGATE"
ROLE_SUPPORTED_BY_EVIDENCE = "ROLE_SUPPORTED_BY_EVIDENCE"
ROLE_NOT_ESTABLISHED = "ROLE_NOT_ESTABLISHED"
INSUFFICIENT_INFORMATION = "INSUFFICIENT_INFORMATION"

CONFIRMED_SAME_ENTITY = "CONFIRMED_SAME_ENTITY"
POSSIBLE_DUPLICATE = "POSSIBLE_DUPLICATE"
IDENTITY_CONFLICT = "IDENTITY_CONFLICT"
DISTINCT_ENTITIES = "DISTINCT_ENTITIES"

NOT_GRANTED = "NOT GRANTED"

# Default bounded cohort size (matches entity-graph cap).
DEFAULT_CANDIDATE_LIMIT = 200


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _iso(dt: Optional[datetime]) -> Optional[str]:
    return dt.isoformat() if dt else None


# ---------------------------------------------------------------------------
# Dimension assessment helpers (each dimension independent)
# ---------------------------------------------------------------------------

def _icp_relevance(icp_assessment: Optional[dict[str, Any]]) -> dict[str, Any]:
    """A. ICP relevance — from the job's immutable ICP snapshot assessment.

    Independent dimension. MATCH/MISMATCH/UNKNOWN; never a probability.
    """
    icp_assessment = icp_assessment or {}
    fit = icp_assessment.get("fit", UNKNOWN)
    exclusion = icp_assessment.get("exclusion", UNVERIFIED)
    reasons = icp_assessment.get("reasons", [])
    missing = icp_assessment.get("missing_evidence", [])

    if fit == MATCH and exclusion == CLEAR:
        level = "HIGH"
    elif fit == MATCH and exclusion in (UNVERIFIED, CLEAR):
        level = "MEDIUM"
    elif fit == MISMATCH or exclusion == BLOCKED:
        level = "NONE"
    else:
        level = "LOW"

    return {
        "level": level,
        "fit": fit,
        "exclusion": exclusion,
        "reasons": reasons,
        "missing_evidence": missing,
        "note": "ICP fit is distinct from buying intent and source trust.",
    }


def _evidence_quality_and_coverage(
    evidence_rows: list[Any],
    dossier_coverage: Optional[dict[str, Any]] = None,
) -> dict[str, Any]:
    """B. Evidence quality and coverage — independent dimension.

    Quality from source_trust-style observation count/corroboration.
    Coverage from dossier required-attribute coverage (if supplied).
    """
    total = len(evidence_rows)
    sources = {ev.source_url for ev in evidence_rows if ev.source_url}
    outcomes = {ev.verification_outcome for ev in evidence_rows if ev.verification_outcome}
    corroborated = len(sources) >= 2
    conflicted = "conflicted" in outcomes or "disputed" in outcomes

    if conflicted:
        quality = CONFLICTED
    elif corroborated:
        quality = CORROBORATED
    elif total > 0:
        quality = "UNVERIFIED"
    else:
        quality = UNKNOWN

    coverage_ratio = None
    known_attrs: list[str] = []
    unknown_attrs: list[str] = []
    if dossier_coverage:
        coverage_ratio = dossier_coverage.get("coverage_ratio")
        known_attrs = list(dossier_coverage.get("known", []))
        unknown_attrs = list(dossier_coverage.get("unknown", []))

    if total == 0:
        level = "NONE"
    elif conflicted:
        level = "LOW"
    elif corroborated and (coverage_ratio is None or coverage_ratio >= 0.66):
        level = "HIGH"
    elif total > 0:
        level = "MEDIUM"
    else:
        level = "LOW"

    return {
        "level": level,
        "quality": quality,
        "observations": total,
        "corroborating_sources": len(sources),
        "coverage_ratio": coverage_ratio,
        "known_attributes": known_attrs,
        "unknown_attributes": unknown_attrs,
        "note": "Evidence quality is distinct from ICP fit and buying intent.",
    }


def _source_reliability_and_freshness(
    source_trust: Optional[dict[str, Any]],
) -> dict[str, Any]:
    """C. Source reliability and freshness — independent dimension.

    Governance (fixture vs live), freshness (observation-date authoritative).
    """
    source_trust = source_trust or {}
    governance = source_trust.get("governance", {})
    freshness = source_trust.get("freshness", {})
    evidence_quality = source_trust.get("evidence_quality", {})

    gov_status = governance.get("status", "UNKNOWN")
    live_sources = governance.get("live_sources", []) or []
    fresh_status = freshness.get("status", FRESHNESS_UNKNOWN)
    age_days = freshness.get("age_days")

    restricted = bool(live_sources) or gov_status == "SOURCE_LIVE_BLOCKED"

    if fresh_status == REQUIRES_HUMAN_REVIEW:
        freshness_level = "REQUIRES_REVIEW"
    elif fresh_status == STALE:
        freshness_level = "STALE"
    elif fresh_status == CURRENT:
        freshness_level = "CURRENT"
    else:
        freshness_level = "UNKNOWN"

    if restricted:
        level = "RESTRICTED"
    elif fresh_status == REQUIRES_HUMAN_REVIEW:
        level = "REVIEW"
    elif fresh_status == STALE:
        level = "AGING"
    elif fresh_status == CURRENT and not restricted:
        level = "RELIABLE"
    else:
        level = "UNKNOWN"

    return {
        "level": level,
        "governance_status": gov_status,
        "freshness_status": fresh_status,
        "freshness_level": freshness_level,
        "observation_date": freshness.get("observation_date"),
        "import_date": freshness.get("import_date"),
        "age_days": age_days,
        "policy_ttl_days": freshness.get("policy_ttl_days"),
        "live_sources": live_sources,
        "restricted": restricted,
        "evidence_quality": evidence_quality.get("status"),
        "note": "Source trust is distinct from ICP fit and buying intent. No outreach permission.",
    }


def _observed_business_developments(
    signals: Optional[dict[str, Any]],
) -> dict[str, Any]:
    """D. Observed business developments — independent dimension.

    Events from Stage 07 watchtower. An event is NOT proof of buying intent.
    """
    signals = signals or {}
    events = signals.get("events", []) or []
    event_count = len(events)

    unverified = sum(1 for e in events if e.get("verification") == "UNVERIFIED_CLAIM")
    conflicted = sum(1 for e in events if e.get("verification") == "CONFLICTED_EVIDENCE")
    observed = sum(1 for e in events if e.get("verification") == "OBSERVED_EVENT")

    if conflicted:
        level = "CONFLICTED"
    elif unverified and not observed:
        level = "UNVERIFIED_ONLY"
    elif event_count > 0:
        level = "OBSERVED"
    else:
        level = "NONE"

    return {
        "level": level,
        "event_count": event_count,
        "unverified_events": unverified,
        "conflicted_events": conflicted,
        "observed_events": observed,
        "event_types": [e.get("event_type") for e in events if e.get("event_type")],
        "note": "An observed event is NOT proof of purchase intent. No outreach permission.",
    }


def _business_need_strength(
    business_need: Optional[dict[str, Any]],
) -> dict[str, Any]:
    """E. Business need hypothesis strength — independent dimension.

    Hypothesis only — NOT confirmed demand, budget, or buying intent.
    """
    business_need = business_need or {}
    status = business_need.get("status", UNKNOWN)
    hypothesis_count = business_need.get("hypothesis_count", 0)
    matched_services = business_need.get("matched_services", []) or []

    if status == SUPPORTED_HYPOTHESIS and hypothesis_count > 0:
        level = "SUPPORTED"
    elif status == WEAK_HYPOTHESIS:
        level = "WEAK"
    elif status == NOT_APPLICABLE:
        level = "NOT_APPLICABLE"
    elif status == CONFLICTED_EVIDENCE:
        level = "CONFLICTED"
    else:
        level = "INSUFFICIENT"

    return {
        "level": level,
        "status": status,
        "hypothesis_count": hypothesis_count,
        "matched_services": matched_services,
        "note": "Hypothesis only — NOT confirmed demand, buying intent, or outreach permission.",
    }


def _buyer_role_readiness(
    buyer_roles: Optional[dict[str, Any]],
) -> dict[str, Any]:
    """F. Buyer role research readiness — independent dimension.

    Organizational roles to investigate — NOT verified people or contacts.
    """
    buyer_roles = buyer_roles or {}
    status = buyer_roles.get("status", UNKNOWN)
    role_count = buyer_roles.get("role_count", 0)
    roles = buyer_roles.get("roles", []) or []

    if status == ROLE_SUPPORTED_BY_EVIDENCE and role_count > 0:
        level = "SUPPORTED"
    elif status == ROLE_TO_INVESTIGATE and role_count > 0:
        level = "TO_INVESTIGATE"
    elif status == ROLE_NOT_ESTABLISHED:
        level = "NOT_ESTABLISHED"
    else:
        level = "INSUFFICIENT"

    return {
        "level": level,
        "status": status,
        "role_count": role_count,
        "suggested_roles": [r.get("suggested_role") for r in roles if r.get("suggested_role")],
        "note": "Roles are hypotheses to investigate — NOT verified people, contacts, or buying authority.",
    }


def _identity_confidence(
    candidate: Any,
    entity_relationships: list[dict[str, Any]],
) -> dict[str, Any]:
    """G. Identity confidence — independent dimension.

    Namespace-aware. Different namespaces are NOT equivalent identities.
    """
    reg_id = getattr(candidate, "registration_id", None)
    reg_ns = getattr(candidate, "registration_namespace", None)
    has_reg = bool(reg_id)
    has_ns = bool(reg_ns)

    # Find relationships involving this candidate.
    cid = str(candidate.id)
    same_entity = False
    possible_dup = False
    identity_conflict = False
    shared_identifier = False
    unresolved = False

    for rel in entity_relationships or []:
        ea, eb = rel.get("entity_a"), rel.get("entity_b")
        if ea != cid and eb != cid:
            continue
        cls = rel.get("classification")
        rel_type = rel.get("relationship")
        if cls == CONFIRMED_SAME_ENTITY or rel_type == "SAME_ENTITY_SUPPORTED":
            same_entity = True
        if cls == POSSIBLE_DUPLICATE or rel_type == "POSSIBLE_DUPLICATE":
            possible_dup = True
        if cls == IDENTITY_CONFLICT or rel_type == "IDENTITY_CONFLICT":
            identity_conflict = True
        if rel_type == "SHARED_IDENTIFIER":
            shared_identifier = True
        if rel_type == "UNRESOLVED" or cls == "INSUFFICIENT_EVIDENCE":
            unresolved = True

    if identity_conflict:
        level = "CONFLICT"
    elif shared_identifier and not has_ns:
        level = "UNCERTAIN_NAMESPACE"
    elif same_entity:
        level = "CONFIRMED"
    elif possible_dup:
        level = "POSSIBLE_DUPLICATE"
    elif shared_identifier:
        level = "SHARED_IDENTIFIER"
    elif unresolved and not has_reg:
        level = "NO_IDENTIFIER"
    elif has_reg and not has_ns:
        level = "UNRESOLVED_NAMESPACE"
    elif has_reg and has_ns:
        level = "IDENTIFIED"
    else:
        level = "UNKNOWN"

    return {
        "level": level,
        "has_registration_id": has_reg,
        "has_registration_namespace": has_ns,
        "registration_id": reg_id,
        "registration_namespace": reg_ns,
        "same_entity": same_entity,
        "possible_duplicate": possible_dup,
        "identity_conflict": identity_conflict,
        "shared_identifier": shared_identifier,
        "note": "Different registration namespaces are not equivalent identities.",
    }


def _research_completeness(
    icp: dict[str, Any],
    evidence: dict[str, Any],
    source: dict[str, Any],
    identity: dict[str, Any],
) -> dict[str, Any]:
    """H. Research completeness — aggregate of available evidence coverage."""
    signals = 0
    total = 0

    # ICP assessed?
    if icp["fit"] != UNKNOWN:
        signals += 1
    total += 1

    # Evidence present?
    if evidence["observations"] > 0:
        signals += 1
    total += 1

    # Freshness known?
    if source["freshness_status"] != FRESHNESS_UNKNOWN:
        signals += 1
    total += 1

    # Identity has at least a registration id or namespace?
    if identity["has_registration_id"] or identity["has_registration_namespace"]:
        signals += 1
    total += 1

    ratio = round(signals / total, 3) if total else 0.0

    if ratio >= 0.75:
        level = "COMPLETE"
    elif ratio >= 0.5:
        level = "PARTIAL"
    else:
        level = "INCOMPLETE"

    return {
        "level": level,
        "ratio": ratio,
        "signals": signals,
        "total_dimensions": total,
        "note": "Completeness reflects available stored evidence only.",
    }


def _exclusions_and_governance(
    screening: Optional[dict[str, Any]],
    source: dict[str, Any],
    icp: dict[str, Any],
) -> dict[str, Any]:
    """I. Exclusions and governance restrictions — independent dimension.

    Mandatory restrictions override commercial attractiveness.
    """
    screening = screening or {}
    disposition = screening.get("disposition", "NO_CONFIRMED_EXCLUSIONS")
    rules = screening.get("rules", []) or []

    excluded = disposition == EXCLUDED_BY_EXPLICIT_RULE
    restricted = disposition == SOURCE_RESTRICTED or source["restricted"]
    icp_blocked = icp["exclusion"] == BLOCKED

    human_review = disposition == "REQUIRES_HUMAN_REVIEW"
    insufficient = disposition == "INSUFFICIENT_INFORMATION"

    return {
        "disposition": disposition,
        "excluded": excluded,
        "restricted": restricted,
        "icp_blocked": icp_blocked,
        "human_review": human_review,
        "insufficient": insufficient,
        "rule_count": len(rules),
        "triggered_rules": [r.get("rule_id") for r in rules if r.get("rule_id")],
        "rule_categories": [r.get("category") for r in rules if r.get("category")],
        "note": "Mandatory restrictions override commercial attractiveness.",
    }


def _human_review_requirements(
    identity: dict[str, Any],
    source: dict[str, Any],
    screening: dict[str, Any],
    business_need: dict[str, Any],
    evidence: dict[str, Any],
    icp: dict[str, Any],
) -> list[dict[str, Any]]:
    """J. Outstanding human-review requirements — independent list."""
    requirements: list[dict[str, Any]] = []

    if identity["identity_conflict"]:
        requirements.append({
            "requirement": "Resolve conflicting company identity",
            "reason": "Same normalized name with conflicting registration identifiers.",
            "severity": "HIGH",
            "basis": "identity",
        })
    if identity["level"] == "UNCERTAIN_NAMESPACE":
        requirements.append({
            "requirement": "Verify registration namespace",
            "reason": "Shared identifier value across different namespaces — no automatic confirmation.",
            "severity": "MEDIUM",
            "basis": "identity",
        })
    if source["freshness_status"] == REQUIRES_HUMAN_REVIEW:
        requirements.append({
            "requirement": "Review future-dated evidence",
            "reason": "Observation date is in the future; fact age cannot be established.",
            "severity": "HIGH",
            "basis": "freshness",
        })
    if evidence["quality"] == CONFLICTED:
        requirements.append({
            "requirement": "Resolve conflicting evidence",
            "reason": "Conflicting material claims across sources.",
            "severity": "HIGH",
            "basis": "evidence",
        })
    if screening["human_review"]:
        requirements.append({
            "requirement": "Human exception review",
            "reason": "Negative screening flagged unresolved conditions.",
            "severity": "HIGH",
            "basis": "screening",
        })
    if business_need["level"] == "INSUFFICIENT" and icp["level"] == "HIGH":
        requirements.append({
            "requirement": "Collect permitted supporting evidence",
            "reason": "Strong ICP fit but insufficient business-need evidence.",
            "severity": "MEDIUM",
            "basis": "business_need",
        })

    return requirements


# ---------------------------------------------------------------------------
# Core prioritization for a single candidate
# ---------------------------------------------------------------------------

def prioritize_candidate(
    candidate: Any,
    evidence_rows: list[Any],
    *,
    icp_assessment: Optional[dict[str, Any]] = None,
    business_need: Optional[dict[str, Any]] = None,
    buyer_roles: Optional[dict[str, Any]] = None,
    qualification: Optional[dict[str, Any]] = None,
    screening: Optional[dict[str, Any]] = None,
    source_trust: Optional[dict[str, Any]] = None,
    entity_relationships: Optional[list[dict[str, Any]]] = None,
    dossier: Optional[dict[str, Any]] = None,
    signals: Optional[dict[str, Any]] = None,
    service_context: Optional[str] = None,
    job_context: Optional[dict[str, Any]] = None,
) -> dict[str, Any]:
    """Produce an explainable research priority for one candidate.

    All inputs are read-only stored data. Returns a dict with the priority
    disposition, independent dimensions, factors, evidence traceability, and
    suggested next research action.
    """
    cid = str(candidate.id)
    company_name = getattr(candidate, "company_name", "unknown")
    research_job_id = getattr(candidate, "research_job_id", None)

    # --- Independent dimensions ---
    icp = _icp_relevance(icp_assessment)
    evidence = _evidence_quality_and_coverage(
        evidence_rows, dossier_coverage=(dossier or {}).get("coverage") if dossier else None
    )
    source = _source_reliability_and_freshness(source_trust)
    developments = _observed_business_developments(signals)
    need = _business_need_strength(business_need)
    roles = _buyer_role_readiness(buyer_roles)
    identity = _identity_confidence(candidate, entity_relationships or [])
    completeness = _research_completeness(icp, evidence, source, identity)
    exclusions = _exclusions_and_governance(screening, source, icp)
    review_reqs = _human_review_requirements(identity, source, exclusions, need, evidence, icp)

    # --- Supporting + contextual evidence record IDs (traceability) ---
    supporting_evidence_ids = [str(ev.id) for ev in evidence_rows if ev.id]
    contextual_evidence_refs = [
        {
            "evidence_id": str(ev.id),
            "source_url": ev.source_url,
            "source_record_id": _extract_record_id(ev.source_url),
            "fact_supported": ev.fact_supported,
        }
        for ev in evidence_rows
        if ev.id
    ]

    # --- Identity limitations ---
    identity_limitations: list[str] = []
    if not identity["has_registration_id"]:
        identity_limitations.append("No registration identifier on record.")
    if not identity["has_registration_namespace"] and identity["has_registration_id"]:
        identity_limitations.append("Registration identifier present but namespace unknown.")
    if identity["shared_identifier"] and not identity["has_registration_namespace"]:
        identity_limitations.append(
            "Shared identifier value across namespaces — not confirmed as the same entity."
        )
    if identity["identity_conflict"]:
        identity_limitations.append("Material identity conflict detected (same name, conflicting identifiers).")

    # --- Missing information (honest lineage) ---
    missing_information: list[str] = []
    if icp["fit"] == UNKNOWN:
        missing_information.append("ICP fit unknown — required ICP criteria not confirmed.")
    if evidence["observations"] == 0:
        missing_information.append("No source evidence available.")
    if source["freshness_status"] == FRESHNESS_UNKNOWN:
        missing_information.append("Observation date unknown — freshness cannot be assessed.")
    if need["level"] == "INSUFFICIENT":
        missing_information.append("Business need hypothesis not supported by available evidence.")
    if roles["level"] == "INSUFFICIENT":
        missing_information.append("Buyer role readiness not established.")
    if not identity["has_registration_id"]:
        missing_information.append("Company identity not confirmed by registration identifier.")

    # --- Triggered screening rules ---
    triggered_rules = list(exclusions["triggered_rules"])
    if exclusions["icp_blocked"]:
        triggered_rules.append("icp_hard_mismatch")
    if exclusions["restricted"]:
        triggered_rules.append("source_restricted")

    # --- Disposition (precedence order) ---
    disposition = STANDARD_RESEARCH_PRIORITY
    contributing_factors: list[str] = []
    blocking_factors: list[str] = []
    next_action = "Review candidate profile and available evidence."

    # 1. EXCLUDED_BY_EXPLICIT_RULE — highest, cannot be overridden.
    if exclusions["excluded"]:
        disposition = EXCLUDED_BY_EXPLICIT_RULE
        blocking_factors.append("Explicit client exclusion rule matched.")
        next_action = "Defer due to explicit exclusion."
    # 2. SOURCE_RESTRICTED — cannot become HIGH_RESEARCH_PRIORITY.
    elif exclusions["restricted"]:
        disposition = SOURCE_RESTRICTED
        blocking_factors.append("Evidence from unapproved or restricted source.")
        next_action = "Review source governance before further research."
    # 3. HUMAN_REVIEW_REQUIRED — material unresolved identity.
    elif identity["identity_conflict"] or exclusions["human_review"]:
        disposition = HUMAN_REVIEW_REQUIRED
        blocking_factors.append("Unresolved identity or screening condition requires human review.")
        next_action = "Request human exception review."
    # 4. FURTHER_EVIDENCE_REQUIRED — insufficient evidence.
    elif (
        evidence["observations"] == 0
        or source["freshness_status"] == REQUIRES_HUMAN_REVIEW
        or evidence["quality"] == CONFLICTED
        or need["level"] == "INSUFFICIENT"
        or icp["fit"] == UNKNOWN
    ):
        disposition = FURTHER_EVIDENCE_REQUIRED
        blocking_factors.append("Insufficient evidence to support a research priority.")
        next_action = "Collect permitted supporting evidence."
    # 5. HIGH_RESEARCH_PRIORITY — all conditions satisfied.
    elif (
        icp["level"] in ("HIGH", "MEDIUM")
        and evidence["level"] in ("HIGH", "MEDIUM")
        and source["level"] in ("RELIABLE", "CURRENT")
        and need["level"] == "SUPPORTED"
        and identity["level"] in ("CONFIRMED", "IDENTIFIED")
        and not exclusions["excluded"]
        and not exclusions["restricted"]
    ):
        disposition = HIGH_RESEARCH_PRIORITY
        contributing_factors.append("Strong ICP relevance against job snapshot.")
        contributing_factors.append("Trusted, fresh source evidence.")
        contributing_factors.append("Supported business-need hypothesis.")
        contributing_factors.append("Resolved company identity.")
        next_action = "Investigate relevant buyer roles."
    # 6. STANDARD_RESEARCH_PRIORITY — default.
    else:
        disposition = STANDARD_RESEARCH_PRIORITY
        if icp["level"] == "HIGH":
            contributing_factors.append("Strong ICP relevance.")
        if evidence["level"] in ("HIGH", "MEDIUM"):
            contributing_factors.append("Adequate evidence coverage.")
        if need["level"] == "SUPPORTED":
            contributing_factors.append("Business-need hypothesis supported.")
        next_action = "Verify company identity and collect supporting evidence."

    # Blocking factors from dimensions.
    if icp["fit"] == MISMATCH:
        blocking_factors.append("ICP hard mismatch against job snapshot.")
    if icp["exclusion"] == BLOCKED:
        blocking_factors.append("ICP exclusion detected.")
    if evidence["quality"] == CONFLICTED:
        blocking_factors.append("Conflicting material claims across sources.")
    if source["restricted"]:
        blocking_factors.append("Source governance restriction.")
    if identity["identity_conflict"]:
        blocking_factors.append("Material identity conflict — requires human review.")

    # --- Suggested next research action (from disposition) ---
    if disposition == EXCLUDED_BY_EXPLICIT_RULE:
        next_action = "Defer due to explicit exclusion."
    elif disposition == SOURCE_RESTRICTED:
        next_action = "Review source governance before further research."
    elif disposition == HUMAN_REVIEW_REQUIRED:
        next_action = "Request human exception review."
    elif disposition == FURTHER_EVIDENCE_REQUIRED:
        next_action = "Collect permitted supporting evidence."
    elif disposition == HIGH_RESEARCH_PRIORITY:
        next_action = "Investigate relevant buyer roles."
    else:
        next_action = "Verify company identity and collect supporting evidence."

    # --- Result ---
    return {
        "candidate_id": cid,
        "research_job_id": research_job_id,
        "company_name": company_name,
        "priority_disposition": disposition,
        "priority_policy_version": PRIORITY_POLICY_VERSION,
        "dimensions": {
            "a_icp_relevance": icp,
            "b_evidence_quality_and_coverage": evidence,
            "c_source_reliability_and_freshness": source,
            "d_observed_business_developments": developments,
            "e_business_need_strength": need,
            "f_buyer_role_research_readiness": roles,
            "g_identity_confidence": identity,
            "h_research_completeness": completeness,
            "i_exclusions_and_governance": exclusions,
            "j_outstanding_human_review_requirements": review_reqs,
        },
        "positive_contributing_factors": contributing_factors,
        "blocking_factors": blocking_factors,
        "missing_information": missing_information,
        "triggered_screening_rules": triggered_rules,
        "supporting_evidence_record_ids": supporting_evidence_ids,
        "contextual_evidence_references": contextual_evidence_refs,
        "identity_limitations": identity_limitations,
        "human_review_requirements": review_reqs,
        "suggested_next_research_action": next_action,
        "immutable_job_context": job_context or {},
        "evaluation_timestamp": _now().isoformat(),
        "note": (
            "Research priority only — NOT confirmed buying intent, expected revenue, "
            "or conversion rate. No outreach permission is granted. Synthetic fixtures "
            "are NOT real market data."
        ),
    }


def _extract_record_id(source_url: Optional[str]) -> str:
    if not source_url:
        return ""
    try:
        rest = source_url.split("://", 1)[1]
        parts = rest.split("/", 1)
        return parts[1] if len(parts) > 1 else ""
    except Exception:
        return ""


# ---------------------------------------------------------------------------
# Batch prioritization for a job (bounded cohort, deterministic ordering)
# ---------------------------------------------------------------------------

def _tier_order(disposition: str) -> int:
    """Lower = higher priority tier."""
    order = {
        EXCLUDED_BY_EXPLICIT_RULE: 0,
        SOURCE_RESTRICTED: 1,
        HUMAN_REVIEW_REQUIRED: 2,
        FURTHER_EVIDENCE_REQUIRED: 3,
        HIGH_RESEARCH_PRIORITY: 4,
        STANDARD_RESEARCH_PRIORITY: 5,
    }
    return order.get(disposition, 99)


def prioritize_job(
    db: Any,
    *,
    job_id: str,
    client_company_id: str,
    limit: int = DEFAULT_CANDIDATE_LIMIT,
    offset: int = 0,
) -> dict[str, Any]:
    """Prioritize all candidates in a research job (bounded cohort).

    Tenant-scoped. Filter by tenant + job BEFORE limits. Deterministic
    ordering within tiers with a stable unique-ID tie-breaker. Restricted and
    excluded records are visible in separate outcomes, not ranked as actionable.
    """
    from app.crud import research_candidate, research_evidence, research_job
    from app.models.research_candidate import ResearchCandidate
    from app.services.research.entity_graph import build_entity_graph
    from app.services.research.dossier import build_dossier
    from app.services.research.source_trust import assess_source_trust
    from app.services.research.signal_watchtower import assess_signals
    from app.services.research.business_need import assess_business_need
    from app.services.research.buyer_role_mapping import assess_buyer_roles
    from app.services.research.qualification import qualify_candidate
    from app.services.research.negative_screening import screen_candidate

    job = research_job.get(db, id=job_id, client_company_id=client_company_id)
    if not job:
        raise ValueError(f"Research job not found: {job_id}")

    icp_snapshot = getattr(job, "icp_snapshot", None) or {}
    service_snapshot = getattr(job, "service_snapshot", None)
    job_context = {
        "job_id": job_id,
        "icp_snapshot": icp_snapshot,
        "service_snapshot": service_snapshot,
        "research_status": getattr(job, "research_status", None),
        "created_at": _iso(getattr(job, "created_at", None)),
    }

    # Resolve client services from the job's immutable service snapshot.
    from app.crud import business_profile
    client_services: list[str] = []
    service_context = "UNAVAILABLE"
    if service_snapshot:
        client_services = list(service_snapshot.get("product_categories") or []) + list(
            service_snapshot.get("offerings") or []
        )
        service_context = "IMMUTABLE_JOB_SNAPSHOT"
    else:
        bp = business_profile.get_by_client(db, client_company_id=client_company_id)
        if bp:
            client_services = list(bp.product_categories or []) + list(bp.offerings or [])
            service_context = "CURRENT_CONTEXT"

    # Total candidates for this job (tenant-scoped, no limit) for metadata.
    total_candidates = db.query(ResearchCandidate).filter(
        ResearchCandidate.client_company_id == client_company_id,
        ResearchCandidate.research_job_id == job_id,
        ResearchCandidate.is_deleted == False,  # noqa: E712
    ).count()

    # Deterministic ordering by company_name, then id, BEFORE limit/offset.
    job_candidates = (
        db.query(ResearchCandidate)
        .filter(
            ResearchCandidate.client_company_id == client_company_id,
            ResearchCandidate.research_job_id == job_id,
            ResearchCandidate.is_deleted == False,  # noqa: E712
        )
        .order_by(ResearchCandidate.company_name.asc(), ResearchCandidate.id.asc())
        .limit(limit)
        .offset(offset)
        .all()
    )

    processed_candidates = len(job_candidates)
    omitted_candidates = max(0, total_candidates - processed_candidates)
    is_truncated = omitted_candidates > 0

    # Build entity graph over the processed cohort for identity context.
    evidence_by_candidate: dict[str, list[Any]] = {}
    for c in job_candidates:
        evidence_by_candidate[str(c.id)] = research_evidence.get_by_candidate(
            db, client_company_id=client_company_id, candidate_id=str(c.id)
        )

    graph = build_entity_graph(list(job_candidates), evidence_by_candidate)
    rel_by_candidate: dict[str, list[dict[str, Any]]] = {}
    for rel in graph.get("relationships", []):
        for key in ("entity_a", "entity_b"):
            cid_rel = rel.get(key)
            other = rel.get("entity_b") if key == "entity_a" else rel.get("entity_a")
            rel_by_candidate.setdefault(cid_rel, []).append({**rel, "other_entity": other})

    # Prioritize each candidate.
    results: list[dict[str, Any]] = []
    for c in job_candidates:
        cid = str(c.id)
        evs = evidence_by_candidate.get(cid, [])

        # Reuse existing stage services (no duplicated business logic).
        icp_assessment = getattr(c, "icp_assessment", None) or {}
        dossier = build_dossier(c, evs, job_icp_snapshot=icp_snapshot)
        st = assess_source_trust(c, evs)
        sig = assess_signals(c, evs)
        bn = assess_business_need(c, evs, client_services=client_services, icp_snapshot=icp_snapshot)
        br = assess_buyer_roles(c, evs, client_services=client_services, icp_snapshot=icp_snapshot)
        q = qualify_candidate(
            c, evs,
            icp_assessment=icp_assessment,
            business_need=bn,
            buyer_roles=br,
            icp_snapshot=icp_snapshot,
        )
        sc = screen_candidate(
            c, evs,
            icp_assessment=icp_assessment,
            service_snapshot=service_snapshot,
        )

        result = prioritize_candidate(
            c, evs,
            icp_assessment=icp_assessment,
            business_need=bn,
            buyer_roles=br,
            qualification=q,
            screening=sc,
            source_trust=st,
            entity_relationships=rel_by_candidate.get(cid, []),
            dossier=dossier,
            signals=sig,
            service_context=service_context,
            job_context=job_context,
        )
        results.append(result)

    # Deterministic ordering within tier: tier first, then company_name, then id.
    results.sort(key=lambda r: (_tier_order(r["priority_disposition"]), r["company_name"], r["candidate_id"]))

    # Priority distribution.
    distribution: dict[str, int] = {}
    for r in results:
        d = r["priority_disposition"]
        distribution[d] = distribution.get(d, 0) + 1

    return {
        "job_id": job_id,
        "client_company_id": client_company_id,
        "priority_policy_version": PRIORITY_POLICY_VERSION,
        "cohort_scope": "job",
        "total_candidates": total_candidates,
        "processed_candidates": processed_candidates,
        "omitted_candidates": omitted_candidates,
        "is_truncated": is_truncated,
        "candidate_limit": limit,
        "offset": offset,
        "priority_distribution": distribution,
        "results": results,
        "evaluated_at": _now().isoformat(),
        "note": (
            "Ranking is computed over the bounded processed cohort only. "
            "Restricted and excluded records are visible in separate outcomes "
            "and are not ranked as actionable targets. Synthetic fixtures are "
            "NOT real market data."
        ),
    }
