"""Stable evidence reference helper (Command 018-R26, Task 01).

Propagates ACTUAL stored ResearchEvidence primary keys through research
outputs so lineage is traceable to specific records (not just URLs).
Two observations sharing a URL remain distinct by evidence_id.
"""

from __future__ import annotations

from typing import Any

from app.models.research_evidence import ResearchEvidence


def evidence_refs(evidence_rows: list[ResearchEvidence]) -> list[dict[str, Any]]:
    """Return stable evidence references with actual stored IDs.

    Each ref: evidence_id (PK), candidate_id, source_url, source_record_id,
    source_title, fact_supported, observation_timestamp.
    """
    refs = []
    for ev in evidence_rows:
        refs.append({
            "evidence_id": str(ev.id),
            "candidate_id": str(ev.candidate_id) if getattr(ev, "candidate_id", None) else None,
            "source_url": ev.source_url,
            "source_record_id": _extract_record_id(ev.source_url),
            "source_title": ev.source_title,
            "fact_supported": ev.fact_supported,
            "observation_timestamp": ev.observation_timestamp.isoformat() if ev.observation_timestamp else None,
        })
    return refs


def _extract_record_id(source_url: str) -> str:
    try:
        rest = source_url.split("://", 1)[1]
        parts = rest.split("/", 1)
        return parts[1] if len(parts) > 1 else ""
    except Exception:
        return ""