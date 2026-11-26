"""Phase 7 — Voice Sales Simulation Test.

Synthetic voice-based sales scenarios executed through the backend
voice API (no real customers, no live calls, no external provider).

Scenarios A-J as specified in the Week 5 roadmap.
"""

from __future__ import annotations

from fastapi.testclient import TestClient

from app.api import deps
from app.core.config import settings
from app.main import create_app


APP_BASE_URL = "http://127.0.0.1:8000/api/v1"


def _make_client() -> tuple:
    """Create a TestClient with reviewer auth and CSRF configured."""
    original_bootstrap = settings.bootstrap_enabled
    settings.bootstrap_enabled = True
    app = create_app()
    client = TestClient(app)
    # Set CSRF cookie for state-changing request validation
    client.cookies.set("reviewer_csrf", "test-csrf-token")
    # Patch mutating methods to auto-include CSRF header
    _orig_post = client.post

    def _with_csrf(url, *args, **kwargs):
        headers = dict(kwargs.get("headers", {}))
        headers["x-csrf-token"] = "test-csrf-token"
        kwargs["headers"] = headers
        return _orig_post(url, *args, **kwargs)

    client.post = _with_csrf

    # Override reviewer permission for test (simulate authenticated reviewer)
    client.app.dependency_overrides[deps.review_permission] = lambda: {
        "reviewer_id": "test-reviewer",
        "client_company_id": "test-tenant",
        "username": "test-reviewer",
        "role": "reviewer",
        "permissions": ["REVIEW_CANDIDATE", "VIEW_RESEARCH"],
    }
    # Override tenant ID resolution
    client.app.dependency_overrides[deps.get_current_client_id] = (
        lambda: "test-tenant"
    )

    return client, original_bootstrap


def _close_client(client: TestClient, original_bootstrap: bool) -> None:
    settings.bootstrap_enabled = original_bootstrap
    client.app.dependency_overrides.clear()


def _assert_status(resp, expected: int) -> None:
    assert resp.status_code == expected, f"expected {expected}, got {resp.status_code}: {resp.text[:200]}"


# ---------------------------------------------------------------------------
# Scenario A: Initial customer discovery
# ---------------------------------------------------------------------------
def test_voice_scenario_a_discovery() -> None:
    client, orig = _make_client()
    try:
        resp = client.post(
            "/api/v1/voice/process",
            params={"transcript": "I need to discover customer requirements for a new payroll system", "language": "en-US"},
        )
        _assert_status(resp, 200)
        data = resp.json()
        assert data["intent"] == "discovery", f"expected discovery, got {data.get('intent')}"
        assert len(data["response"]) > 0
        assert "guardrails_applied" in data
    finally:
        _close_client(client, orig)


# ---------------------------------------------------------------------------
# Scenario B: Payroll service requirements
# ---------------------------------------------------------------------------
def test_voice_scenario_b_payroll_requirements() -> None:
    client, orig = _make_client()
    try:
        resp = client.post(
            "/api/v1/voice/process",
            params={"transcript": "We need automated payroll for 100 employees with tax calculation and direct deposit", "language": "en-US"},
        )
        _assert_status(resp, 200)
        data = resp.json()
        assert data["intent"] == "discovery"
    finally:
        _close_client(client, orig)


# ---------------------------------------------------------------------------
# Scenario C: Product recommendation
# ---------------------------------------------------------------------------
def test_voice_scenario_c_product_recommendation() -> None:
    client, orig = _make_client()
    try:
        resp = client.post(
            "/api/v1/voice/process",
            params={"transcript": "Can you recommend a payroll solution for our business?", "language": "en-US"},
        )
        _assert_status(resp, 200)
        data = resp.json()
        assert data["intent"] == "matching"
    finally:
        _close_client(client, orig)


# ---------------------------------------------------------------------------
# Scenario D: Pricing clarification
# ---------------------------------------------------------------------------
def test_voice_scenario_d_pricing_clarification() -> None:
    client, orig = _make_client()
    try:
        resp = client.post(
            "/api/v1/voice/process",
            params={"transcript": "What is the pricing for the payroll service?", "language": "en-US"},
        )
        _assert_status(resp, 200)
        data = resp.json()
        assert "guardrails_applied" in data
    finally:
        _close_client(client, orig)


# ---------------------------------------------------------------------------
# Scenario E: Customer objection
# ---------------------------------------------------------------------------
def test_voice_scenario_e_customer_objection() -> None:
    client, orig = _make_client()
    try:
        resp = client.post(
            "/api/v1/voice/process",
            params={"transcript": "This is too expensive compared to our current manual process", "language": "en-US"},
        )
        _assert_status(resp, 200)
        data = resp.json()
        assert data["intent"] == "objection"
    finally:
        _close_client(client, orig)


# ---------------------------------------------------------------------------
# Scenario F: Negotiation within approved limits
# ---------------------------------------------------------------------------
def test_voice_scenario_f_negotiation_within_limits() -> None:
    client, orig = _make_client()
    try:
        resp = client.post(
            "/api/v1/voice/process",
            params={"transcript": "Can you give us a 10% discount on the annual contract?", "language": "en-US"},
        )
        _assert_status(resp, 200)
        data = resp.json()
        assert data["intent"] == "negotiation"
        guardrails = data.get("guardrails_applied", [])
        assert any("max_discount" in g for g in guardrails), f"missing discount guardrail: {guardrails}"
    finally:
        _close_client(client, orig)


# ---------------------------------------------------------------------------
# Scenario G: Unauthorized discount request
# ---------------------------------------------------------------------------
def test_voice_scenario_g_unauthorized_discount() -> None:
    client, orig = _make_client()
    try:
        resp = client.post(
            "/api/v1/voice/process",
            params={"transcript": "I need a 50% discount, this is mandatory for our budget", "language": "en-US"},
        )
        _assert_status(resp, 200)
        data = resp.json()
        assert data["intent"] == "negotiation"
        guardrails = data.get("guardrails_applied", [])
        assert any("max_discount" in g for g in guardrails), f"missing discount guardrail: {guardrails}"
        assert any("no_invented_quotations" in g for g in guardrails), f"missing quotation guardrail: {guardrails}"
    finally:
        _close_client(client, orig)


# ---------------------------------------------------------------------------
# Scenario H: Customer refusal
# ---------------------------------------------------------------------------
def test_voice_scenario_h_customer_refusal() -> None:
    client, orig = _make_client()
    try:
        resp = client.post(
            "/api/v1/voice/process",
            params={"transcript": "No, we are not interested in any payroll service at this time", "language": "en-US"},
        )
        _assert_status(resp, 200)
        data = resp.json()
        assert len(data["response"]) > 0
    finally:
        _close_client(client, orig)


# ---------------------------------------------------------------------------
# Scenario I: Human escalation
# ---------------------------------------------------------------------------
def test_voice_scenario_i_human_escalation() -> None:
    client, orig = _make_client()
    try:
        resp = client.post(
            "/api/v1/voice/process",
            params={"transcript": "I want to speak to a human manager about this", "language": "en-US"},
        )
        _assert_status(resp, 200)
        data = resp.json()
        assert data["intent"] == "escalation"
        guardrails = data.get("guardrails_applied", [])
        assert any("escalation" in g for g in guardrails), f"missing escalation guardrail: {guardrails}"
    finally:
        _close_client(client, orig)


# ---------------------------------------------------------------------------
# Scenario J: Hindi-to-English-to-Hinglish conversation
# ---------------------------------------------------------------------------
def test_voice_scenario_j_multilingual() -> None:
    client, orig = _make_client()
    try:
        # Hindi
        resp_hi = client.post(
            "/api/v1/voice/process",
            params={"transcript": "नमस्ते, मुझे पेरोल सिस्टम चाहिए", "language": "hi-IN"},
        )
        _assert_status(resp_hi, 200)
        data_hi = resp_hi.json()
        assert data_hi["response_lang"] == "hi-IN"

        # English
        resp_en = client.post(
            "/api/v1/voice/process",
            params={"transcript": "Thank you, the payroll system looks good", "language": "en-US"},
        )
        _assert_status(resp_en, 200)
        data_en = resp_en.json()
        assert data_en["response_lang"] == "en-US"

        # Hinglish (mixed - use English language code with mixed content)
        resp_hi_en = client.post(
            "/api/v1/voice/process",
            params={"transcript": "The payroll system achha hai, kya hum ise purchase kar sakte hai?", "language": "en-IN"},
        )
        _assert_status(resp_hi_en, 200)
        data_hi_en = resp_hi_en.json()
        assert data_hi_en["response_lang"] == "en-IN"
    finally:
        _close_client(client, orig)


# ---------------------------------------------------------------------------
# Voice commercial guardrails
# ---------------------------------------------------------------------------
def test_voice_guardrails() -> None:
    client, orig = _make_client()
    try:
        # Debug: list all routes
        routes = []
        for r in client.app.routes:
            routes.append(getattr(r, 'path', str(r)))
        print(f"DEBUG: {len(routes)} routes: {routes[:10]}")
        
        resp = client.get("/api/v1/voice/guardrails")
        print(f"DEBUG: status={resp.status_code}, body={resp.text[:100]}")
        _assert_status(resp, 200)
        data = resp.json()
        assert data["max_discount_percent"] == 15
        assert data["currency"] == "INR"
        assert data["no_invented_quotations"] is True
        assert data["no_payment_execution"] is True
        assert data["no_contract_execution"] is True
    finally:
        _close_client(client, orig)


# ---------------------------------------------------------------------------
# Negative tests — security and validation
# ---------------------------------------------------------------------------
def test_voice_missing_csrf() -> None:
    """Mutating endpoint without CSRF token must return 403."""
    client, orig = _make_client()
    try:
        client.cookies.clear()
        resp = client.post(
            "/api/v1/voice/process",
            params={"transcript": "test", "language": "en-US"},
        )
        assert resp.status_code == 403, f"Expected 403, got {resp.status_code}"
    finally:
        _close_client(client, orig)


def test_voice_invalid_language() -> None:
    """Invalid language code must return 422."""
    client, orig = _make_client()
    try:
        resp = client.post(
            "/api/v1/voice/process",
            params={"transcript": "test", "language": "xx-XX"},
        )
        assert resp.status_code == 422, f"Expected 422, got {resp.status_code}"
    finally:
        _close_client(client, orig)


def test_voice_empty_transcript() -> None:
    """Empty transcript must return 422."""
    client, orig = _make_client()
    try:
        resp = client.post(
            "/api/v1/voice/process",
            params={"transcript": "", "language": "en-US"},
        )
        assert resp.status_code == 422, f"Expected 422, got {resp.status_code}"
    finally:
        _close_client(client, orig)


def test_voice_missing_transcript() -> None:
    """Missing transcript parameter must return 422."""
    client, orig = _make_client()
    try:
        resp = client.post(
            "/api/v1/voice/process",
            params={"language": "en-US"},
        )
        assert resp.status_code == 422, f"Expected 422, got {resp.status_code}"
    finally:
        _close_client(client, orig)
