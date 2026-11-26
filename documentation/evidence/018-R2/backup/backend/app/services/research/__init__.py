"""Research engine service package.

Provides the Lead Hunter research pipeline:
- Source adapters (public business source access)
- Research orchestration (stage-driven pipeline)
- Data extraction (company fact extraction)
- Verification (identity verification)
- Duplicate detection (name/domain dedup)
- Qualification (explainable scoring)
- CRM integration safety (review-first import)
"""

from app.services.research.source_adapter import (
    SourceAdapter,
    ExtractedCompany,
    SourceFetchResult,
    is_safe_public_url,
    RESEARCH_STATUSES,
    VERIFICATION_STATUSES,
    REVIEW_DECISIONS,
)

__all__ = [
    "SourceAdapter",
    "ExtractedCompany",
    "SourceFetchResult",
    "is_safe_public_url",
    "RESEARCH_STATUSES",
    "VERIFICATION_STATUSES",
    "REVIEW_DECISIONS",
]
