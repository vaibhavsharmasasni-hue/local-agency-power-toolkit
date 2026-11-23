"""Positive + negative TLS verification tests (Command 018-R11).

Uses a self-signed test CA and a loopback HTTPS server. Production TLS
verification (ssl.create_default_context + server_hostname) is exercised
unchanged; tests inject trust of the test CA only, never weakening prod.

No test private keys or secrets are committed.
"""

import datetime
import ssl
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest
from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.x509.oid import NameOID

from app.services.research import public_source_adapter as psa
from app.services.research import source_approval
from app.services.research.public_source_adapter import PublicSourceAdapter


def _make_cert(common_name, san_names):
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    subject = issuer = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, common_name)])
    now = datetime.datetime.now(datetime.timezone.utc)
    cert = (
        x509.CertificateBuilder()
        .subject_name(subject)
        .issuer_name(issuer)
        .public_key(key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(now - datetime.timedelta(days=1))
        .not_valid_after(now + datetime.timedelta(days=30))
        .add_extension(
            x509.SubjectAlternativeName([x509.DNSName(n) for n in san_names]),
            critical=False,
        )
        .sign(key, hashes.SHA256())
    )
    return cert, key


class _Handler(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def do_GET(self):
        body = b"<html><title>TLS OK</title></html>"
        self.send_response(200)
        self.send_header("Content-Type", "text/html")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


@pytest.fixture()
def tls_server():
    cert, key = _make_cert("tlsok.local", ["tlsok.local"])
    cert_file = cert.public_bytes(serialization.Encoding.PEM)
    key_file = key.private_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PrivateFormat.TraditionalOpenSSL,
        encryption_algorithm=serialization.NoEncryption(),
    )
    srv = ThreadingHTTPServer(("127.0.0.1", 0), _Handler)
    port = srv.server_address[1]
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    ctx.load_cert_chain(certfile=None, keyfile=None) if False else None
    import tempfile

    cf = tempfile.NamedTemporaryFile(delete=False, suffix=".pem")
    cf.write(cert_file); cf.close()
    kf = tempfile.NamedTemporaryFile(delete=False, suffix=".pem")
    kf.write(key_file); kf.close()
    ctx.load_cert_chain(cf.name, kf.name)
    srv.socket = ctx.wrap_socket(srv.socket, server_side=True)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    yield port, cert_file
    srv.shutdown()


def test_positive_tls_trusted_cert(tls_server, monkeypatch):
    port, cert_file = tls_server
    # Trust ONLY the test CA (inject trust; prod default context unchanged).
    real_create = ssl.create_default_context

    def _tmp_context(*a, **k):
        ctx = real_create(*a, **k)
        ctx.load_verify_locations(cadata=cert_file.decode())
        return ctx

    monkeypatch.setattr(psa.ssl, "create_default_context", _tmp_context)
    monkeypatch.setattr(psa, "_validate_url_hard", lambda url: None)
    monkeypatch.setattr(psa, "_resolve_public", lambda h: "127.0.0.1")
    monkeypatch.setitem(
        source_approval.APPROVED_SOURCES, "tlsok.local",
        {"user_authorized": True, "domain": "tlsok.local"},
    )
    adapter = PublicSourceAdapter(allowed_domains={"tlsok.local"})
    result = adapter.fetch(f"https://tlsok.local:{port}/")
    assert result.success is True, result.error_message
    assert result.status_code == 200


def test_wrong_hostname_rejected(tls_server, monkeypatch):
    port, cert_file = tls_server
    real_create = ssl.create_default_context

    def _tmp_context(*a, **k):
        ctx = real_create(*a, **k)
        ctx.load_verify_locations(cadata=cert_file.decode())
        return ctx

    monkeypatch.setattr(psa.ssl, "create_default_context", _tmp_context)
    monkeypatch.setattr(psa, "_validate_url_hard", lambda url: None)
    monkeypatch.setattr(psa, "_resolve_public", lambda h: "127.0.0.1")
    monkeypatch.setitem(
        source_approval.APPROVED_SOURCES, "wronghost.local",
        {"user_authorized": True, "domain": "wronghost.local"},
    )
    adapter = PublicSourceAdapter(allowed_domains={"wronghost.local"})
    # Cert is for tlsok.local, not wronghost.local -> hostname verify must fail.
    result = adapter.fetch(f"https://wronghost.local:{port}/")
    assert result.success is False


def test_untrusted_cert_rejected(tls_server, monkeypatch):
    port, _ = tls_server
    # Do NOT load the test CA into the default context -> untrusted.
    monkeypatch.setattr(psa, "_validate_url_hard", lambda url: None)
    monkeypatch.setattr(psa, "_resolve_public", lambda h: "127.0.0.1")
    monkeypatch.setitem(
        source_approval.APPROVED_SOURCES, "tlsok.local",
        {"user_authorized": True, "domain": "tlsok.local"},
    )
    adapter = PublicSourceAdapter(allowed_domains={"tlsok.local"})
    result = adapter.fetch(f"https://tlsok.local:{port}/")
    assert result.success is False