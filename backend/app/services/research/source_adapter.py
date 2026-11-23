"""Base source adapter for public business research.

All source adapters inherit from this class. Adapters implement read-only,
rate-limited access to publicly available business information. They must
never bypass login requirements, circumvent CAPTCHAs, rotate proxies to
bypass restrictions, scrape private profiles, harvest personal contact
data, or access restricted/paid data.

SSRF protection: adapters must only fetch http/https URLs on public
hostnames. Internal/private IP ranges and localhost are rejected.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any, Optional
from urllib.parse import urlparse
import ipaddress
import re

# ---------------------------------------------------------------------------
# Status enums
# ---------------------------------------------------------------------------

RESEARCH_STATUSES = {
    "pending",
    "in_progress",
    "completed",
    "failed",
}

VERIFICATION_STATUSES = {
    "insufficient_evidence",
    "partially_verified",
    "verified",
    "rejected",
}

REVIEW_DECISIONS = {
    "pending",
    "approved",
    "rejected",
}

# ---------------------------------------------------------------------------
# SSRF protection
# ---------------------------------------------------------------------------

_PRIVATE_IP_RANGES = [
    ipaddress.ip_network("0.0.0.0/8"),      # This host
    ipaddress.ip_network("10.0.0.0/8"),     # Private
    ipaddress.ip_network("100.64.0.0/10"),  # Carrier-grade NAT
    ipaddress.ip_network("127.0.0.0/8"),    # Loopback
    ipaddress.ip_network("169.254.0.0/16"), # Link-local
    ipaddress.ip_network("172.16.0.0/12"),  # Private
    ipaddress.ip_network("192.168.0.0/16"), # Private
    ipaddress.ip_network("224.0.0.0/4"),    # Multicast
    ipaddress.ip_network("::1/128"),        # IPv6 loopback
    ipaddress.ip_network("fc00::/7"),       # IPv6 unique local
    ipaddress.ip_network("fe80::/10"),      # IPv6 link-local
]

# Known metadata service hostnames that resolve to link-local IPS
# and should never be fetched, even if DNS resolution bypasses IP checks.
_METADATA_HOSTNAMES = {
    "metadata.google.internal",
    "metadata.azure.com",
    "169.254.169.254",
}


def is_safe_public_url(url: str) -> bool:
    """Return True if the URL is a safe, public, http/https URL.

    Rejects:
    - Non-http/https schemes
    - Internal/private IP addresses (SSRF protection)
    - localhost
    - Hostnames that cannot be parsed
    - Known cloud metadata hostnames
    """
    try:
        parsed = urlparse(url)
    except Exception:
        return False

    if parsed.scheme not in ("http", "https"):
        return False
    if not parsed.hostname:
        return False

    # Reject known metadata hostnames
    if parsed.hostname.lower() in _METADATA_HOSTNAMES:
        return False

    # Reject localhost hostname
    if parsed.hostname.lower() in ("localhost", "localhost.localdomain"):
        return False

    try:
        host_ip = ipaddress.ip_address(parsed.hostname)
    except ValueError:
        # Hostname is a domain name (not a literal IP) — allow it
        return True

    # Reject private/internal/loopback IPs
    for private_range in _PRIVATE_IP_RANGES:
        if host_ip in private_range:
            return False

    return True


# ---------------------------------------------------------------------------
# Data classes
# ---------------------------------------------------------------------------


@dataclass
class ExtractedCompany:
    """Company data extracted from a public source, with provenance."""

    company_name: str
    website: Optional[str] = None
    domain: Optional[str] = None
    industry: Optional[str] = None
    city: Optional[str] = None
    region: Optional[str] = None
    business_description: Optional[str] = None
    published_services: Optional[str] = None
    data_source: Optional[str] = None
    source_url: Optional[str] = None
    source_title: Optional[str] = None
    facts: list[str] = field(default_factory=list)
    confidence: str = "low"
    verification_outcome: str = "unverified"


@dataclass
class SourceFetchResult:
    """Result of fetching a source URL."""

    url: str
    success: bool
    html_content: Optional[str] = None
    source_title: Optional[str] = None
    status_code: Optional[int] = None
    error_message: Optional[str] = None


# ---------------------------------------------------------------------------
# Base source adapter
# ---------------------------------------------------------------------------


class SourceAdapter(ABC):
    """Base class for all public business source adapters.

    Subclasses must implement:
    - can_fetch(url) — whether this adapter handles a URL
    - fetch(url) — read-only fetch of source content
    - extract(html_content, url) — extract company facts from content
    - validate_source(url) — validate source accessibility/terms

    Adapters must be read-only and respect source terms, robots.txt,
    rate limits, and access restrictions.
    """

    adapter_name: str = "base"
    source_classification: str = "unknown"

    def can_fetch(self, url: str) -> bool:
        """Return True if this adapter can handle the given URL."""
        return False

    @abstractmethod
    def fetch(self, url: str) -> SourceFetchResult:
        """Fetch source content read-only.

        Returns a SourceFetchResult. On failure, success=False with
        error_message set. No exception should escape.
        """

    @abstractmethod
    def extract(
        self, html_content: str, url: str
    ) -> ExtractedCompany:
        """Extract company facts from fetched source content."""

    def validate_source(self, url: str) -> bool:
        """Validate that the source may be accessed.

        Default implementation checks SSRF safety only. Subclasses may
        add robots.txt, rate-limit, or terms-of-service checks.
        """
        return is_safe_public_url(url)
