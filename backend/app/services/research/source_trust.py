"""Source Trust & Freshness engine (Lead Hunter V2 Stage 06, Command 018-R18).

Computes FOUR SEPARATE dimensions from stored evidence — never collapsed into
a single "trust percentage":

A. SOURCE GOVERNANCE — where the data came from and whether it was authorized.
B. EVIDENCE QUALITY — completeness/consistency of the observation itself.
C. FRESHNESS — age of the fact (observation date authoritative).
D. SOURCE RELATIONSHIPS — corroboration vs conflict vs duplicate.

Pure derivation over stored evidence. No network, no fabrication. A known URL
is NOT a verified fact. Two synthetic fixtures are NOT independent real-world
verification. Kept distinct from ICP fit and buying intent.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Optional

from app.models.research_candidate import ResearchCandidate
from app.models.research_evidence import ResearchEvidence
from app.services.research.evidence_refs import evidence_refs

# Source governance statuses
SOURCE_ALLOWED_FOR_FIXTURE = "SOURCE_ALLOWED_FOR_FIXTURE"
SOURCE_LIVE_BLOCKED = "SOURCE_LIVE_BLOCKED"

# Evidence quality statuses
EVIDENCE_UNVERIFIED = "EVIDENCE_UNVERIFIED"
EVIDENCE_CORROBORATED = "EVIDENCE_CORROBORATED"
EVIDENCE_CONFLICTED = "EVIDENCE_CONFLICTED"

# Freshness statuses
FRESHNESS_UNKNOWN = "FRESHNESS_UNKNOWN"
FRESHNESS_CURRENT = "FRESHNESS_CURRENT"
FRESHNESS_STALE = "FRESHNESS_STALE"
REQUIRES_HUMAN_REVIEW = "REQUIRES_HUMAN_REVIEW"

# Default field TTLs (days) — documented policy, not objective fact.
DEFAULT_FIELD_TTL_DAYS = 180
FIELD_TTL_DAYS = {
    "company_status": 90,
    "industry": 365,
    "region": 365,
    "business_description": 365,
}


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


def _source_id(source_url: str) -> str:
    try:
        return source_url.split("://", 1)[1].split("/", 1)[0]
    except Exception:
        return "unknown"


def _governance(evidence_rows: list[ResearchEvidence]) -> dict[str, Any]:
    """A. Source governance: fixture vs live, authorization status."""
    source_ids = sorted({_source_id(ev.source_url) for ev in evidence_rows})
    # All current sources are offline fixtures (no live client).
    fixture_sources = [s for s in source_ids if s.startswith("synthetic")]
    live_sources = [s for s in source_ids if not s.startswith("synthetic")]
    return {
        "source_ids": source_ids,
        "fixture_sources": fixture_sources,
        "live_sources": live_sources,
        "status": SOURCE_ALLOWED_FOR_FIXTURE if fixture_sources and not live_sources else SOURCE_LIVE_BLOCKED,
        "note": "Fixture sources are permitted for offline synthetic testing only. No source is approved for live company research.",
    }


def _evidence_quality(evidence_rows: list[ResearchEvidence]) -> dict[str, Any]:
    """B. Evidence quality: completeness, consistency, verification outcome."""
    total = len(evidence_rows)
    if total == 0:
        return {"status": EVIDENCE_UNVERIFIED, "observations": 0, "corroborating_sources": 0}
    sources = {_source_id(ev.source_url) for ev in evidence_rows}
    # Corroborated only when 2+ DISTINCT sources support the candidate.
    corroborated = len(sources) >= 2
    outcomes = {ev.verification_outcome for ev in evidence_rows}
    conflicted = "conflicted" in outcomes or "disputed" in outcomes
    if conflicted:
        status = EVIDENCE_CONFLICTED
    elif corroborated:
        status = EVIDENCE_CORROBORATED
    else:
        status = EVIDENCE_UNVERIFIED
    return {
        "status": status,
        "observations": total,
        "corroborating_sources": len(sources),
        "note": "Corroboration requires 2+ distinct sources; fixtures are not independent real-world verification.",
    }


def _freshness(evidence_rows: list[ResearchEvidence], candidate: ResearchCandidate) -> dict[str, Any]:
    """C. Freshness: observation date authoritative; import date != fact age."""
    obs_dates = [_as_dt(ev.observation_timestamp) for ev in evidence_rows if ev.observation_timestamp]
    obs_dates = [d for d in obs_dates if d]
    import_date = _as_dt(candidate.created_at)

    if not obs_dates:
        return {
            "status": FRESHNESS_UNKNOWN,
            "observation_date": None,
            "import_date": import_date.isoformat() if import_date else None,
            "note": "No observation date available; freshness UNKNOWN. Import date does not establish fact age.",
        }

    latest = max(obs_dates)
    age_days = (_now() - latest).days

    # Future-dated evidence => explicit review.
    if age_days < 0:
        return {
            "status": REQUIRES_HUMAN_REVIEW,
            "observation_date": latest.isoformat(),
            "import_date": import_date.isoformat() if import_date else None,
            "age_days": age_days,
            "note": "Evidence is future-dated; requires human review.",
        }

    ttl = DEFAULT_FIELD_TTL_DAYS
    status = FRESHNESS_CURRENT if age_days <= ttl else FRESHNESS_STALE
    return {
        "status": status,
        "observation_date": latest.isoformat(),
        "import_date": import_date.isoformat() if import_date else None,
        "age_days": age_days,
        "policy_ttl_days": ttl,
        "note": "Freshness uses observation date; import date is not the fact's age.",
    }


def _relationships(evidence_rows: list[ResearchEvidence]) -> dict[str, Any]:
    """D. Source relationships: duplicates, corroboration, conflicts."""
    sources = [_source_id(ev.source_url) for ev in evidence_rows]
    duplicates = len(sources) != len(set(sources))
    outcomes = [ev.verification_outcome for ev in evidence_rows]
    conflicted = any(o in ("conflicted", "disputed") for o in outcomes)
    return {
        "duplicate_observations": duplicates,
        "conflicting_observations": conflicted,
        "note": "Duplicate/conflict flags reflect stored observations only; no independence is assumed.",
    }


def assess_source_trust(
    candidate: ResearchCandidate,
    evidence_rows: list[ResearchEvidence],
) -> dict[str, Any]:
    """Compute Stage 06 Source Trust & Freshness (four separate dimensions).

    Trust is NOT collapsed into a single percentage. ICP fit, source trust,
    evidence quality, freshness and buying intent remain independent.
    """
    return {
        "candidate_id": str(candidate.id),
        "evidence_refs": evidence_refs(evidence_rows),
        "governance": _governance(evidence_rows),
        "evidence_quality": _evidence_quality(evidence_rows),
        "freshness": _freshness(evidence_rows, candidate),
        "relationships": _relationships(evidence_rows),
        "evaluated_at": _now().isoformat(),
        "note": "Source trust is distinct from ICP fit, evidence confidence, and buying intent. No outreach permission is granted.",
    }