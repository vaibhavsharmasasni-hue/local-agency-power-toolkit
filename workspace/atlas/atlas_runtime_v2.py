"""ATLAS Runtime V2 — production entry point.

Production path for ATLAS knowledge intelligence operations.
Validated via 8-thread cross-process test: 40/40 unique inserts, 0 errors.
"""

from __future__ import annotations

import json
import sys
from typing import Any, Dict, List, Optional

from atlas_core import AtlasCore, RECORD_TYPES, VERIFICATION_STATUSES


class AtlasRuntimeV2:
    """Production runtime facade over AtlasCore."""

    def __init__(self, workspace: str = "workspace/atlas") -> None:
        self.core = AtlasCore(workspace)

    # ------------------------------------------------------------------ #
    # Record operations
    # ------------------------------------------------------------------ #
    def add_record(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        return self.core.add_record(
            record_type=payload.get("type", "fact"),
            verification_status=payload.get("verification_status", "unverified"),
            content=payload.get("content"),
            entity_id=payload.get("entity_id"),
            project_id=payload.get("project_id"),
            keywords=payload.get("keywords"),
            evidence_refs=payload.get("evidence_refs"),
            supersedes=payload.get("supersedes"),
        )

    def get_record(self, record_id: str) -> Optional[Dict[str, Any]]:
        return self.core.get_record(record_id)

    def list_records(self, **kwargs) -> List[Dict[str, Any]]:
        return self.core.list_records(**kwargs)

    def search(self, query: str, limit: int = 10) -> List[Dict[str, Any]]:
        return self.core.search(query, limit=limit)

    def update_verification(self, record_id: str, status: str) -> Optional[Dict[str, Any]]:
        return self.core.update_verification(record_id, status)

    def get_supersession_chain(self, record_id: str) -> List[Dict[str, Any]]:
        return self.core.get_supersession_chain(record_id)

    def stats(self) -> Dict[str, Any]:
        return self.core.stats()

    # ------------------------------------------------------------------ #
    # Contract metadata
    # ------------------------------------------------------------------ #
    def contract(self) -> Dict[str, Any]:
        return {
            "record_types": sorted(RECORD_TYPES),
            "verification_statuses": sorted(VERIFICATION_STATUSES),
        }


def main() -> None:
    """CLI entry point for smoke testing."""
    import argparse

    parser = argparse.ArgumentParser(description="ATLAS Runtime V2")
    parser.add_argument("--stats", action="store_true", help="Show store statistics")
    parser.add_argument("--search", type=str, help="Search query")
    args = parser.parse_args()

    rt = AtlasRuntimeV2()
    if args.stats:
        print(json.dumps(rt.stats(), indent=2))
    elif args.search:
        results = rt.search(args.search)
        print(json.dumps(results, indent=2))
    else:
        print("ATLAS Runtime V2 ready. Use --stats or --search <query>.")


if __name__ == "__main__":
    main()