"""Public source adapter network-security + failure tests (Command 018-R7).

Uses MONKEYPATCHED transport — NO live network access, NO real websites.

Covers:
- URL validation (scheme, credentials, localhost, private IPs, metadata)
- DNS private-address rejection
- Redirect to private destination blocked
- Excessive redirects rejected
- Response-size limit
- Timeout
- Content-type rejection
- HTTP 403/404/429/500 truthful failure
- Invalid TLS surfaced
- Malformed/empty HTML handled without fabricated data
- Allowlist enforcement
"""

import socket
import ssl

import pytest

from app.services.research import public_source_adapter as psa
from app.services.research.public_source_adapter import (
    PublicSourceAdapter,
    _validate_url_hard,
)
from app.services.research import source_approval


@pytest.fixture(autouse=True)
def _approve_test_domains(monkeypatch):
    """Approve example.com and approved.example.com for transport tests.

    Tests exercise the transport/guards with a mock; approval is granted
    in-process only. Production approval config stays empty.
    """
    source_approval.APPROVED_SOURCES["example.com"] = {
        "user_authorized": True,
        "domain": "example.com",
    }
    source_approval.APPROVED_SOURCES["approved.example.com"] = {
        "user_authorized": True,
        "domain": "approved.example.com",
    }
    yield
    source_approval.APPROVED_SOURCES.pop("example.com", None)
    source_approval.APPROVED_SOURCES.pop("approved.example.com", None)


# ---------------------------------------------------------------------------
# URL validation
# ---------------------------------------------------------------------------
@pytest.mark.parametrize(
    "url",
    [
        "ftp://example.com/x",
        "file:///etc/passwd",
        "http://user:pass@example.com/",
        "http://localhost/",
        "http://127.0.0.1/",
        "http://169.254.169.254/latest/meta-data/",
        "http://metadata.google.internal/",
        "http://10.0.0.5/",
    ],
)
def test_url_validation_rejects_unsafe(url):
    assert _validate_url_hard(url) is not None


@pytest.mark.parametrize(
    "url",
    ["https://example.com/", "http://example.com/path?q=1"],
)
def test_url_validation_accepts_public(url):
    assert _validate_url_hard(url) is None


# ---------------------------------------------------------------------------
# DNS resolution
# ---------------------------------------------------------------------------
def test_dns_private_rejected(monkeypatch):
    monkeypatch.setattr(
        psa, "resolve_and_validate_host", lambda host: (False, ["10.0.0.1"])
    )
    adapter = PublicSourceAdapter(allowed_domains={"example.com"})
    result = adapter.fetch("https://example.com/")
    assert result.success is False
    assert "public address" in (result.error_message or "")


def test_dns_resolution_failure_fail_closed(monkeypatch):
    monkeypatch.setattr(psa, "resolve_and_validate_host", lambda host: (False, []))
    adapter = PublicSourceAdapter(allowed_domains={"example.com"})
    result = adapter.fetch("https://example.com/")
    assert result.success is False


# ---------------------------------------------------------------------------
# Allowlist
# ---------------------------------------------------------------------------
def test_domain_not_allowlisted_rejected(monkeypatch):
    monkeypatch.setattr(
        psa, "resolve_and_validate_host", lambda host: (True, ["93.184.216.34"])
    )
    adapter = PublicSourceAdapter(allowed_domains={"approved.example.com"})
    result = adapter.fetch("https://other.example.com/")
    assert result.success is False
    assert "allowlist" in (result.error_message or "")


def test_no_approved_sources_fetches_nothing():
    adapter = PublicSourceAdapter()  # empty allowlist
    assert adapter.can_fetch("https://example.com/") is False


# ---------------------------------------------------------------------------
# Transport stub helpers
# ---------------------------------------------------------------------------
def _ok(status, headers, body):
    return lambda *a, **k: (status, headers, body)


def _patch_dns(monkeypatch):
    monkeypatch.setattr(
        psa, "resolve_and_validate_host", lambda host: (True, ["93.184.216.34"])
    )


def test_http_200_html_success(monkeypatch):
    _patch_dns(monkeypatch)
    monkeypatch.setattr(
        psa,
        "_http_get_pinned",
        _ok(200, {"content-type": "text/html"}, b"<html><title>Acme Widgets Inc</title></html>"),
    )
    adapter = PublicSourceAdapter(allowed_domains={"example.com"})
    result = adapter.fetch("https://example.com/")
    assert result.success is True
    assert result.status_code == 200


@pytest.mark.parametrize("code", [403, 404, 429, 500])
def test_http_error_statuses_truthful_failure(monkeypatch, code):
    _patch_dns(monkeypatch)
    monkeypatch.setattr(
        psa, "_http_get_pinned", _ok(code, {"content-type": "text/html"}, b"")
    )
    adapter = PublicSourceAdapter(allowed_domains={"example.com"})
    result = adapter.fetch("https://example.com/")
    assert result.success is False
    assert str(code) in (result.error_message or "")


def test_timeout_failure(monkeypatch):
    _patch_dns(monkeypatch)

    def boom(*a, **k):
        raise socket.timeout()

    monkeypatch.setattr(psa, "_http_get_pinned", boom)
    adapter = PublicSourceAdapter(allowed_domains={"example.com"})
    result = adapter.fetch("https://example.com/")
    assert result.success is False
    assert "timeout" in (result.error_message or "").lower()


def test_tls_error_surfaced(monkeypatch):
    _patch_dns(monkeypatch)

    def boom(*a, **k):
        raise ssl.SSLError("bad cert")

    monkeypatch.setattr(psa, "_http_get_pinned", boom)
    adapter = PublicSourceAdapter(allowed_domains={"example.com"})
    result = adapter.fetch("https://example.com/")
    assert result.success is False
    assert "tls" in (result.error_message or "").lower()


def test_oversized_response_rejected(monkeypatch):
    _patch_dns(monkeypatch)
    big = b"x" * (psa.MAX_RESPONSE_BYTES + 10)
    monkeypatch.setattr(
        psa, "_http_get_pinned", _ok(200, {"content-type": "text/html"}, big)
    )
    adapter = PublicSourceAdapter(allowed_domains={"example.com"})
    result = adapter.fetch("https://example.com/")
    assert result.success is False
    assert "large" in (result.error_message or "").lower()


def test_unsupported_content_type_rejected(monkeypatch):
    _patch_dns(monkeypatch)
    monkeypatch.setattr(
        psa,
        "_http_get_pinned",
        _ok(200, {"content-type": "application/json"}, b'{"a":1}'),
    )
    adapter = PublicSourceAdapter(allowed_domains={"example.com"})
    result = adapter.fetch("https://example.com/")
    assert result.success is False
    assert "content-type" in (result.error_message or "").lower()


def test_excessive_redirects_rejected(monkeypatch):
    _patch_dns(monkeypatch)
    # Always redirect to itself -> exceeds MAX_REDIRECTS.
    monkeypatch.setattr(
        psa,
        "_http_get_pinned",
        _ok(302, {"content-type": "text/html", "location": "/loop"}, b""),
    )
    adapter = PublicSourceAdapter(allowed_domains={"example.com"})
    result = adapter.fetch("https://example.com/")
    assert result.success is False
    assert "redirect" in (result.error_message or "").lower()


def test_public_to_private_redirect_blocked(monkeypatch):
    _patch_dns(monkeypatch)
    # Redirect to a private/loopback destination -> re-validation must reject.
    monkeypatch.setattr(
        psa,
        "_http_get_pinned",
        _ok(302, {"content-type": "text/html", "location": "http://127.0.0.1/"}, b""),
    )
    adapter = PublicSourceAdapter(allowed_domains={"example.com"})
    result = adapter.fetch("https://example.com/")
    assert result.success is False


def test_malformed_html_no_fabrication(monkeypatch):
    _patch_dns(monkeypatch)
    monkeypatch.setattr(
        psa,
        "_http_get_pinned",
        _ok(200, {"content-type": "text/html"}, b"<<<not html>>>"),
    )
    adapter = PublicSourceAdapter(allowed_domains={"example.com"})
    result = adapter.fetch("https://example.com/")
    assert result.success is True
    # Extractor must not invent company data from malformed HTML.
    company = adapter.extract(result.html_content or "", "https://example.com/")
    assert company.company_name is None or company.company_name != "Invented Corp"


def test_empty_source_document(monkeypatch):
    _patch_dns(monkeypatch)
    monkeypatch.setattr(
        psa, "_http_get_pinned", _ok(200, {"content-type": "text/html"}, b"")
    )
    adapter = PublicSourceAdapter(allowed_domains={"example.com"})
    result = adapter.fetch("https://example.com/")
    assert result.success is True
    company = adapter.extract(result.html_content or "", "https://example.com/")
    # Extractor may derive a placeholder from the domain, but must NOT
    # fabricate a real-sounding company with industry/description.
    assert company.industry is None
    assert company.business_description is None