"""Controlled, bounded public-source HTTP adapter (Command 018-R7).

This adapter implements the SECURITY transport layer for real public-source
research, using only the Python standard library (no new packages). It is
INTENTIONALLY DISABLED by default (LIVE_FETCH_ENABLED = False) and has no
approved sources configured, so it performs NO live access unless a future
authorized deployment enables it with an explicit allowlist.

Security properties (all enforced before/while fetching):

- HTTP/HTTPS only; embedded URL credentials rejected.
- Hostname resolved and EVERY resolved address checked against private /
  loopback / link-local / metadata ranges (fail-closed).
- Connection is PINNED to a validated IP while TLS hostname verification
  uses the ORIGINAL hostname (defends against DNS rebinding; TLS never
  weakened).
- Redirects limited to MAX_REDIRECTS; every redirect destination is fully
  re-validated (blocks public-to-private redirects).
- Connect + read timeouts applied.
- Response size streamed and capped at MAX_RESPONSE_BYTES (blocks
  decompression-bomb / oversized responses).
- Content-Type restricted to HTML types.
- Retrieved HTML is treated as untrusted data (never executed).
"""

from __future__ import annotations

import socket
import ssl
from typing import Optional
from urllib.parse import urljoin, urlparse

from app.services.research.source_adapter import (
    ALLOWED_CONTENT_TYPES,
    FETCH_TIMEOUT_SECONDS,
    MAX_REDIRECTS,
    MAX_RESPONSE_BYTES,
    ExtractedCompany,
    SourceAdapter,
    SourceFetchResult,
    _is_ip_private,
    is_safe_public_url,
    resolve_and_validate_host,
    guard_response,
)

# Reserved hostnames that must never be fetched.
_RESERVED_HOSTS = {
    "localhost",
    "localhost.localdomain",
    "metadata",
    "metadata.google.internal",
    "metadata.azure.com",
}


def _validate_url_hard(url: str) -> Optional[str]:
    """Return an error string if the URL is unsafe, else None."""
    try:
        parsed = urlparse(url)
    except Exception:
        return "malformed URL"

    if parsed.scheme not in ("http", "https"):
        return f"scheme not allowed: {parsed.scheme}"

    # Embedded credentials (user:pass@host) are rejected.
    if parsed.username or parsed.password:
        return "embedded credentials not allowed"

    hostname = parsed.hostname
    if not hostname:
        return "missing hostname"

    if hostname.lower() in _RESERVED_HOSTS:
        return "reserved hostname"

    # Literal IP in the URL must itself be public.
    import ipaddress

    try:
        ip = ipaddress.ip_address(hostname)
        if _is_ip_private(hostname):
            return "private/loopback IP literal"
        return None
    except ValueError:
        pass

    # String-level SSRF check.
    if not is_safe_public_url(url):
        return "failed SSRF string validation"

    return None


def _resolve_public(hostname: str) -> Optional[str]:
    """Resolve hostname and return a safe public IP to pin to, else None."""
    is_safe, addresses = resolve_and_validate_host(hostname)
    if not is_safe or not addresses:
        return None
    # Pin to the first validated public address.
    return addresses[0]


def _http_get_pinned(
    url: str,
    *,
    pinned_ip: str,
    host_header: str,
    port: int,
    use_tls: bool,
) -> tuple[int, dict[str, str], bytes]:
    """Perform a single GET pinned to a validated IP.

    Returns (status_code, headers, body_bytes). Raises on transport
    errors. TLS (when used) validates the certificate against the ORIGINAL
    hostname while connecting to pinned_ip.
    """
    sock = socket.create_connection((pinned_ip, port), timeout=FETCH_TIMEOUT_SECONDS)

    if use_tls:
        ctx = ssl.create_default_context()
        # server_hostname = original host => proper SNI + cert/hostname verify.
        sock = ctx.wrap_socket(sock, server_hostname=host_header)

    try:
        parsed = urlparse(url)
        path = parsed.path or "/"
        query = parsed.query
        request_target = path + (f"?{query}" if query else "")
        req = (
            f"GET {request_target} HTTP/1.1\r\n"
            f"Host: {host_header}\r\n"
            "User-Agent: ai-sales-agency-research/1.0\r\n"
            "Accept: text/html,application/xhtml+xml\r\n"
            "Connection: close\r\n\r\n"
        )
        sock.sendall(req.encode("utf-8"))

        chunks: list[bytes] = []
        total = 0
        while True:
            chunk = sock.recv(65536)
            if not chunk:
                break
            total += len(chunk)
            if total > MAX_RESPONSE_BYTES * 2:
                raise ValueError("response exceeded hard byte cap")
            chunks.append(chunk)
        raw = b"".join(chunks)
    finally:
        sock.close()

    header_blob, _, body = raw.partition(b"\r\n\r\n")
    header_text = header_blob.decode("latin-1", errors="replace")
    lines = header_text.split("\r\n")
    status_code = int(lines[0].split(" ")[1])

    headers: dict[str, str] = {}
    for line in lines[1:]:
        if ":" in line:
            k, v = line.split(":", 1)
            headers[k.strip().lower()] = v.strip()

    return status_code, headers, body


class PublicSourceAdapter(SourceAdapter):
    """Bounded, read-only public HTTP(S) source adapter (disabled by default)."""

    adapter_name = "public_source"
    source_classification = "business_directory"

    def __init__(self, allowed_domains: Optional[set[str]] = None):
        # No approved sources by default => nothing is fetchable.
        self._allowed_domains = allowed_domains or set()

    def can_fetch(self, url: str) -> bool:
        if not self._allowed_domains:
            return False
        hostname = (urlparse(url).hostname or "").lower()
        return hostname in self._allowed_domains

    def validate_source(self, url: str) -> bool:
        if _validate_url_hard(url) is not None:
            return False
        hostname = (urlparse(url).hostname or "").lower()
        if self._allowed_domains and hostname not in self._allowed_domains:
            return False
        return True

    def fetch(self, url: str) -> SourceFetchResult:
        current = url
        redirect_count = 0

        while True:
            err = _validate_url_hard(current)
            if err:
                return SourceFetchResult(url=current, success=False, error_message=err)

            hostname = (urlparse(current).hostname or "").lower()
            if self._allowed_domains and hostname not in self._allowed_domains:
                return SourceFetchResult(
                    url=current,
                    success=False,
                    error_message=f"domain not allowlisted: {hostname}",
                )

            # Defense-in-depth: require explicit user-authorized source approval.
            from app.services.research.source_approval import is_source_approved

            if not is_source_approved(hostname):
                return SourceFetchResult(
                    url=current,
                    success=False,
                    error_message=f"source not approved for research: {hostname}",
                )

            pinned_ip = _resolve_public(hostname)
            if pinned_ip is None:
                return SourceFetchResult(
                    url=current,
                    success=False,
                    error_message="host did not resolve to a public address",
                )

            parsed = urlparse(current)
            use_tls = parsed.scheme == "https"
            port = parsed.port or (443 if use_tls else 80)

            try:
                status, headers, body = _http_get_pinned(
                    current,
                    pinned_ip=pinned_ip,
                    host_header=hostname,
                    port=port,
                    use_tls=use_tls,
                )
            except socket.timeout:
                return SourceFetchResult(
                    url=current, success=False, error_message="timeout"
                )
            except ssl.SSLError as e:
                return SourceFetchResult(
                    url=current, success=False, error_message=f"TLS error: {e}"
                )
            except Exception as e:
                return SourceFetchResult(
                    url=current, success=False, error_message=f"transport error: {e}"
                )

            # Handle redirects manually with FULL re-validation of destination.
            if status in (301, 302, 303, 307, 308):
                redirect_count += 1
                if redirect_count > MAX_REDIRECTS:
                    return SourceFetchResult(
                        url=current,
                        success=False,
                        error_message=f"too many redirects (> {MAX_REDIRECTS})",
                    )
                location = headers.get("location")
                if not location:
                    return SourceFetchResult(
                        url=current,
                        success=False,
                        error_message="redirect without Location header",
                    )
                # Resolve relative redirects and re-validate the destination
                # from scratch on the next loop (blocks public-to-private).
                current = urljoin(current, location)
                continue

            content_type = headers.get("content-type", "")
            ok, reason = guard_response(
                status_code=status,
                content_type=content_type,
                content_length=len(body),
                redirect_count=redirect_count,
            )
            if not ok:
                return SourceFetchResult(
                    url=current, success=False, error_message=reason
                )

            if status != 200:
                return SourceFetchResult(
                    url=current,
                    success=False,
                    error_message=f"HTTP {status}",
                    status_code=status,
                )

            return SourceFetchResult(
                url=current,
                success=True,
                html_content=body.decode("utf-8", errors="replace"),
                source_title=None,
                status_code=status,
            )

    def extract(self, html_content: str, url: str) -> ExtractedCompany:
        # Reuse the project's CompanyExtractor behavior is the orchestrator's
        # job; this adapter only fetches. Provide a minimal extraction stub.
        from app.services.research.extractor import CompanyExtractor

        return CompanyExtractor().extract(html_content, url)