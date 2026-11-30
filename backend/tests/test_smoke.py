"""Backend smoke tests for the AI Sales Agency foundation.

These tests run in-process and require no database or external services.
No outreach or payment operations are executed.
"""

from fastapi.testclient import TestClient

from app.main import create_app


def test_application_imports_successfully():
    """The FastAPI application factory imports and builds without error."""
    app = create_app()
    assert app is not None


def test_health_endpoint_returns_200():
    """GET /health responds with HTTP 200."""
    app = create_app()
    client = TestClient(app)
    response = client.get("/health")
    assert response.status_code == 200


def test_health_response_contains_service_identity():
    """GET /health response contains expected service identity fields."""
    app = create_app()
    client = TestClient(app)
    response = client.get("/health")
    payload = response.json()
    assert payload["status"] == "ok"
    assert payload["service"] == "ai-sales-agency-backend"
    assert payload["stage"] == "crm-foundation"


def test_payment_endpoints_exist():
    """The P-01/P-02 build exposes payment and revenue routes."""
    app = create_app()
    client = TestClient(app)
    routes = {getattr(route, "path", None) for route in app.routes}
    assert "/health" in routes
    # Payment endpoints (P-01)
    assert any("/payments/verify" in str(r) for r in routes if r)
    assert any("/payments/webhook" in str(r) for r in routes if r)
    assert any("/payments/{payment_id}" in str(r) for r in routes if r)
    # Revenue endpoints (P-02)
    assert any("/revenue/entries" in str(r) for r in routes if r)
    assert any("/revenue/snapshots" in str(r) for r in routes if r)
    assert any("/revenue/summary" in str(r) for r in routes if r)
