"""Real local HTTP transport integration harness (Command 018-R10).

Exercises the ACTUAL socket transport in public_source_adapter._http_get_pinned
against a controlled loopback HTTP server — NOT a mock of the socket path.

Production SSRF validation is unchanged: loopback/private destinations are
still rejected by the real _validate_url_hard. Tests inject a test-only
hostname ("testserver.local") that maps to 127.0.0.1 for the pinned
connection, so the real socket code runs while production guards remain
intact for real callers.

No external website access. Deterministic controlled fixtures only.
"""

import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from app.services.research import public_source_adapter as psa
from app.services.research.public_source_adapter import (
    PublicSourceAdapter,
    _validate_url_hard,
)


class _Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):  # silence
        pass

    def _send(self, code, body=b"", content_type="text/html", headers=None):
        self.send_response(code)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        if headers:
            for k, v in headers.items():
                self.send_header(k, v)
        self.end_headers()
        if body:
            self.wfile.write(body)

    def do_GET(self):
        path = self.path.split("?")[0]
        if path == "/ok":
            self._send(200, b"<html><head><title>Test Co</title></head><body>Widgets</body></html>")
        elif path == "/404":
            self._send(404, b"not found")
        elif path == "/403":
            self._send(403, b"forbidden")
        elif path == "/429":
            self._send(429, b"rate limited")
        elif path == "/500":
            self._send(500, b"server error")
        elif path == "/wrongtype":
            self._send(200, b'{"a":1}', content_type="application/json")
        elif path == "/big":
            self._send(200, b"x" * (psa.MAX_RESPONSE_BYTES + 1024))
        elif path == "/redir1":
            self._send(302, b"", headers={"Location": "/redir2"})
        elif path == "/redir2":
            self._send(302, b"", headers={"Location": "/ok"})
        elif path == "/redirpriv":
            self._send(302, b"", headers={"Location": "http://10.0.0.1/secret"})
        elif path == "/redirloop":
            self._send(302, b"", headers={"Location": "/redirloop"})
        elif path == "/truncated":
            # Send headers claiming a large body, then close early.
            self.send_response(200)
            self.send_header("Content-Type", "text/html")
            self.send_header("Content-Length", "100000")
            self.end_headers()
            self.wfile.write(b"<html>short")
            self.wfile.flush()
            self.close_connection = True
        else:
            self._send(404, b"unknown")


@pytest.fixture()
def local_server():
    srv = ThreadingHTTPServer(("127.0.0.1", 0), _Handler)
    port = srv.server_address[1]
    t = threading.Thread(target=srv.serve_forever, daemon=True)
    t.start()
    yield port
    srv.shutdown()


@pytest.fixture()
def test_transport(monkeypatch, local_server):
    """Inject test-only host mapping so the REAL socket transport runs.

    Production _validate_url_hard is preserved for real hosts (loopback/private
    still rejected). Only the synthetic "testserver.local" is allowed and is
    pinned to the local server's loopback port. Source approval is granted
    in-process (test-only); production APPROVED_SOURCES stays empty.
    """
    from app.services.research import source_approval

    port = local_server

    def _patched_validate(url):
        # Reject private/loopback literals exactly like production.
        if "127.0.0.1" in url or "10.0.0.1" in url or "localhost" in url:
            return "private/loopback IP literal"
        # Allow only our synthetic test host.
        if "testserver.local" in url:
            return None
        return _validate_url_hard(url)

    monkeypatch.setattr(psa, "_validate_url_hard", _patched_validate)
    monkeypatch.setattr(psa, "_resolve_public", lambda host: "127.0.0.1" if host == "testserver.local" else None)
    # Test-only approval of the synthetic host.
    monkeypatch.setitem(
        source_approval.APPROVED_SOURCES,
        "testserver.local",
        {"user_authorized": True, "domain": "testserver.local"},
    )

    adapter = PublicSourceAdapter(allowed_domains={"testserver.local"})
    return adapter, port


def _url(port, path):
    return f"http://testserver.local:{port}{path}"


def test_successful_html_retrieval(test_transport):
    adapter, port = test_transport
    result = adapter.fetch(_url(port, "/ok"))
    assert result.success is True, result.error_message
    assert result.status_code == 200
    assert "<title>Test Co</title>" in (result.html_content or "")


@pytest.mark.parametrize("code", [403, 404, 429, 500])
def test_http_error_statuses(test_transport, code):
    adapter, port = test_transport
    result = adapter.fetch(_url(port, f"/{code}"))
    assert result.success is False
    assert str(code) in (result.error_message or "")


def test_multi_hop_redirect(test_transport):
    adapter, port = test_transport
    result = adapter.fetch(_url(port, "/redir1"))
    assert result.success is True, result.error_message
    assert result.status_code == 200


def test_redirect_to_private_blocked(test_transport):
    adapter, port = test_transport
    result = adapter.fetch(_url(port, "/redirpriv"))
    assert result.success is False
    # The private redirect destination is rejected by validation.
    assert result.error_message is not None


def test_excessive_redirects_rejected(test_transport):
    adapter, port = test_transport
    result = adapter.fetch(_url(port, "/redirloop"))
    assert result.success is False
    assert "redirect" in (result.error_message or "").lower()


def test_invalid_content_type(test_transport):
    adapter, port = test_transport
    result = adapter.fetch(_url(port, "/wrongtype"))
    assert result.success is False
    assert "content-type" in (result.error_message or "").lower()


def test_oversized_body_rejected(test_transport):
    adapter, port = test_transport
    result = adapter.fetch(_url(port, "/big"))
    assert result.success is False
    assert "large" in (result.error_message or "").lower()


def test_truncated_response(test_transport):
    adapter, port = test_transport
    # Truncated body is shorter than declared; transport returns what it read.
    result = adapter.fetch(_url(port, "/truncated"))
    # Either a clean short read (success with partial body) or an explicit
    # transport error — both are acceptable, never a fabricated full body.
    if result.success:
        assert len(result.html_content or "") < 100000
    else:
        assert result.error_message is not None


def test_tls_handshake_against_plain_server(test_transport):
    """TLS against a plain-HTTP server must raise an SSLError (not weaken TLS)."""
    adapter, port = test_transport
    # Force https scheme; server is plain HTTP -> TLS handshake fails.
    result = adapter.fetch(f"https://testserver.local:{port}/ok")
    assert result.success is False
    assert "tls" in (result.error_message or "").lower() or "transport" in (result.error_message or "").lower()


def test_production_loopback_still_rejected():
    """Production validation still rejects loopback/private (no test injection)."""
    assert _validate_url_hard("http://127.0.0.1/") is not None
    assert _validate_url_hard("http://10.0.0.1/") is not None
    assert _validate_url_hard("http://localhost/") is not None
    # And an unapproved host is refused by the real adapter.
    adapter = PublicSourceAdapter(allowed_domains=set())
    result = adapter.fetch("http://127.0.0.1/")
    assert result.success is False


def test_source_approval_gate_blocks_unapproved(monkeypatch, local_server):
    """The source-approval gate blocks hosts not user-authorized."""
    from app.services.research import source_approval

    monkeypatch.setattr(psa, "_validate_url_hard", lambda url: None)
    monkeypatch.setattr(psa, "_resolve_public", lambda host: "127.0.0.1")
    # Ensure an unapproved host is not in APPROVED_SOURCES.
    monkeypatch.setattr(source_approval, "APPROVED_SOURCES", {})
    adapter = PublicSourceAdapter(allowed_domains={"unapproved.local"})
    result = adapter.fetch(f"http://unapproved.local:{local_server}/ok")
    assert result.success is False
    assert "not approved" in (result.error_message or "").lower()