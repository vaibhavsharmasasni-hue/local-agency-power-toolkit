"""AI Opportunity Brief service (Lead Hunter V2 Stage 14, Command 018-R28).

Synthesizes a structured, source-grounded AI Opportunity Brief from stored
candidate/evidence + prior Lead Hunter stage results. Pure derivation — no
network, no LLM, no buying-intent inference, no outreach permission, no CRM
writes. No assessment logic is duplicated here: all dimensions are consumed
from prior stages (dossier, source_trust, signals, business_need, buyer_roles,
qualification, screening, entity_graph, prioritization).

Separates observed facts (evidence-backed, traceable to actual ResearchEvidence
PKs) from hypotheses (business need, buyer role). Every fact carries full
evidence lineage: actual evidence_id, source_id, source_record_id, source_url,
observed fact, observation timestamp.

Brief dispositions (ordered by precedence, highest first):
  EXCLUDED              - explicit client exclusion (cannot be overridden)
  SOURCE_RESTRICTED     - unapproved/restricted source evidence
  HUMAN_REVIEW_REQUIRED - material identity conflict / unresolved identity
  FURTHER_EVIDENCE_REQUIRED - insufficient evidence to support a brief
  RESEARCH_BRIEF_AVAILABLE - brief is complete and actionable

Authorization: NOT_GRANTED (default) — never grants outreach permission.
Policy version: 1.0 (scores/dispositions are NOT probabilities).
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Optional

# ---------------------------------------------------------------------------
# Policy version
# ---------------------------------------------------------------------------

OPPORTUNITY_BRIEF_POLICY_VERSION = "1.0"

# ---------------------------------------------------------------------------
# Disposition constants (ordered by precedence, highest first)
# ---------------------------------------------------------------------------

RESEARCH_BRIEF_AVAILABLE = "RESEARCH_BRIEF_AVAILABLE"
FURTHER_EVIDENCE_REQUIRED = "FURTHER_EVIDENCE_REQUIRED"
HUMAN_REVIEW_REQUIRED = "HUMAN_REVIEW_REQUIRED"
EXCLUDED = "EXCLUDED"
SOURCE_RESTRICTED = "SOURCE_RESTRICTED"

# ---------------------------------------------------------------------------
# Authorization default
# ---------------------------------------------------------------------------

NOT_GRANTED = "NOT_GRANTED"

# ---------------------------------------------------------------------------
# Fact / hypothesis type constants
# ---------------------------------------------------------------------------

OBSERVED_FACT = "OBSERVED_FACT"
SOURCE_CLAIM = "SOURCE_CLAIM"
DERIVED_ASSESSMENT = "DERIVED_ASSESSMENT"
BUSINESS_NEED_HYPOTHESIS = "BUSINESS_NEED_HYPOTHESIS"
ROLE_HYPOTHESIS = "ROLE_HYPOTHESIS"
SUGGESTED_DISCOVERY_QUESTION = "SUGGESTED_DISCOVERY_QUESTION"
UNKNOWN = "UNKNOWN"

# Default bounded cohort size (matches entity-graph / priority cap).
DEFAULT_CANDIDATE_LIMIT = 200


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _iso(dt: Optional[datetime]) -> Optional[str]:
    return dt.isoformat() if dt else None


def _as_iso(v: Any) -> Optional[str]:
    """Normalize observation_timestamp to ISO string (handles str or datetime)."""
    if v is None:
        return None
    if isinstance(v, str):
        return v
    if isinstance(v, datetime):
        return v.isoformat() if v.tzinfo else v.replace(tzinfo=timezone.utc).isoformat()
    return None


def _extract_source_id(source_url: Optional[str]) -> str:
    if not source_url:
        return "unknown"
    try:
        rest = source_url.split("://", 1)[1]
        return rest.split("/", 1)[0]
    except Exception:
        return "unknown"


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
# Observed facts from dossier evidence entries
# ---------------------------------------------------------------------------

def _observed_facts(
    dossier: Optional[dict[str, Any]],
    evidence_rows: list[Any],
) -> list[dict[str, Any]]:
    """Extract observed facts with full evidence lineage from dossier source_evidence.

    Each fact: type OBSERVED_FACT, the fact text, evidence_id (actual PK),
    source_id, source_record_id, source_url, observation_timestamp,
    verification_outcome.
    """
    facts: list[dict[str, Any]] = []
    if dossier:
        for entry in dossier.get("source_evidence", []) or []:
            facts.append({
                "fact_type": OBSERVED_FACT,
                "fact": entry.get("fact_supported", ""),
                "evidence_id": entry.get("evidence_id", ""),
                "source_id": entry.get("source_id", ""),
                "source_record_id": entry.get("source_record_id", ""),
                "source_url": entry.get("source_url", ""),
                "source_title": entry.get("source_title"),
            "observation_timestamp": _as_iso(entry.get("observation_timestamp")),
            "verification_outcome": entry.get("verification_outcome"),
            "provenance": entry.get("provenance"),
        })
    # Fallback: any evidence rows not already covered by dossier entries.
    covered_ids = {f["evidence_id"] for f in facts if f["evidence_id"]}
    for ev in evidence_rows or []:
        if str(ev.id) not in covered_ids:
            facts.append({
                "fact_type": OBSERVED_FACT,
                "fact": ev.fact_supported or "",
                "evidence_id": str(ev.id),
                "source_id": _extract_source_id(ev.source_url),
                "source_record_id": _extract_record_id(ev.source_url),
                "source_url": ev.source_url,
                "source_title": ev.source_title,
                "observation_timestamp": _as_iso(ev.observation_timestamp),
                "verification_outcome": ev.verification_outcome,
                "provenance": ev.source_classification,
            })
    return facts


# ---------------------------------------------------------------------------
# Source claims (unverified / conflicted evidence treated as claims, not facts)
# ---------------------------------------------------------------------------

def _source_claims(evidence_rows: list[Any]) -> list[dict[str, Any]]:
    """Extract source claims — evidence that is not fully verified.

    These are claims made by sources, not confirmed observations. Type SOURCE_CLAIM.
    """
    claims: list[dict[str, Any]] = []
    for ev in evidence_rows or []:
        outcome = (ev.verification_outcome or "").lower()
        if outcome in ("unverified", "conflicted", "disputed", "pending"):
            claims.append({
                "fact_type": SOURCE_CLAIM,
                "fact": ev.fact_supported or "",
                "evidence_id": str(ev.id),
                "source_id": _extract_source_id(ev.source_url),
                "source_record_id": _extract_record_id(ev.source_url),
                "source_url": ev.source_url,
                "source_title": ev.source_title,
            "observation_timestamp": _as_iso(ev.observation_timestamp),
            "verification_outcome": ev.verification_outcome,
            "note": "Unverified source claim — NOT confirmed observation.",
            })
    return claims


# ---------------------------------------------------------------------------
# Business need hypotheses (Stage 08 output, re-tagged)
# ---------------------------------------------------------------------------

def _business_need_hypotheses(business_need: Optional[dict[str, Any]]) -> list[dict[str, Any]]:
    """Re-tag Stage 08 business need hypotheses as BUSINESS_NEED_HYPOTHESIS type."""
    business_need = business_need or {}
    hypotheses: list[dict[str, Any]] = []
    for h in business_need.get("hypotheses", []) or []:
        hypotheses.append({
            "fact_type": BUSINESS_NEED_HYPOTHESIS,
            "hypothesis_id": h.get("hypothesis_id", ""),
            "client_service": h.get("client_service", ""),
            "proposed_need": h.get("proposed_need", ""),
            "reasoning": h.get("reasoning", ""),
            "status": h.get("status", UNKNOWN),
            "supporting_evidence": h.get("supporting_evidence", []),
            "evidence_refs": h.get("evidence_refs", []),
            "counter_evidence": h.get("counter_evidence", ""),
            "missing_information": h.get("missing_information", []),
            "verification_questions": h.get("verification_questions", []),
            "note": h.get("note", "Hypothesis only — NOT confirmed demand, buying intent, or outreach permission."),
        })
    return hypotheses


# ---------------------------------------------------------------------------
# Buyer role hypotheses (Stage 09 output, re-tagged)
# ---------------------------------------------------------------------------

def _role_hypotheses(buyer_roles: Optional[dict[str, Any]]) -> list[dict[str, Any]]:
    """Re-tag Stage 09 buyer role hypotheses as ROLE_HYPOTHESIS type."""
    buyer_roles = buyer_roles or {}
    hypotheses: list[dict[str, Any]] = []
    for r in buyer_roles.get("roles", []) or []:
        hypotheses.append({
            "fact_type": ROLE_HYPOTHESIS,
            "role_id": r.get("role_id", ""),
            "role_category": r.get("role_category", ""),
            "suggested_role": r.get("suggested_role", ""),
            "rationale": r.get("rationale", ""),
            "verification_status": r.get("verification_status", UNKNOWN),
            "supporting_evidence": r.get("supporting_evidence", []),
            "evidence_refs": r.get("evidence_refs", []),
            "missing_information": r.get("missing_information", []),
            "note": r.get("note", "Role hypothesis only — NOT a verified person, contact, or buying authority. No outreach permission."),
        })
    return hypotheses


# ---------------------------------------------------------------------------
# Derived assessments (Stage 13 dimension summaries, re-presented)
# ---------------------------------------------------------------------------

def _derived_assessments(
    prioritization: Optional[dict[str, Any]],
    qualification: Optional[dict[str, Any]],
) -> dict[str, Any]:
    """Summarize derived assessments from Stage 13 + Stage 10 outputs.

    No new computation — re-presents what prior stages already computed.
    """
    prioritization = prioritization or {}
    qualification = qualification or {}
    dimensions = prioritization.get("dimensions", {}) or {}

    return {
        "priority_disposition": prioritization.get("priority_disposition", UNKNOWN),
        "priority_policy_version": prioritization.get("priority_policy_version", OPPORTUNITY_BRIEF_POLICY_VERSION),
        "icp_fit": dimensions.get("a_icp_relevance", {}).get("fit", UNKNOWN),
        "icp_level": dimensions.get("a_icp_relevance", {}).get("level", UNKNOWN),
        "evidence_quality": dimensions.get("b_evidence_quality_and_coverage", {}).get("quality", UNKNOWN),
        "evidence_observations": dimensions.get("b_evidence_quality_and_coverage", {}).get("observations", 0),
        "source_governance": dimensions.get("c_source_reliability_and_freshness", {}).get("governance_status", UNKNOWN),
        "source_freshness": dimensions.get("c_source_reliability_and_freshness", {}).get("freshness_status", UNKNOWN),
        "identity_level": dimensions.get("g_identity_confidence", {}).get("level", UNKNOWN),
        "identity_conflict": dimensions.get("g_identity_confidence", {}).get("identity_conflict", False),
        "completeness_level": dimensions.get("h_research_completeness", {}).get("level", UNKNOWN),
        "completeness_ratio": dimensions.get("h_research_completeness", {}).get("ratio", 0.0),
        "screening_disposition": qualification.get("disposition", UNKNOWN) if qualification else UNKNOWN,
        "outreach_eligibility": qualification.get("outreach_eligibility", NOT_GRANTED) if qualification else NOT_GRANTED,
    }


# ---------------------------------------------------------------------------
# Discovery questions (aggregated from all stages)
# ---------------------------------------------------------------------------

def _discovery_questions(
    business_need: Optional[dict[str, Any]],
    buyer_roles: Optional[dict[str, Any]],
    prioritization: Optional[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Aggregate suggested discovery questions from all stage outputs."""
    questions: list[dict[str, Any]] = []
    seen: set[str] = set()

    def add(text: str, basis: str) -> None:
        if not text or text in seen:
            return
        seen.add(text)
        questions.append({"question": text, "type": SUGGESTED_DISCOVERY_QUESTION, "basis": basis})

    business_need = business_need or {}
    for q in business_need.get("verification_questions", []) or []:
        add(q, "business_need")
    for h in business_need.get("hypotheses", []) or []:
        for q in h.get("verification_questions", []) or []:
            add(q, "business_need")

    buyer_roles = buyer_roles or {}
    for r in buyer_roles.get("roles", []) or []:
        for m in r.get("missing_information", []) or []:
            add(f"Who holds the {r.get('suggested_role', 'role')} and can confirm: {m}?", "buyer_role")

    prioritization = prioritization or {}
    for req in prioritization.get("human_review_requirements", []) or []:
        add(req.get("requirement", ""), "human_review")

    # Generic fallback when nothing specific is available.
    if not questions:
        add("What is the company's current business need for our services?", "general")
        add("Who is the decision-maker for this purchase?", "general")

    return questions


# ---------------------------------------------------------------------------
# Disposition reasoning
# ---------------------------------------------------------------------------

def _disposition_reasoning(
    disposition: str,
    derived: dict[str, Any],
    screening: Optional[dict[str, Any]],
) -> str:
    """Plain-language reasoning for the assigned brief disposition."""
    screening = screening or {}
    if disposition == EXCLUDED:
        return (
            "Brief excluded: explicit client screening rule matched. "
            "No opportunity brief is generated for excluded candidates."
        )
    if disposition == SOURCE_RESTRICTED:
        return (
            "Brief restricted: evidence originates from unapproved or restricted sources. "
            "Review source governance before generating a brief."
        )
    if disposition == HUMAN_REVIEW_REQUIRED:
        return (
            "Brief requires human review: material identity conflict or unresolved "
            "screening condition. A reviewer must resolve before briefing."
        )
    if disposition == FURTHER_EVIDENCE_REQUIRED:
        return (
            "Brief cannot be completed: insufficient evidence to support fact-grounded "
            "observations, business-need hypotheses, or role hypotheses. Collect permitted "
            "supporting evidence first."
        )
    # RESEARCH_BRIEF_AVAILABLE
    parts = [
        f"Priority: {derived.get('priority_disposition', 'unknown')}.",
        f"ICP fit: {derived.get('icp_fit', 'unknown')} ({derived.get('icp_level', 'unknown')}).",
        f"Evidence: {derived.get('evidence_observations', 0)} observation(s), quality {derived.get('evidence_quality', 'unknown')}.",
        f"Source: {derived.get('source_governance', 'unknown')} governance, freshness {derived.get('source_freshness', 'unknown')}.",
        f"Identity: {derived.get('identity_level', 'unknown')}{' — conflict detected' if derived.get('identity_conflict') else ''}.",
        f"Completeness: {derived.get('completeness_level', 'unknown')} ({derived.get('completeness_ratio', 0) * 100:.0f}%).",
    ]
    if screening.get("rule_count", 0) > 0:
        parts.append(f"Screening: {screening['rule_count']} rule(s) triggered, disposition {screening.get('disposition', 'unknown')}.")
    return " ".join(parts)


# ---------------------------------------------------------------------------
# Missing information (honest lineage)
# ---------------------------------------------------------------------------

def _missing_information(
    dossier: Optional[dict[str, Any]],
    source_trust: Optional[dict[str, Any]],
    business_need: Optional[dict[str, Any]],
    buyer_roles: Optional[dict[str, Any]],
    prioritization: Optional[dict[str, Any]],
) -> list[str]:
    """Compile honest missing-information list from all stages."""
    missing: list[str] = []
    seen: set[str] = set()

    def add(text: str) -> None:
        if text and text not in seen:
            seen.add(text)
            missing.append(text)

    dossier = dossier or {}
    source_trust = source_trust or {}
    business_need = business_need or {}
    buyer_roles = buyer_roles or {}
    prioritization = prioritization or {}

    if source_trust.get("freshness", {}).get("status") == "FRESHNESS_UNKNOWN":
        add("Observation date unknown — freshness cannot be assessed.")
    if source_trust.get("governance", {}).get("restricted"):
        add("Source governance restriction — evidence from unapproved/restricted source.")
    if business_need.get("status") in ("INSUFFICIENT_EVIDENCE", "NOT_APPLICABLE"):
        add("Business need hypothesis not supported by available evidence.")
    if buyer_roles.get("status") in ("INSUFFICIENT_INFORMATION", "ROLE_NOT_ESTABLISHED"):
        add("Buyer role readiness not established — no roles to investigate.")
    dimensions = prioritization.get("dimensions", {}) or {}
    if dimensions.get("a_icp_relevance", {}).get("fit") == UNKNOWN:
        add("ICP fit unknown — required ICP criteria not confirmed.")
    if dimensions.get("b_evidence_quality_and_coverage", {}).get("observations", 0) == 0:
        add("No source evidence available.")
    if dimensions.get("g_identity_confidence", {}).get("identity_conflict"):
        add("Material identity conflict — same name, conflicting registration identifiers.")
    if not dossier.get("identity", {}).get("registration_identifiers"):
        add("Company identity not confirmed by registration identifier.")

    return missing


# ---------------------------------------------------------------------------
# Blocking factors
# ---------------------------------------------------------------------------

def _blocking_factors(
    disposition: str,
    derived: dict[str, Any],
    screening: Optional[dict[str, Any]],
) -> list[str]:
    """Compile blocking factors from disposition and dimensions."""
    factors: list[str] = []
    screening = screening or {}

    if disposition == EXCLUDED:
        factors.append("Explicit client exclusion rule matched.")
    if disposition == SOURCE_RESTRICTED:
        factors.append("Evidence from unapproved or restricted source.")
    if disposition == HUMAN_REVIEW_REQUIRED:
        if derived.get("identity_conflict"):
            factors.append("Material identity conflict — requires human review.")
        if screening.get("disposition") == "REQUIRES_HUMAN_REVIEW":
            factors.append("Screening condition requires human exception review.")
    if disposition == FURTHER_EVIDENCE_REQUIRED:
        factors.append("Insufficient evidence to support a research brief.")
    if derived.get("source_governance") == "SOURCE_LIVE_BLOCKED":
        factors.append("Live source access is blocked.")
    if derived.get("evidence_observations", 0) == 0:
        factors.append("No source evidence observations available.")

    return factors


# ---------------------------------------------------------------------------
# Suggested next action
# ---------------------------------------------------------------------------

def _suggested_next_action(disposition: str, derived: dict[str, Any]) -> str:
    if disposition == EXCLUDED:
        return "Defer — candidate is excluded by client screening rule."
    if disposition == SOURCE_RESTRICTED:
        return "Review source governance before generating any opportunity brief."
    if disposition == HUMAN_REVIEW_REQUIRED:
        return "Request human exception review to resolve identity or screening condition."
    if disposition == FURTHER_EVIDENCE_REQUIRED:
        return "Collect permitted supporting evidence before briefing."
    if derived.get("identity_conflict"):
        return "Resolve identity conflict, then investigate buyer roles."
    if derived.get("priority_disposition") in ("HIGH_RESEARCH_PRIORITY", "STANDARD_RESEARCH_PRIORITY"):
        return "Review opportunity brief; investigate relevant buyer roles."
    return "Review candidate profile and available evidence."


# ---------------------------------------------------------------------------
# Core brief for a single candidate
# ---------------------------------------------------------------------------

def build_opportunity_brief(
    candidate: Any,
    evidence_rows: list[Any],
    *,
    dossier: Optional[dict[str, Any]] = None,
    source_trust: Optional[dict[str, Any]] = None,
    signals: Optional[dict[str, Any]] = None,
    business_need: Optional[dict[str, Any]] = None,
    buyer_roles: Optional[dict[str, Any]] = None,
    qualification: Optional[dict[str, Any]] = None,
    screening: Optional[dict[str, Any]] = None,
    prioritization: Optional[dict[str, Any]] = None,
    entity_relationships: Optional[list[dict[str, Any]]] = None,
    service_context: Optional[str] = None,
    job_context: Optional[dict[str, Any]] = None,
) -> dict[str, Any]:
    """Build an AI Opportunity Brief for one candidate.

    Consumes pre-computed stage outputs (no duplicated assessment logic).
    Separates observed facts from hypotheses. Every fact carries full evidence
    lineage to the actual ResearchEvidence primary key.
    """
    cid = str(candidate.id)
    company_name = getattr(candidate, "company_name", "unknown")
    research_job_id = getattr(candidate, "research_job_id", None)

    dossier = dossier or {}
    source_trust = source_trust or {}
    signals = signals or {}
    business_need = business_need or {}
    buyer_roles = buyer_roles or {}
    qualification = qualification or {}
    screening = screening or {}
    prioritization = prioritization or {}

    observed_facts = _observed_facts(dossier, evidence_rows)
    source_claims = _source_claims(evidence_rows)
    need_hypotheses = _business_need_hypotheses(business_need)
    role_hypotheses = _role_hypotheses(buyer_roles)
    derived = _derived_assessments(prioritization, qualification)
    questions = _discovery_questions(business_need, buyer_roles, prioritization)
    missing = _missing_information(dossier, source_trust, business_need, buyer_roles, prioritization)

    screening_disposition = screening.get("disposition", "NO_CONFIRMED_EXCLUSIONS")
    priority_disposition = derived.get("priority_disposition", UNKNOWN)

    # --- Brief disposition (precedence order) ---
    brief_disposition = RESEARCH_BRIEF_AVAILABLE

    # 1. EXCLUDED — explicit client exclusion, cannot be overridden.
    if screening_disposition == EXCLUDED or priority_disposition == "EXCLUDED_BY_EXPLICIT_RULE":
        brief_disposition = EXCLUDED
    # 2. SOURCE_RESTRICTED — unapproved/restricted source evidence.
    elif screening_disposition == SOURCE_RESTRICTED or source_trust.get("governance", {}).get("restricted") or priority_disposition == "SOURCE_RESTRICTED":
        brief_disposition = SOURCE_RESTRICTED
    # 3. HUMAN_REVIEW_REQUIRED — material identity conflict or screening review.
    elif (
        derived.get("identity_conflict")
        or screening_disposition == "REQUIRES_HUMAN_REVIEW"
        or priority_disposition == "HUMAN_REVIEW_REQUIRED"
    ):
        brief_disposition = HUMAN_REVIEW_REQUIRED
    # 4. FURTHER_EVIDENCE_REQUIRED — insufficient evidence.
    elif (
        len(observed_facts) == 0
        or source_trust.get("freshness", {}).get("status") == "REQUIRES_HUMAN_REVIEW"
        or derived.get("evidence_quality") == "CONFLICTED"
        or business_need.get("status") in ("INSUFFICIENT_EVIDENCE",)
        or derived.get("icp_fit") == UNKNOWN
    ):
        brief_disposition = FURTHER_EVIDENCE_REQUIRED
    # 5. RESEARCH_BRIEF_AVAILABLE — brief is complete and actionable.
    else:
        brief_disposition = RESEARCH_BRIEF_AVAILABLE

    reasoning = _disposition_reasoning(brief_disposition, derived, screening)
    blocking = _blocking_factors(brief_disposition, derived, screening)
    next_action = _suggested_next_action(brief_disposition, derived)

    # --- Evidence lineage (full traceability) ---
    evidence_lineage: list[dict[str, Any]] = []
    for ev in evidence_rows or []:
        evidence_lineage.append({
            "evidence_id": str(ev.id),
            "candidate_id": str(getattr(ev, "candidate_id", cid) or cid),
            "source_url": ev.source_url,
            "source_record_id": _extract_record_id(ev.source_url),
            "source_title": ev.source_title,
            "fact_supported": ev.fact_supported,
            "observation_timestamp": _as_iso(ev.observation_timestamp),
            "verification_outcome": ev.verification_outcome,
        })

    return {
        "candidate_id": cid,
        "research_job_id": research_job_id,
        "company_name": company_name,
        "brief_disposition": brief_disposition,
        "brief_policy_version": OPPORTUNITY_BRIEF_POLICY_VERSION,
        "authorization_level": NOT_GRANTED,
        "observed_facts": observed_facts,
        "source_claims": source_claims,
        "business_need_hypotheses": need_hypotheses,
        "role_hypotheses": role_hypotheses,
        "derived_assessments": derived,
        "discovery_questions": questions,
        "disposition_reasoning": reasoning,
        "missing_information": missing,
        "blocking_factors": blocking,
        "suggested_next_action": next_action,
        "evidence_lineage": evidence_lineage,
        "signal_events": (signals.get("events", []) or []) if signals else [],
        "signal_event_count": signals.get("event_count", 0) if signals else 0,
        "service_context": service_context or "UNAVAILABLE",
        "immutable_job_context": job_context or {},
        "evaluation_timestamp": _now().isoformat(),
        "note": (
            "AI Opportunity Brief only — derived from stored evidence + prior Lead Hunter "
            "stage results. Observed facts are evidence-backed; hypotheses (business need, "
            "buyer role) are NOT confirmed demand, buying intent, or outreach permission. "
            "Authorization level: NOT_GRANTED. Synthetic fixtures are NOT real market data."
        ),
    }


# ---------------------------------------------------------------------------
# Batch briefs for a job (bounded cohort, deterministic ordering)
# ---------------------------------------------------------------------------

def _tier_order(disposition: str) -> int:
    """Lower = higher priority tier for brief disposition ordering."""
    order = {
        EXCLUDED: 0,
        SOURCE_RESTRICTED: 1,
        HUMAN_REVIEW_REQUIRED: 2,
        FURTHER_EVIDENCE_REQUIRED: 3,
        RESEARCH_BRIEF_AVAILABLE: 4,
    }
    return order.get(disposition, 99)


def build_job_opportunity_briefs(
    db: Any,
    *,
    job_id: str,
    client_company_id: str,
    limit: int = DEFAULT_CANDIDATE_LIMIT,
    offset: int = 0,
) -> dict[str, Any]:
    """Build AI Opportunity Briefs for all candidates in a research job.

    Tenant-scoped. Filter by tenant + job BEFORE limits. Deterministic ordering
    within tiers with a stable unique-ID tie-breaker.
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
    from app.services.research.opportunity_prioritization import prioritize_candidate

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

    # Build brief for each candidate.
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
        prio = prioritize_candidate(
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

        result = build_opportunity_brief(
            c, evs,
            dossier=dossier,
            source_trust=st,
            signals=sig,
            business_need=bn,
            buyer_roles=br,
            qualification=q,
            screening=sc,
            prioritization=prio,
            entity_relationships=rel_by_candidate.get(cid, []),
            service_context=service_context,
            job_context=job_context,
        )
        results.append(result)

    # Deterministic ordering within tier: tier first, then company_name, then id.
    results.sort(key=lambda r: (_tier_order(r["brief_disposition"]), r["company_name"], r["candidate_id"]))

    # Disposition distribution.
    distribution: dict[str, int] = {}
    for r in results:
        d = r["brief_disposition"]
        distribution[d] = distribution.get(d, 0) + 1

    return {
        "job_id": job_id,
        "client_company_id": client_company_id,
        "brief_policy_version": OPPORTUNITY_BRIEF_POLICY_VERSION,
        "cohort_scope": "job",
        "total_candidates": total_candidates,
        "processed_candidates": processed_candidates,
        "omitted_candidates": omitted_candidates,
        "is_truncated": is_truncated,
        "candidate_limit": limit,
        "offset": offset,
        "brief_distribution": distribution,
        "results": results,
        "evaluated_at": _now().isoformat(),
        "note": (
            "Briefs are computed over the bounded processed cohort only. "
            "Restricted and excluded records are visible in separate outcomes "
            "and are not briefed as actionable opportunities. Synthetic fixtures "
            "are NOT real market data."
        ),
    }
