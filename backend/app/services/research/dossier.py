"""Company Intelligence Dossier builder (Lead Hunter V2 Stage 05, Command 018-R17).

Builds a structured, evidence-grounded dossier from STORED candidate + evidence
records. Pure derivation — no new data, no network, no fabrication.

Answers: what do we know, which sources support it, what conflicts, what is
missing, and how fresh/reliable is it. Keeps fit, intent, freshness,
completeness and identity certainty as SEPARATE concepts.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Optional

from app.models.research_candidate import ResearchCandidate
from app.models.research_evidence import ResearchEvidence
from app.services.research.provenance import Provenance

FRESH_UNKNOWN = "UNKNOWN"


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _as_dt(v) -> Optional[datetime]:
    if v is None:
        return None
    if isinstance(v, datetime):
        return v if v.tzinfo else v.replace(tzinfo=timezone.utc)
    if isinstance(v, str):
        try:
            dt = datetime.fromisoformat(v)
            return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)
        except ValueError:
            return None
    return None


def _freshness(observation: Optional[datetime], imported: Optional[datetime]) -> dict[str, Any]:
    """Conservative freshness. Observation date is authoritative; import date
    is NOT the fact's age. Missing observation -> UNKNOWN."""
    obs = _as_dt(observation)
    imp = _as_dt(imported)
    if obs is None:
        return {"status": FRESH_UNKNOWN, "observation_date": None, "import_date": imp.isoformat() if imp else None}
    age_days = (_now() - obs).days
    if age_days <= 30:
        status = "FRESH"
    elif age_days <= 180:
        status = "AGING"
    else:
        status = "STALE"
    return {"status": status, "observation_date": obs.isoformat(), "import_date": imp.isoformat() if imp else None, "age_days": age_days}


def _extract_source_id(source_url: str) -> str:
    # offline://{source_id}/{record_id}
    try:
        rest = source_url.split("://", 1)[1]
        return rest.split("/", 1)[0]
    except Exception:
        return "unknown"


def _extract_record_id(source_url: str) -> str:
    try:
        rest = source_url.split("://", 1)[1]
        parts = rest.split("/", 1)
        return parts[1] if len(parts) > 1 else ""
    except Exception:
        return ""


def build_dossier(
    candidate: ResearchCandidate,
    evidence_rows: list[ResearchEvidence],
    *,
    job_icp_snapshot: Optional[dict] = None,
) -> dict[str, Any]:
    """Build an evidence-grounded company intelligence dossier. Pure derivation."""
    # A. Identity
    observed_names: list[dict[str, Any]] = []
    source_ids: set[str] = set()
    record_ids: list[str] = []
    provenance_set: set[str] = set()
    attributes: dict[str, dict[str, Any]] = {}
    evidence_entries: list[dict[str, Any]] = []

    for ev in evidence_rows:
        sid = _extract_source_id(ev.source_url)
        rid = _extract_record_id(ev.source_url)
        source_ids.add(sid)
        if rid:
            record_ids.append(rid)
        provenance_set.add((ev.source_classification or candidate.data_source or Provenance.UNKNOWN_OR_UNVERIFIED.value))
        # Original observed name is embedded in fact_supported for fixtures.
        observed_names.append({
            "source_id": sid,
            "source_record_id": rid,
            "fact": ev.fact_supported,
            "observation_timestamp": _as_dt(ev.observation_timestamp).isoformat() if ev.observation_timestamp else None,
        })
        evidence_entries.append({
            "evidence_id": str(ev.id),
            "source_id": sid,
            "source_record_id": rid,
            "source_url": ev.source_url,
            "source_title": ev.source_title,
            "fact_supported": ev.fact_supported,
            "confidence": ev.confidence,
            "verification_outcome": ev.verification_outcome,
            "provenance": ev.source_classification or candidate.data_source or Provenance.UNKNOWN_OR_UNVERIFIED.value,
            "observation_timestamp": _as_dt(ev.observation_timestamp).isoformat() if ev.observation_timestamp else None,
        })

    # B. Business characteristics (from candidate — the resolved entity)
    characteristics = {
        "industry": candidate.industry,
        "city": candidate.city,
        "region": candidate.region,
        "business_description": candidate.business_description,
        "published_services": candidate.published_services,
    }

    # D. Conflicts: different observed names are variants, not fraud.
    distinct_names = sorted({n["fact"] for n in observed_names if n["fact"]})
    name_variants = sorted({n for n in distinct_names})

    # E. Coverage: supported vs unknown required attributes
    required_attrs = ["company_name", "industry", "region"]
    known = [a for a in required_attrs if getattr(candidate, a, None)]
    unknown = [a for a in required_attrs if not getattr(candidate, a, None)]
    coverage = round(len(known) / len(required_attrs), 3) if required_attrs else 0.0

    # Freshness: use the most recent observation across evidence.
    obs_dates = [ _as_dt(ev.observation_timestamp) for ev in evidence_rows if ev.observation_timestamp ]
    obs_dates = [d for d in obs_dates if d]
    latest_obs = max(obs_dates) if obs_dates else None
    import_date = _as_dt(candidate.created_at)
    fresh = _freshness(latest_obs, import_date)

    # G. Further verification needs
    needs: list[str] = []
    for a in unknown:
        needs.append(f"Missing {a}")
    if not source_ids:
        needs.append("No source evidence available")
    if fresh["status"] == FRESH_UNKNOWN:
        needs.append("Observation date unknown — cannot assess freshness")

    return {
        "candidate_id": str(candidate.id),
        "research_job_id": candidate.research_job_id,
        "identity": {
            "canonical_name": candidate.company_name,
            "observed_names": observed_names,
            "name_variant_count": len(distinct_names),
            "registration_identifiers": sorted(set(record_ids)),
            "source_ids": sorted(source_ids),
            "entity_resolution": "resolved" if len(distinct_names) <= 1 else "resolved_with_name_variants",
        },
        "characteristics": characteristics,
        "source_evidence": evidence_entries,
        "conflicts": {
            "name_variants": name_variants,
            "note": "Name variants across sources are observations, not confirmed legal conflicts.",
            "unresolved_fields": [],
        },
        "coverage": {
            "required_attributes": required_attrs,
            "known": known,
            "unknown": unknown,
            "coverage_ratio": coverage,
        },
        "freshness": fresh,
        "icp_context": job_icp_snapshot,
        "further_verification_needs": needs,
        "provenance": sorted(provenance_set),
        "generated_at": _now().isoformat(),
    }