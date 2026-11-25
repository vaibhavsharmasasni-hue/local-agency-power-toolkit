"""Multi-source company discovery + governance (Lead Hunter V2 Stage 04, Command 018-R16).

Provides:
- Source registry with approval status (default-deny).
- Two distinct OFFLINE synthetic source adapters with DIFFERENT field formats
  to exercise real normalization.
- Normalization into the candidate model.
- Cautious cross-source entity resolution (strong identifiers; names alone
  are not proof).

All sources are synthetic/offline. No live network. No source is approved
for live access by this module — APPROVED_SOURCES (live) stays empty.
"""

from __future__ import annotations

import re
import uuid
from dataclasses import dataclass, field
from typing import Any, Optional

from app.services.research.provenance import Provenance

# ---------------------------------------------------------------------------
# Source governance
# ---------------------------------------------------------------------------

CONFIRMED_DUPLICATE = "CONFIRMED_DUPLICATE"
POSSIBLE_DUPLICATE = "POSSIBLE_DUPLICATE"
DISTINCT = "DISTINCT"
INSUFFICIENT_EVIDENCE = "INSUFFICIENT_EVIDENCE"


@dataclass
class SourceDefinition:
    """Governance record for a research source. Default-deny for live access."""

    source_id: str
    publisher: str
    source_category: str
    retrieval_method: str
    permitted_fields: list[str]
    license_verified: bool = False
    authorization_evidence: Optional[str] = None
    access_restrictions: Optional[str] = None
    rate_limit: Optional[int] = None
    approval_status: str = "PENDING"  # PENDING / APPROVED / BLOCKED
    attribution: Optional[str] = None

    @property
    def live_access_allowed(self) -> bool:
        # Live access requires explicit approval AND verified license AND a
        # non-offline retrieval method. Offline fixtures NEVER allow live access.
        if self.retrieval_method.startswith("offline"):
            return False
        return self.approval_status == "APPROVED" and self.license_verified


# Registry of sources. All SYNTHETIC/offline for this command.
SOURCE_REGISTRY: dict[str, SourceDefinition] = {
    "synthetic-alpha": SourceDefinition(
        source_id="synthetic-alpha",
        publisher="Synthetic Test Source A",
        source_category="offline_fixture",
        retrieval_method="offline_csv",
        permitted_fields=["company_name", "industry", "city", "state", "registration_id"],
        license_verified=True,
        authorization_evidence="offline synthetic fixture — no live access",
        approval_status="APPROVED",  # offline fixture only
        attribution="Synthetic demo data",
    ),
    "synthetic-beta": SourceDefinition(
        source_id="synthetic-beta",
        publisher="Synthetic Test Source B",
        source_category="offline_fixture",
        retrieval_method="offline_json",
        permitted_fields=["legal_name", "business_category", "location", "company_identifier"],
        license_verified=True,
        authorization_evidence="offline synthetic fixture — no live access",
        approval_status="APPROVED",
        attribution="Synthetic demo data",
    ),
}


def list_sources() -> list[dict[str, Any]]:
    return [
        {
            "source_id": s.source_id,
            "publisher": s.publisher,
            "source_category": s.source_category,
            "retrieval_method": s.retrieval_method,
            "permitted_fields": s.permitted_fields,
            "approval_status": s.approval_status,
            "live_access_allowed": s.live_access_allowed,
        }
        for s in SOURCE_REGISTRY.values()
    ]


def is_source_available(source_id: str) -> bool:
    return source_id in SOURCE_REGISTRY


# ---------------------------------------------------------------------------
# Synthetic source adapters (offline, distinct field formats)
# ---------------------------------------------------------------------------

# Source A format: company_name / industry / city / state / registration_id
SYNTHETIC_ALPHA_ROWS = [
    {"company_name": "Acme Discovery Co", "industry": "software", "city": "Austin",
     "state": "TX", "registration_id": "REG-A-001", "registration_namespace": "REG"},
    {"company_name": "Globex Discovery Inc", "industry": "software", "city": "Seattle",
     "state": "WA", "registration_id": "REG-A-002", "registration_namespace": "REG"},
]

# Source B format: legal_name / business_category / location / company_identifier
SYNTHETIC_BETA_ROWS = [
    {"legal_name": "Acme Discovery Company", "business_category": "software",
     "location": "Austin, TX", "company_identifier": "REG-A-001",  # same reg id as A-001 -> duplicate
     "registration_namespace": "REG"},
    {"legal_name": "Initech Discovery LLC", "business_category": "software",
     "location": "Boston, MA", "company_identifier": "REG-B-003",
     "registration_namespace": "REG"},
]


def _split_location(loc: str) -> tuple[Optional[str], Optional[str]]:
    if not loc:
        return None, None
    parts = [p.strip() for p in loc.split(",")]
    if len(parts) >= 2:
        return parts[0], parts[1]
    return parts[0] if parts else None, None


def fetch_source_records(source_id: str) -> list[dict[str, Any]]:
    """Return normalized records from an offline synthetic source.

    Each returned record has a uniform shape with provenance. No network.
    """
    if source_id == "synthetic-alpha":
        out = []
        for r in SYNTHETIC_ALPHA_ROWS:
            out.append({
                "company_name": r["company_name"],
                "industry": r["industry"],
                "city": r["city"],
                "region": r["state"],
                "registration_id": r["registration_id"],
                "registration_namespace": r.get("registration_namespace"),
                "source_id": "synthetic-alpha",
                "source_record_id": r["registration_id"],
                "provenance": Provenance.SYNTHETIC_FIXTURE.value,
            })
        return out
    if source_id == "synthetic-beta":
        out = []
        for r in SYNTHETIC_BETA_ROWS:
            city, region = _split_location(r["location"])
            out.append({
                "company_name": r["legal_name"],
                "industry": r["business_category"],
                "city": city,
                "region": region,
                "registration_id": r["company_identifier"],
                "registration_namespace": r.get("registration_namespace"),
                "source_id": "synthetic-beta",
                "source_record_id": r["company_identifier"],
                "provenance": Provenance.SYNTHETIC_FIXTURE.value,
            })
        return out
    return []


# ---------------------------------------------------------------------------
# Normalization
# ---------------------------------------------------------------------------

def normalize_record(raw: dict[str, Any]) -> dict[str, Any]:
    """Normalize a source record into the candidate shape. Preserves source values."""
    return {
        "company_name": (raw.get("company_name") or "").strip() or None,
        "industry": (raw.get("industry") or "").strip().lower() or None,
        "city": (raw.get("city") or "").strip() or None,
        "region": (raw.get("region") or "").strip() or None,
        "registration_id": (raw.get("registration_id") or "").strip() or None,
        "registration_namespace": (raw.get("registration_namespace") or "").strip() or None,
        "source_id": raw.get("source_id"),
        "source_record_id": raw.get("source_record_id"),
        "provenance": raw.get("provenance", Provenance.UNKNOWN_OR_UNVERIFIED.value),
    }


# ---------------------------------------------------------------------------
# Entity resolution / deduplication
# ---------------------------------------------------------------------------

_SUFFIXES = {"inc", "llc", "ltd", "limited", "corp", "corporation", "company", "co", "pvt", "private"}


def _normalize_name(name: Optional[str]) -> str:
    if not name:
        return ""
    tokens = re.findall(r"[a-z0-9]+", name.lower())
    tokens = [t for t in tokens if t not in _SUFFIXES]
    return " ".join(tokens)


def _reg_key(reg: Optional[str]) -> str:
    return (reg or "").strip().lower()


def resolve_duplicate(
    existing: list[dict[str, Any]],
    candidate: dict[str, Any],
) -> tuple[str, Optional[str]]:
    """Classify a candidate against existing records.

    Returns (classification, matched_source_record_id).
    - CONFIRMED_DUPLICATE: same non-empty registration_id.
    - POSSIBLE_DUPLICATE: same normalized name but no shared registration id.
    - DISTINCT: no match.
    - INSUFFICIENT_EVIDENCE: candidate has neither name nor registration id.
    """
    cand_reg = _reg_key(candidate.get("registration_id"))
    cand_name = _normalize_name(candidate.get("company_name"))

    if not cand_reg and not cand_name:
        return INSUFFICIENT_EVIDENCE, None

    # Strong identifier match first.
    if cand_reg:
        for e in existing:
            if _reg_key(e.get("registration_id")) == cand_reg:
                return CONFIRMED_DUPLICATE, e.get("source_record_id")

    # Name-only match -> possible (not confirmed).
    if cand_name:
        for e in existing:
            if _normalize_name(e.get("company_name")) == cand_name:
                return POSSIBLE_DUPLICATE, e.get("source_record_id")

    return DISTINCT, None


def discover_from_sources(
    source_ids: list[str],
    *,
    max_records: int = 100,
) -> dict[str, Any]:
    """Run multi-source discovery across offline synthetic sources.

    Returns normalized records with duplicate classification. No network.
    """
    all_records: list[dict[str, Any]] = []
    for sid in source_ids:
        if not is_source_available(sid):
            continue
        for raw in fetch_source_records(sid):
            all_records.append(normalize_record(raw))
            if len(all_records) >= max_records:
                break

    # Classify duplicates against earlier records (cross-source).
    seen: list[dict[str, Any]] = []
    results: list[dict[str, Any]] = []
    for rec in all_records:
        cls, matched = resolve_duplicate(seen, rec)
        rec_out = dict(rec)
        rec_out["duplicate_status"] = cls
        rec_out["duplicate_of"] = matched
        results.append(rec_out)
        # Only distinct records become the "existing" baseline for later matches.
        if cls == DISTINCT:
            seen.append(rec)

    return {
        "records": results,
        "total": len(results),
        "confirmed_duplicates": sum(1 for r in results if r["duplicate_status"] == CONFIRMED_DUPLICATE),
        "possible_duplicates": sum(1 for r in results if r["duplicate_status"] == POSSIBLE_DUPLICATE),
        "distinct": sum(1 for r in results if r["duplicate_status"] == DISTINCT),
        "sources": source_ids,
    }