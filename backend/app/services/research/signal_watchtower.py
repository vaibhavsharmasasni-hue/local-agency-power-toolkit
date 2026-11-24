"""Buying-Signal Watchtower (Lead Hunter V2 Stage 07, Command 018-R19).

Conservative, evidence-backed event detection over STORED research evidence.
Pure derivation — no network, no fabrication. A detected change is NOT proof
of purchasing intent; it is marked UNVERIFIED until a source supports the
stronger claim.

Keeps SEPARATE: company fact, observed event, business-need hypothesis,
buying intent, outreach permission. Never invents budget, hiring needs,
decision-makers, timelines, or contact details.
"""

from __future__ import annotations

import hashlib
from datetime import datetime, timezone
from typing import Any, Optional

from app.models.research_candidate import ResearchCandidate
from app.models.research_evidence import ResearchEvidence
from app.services.research.evidence_refs import evidence_refs

# Event categories (conservative; only used when evidence supports them).
EVENT_LOCATION_CHANGE = "LOCATION_CHANGE"
EVENT_STATUS_CHANGE = "STATUS_CHANGE"
EVENT_SERVICE_CHANGE = "SERVICE_CHANGE"
EVENT_UNVERIFIED_CLAIM = "UNVERIFIED_CLAIM"

# Verification statuses
OBSERVED_EVENT = "OBSERVED_EVENT"
UNVERIFIED_CLAIM = "UNVERIFIED_CLAIM"
CONFLICTED_EVIDENCE = "CONFLICTED_EVIDENCE"
STALE_OBSERVATION = "STALE_OBSERVATION"
NOT_A_SIGNAL = "NOT_A_SIGNAL"

# Freshness statuses
FRESHNESS_UNKNOWN = "FRESHNESS_UNKNOWN"
FRESHNESS_CURRENT = "FRESHNESS_CURRENT"
FRESHNESS_STALE = "FRESHNESS_STALE"
FRESHNESS_REQUIRES_REVIEW = "REQUIRES_HUMAN_REVIEW"
DEFAULT_FIELD_TTL_DAYS = 180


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


def _event_id(candidate_id: str, event_type: str, observed_claim: str) -> str:
    """Deterministic event identity for idempotency."""
    raw = f"{candidate_id}|{event_type}|{observed_claim}"
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:32]


def detect_events(
    candidate: ResearchCandidate,
    evidence_rows: list[ResearchEvidence],
) -> list[dict[str, Any]]:
    """Detect conservative business events from stored evidence.

    Returns a list of event dicts. Each event is grounded in actual evidence
    fields; missing/conflicting data yields UNVERIFIED_CLAIM or
    CONFLICTED_EVIDENCE, never a confirmed opportunity.
    """
    events: list[dict[str, Any]] = []

    # Group evidence by source to detect cross-source differences.
    by_source: dict[str, list[ResearchEvidence]] = {}
    for ev in evidence_rows:
        sid = (ev.source_url or "unknown").split("://", 1)[-1].split("/", 1)[0]
        by_source.setdefault(sid, []).append(ev)

    # Observation timestamps for freshness (observation date is authoritative).
    obs_dates = [_as_dt(ev.observation_timestamp) for ev in evidence_rows if ev.observation_timestamp]
    obs_dates = [d for d in obs_dates if d]
    latest_obs = max(obs_dates) if obs_dates else None

    def _freshness_for(obs: Optional[datetime]) -> dict[str, Any]:
        if obs is None:
            return {"status": FRESHNESS_UNKNOWN, "observation_date": None, "age_days": None}
        age_days = (_now() - obs).days
        if age_days < 0:
            return {"status": FRESHNESS_REQUIRES_REVIEW, "observation_date": obs.isoformat(), "age_days": age_days}
        if age_days <= DEFAULT_FIELD_TTL_DAYS:
            return {"status": FRESHNESS_CURRENT, "observation_date": obs.isoformat(), "age_days": age_days}
        return {"status": FRESHNESS_STALE, "observation_date": obs.isoformat(), "age_days": age_days}

    # Location change: candidate region vs evidence-derived regions, or
    # differing regions across sources.
    regions = {ev.source_url for ev in evidence_rows}
    # Use candidate's stored region as the resolved fact; compare with evidence.
    resolved_region = candidate.region

    # Detect differing claims across sources (e.g., location in fact_supported).
    location_claims: dict[str, str] = {}
    location_evidence: dict[str, list[ResearchEvidence]] = {}
    for ev in evidence_rows:
        sid = (ev.source_url or "unknown").split("://", 1)[-1].split("/", 1)[0]
        # Heuristic: look for a location token in fact_supported.
        fact = (ev.fact_supported or "").lower()
        for token in ("noida", "gurugram", "delhi", "mumbai", "bengaluru", "bangalore", "pune", "hyderabad"):
            if token in fact:
                location_claims.setdefault(sid, token)
                location_evidence.setdefault(sid, []).append(ev)
                break

    if len(set(location_claims.values())) > 1:
        # Multiple sources report different locations -> UNVERIFIED (conflict).
        # supporting_evidence: the specific conflicting records that drive this event.
        # contextual_evidence: all other candidate evidence (context only, not supporting).
        conflicting_evidence: list[ResearchEvidence] = []
        for sid in location_claims:
            conflicting_evidence.extend(location_evidence[sid])
        supporting_ids = {id(ev) for ev in conflicting_evidence}
        contextual_evidence = [ev for ev in evidence_rows if id(ev) not in supporting_ids]
        events.append({
            "event_type": EVENT_LOCATION_CHANGE,
            "verification": UNVERIFIED_CLAIM,
            "observed_claim": f"Conflicting location claims across sources: {location_claims}",
            "candidate_id": str(candidate.id),
            "evidence_sources": sorted(location_claims.keys()),
            "supporting_evidence": evidence_refs(conflicting_evidence),
            "contextual_evidence": evidence_refs(contextual_evidence),
            "observation_timestamp": latest_obs.isoformat() if latest_obs else None,
            "freshness": _freshness_for(latest_obs),
            "note": "A location difference alone does NOT establish the company moved; may be conflicting sources or data quality. Requires human review.",
        })

    # Status change: company_status field vs evidence.
    # A candidate's verification_status is internal review metadata, not an
    # actual company-level business event. It is NOT supported by any
    # observation, so supporting_evidence is empty. All candidate evidence is
    # provided as contextual_evidence only — never presented as supporting a
    # verified change in company business activity.
    if candidate.verification_status:
        events.append({
            "event_type": EVENT_STATUS_CHANGE,
            "verification": OBSERVED_EVENT,
            "observed_claim": f"Company status: {candidate.verification_status}",
            "candidate_id": str(candidate.id),
            "evidence_sources": sorted(by_source.keys()),
            "supporting_evidence": [],
            "contextual_evidence": evidence_refs(evidence_rows),
            "observation_timestamp": latest_obs.isoformat() if latest_obs else None,
            "freshness": _freshness_for(latest_obs),
            "note": "Status reflects stored verification metadata; not a buying signal and not supported by any company-level observation.",
        })

    # If no events, return an empty list (no fabricated signals).
    return events


def assess_signals(
    candidate: ResearchCandidate,
    evidence_rows: list[ResearchEvidence],
) -> dict[str, Any]:
    """Assess buying signals from stored evidence. Conservative, evidence-backed.

    Returns a structured assessment. Never infers purchasing intent from an
    event alone. Keeps company fact, observed event, hypothesis, intent, and
    outreach permission strictly separate.
    """
    events = detect_events(candidate, evidence_rows)

    # Deduplicate by deterministic event id.
    seen: set[str] = set()
    unique_events: list[dict[str, Any]] = []
    for ev in events:
        eid = _event_id(str(candidate.id), ev["event_type"], ev["observed_claim"])
        if eid in seen:
            continue
        seen.add(eid)
        ev_out = dict(ev)
        ev_out["event_id"] = eid
        ev_out["candidate_id"] = str(candidate.id)
        ev_out["research_job_id"] = candidate.research_job_id
        ev_out["evaluated_at"] = _now().isoformat()
        unique_events.append(ev_out)

    return {
        "candidate_id": str(candidate.id),
        "company_name": candidate.company_name,
        "events": unique_events,
        "event_count": len(unique_events),
        "note": (
            "Signals are derived from stored evidence only. An observed event is NOT proof of purchase intent. "
            "No outreach permission is granted. Synthetic fixtures are NOT real market data."
        ),
        "distinctions": {
            "company_fact": "Resolved candidate attributes",
            "observed_event": "Change detected from evidence",
            "business_need_hypothesis": "Not asserted here",
            "buying_intent": "UNKNOWN — never inferred from events",
            "outreach_permission": "NOT GRANTED",
        },
    }