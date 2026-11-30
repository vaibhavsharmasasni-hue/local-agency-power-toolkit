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
    ALLOWED_CONTENT_TYPES,
    FETCH_TIMEOUT_SECONDS,
    LIVE_FETCH_ENABLED,
    MAX_REDIRECTS,
    MAX_RESPONSE_BYTES,
    RESEARCH_STATUSES,
    REVIEW_DECISIONS,
    VERIFICATION_STATUSES,
    ExtractedCompany,
    SourceAdapter,
    SourceFetchResult,
    guard_response,
    is_safe_public_url,
    resolve_and_validate_host,
    validate_public_url,
)

__all__ = [
    "ALLOWED_CONTENT_TYPES",
    "FETCH_TIMEOUT_SECONDS",
    "LIVE_FETCH_ENABLED",
    "MAX_REDIRECTS",
    "MAX_RESPONSE_BYTES",
    "RESEARCH_STATUSES",
    "REVIEW_DECISIONS",
    "VERIFICATION_STATUSES",
    "ExtractedCompany",
    "SourceAdapter",
    "SourceFetchResult",
    "guard_response",
    "is_safe_public_url",
    "resolve_and_validate_host",
    "validate_public_url",
]
