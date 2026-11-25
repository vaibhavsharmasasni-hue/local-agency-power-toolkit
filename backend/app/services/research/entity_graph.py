"""Entity Graph & Deduplication (Lead Hunter V2 Stage 12, Command 018-R24).

Conservative entity relationship + deduplication layer built on the existing
Stage 04 candidate-resolution foundation. Represents entity nodes, observation
nodes, and evidence-backed relationships. Never fabricates ownership,
subsidiaries, or shared directors. Pure derivation — no network, no CRM writes.

Classifications: CONFIRMED_SAME_ENTITY / POSSIBLE_DUPLICATE / IDENTITY_CONFLICT
/ DISTINCT_ENTITIES / INSUFFICIENT_EVIDENCE.

Relationships: SAME_ENTITY_SUPPORTED / POSSIBLE_DUPLICATE / IDENTITY_CONFLICT
/ SHARED_IDENTIFIER / OBSERVED_NAME_VARIANT / UNRESOLVED.
"""

from __future__ import annotations

import re
from typing import Any, Optional

from app.models.research_candidate import ResearchCandidate
from app.models.research_evidence import ResearchEvidence

CONFIRMED_SAME_ENTITY = "CONFIRMED_SAME_ENTITY"
POSSIBLE_DUPLICATE = "POSSIBLE_DUPLICATE"
IDENTITY_CONFLICT = "IDENTITY_CONFLICT"
DISTINCT_ENTITIES = "DISTINCT_ENTITIES"
INSUFFICIENT_EVIDENCE = "INSUFFICIENT_EVIDENCE"

SAME_ENTITY_SUPPORTED = "SAME_ENTITY_SUPPORTED"
POSSIBLE_DUP = "POSSIBLE_DUPLICATE"
IDENTITY_CONFLICT_REL = "IDENTITY_CONFLICT"
SHARED_IDENTIFIER = "SHARED_IDENTIFIER"
OBSERVED_NAME_VARIANT = "OBSERVED_NAME_VARIANT"
UNRESOLVED = "UNRESOLVED"

_SUFFIXES = {"inc", "llc", "ltd", "limited", "corp", "corporation", "company", "co", "pvt", "private"}


def _norm_name(name: Optional[str]) -> str:
    if not name:
        return ""
    tokens = re.findall(r"[a-z0-9]+", name.lower())
    return " ".join(t for t in tokens if t not in _SUFFIXES)


def _reg_key(reg: Optional[str]) -> str:
    return (reg or "").strip().lower()


def _ns_key(ns: Optional[str]) -> str:
    return (ns or "").strip().lower()


def build_entity_graph(
    candidates: list[ResearchCandidate],
    evidence_by_candidate: dict[str, list[ResearchEvidence]],
) -> dict[str, Any]:
    """Build an evidence-grounded entity graph over candidates.

    Returns nodes (candidates), observation nodes (evidence), and relationships.
    Pure derivation — no fabricated edges.
    """
    nodes = []
    for c in candidates:
        nodes.append({
            "candidate_id": str(c.id),
            "company_name": c.company_name,
            "normalized_name": _norm_name(c.company_name),
            "research_job_id": c.research_job_id,
            "is_duplicate": bool(c.is_duplicate),
            "duplicate_of": str(c.duplicate_of) if c.duplicate_of else None,
            "registration_id": getattr(c, "registration_id", None),
            "registration_namespace": getattr(c, "registration_namespace", None),
        })

    # Observation nodes (evidence records).
    observations = []
    for cid, evs in evidence_by_candidate.items():
        for ev in evs:
            observations.append({
                "candidate_id": cid,
                "evidence_id": str(ev.id),
                "source_url": ev.source_url,
                "source_record_id": _extract_record_id(ev.source_url),
                "fact_supported": ev.fact_supported,
                "observation_timestamp": ev.observation_timestamp.isoformat() if ev.observation_timestamp else None,
            })

    # Relationships: compare candidates pairwise within the same tenant.
    relationships = []
    for i in range(len(candidates)):
        for j in range(i + 1, len(candidates)):
            a, b = candidates[i], candidates[j]
            if a.client_company_id != b.client_company_id:
                continue
            rel = _assess_relationship(a, b)
            if rel["relationship"] != UNRESOLVED:
                relationships.append(rel)

    return {
        "nodes": nodes,
        "observations": observations,
        "relationships": relationships,
        "node_count": len(nodes),
        "observation_count": len(observations),
        "relationship_count": len(relationships),
        "note": "Entity graph derived from stored candidates + evidence. No fabricated ownership/subsidiary/director relationships. Synthetic fixtures are NOT real market data.",
    }


def _extract_record_id(source_url: str) -> str:
    try:
        rest = source_url.split("://", 1)[1]
        parts = rest.split("/", 1)
        return parts[1] if len(parts) > 1 else ""
    except Exception:
        return ""


def _assess_relationship(a: ResearchCandidate, b: ResearchCandidate) -> dict[str, Any]:
    """Assess the relationship between two candidates. Conservative.

    Namespace-aware identifier comparison:
    - Same namespace + same identifier → CONFIRMED_SAME_ENTITY
    - Same identifier value, different namespaces → SHARED_IDENTIFIER (no automatic confirmation)
    - Same identifier value, unknown namespace → preserve uncertainty (no confirmation)
    - Different identifiers + same name → IDENTITY_CONFLICT (only if namespaces are comparable)
    - Same name, no shared identifier → POSSIBLE_DUPLICATE (not confirmed)
    - No reliable match → INSUFFICIENT_EVIDENCE
    """
    reg_a = _reg_key(getattr(a, "registration_id", None))
    reg_b = _reg_key(getattr(b, "registration_id", None))
    ns_a = _ns_key(getattr(a, "registration_namespace", None))
    ns_b = _ns_key(getattr(b, "registration_namespace", None))
    name_a = _norm_name(a.company_name)
    name_b = _norm_name(b.company_name)

    same_name = bool(name_a and name_b and name_a == name_b)
    same_reg_value = bool(reg_a and reg_b and reg_a == reg_b)
    same_namespace = bool(ns_a and ns_b and ns_a == ns_b)
    both_have_reg = bool(reg_a and reg_b)
    both_have_namespace = bool(ns_a and ns_b)

    # Strong identifier match: same namespace + same value.
    if both_have_reg and same_reg_value:
        if same_namespace:
            return {
                "entity_a": str(a.id),
                "entity_b": str(b.id),
                "relationship": SAME_ENTITY_SUPPORTED,
                "classification": CONFIRMED_SAME_ENTITY,
                "rule": "same registration identifier and namespace",
                "evidence": [str(a.id), str(b.id)],
            }
        # Same value, different namespaces: no automatic confirmation.
        return {
            "entity_a": str(a.id),
            "entity_b": str(b.id),
            "relationship": SHARED_IDENTIFIER,
            "classification": INSUFFICIENT_EVIDENCE,
            "rule": "same registration identifier, different namespaces",
            "evidence": [str(a.id), str(b.id)],
        }

    # Same identifier value but unknown namespace: preserve uncertainty.
    if same_reg_value and not both_have_namespace:
        return {
            "entity_a": str(a.id),
            "entity_b": str(b.id),
            "relationship": UNRESOLVED,
            "classification": INSUFFICIENT_EVIDENCE,
            "rule": "same registration identifier, namespace unknown",
            "evidence": [],
        }

    # Different identifiers: conflict ONLY if credible same-entity indicators
    # (same normalized name) exist AND namespaces are comparable.
    if both_have_reg and not same_reg_value and same_name and both_have_namespace:
        return {
            "entity_a": str(a.id),
            "entity_b": str(b.id),
            "relationship": IDENTITY_CONFLICT_REL,
            "classification": IDENTITY_CONFLICT,
            "rule": "same normalized name but conflicting registration identifiers",
            "evidence": [str(a.id), str(b.id)],
        }

    # Name-only match → possible (not confirmed).
    if same_name:
        return {
            "entity_a": str(a.id),
            "entity_b": str(b.id),
            "relationship": OBSERVED_NAME_VARIANT,
            "classification": POSSIBLE_DUPLICATE,
            "rule": "same normalized name, no shared registration identifier",
            "evidence": [str(a.id), str(b.id)],
        }

    return {
        "entity_a": str(a.id),
        "entity_b": str(b.id),
        "relationship": UNRESOLVED,
        "classification": INSUFFICIENT_EVIDENCE,
        "rule": "no reliable identifier or name match",
        "evidence": [],
    }