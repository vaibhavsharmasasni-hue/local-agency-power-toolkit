"""Public research source approval configuration (Command 018-R9).

EMPTY / DISABLED by default. No source is approved for automated retrieval
until an operator explicitly adds a reviewed entry AND the user authorizes
that exact source.

Each entry documents everything required before any external fetch:
- domain: exact approved domain
- operator: legal operator / source identity
- purpose: permitted research purpose
- terms_url: where access terms are published
- robots_url: robots.txt location
- allowed_path_prefixes: URL path allowlist
- rate_limit_per_minute: max requests/minute
- max_requests_per_job: hard cap per job
- permitted_data_categories: e.g. ["company_name","industry"]
- provenance_required: must record source + timestamp
- revocation: how to revoke
- user_authorized: MUST be True (set only by the user, never the agent)
"""

from __future__ import annotations

from typing import TypedDict


class ApprovedSource(TypedDict, total=False):
    domain: str
    operator: str
    purpose: str
    terms_url: str
    robots_url: str
    allowed_path_prefixes: list[str]
    rate_limit_per_minute: int
    max_requests_per_job: int
    permitted_data_categories: list[str]
    provenance_required: bool
    revocation: str
    user_authorized: bool


# EMPTY: no source is approved. The public adapter refuses to fetch anything
# until an entry is added here with user_authorized=True by the operator.
APPROVED_SOURCES: dict[str, ApprovedSource] = {}


def is_source_approved(domain: str) -> bool:
    """Return True only if a source is explicitly approved AND user-authorized."""
    entry = APPROVED_SOURCES.get(domain.lower().strip())
    if not entry:
        return False
    return bool(entry.get("user_authorized", False))


def approved_domains() -> set[str]:
    """Return the set of domains that are approved and user-authorized."""
    return {
        d.lower().strip()
        for d, e in APPROVED_SOURCES.items()
        if e.get("user_authorized", False)
    }