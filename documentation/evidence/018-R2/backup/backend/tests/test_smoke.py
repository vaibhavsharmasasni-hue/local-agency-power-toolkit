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


def test_no_outreach_or_payment_endpoints_exist():
    """The foundation build exposes no outreach or payment routes."""
    app = create_app()
    client = TestClient(app)
    routes = {getattr(route, "path", None) for route in app.routes}
    assert "/health" in routes
    assert not any("outreach" in str(r) for r in routes if r)
    assert not any("payment" in str(r) for r in routes if r)
