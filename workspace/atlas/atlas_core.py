"""ATLAS Core — validated record storage layer (V1.2).

Append-only JSONL records with entity registry, keyword/entity/project index,
type verification, supersession chain, and atomic writes.
"""

from __future__ import annotations

import json
import os
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

# ---------------------------------------------------------------------------
# Contract constants (mirrors knowledge_contract.json)
# ---------------------------------------------------------------------------
RECORD_TYPES = {"entity", "fact", "relation", "event", "decision", "artifact"}
VERIFICATION_STATUSES = {
    "unverified",
    "pending",
    "verified",
    "superseded",
    "rejected",
    "stale",
    "quarantined",
}
RELATIONSHIP_TYPES = {
    "IMPLEMENTED_BY",
    "DEPENDS_ON",
    "BLOCKS",
    "TRIGGERS",
    "PRECEDES",
    "SUPERSEDES",
    "CONTRADICTS",
    "EVIDENCE_FOR",
    "DERIVES_FROM",
    "AUTHORIZES",
    "CONTAINS",
    "RELATED_TO",
    "BELONGS_TO",
}

ID_PREFIX = "atlas"


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _new_id(record_type: str) -> str:
    return f"{ID_PREFIX}-{record_type}-{uuid.uuid4().hex[:8]}"


def _atomic_write(path: Path, text: str) -> None:
    """Write text to path atomically via tmp+rename."""
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(text, encoding="utf-8")
    tmp.replace(path)


# ---------------------------------------------------------------------------
# Core store
# ---------------------------------------------------------------------------
class AtlasCore:
    """Append-only record store with validation, indexing, and supersession."""

    def __init__(self, workspace: str | Path = "workspace/atlas") -> None:
        self.workspace = Path(workspace)
        self.records_path = self.workspace / "records.jsonl"
        self.entities_path = self.workspace / "entities.json"
        self.index_path = self.workspace / "index.json"
        self._lock = False  # single-process module lock

        self.workspace.mkdir(parents=True, exist_ok=True)
        self._records: List[Dict[str, Any]] = []
        self._entities: Dict[str, Dict[str, Any]] = {}
        self._index: Dict[str, Any] = {
            "by_type": {rt: [] for rt in RECORD_TYPES},
            "by_entity": {},
            "by_project": {},
            "by_keyword": {},
        }
        self._load()

    # ------------------------------------------------------------------ #
    # Loading / persistence
    # ------------------------------------------------------------------ #
    def _load(self) -> None:
        if self.records_path.exists():
            with self.records_path.open("r", encoding="utf-8") as f:
                for line in f:
                    line = line.strip()
                    if line:
                        try:
                            rec = json.loads(line)
                            self._records.append(rec)
                            self._index_record(rec)
                        except json.JSONDecodeError:
                            continue  # skip corrupt lines
        if self.entities_path.exists():
            with self.entities_path.open("r", encoding="utf-8") as f:
                self._entities = json.load(f)
        if self.index_path.exists():
            with self.index_path.open("r", encoding="utf-8") as f:
                self._index = json.load(f)

    def _persist(self) -> None:
        _atomic_write(
            self.records_path,
            "\n".join(json.dumps(r, ensure_ascii=False) for r in self._records) + "\n",
        )
        _atomic_write(self.entities_path, json.dumps(self._entities, ensure_ascii=False, indent=2))
        _atomic_write(self.index_path, json.dumps(self._index, ensure_ascii=False, indent=2))

    def _index_record(self, rec: Dict[str, Any]) -> None:
        rid = rec["id"]
        rtype = rec["type"]
        self._index["by_type"].setdefault(rtype, []).append(rid)
        entity_id = rec.get("entity_id")
        if entity_id:
            self._index["by_entity"].setdefault(entity_id, []).append(rid)
        project_id = rec.get("project_id")
        if project_id:
            self._index["by_project"].setdefault(project_id, []).append(rid)
        for kw in rec.get("keywords", []):
            self._index["by_keyword"].setdefault(kw.lower(), []).append(rid)

    # ------------------------------------------------------------------ #
    # Validation
    # ------------------------------------------------------------------ #
    def _validate(self, rec: Dict[str, Any]) -> None:
        rtype = rec.get("type")
        if rtype not in RECORD_TYPES:
            raise ValueError(f"Invalid record type: {rtype!r}")
        vstatus = rec.get("verification_status")
        if vstatus not in VERIFICATION_STATUSES:
            raise ValueError(f"Invalid verification status: {vstatus!r}")
        if "id" not in rec:
            rec["id"] = _new_id(rtype)
        if "created_at" not in rec:
            rec["created_at"] = _utc_now()
        rec.setdefault("updated_at", rec["created_at"])
        rec.setdefault("keywords", [])
        rec.setdefault("superseded_by", None)
        rec.setdefault("supersedes", None)
        rec.setdefault("evidence_refs", [])
        rec.setdefault("project_id", None)
        rec.setdefault("entity_id", None)

    # ------------------------------------------------------------------ #
    # Public API
    # ------------------------------------------------------------------ #
    def add_record(
        self,
        record_type: str,
        verification_status: str = "unverified",
        content: Optional[Dict[str, Any]] = None,
        entity_id: Optional[str] = None,
        project_id: Optional[str] = None,
        keywords: Optional[List[str]] = None,
        evidence_refs: Optional[List[str]] = None,
        supersedes: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Add a validated record. Supersession chain preserved."""
        rec: Dict[str, Any] = {
            "type": record_type,
            "verification_status": verification_status,
            "content": content or {},
            "entity_id": entity_id,
            "project_id": project_id,
            "keywords": keywords or [],
            "evidence_refs": evidence_refs or [],
            "supersedes": supersedes,
            "superseded_by": None,
        }
        self._validate(rec)
        self._records.append(rec)
        self._index_record(rec)

        # If superseding another record, mark it superseded
        if supersedes:
            for existing in self._records:
                if existing["id"] == supersedes:
                    existing["superseded_by"] = rec["id"]
                    existing["verification_status"] = "superseded"
                    existing["updated_at"] = _utc_now()
                    break

        self._persist()
        return dict(rec)

    def get_record(self, record_id: str) -> Optional[Dict[str, Any]]:
        for rec in self._records:
            if rec["id"] == record_id:
                return dict(rec)
        return None

    def list_records(
        self,
        record_type: Optional[str] = None,
        verification_status: Optional[str] = None,
        entity_id: Optional[str] = None,
        project_id: Optional[str] = None,
        keyword: Optional[str] = None,
        include_superseded: bool = False,
    ) -> List[Dict[str, Any]]:
        results: List[Dict[str, Any]] = []
        for rec in self._records:
            if record_type and rec["type"] != record_type:
                continue
            if verification_status and rec["verification_status"] != verification_status:
                continue
            if not include_superseded and rec["verification_status"] == "superseded":
                continue
            if entity_id and rec.get("entity_id") != entity_id:
                continue
            if project_id and rec.get("project_id") != project_id:
                continue
            if keyword:
                kws = [k.lower() for k in rec.get("keywords", [])]
                content_str = json.dumps(rec.get("content", {})).lower()
                if keyword.lower() not in kws and keyword.lower() not in content_str:
                    continue
            results.append(dict(rec))
        return results

    def update_verification(
        self, record_id: str, new_status: str
    ) -> Optional[Dict[str, Any]]:
        if new_status not in VERIFICATION_STATUSES:
            raise ValueError(f"Invalid verification status: {new_status!r}")
        for rec in self._records:
            if rec["id"] == record_id:
                rec["verification_status"] = new_status
                rec["updated_at"] = _utc_now()
                self._persist()
                return dict(rec)
        return None

    def get_supersession_chain(self, record_id: str) -> List[Dict[str, Any]]:
        """Return full chain: original -> ... -> current (non-superseded)."""
        chain: List[Dict[str, Any]] = []
        current = self.get_record(record_id)
        if not current:
            return chain
        # Walk backwards via supersedes
        visited = set()
        node = current
        while node and node["id"] not in visited:
            visited.add(node["id"])
            chain.insert(0, dict(node))
            if node.get("supersedes"):
                node = self.get_record(node["supersedes"])
            else:
                node = None
        return chain

    def search(self, query: str, limit: int = 10) -> List[Dict[str, Any]]:
        """Keyword + verification-ranked search (V1.2 retrieval)."""
        q = query.lower()
        scored: List[tuple[int, Dict[str, Any]]] = []
        for rec in self._records:
            if rec["verification_status"] == "superseded":
                continue
            score = 0
            content_str = json.dumps(rec.get("content", {})).lower()
            kws = [k.lower() for k in rec.get("keywords", [])]
            if q in kws:
                score += 10
            if q in content_str:
                score += 5
            if rec["verification_status"] == "verified":
                score += 3
            elif rec["verification_status"] == "pending":
                score += 1
            if score > 0:
                scored.append((score, dict(rec)))
        scored.sort(key=lambda x: x[0], reverse=True)
        return [r for _, r in scored[:limit]]

    def stats(self) -> Dict[str, Any]:
        by_type: Dict[str, int] = {rt: 0 for rt in RECORD_TYPES}
        by_status: Dict[str, int] = {s: 0 for s in VERIFICATION_STATUSES}
        for rec in self._records:
            by_type[rec["type"]] = by_type.get(rec["type"], 0) + 1
            by_status[rec["verification_status"]] = by_status.get(rec["verification_status"], 0) + 1
        return {
            "total_records": len(self._records),
            "total_entities": len(self._entities),
            "by_type": by_type,
            "by_verification_status": by_status,
            "superseded_count": by_status.get("superseded", 0),
        }