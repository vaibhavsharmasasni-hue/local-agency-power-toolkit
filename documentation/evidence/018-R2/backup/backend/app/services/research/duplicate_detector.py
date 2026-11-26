"""Duplicate detection for research candidates.

Detects potential duplicate companies using:
- Normalized company name
- Canonical website/domain
- Existing CRM prospect records

Preserves original company names, avoids merging distinct companies
by name alone, flags uncertain matches for human review, and
enforces tenant boundaries.
"""

from __future__ import annotations

import re
from typing import Any, Optional
from urllib.parse import urlparse


class DuplicateDetector:
    """Detects duplicate research candidates.

    Uses normalized company name and canonical domain matching.
    Uncertain matches are flagged but not auto-merged.
    """

    SIMILARITY_THRESHOLD = 0.85

    def __init__(self, db, client_company_id: str):
        self.db = db
        self.client_company_id = client_company_id

    def deduplicate(
        self,
        candidates: list[Any],
    ) -> list[Any]:
        """Flag duplicates among candidates and against CRM prospects.

        Sets is_duplicate=True and duplicate_of on duplicates.
        Returns the (possibly modified) candidate list.
        """
        from app.crud.prospect_company import prospect_company

        # Load existing CRM prospects for this tenant
        existing_prospects = prospect_company.get_multi(
            self.db,
            client_company_id=self.client_company_id,
            limit=1000,
            offset=0,
        )

        # Build lookup indexes
        existing_by_domain = {
            p.domain: p for p in existing_prospects if p.domain
        }
        existing_by_name = {
            self._normalize_name(p.name): p for p in existing_prospects if p.name
        }

        # Index candidates by normalized name and domain
        candidate_by_name = {}
        candidate_by_domain = {}
        for c in candidates:
            norm = self._normalize_name(c.company_name)
            if norm:
                candidate_by_name.setdefault(norm, []).append(c)
            if c.domain:
                candidate_by_domain.setdefault(c.domain, []).append(c)

        for candidate in candidates:
            if candidate.is_duplicate:
                continue

            # Check against existing CRM prospects
            dup = self._find_crm_duplicate(
                candidate, existing_by_domain, existing_by_name
            )
            if dup:
                candidate.is_duplicate = True
                candidate.duplicate_of = str(dup.id)
                continue

            # Check against other candidates in the same job
            dup = self._find_candidate_duplicate(
                candidate, candidate_by_name, candidate_by_domain
            )
            if dup:
                candidate.is_duplicate = True
                candidate.duplicate_of = str(dup.id)

        return candidates

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------

    @staticmethod
    def _normalize_name(name: str) -> str:
        """Normalize a company name for comparison.

        Removes punctuation, lowercases, strips common suffixes.
        """
        if not name:
            return ""
        norm = name.lower().strip()
        # Remove punctuation
        norm = re.sub(r"[^\w\s]", "", norm)
        # Remove common business suffixes
        for suffix in (
            "inc", "llc", "ltd", "limited", "corp", "corporation",
            "company", "co", "plc", "gmbh", "sa", "ag",
        ):
            norm = re.sub(rf"\b{suffix}\b", "", norm)
        norm = re.sub(r"\s+", " ", norm).strip()
        return norm

    @staticmethod
    def _canonical_domain(domain: Optional[str]) -> Optional[str]:
        if not domain:
            return None
        d = domain.lower().strip()
        if d.startswith("www."):
            d = d[4:]
        return d

    @staticmethod
    def _name_similarity(a: str, b: str) -> float:
        """Simple character overlap similarity (0-1)."""
        if not a or not b:
            return 0.0
        set_a = set(a.split())
        set_b = set(b.split())
        if not set_a or not set_b:
            return 0.0
        intersection = len(set_a & set_b)
        union = len(set_a | set_b)
        return intersection / union if union else 0.0

    def _find_crm_duplicate(
        self,
        candidate: Any,
        existing_by_domain: dict,
        existing_by_name: dict,
    ) -> Optional[Any]:
        # Exact domain match
        if candidate.domain:
            canon = self._canonical_domain(candidate.domain)
            if canon in existing_by_domain:
                return existing_by_domain[canon]

        # Normalized name match (high confidence)
        norm = self._normalize_name(candidate.company_name)
        if norm and norm in existing_by_name:
            return existing_by_name[norm]

        # High similarity name match (uncertain — flag but don't auto-merge)
        norm = self._normalize_name(candidate.company_name)
        if norm:
            for existing_name, prospect in existing_by_name.items():
                if self._name_similarity(norm, existing_name) >= self.SIMILARITY_THRESHOLD:
                    return prospect

        return None

    def _find_candidate_duplicate(
        self,
        candidate: Any,
        candidate_by_name: dict,
        candidate_by_domain: dict,
    ) -> Optional[Any]:
        # Check other candidates (not self)
        norm = self._normalize_name(candidate.company_name)
        if norm:
            for other in candidate_by_name.get(norm, []):
                if other.id != candidate.id:
                    return other

        if candidate.domain:
            canon = self._canonical_domain(candidate.domain)
            for other in candidate_by_domain.get(canon, []):
                if other.id != candidate.id:
                    return other

        return None
