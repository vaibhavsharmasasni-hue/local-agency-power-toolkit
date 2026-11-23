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
import socket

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
# DNS resolution + connection-destination validation
# ---------------------------------------------------------------------------

# Live arbitrary URL fetching is DISABLED by default. There is no concrete
# SourceAdapter that performs outbound HTTP, and no HTTP client dependency is
# present. This flag exists so a future, explicitly-authorized adapter must
# opt in AND pass the full validation gauntlet below.
LIVE_FETCH_ENABLED = False

# Safe-fetch policy limits (used by any future authorized adapter).
MAX_RESPONSE_BYTES = 2_000_000      # 2 MB hard cap
MAX_REDIRECTS = 3                   # reject long/looping redirect chains
ALLOWED_CONTENT_TYPES = {"text/html", "application/xhtml+xml"}
FETCH_TIMEOUT_SECONDS = 10


def _is_ip_private(ip_str: str) -> bool:
    """Return True if the given IP string is in any blocked range."""
    try:
        ip = ipaddress.ip_address(ip_str)
    except ValueError:
        return True  # unparseable → treat as unsafe
    for private_range in _PRIVATE_IP_RANGES:
        if ip in private_range:
            return True
    return False


def resolve_and_validate_host(hostname: str) -> tuple[bool, list[str]]:
    """Resolve a hostname and verify EVERY resolved address is public.

    Returns (is_safe, resolved_addresses). This defends against:
    - DNS resolving to private/loopback/link-local addresses
    - DNS rebinding where validation-time and use-time resolution differ
      (callers should pin to the validated addresses at connect time)

    Resolution failures are treated as unsafe (fail-closed).
    """
    try:
        infos = socket.getaddrinfo(hostname, None)
    except Exception:
        return False, []

    addresses = sorted({info[4][0] for info in infos})
    if not addresses:
        return False, []

    for addr in addresses:
        if _is_ip_private(addr):
            return False, addresses
    return True, addresses


def validate_public_url(url: str, *, resolve_dns: bool = True) -> bool:
    """Full SSRF validation: URL string + optional DNS destination check.

    This is the recommended entry point for any code that needs to decide
    whether a URL may be fetched. It combines:

    1. Scheme/hostname/metadata/localhost checks (is_safe_public_url)
    2. DNS resolution + destination validation (resolve_and_validate_host),
       which blocks hostnames that resolve to private addresses and
       mitigates DNS rebinding when callers pin to the resolved addresses.

    Set resolve_dns=False only for pure string validation (e.g. unit tests
    of URL parsing) — never for an actual fetch decision.
    """
    if not is_safe_public_url(url):
        return False
    if not resolve_dns:
        return True

    parsed = urlparse(url)
    hostname = parsed.hostname
    if not hostname:
        return False

    # Literal IPs are already fully checked by is_safe_public_url.
    try:
        ipaddress.ip_address(hostname)
        return True
    except ValueError:
        pass

    is_safe, _ = resolve_and_validate_host(hostname)
    return is_safe


def guard_response(
    *,
    status_code: int,
    content_type: Optional[str],
    content_length: Optional[int],
    redirect_count: int,
) -> tuple[bool, Optional[str]]:
    """Validate an HTTP response against the safe-fetch policy.

    Returns (is_allowed, reason). Enforces:
    - redirect count within MAX_REDIRECTS
    - content-type in ALLOWED_CONTENT_TYPES
    - declared content-length within MAX_RESPONSE_BYTES
    """
    if redirect_count > MAX_REDIRECTS:
        return False, f"too many redirects (> {MAX_REDIRECTS})"
    if content_length is not None and content_length > MAX_RESPONSE_BYTES:
        return False, f"response too large (> {MAX_RESPONSE_BYTES} bytes)"
    base_type = (content_type or "").split(";")[0].strip().lower()
    if base_type and base_type not in ALLOWED_CONTENT_TYPES:
        return False, f"unsupported content-type: {base_type}"
    return True, None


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

        Uses full SSRF validation: URL string checks plus DNS destination
        validation to block hostnames resolving to private/loopback/
        link-local addresses and to mitigate DNS rebinding. Subclasses may
        add robots.txt, rate-limit, or terms-of-service checks.
        """
        return validate_public_url(url, resolve_dns=True)
