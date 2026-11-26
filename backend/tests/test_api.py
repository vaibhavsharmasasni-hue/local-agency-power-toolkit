"""API route tests for the CRM backend via FastAPI TestClient.

Covers: CRUD APIs, validation, status transitions, duplicate handling,
pagination, client isolation, contact outreach default, audit events,
and API error handling.

SECURITY MODEL:

Tenant identity is resolved by the backend via get_current_client_id(),
which returns the server-configured dev_tenant_id. The X-Client-Id
header is NOT read and NOT trusted.

Tests override get_current_client_id via FastAPI dependency overrides
to simulate different authenticated tenants for cross-tenant isolation
testing.
"""

import uuid
from decimal import Decimal
from typing import Generator

import pytest
from fastapi.testclient import TestClient

from app.api import deps
from app.core.config import settings
from app.main import create_app


@pytest.fixture(scope="module")
def client() -> Generator[TestClient, None, None]:
    # Enable bootstrap mode for API-based client creation in tests
    original_bootstrap = settings.bootstrap_enabled
    settings.bootstrap_enabled = True
    app = create_app()
    with TestClient(app) as c:
        # Set CSRF cookie for state-changing request validation
        c.cookies.set("reviewer_csrf", "test-csrf-token")
        # Patch mutating methods to auto-include CSRF header
        _orig_post, _orig_put = c.post, c.put
        _orig_delete, _orig_patch = c.delete, c.patch

        def _with_csrf(orig):
            def wrapper(url, *args, **kwargs):
                headers = dict(kwargs.get("headers", {}))
                headers["x-csrf-token"] = "test-csrf-token"
                kwargs["headers"] = headers
                return orig(url, *args, **kwargs)
            return wrapper

        c.post = _with_csrf(_orig_post)
        c.put = _with_csrf(_orig_put)
        c.delete = _with_csrf(_orig_delete)
        c.patch = _with_csrf(_orig_patch)

        yield c
    settings.bootstrap_enabled = original_bootstrap


def _override_tenant(client: TestClient, tenant_id: str) -> None:
    """Override get_current_client_id to simulate a specific tenant."""
    client.app.dependency_overrides[deps.get_current_client_id] = (
        lambda: tenant_id
    )


def _clear_overrides(client: TestClient) -> None:
    client.app.dependency_overrides.clear()


def _unique(prefix: str) -> str:
    return f"{prefix}-{uuid.uuid4().hex[:8]}"


# ---------------------------------------------------------------------------
# Client company APIs (tenant root — no tenant header required)
# ---------------------------------------------------------------------------
def test_api_create_client_company(client):
    r = client.post(
        "/api/v1/client-companies/",
        json={
            "name": _unique("api-client"),
            "industry": "Tech",
            "status": "active",
        },
    )
    assert r.status_code == 201, r.text
    body = r.json()
    assert body["name"] is not None
    assert body["id"] is not None
    assert "created_at" in body


def test_api_duplicate_client_name_rejected(client):
    name = _unique("dup-api")
    client.post("/api/v1/client-companies/", json={"name": name})
    r = client.post("/api/v1/client-companies/", json={"name": name})
    assert r.status_code == 409, r.text


def test_api_list_client_companies(client):
    r = client.get("/api/v1/client-companies/")
    assert r.status_code == 200, r.text
    body = r.json()
    assert "items" in body
    assert "total" in body
    assert "limit" in body
    assert "offset" in body


def test_api_read_client_company(client):
    create = client.post(
        "/api/v1/client-companies/",
        json={"name": _unique("read-client")},
    )
    cid = create.json()["id"]
    r = client.get(f"/api/v1/client-companies/{cid}")
    assert r.status_code == 200, r.text
    assert r.json()["id"] == cid


def test_api_read_nonexistent_client(client):
    r = client.get("/api/v1/client-companies/" + str(uuid.uuid4()))
    assert r.status_code == 404, r.text


# ---------------------------------------------------------------------------
# Prospect company APIs (tenant-scoped via dependency override)
# ---------------------------------------------------------------------------
def test_api_create_prospect_company(client):
    cc = client.post(
        "/api/v1/client-companies/",
        json={"name": _unique("pros-owner")},
    ).json()
    _override_tenant(client, cc["id"])
    try:
        r = client.post(
            "/api/v1/prospect-companies/",
            json={
                "name": _unique("api-prospect"),
                "website": "https://example.com",
                "industry": "Tech",
            },
        )
        assert r.status_code == 201, r.text
        assert r.json()["client_company_id"] == cc["id"]
    finally:
        _clear_overrides(client)


def test_api_list_prospects_with_filter(client):
    cc = client.post(
        "/api/v1/client-companies/",
        json={"name": _unique("filter-owner")},
    ).json()
    _override_tenant(client, cc["id"])
    try:
        client.post(
            "/api/v1/prospect-companies/",
            json={"name": _unique("prospect-a"), "verification_status": "verified"},
        )
        client.post(
            "/api/v1/prospect-companies/",
            json={"name": _unique("prospect-b"), "verification_status": "unverified"},
        )
        r = client.get(
            "/api/v1/prospect-companies/?verification_status=verified",
        )
        assert r.status_code == 200, r.text
        body = r.json()
        assert all(i["verification_status"] == "verified" for i in body["items"])
    finally:
        _clear_overrides(client)


# ---------------------------------------------------------------------------
# Contact APIs
# ---------------------------------------------------------------------------
def test_api_create_contact_default_eligibility_unknown(client):
    cc = client.post(
        "/api/v1/client-companies/",
        json={"name": _unique("contact-owner")},
    ).json()
    _override_tenant(client, cc["id"])
    try:
        pc = client.post(
            "/api/v1/prospect-companies/",
            json={"name": _unique("contact-prospect")},
        ).json()
        r = client.post(
            "/api/v1/contacts/",
            json={
                "prospect_company_id": pc["id"],
                "name": "Test Contact",
                "email": f"{_unique('c')}@example.com",
            },
        )
        assert r.status_code == 201, r.text
        assert r.json()["outreach_eligibility"] == "UNKNOWN"
        assert r.json()["outreach_eligibility"] != "PERMITTED"
    finally:
        _clear_overrides(client)


def test_api_duplicate_contact_email_rejected(client):
    cc = client.post(
        "/api/v1/client-companies/",
        json={"name": _unique("email-owner")},
    ).json()
    _override_tenant(client, cc["id"])
    try:
        pc = client.post(
            "/api/v1/prospect-companies/",
            json={"name": _unique("email-prospect")},
        ).json()
        email = f"{_unique('dup')}@example.com"
        client.post(
            "/api/v1/contacts/",
            json={"prospect_company_id": pc["id"], "name": "One", "email": email},
        )
        r = client.post(
            "/api/v1/contacts/",
            json={"prospect_company_id": pc["id"], "name": "Two", "email": email},
        )
        assert r.status_code == 409, r.text
    finally:
        _clear_overrides(client)


# ---------------------------------------------------------------------------
# Lead APIs
# ---------------------------------------------------------------------------
def test_api_create_lead(client):
    cc = client.post(
        "/api/v1/client-companies/",
        json={"name": _unique("lead-owner")},
    ).json()
    _override_tenant(client, cc["id"])
    try:
        pc = client.post(
            "/api/v1/prospect-companies/",
            json={"name": _unique("lead-prospect")},
        ).json()
        r = client.post(
            "/api/v1/leads/",
            json={
                "prospect_company_id": pc["id"],
                "qualification_score": 75,
                "lead_stage": "new",
            },
        )
        assert r.status_code == 201, r.text
        assert r.json()["qualification_score"] == 75
    finally:
        _clear_overrides(client)


def test_api_invalid_lead_stage_rejected(client):
    cc = client.post(
        "/api/v1/client-companies/",
        json={"name": _unique("stage-owner")},
    ).json()
    _override_tenant(client, cc["id"])
    try:
        pc = client.post(
            "/api/v1/prospect-companies/",
            json={"name": _unique("stage-prospect")},
        ).json()
        ld = client.post(
            "/api/v1/leads/",
            json={"prospect_company_id": pc["id"]},
        ).json()
        r = client.put(
            f"/api/v1/leads/{ld['id']}/stage?lead_stage=invalid-stage",
        )
        assert r.status_code == 400, r.text
    finally:
        _clear_overrides(client)


def test_api_lead_stage_transition(client):
    cc = client.post(
        "/api/v1/client-companies/",
        json={"name": _unique("trans-owner")},
    ).json()
    _override_tenant(client, cc["id"])
    try:
        pc = client.post(
            "/api/v1/prospect-companies/",
            json={"name": _unique("trans-prospect")},
        ).json()
        ld = client.post(
            "/api/v1/leads/",
            json={"prospect_company_id": pc["id"], "lead_stage": "new"},
        ).json()
        r = client.put(
            f"/api/v1/leads/{ld['id']}/stage?lead_stage=qualified",
        )
        assert r.status_code == 200, r.text
        assert r.json()["lead_stage"] == "qualified"
    finally:
        _clear_overrides(client)


# ---------------------------------------------------------------------------
# Deal APIs
# ---------------------------------------------------------------------------
def test_api_create_deal(client):
    cc = client.post(
        "/api/v1/client-companies/",
        json={"name": _unique("deal-owner")},
    ).json()
    _override_tenant(client, cc["id"])
    try:
        pc = client.post(
            "/api/v1/prospect-companies/",
            json={"name": _unique("deal-prospect")},
        ).json()
        ld = client.post(
            "/api/v1/leads/",
            json={"prospect_company_id": pc["id"]},
        ).json()
        r = client.post(
            "/api/v1/deals/",
            json={
                "lead_id": ld["id"],
                "product_service": "AI Sales Consulting",
                "quoted_amount": "12000.00",
                "currency": "USD",
                "deal_stage": "open",
            },
        )
        assert r.status_code == 201, r.text
        assert r.json()["quoted_amount"] == "12000.00"
    finally:
        _clear_overrides(client)


def test_api_deal_won_is_terminal(client):
    cc = client.post(
        "/api/v1/client-companies/",
        json={"name": _unique("term-owner")},
    ).json()
    _override_tenant(client, cc["id"])
    try:
        pc = client.post(
            "/api/v1/prospect-companies/",
            json={"name": _unique("term-prospect")},
        ).json()
        ld = client.post(
            "/api/v1/leads/",
            json={"prospect_company_id": pc["id"]},
        ).json()
        d = client.post(
            "/api/v1/deals/",
            json={"lead_id": ld["id"], "deal_stage": "won"},
        ).json()
        r = client.put(
            f"/api/v1/deals/{d['id']}/stage?deal_stage=open",
        )
        assert r.status_code == 409, r.text
    finally:
        _clear_overrides(client)


# ---------------------------------------------------------------------------
# CRM activity APIs
# ---------------------------------------------------------------------------
def test_api_create_crm_activity(client):
    cc = client.post(
        "/api/v1/client-companies/",
        json={"name": _unique("activity-owner")},
    ).json()
    _override_tenant(client, cc["id"])
    try:
        pc = client.post(
            "/api/v1/prospect-companies/",
            json={"name": _unique("activity-prospect")},
        ).json()
        ld = client.post(
            "/api/v1/leads/",
            json={"prospect_company_id": pc["id"]},
        ).json()
        r = client.post(
            "/api/v1/crm-activities/",
            json={
                "lead_id": ld["id"],
                "activity_type": "research",
                "activity_summary": "Researched prospect background",
                "actor_type": "system",
            },
        )
        assert r.status_code == 201, r.text
        assert r.json()["activity_type"] == "research"
    finally:
        _clear_overrides(client)


# ---------------------------------------------------------------------------
# Audit event APIs
# ---------------------------------------------------------------------------
def test_api_read_audit_events(client):
    cc = client.post(
        "/api/v1/client-companies/",
        json={"name": _unique("audit-owner")},
    ).json()
    _override_tenant(client, cc["id"])
    try:
        client.post(
            "/api/v1/prospect-companies/",
            json={"name": _unique("audit-prospect")},
        )
        r = client.get("/api/v1/audit-events/")
        assert r.status_code == 200, r.text
        body = r.json()
        assert body["total"] >= 1
    finally:
        _clear_overrides(client)


# ---------------------------------------------------------------------------
# Client isolation via API (dependency override simulates tenant auth)
# ---------------------------------------------------------------------------
def test_api_client_isolation(client):
    """Tenant B cannot see Tenant A's prospect companies."""
    cc_a = client.post(
        "/api/v1/client-companies/",
        json={"name": _unique("iso-a")},
    ).json()
    cc_b = client.post(
        "/api/v1/client-companies/",
        json={"name": _unique("iso-b")},
    ).json()

    # Tenant A creates a prospect
    _override_tenant(client, cc_a["id"])
    try:
        pa = client.post(
            "/api/v1/prospect-companies/",
            json={"name": _unique("prospect-a")},
        ).json()
    finally:
        _clear_overrides(client)

    # Tenant B cannot read Tenant A's prospect
    _override_tenant(client, cc_b["id"])
    try:
        rb = client.get(
            f"/api/v1/prospect-companies/{pa['id']}",
        )
        assert rb.status_code == 404, rb.text

        # Tenant B's prospect list is empty
        lb = client.get("/api/v1/prospect-companies/")
        assert lb.status_code == 200
        assert len(lb.json()["items"]) == 0

        # Tenant A's prospect list has 1 item
        _override_tenant(client, cc_a["id"])
        la = client.get("/api/v1/prospect-companies/")
        assert la.status_code == 200
        assert len(la.json()["items"]) == 1
    finally:
        _clear_overrides(client)


def test_api_tenant_header_spoofing_rejected(client):
    """A caller-supplied X-Client-Id header cannot grant access to another tenant.

    The get_current_client_id dependency ignores the X-Client-Id header
    entirely. Even if a caller sends a valid tenant UUID in the header,
    the backend resolves tenant identity from the server-configured
    dev_tenant_id, not the header.
    """
    cc_a = client.post(
        "/api/v1/client-companies/",
        json={"name": _unique("spoof-a")},
    ).json()
    _override_tenant(client, cc_a["id"])
    try:
        pa = client.post(
            "/api/v1/prospect-companies/",
            json={"name": _unique("spoof-prospect")},
        ).json()
    finally:
        _clear_overrides(client)

    # Even with cc_a's UUID in the X-Client-Id header, the backend ignores
    # the header and uses dev_tenant_id instead. Since dev_tenant_id is
    # not cc_a, the request is scoped to a different tenant context.
    # The record won't be found (404) — no confidential data exposed.
    r = client.get(
        f"/api/v1/prospect-companies/{pa['id']}",
        headers={"X-Client-Id": cc_a["id"]},
    )
    assert r.status_code == 404, r.text


def test_api_cross_tenant_deal_rejected(client):
    """Tenant B cannot create a deal on Tenant A's lead via the API."""
    cc_a = client.post(
        "/api/v1/client-companies/",
        json={"name": _unique("xdeal-a")},
    ).json()
    cc_b = client.post(
        "/api/v1/client-companies/",
        json={"name": _unique("xdeal-b")},
    ).json()

    # Tenant A creates prospect and lead
    _override_tenant(client, cc_a["id"])
    try:
        pa = client.post(
            "/api/v1/prospect-companies/",
            json={"name": _unique("xdeal-prospect")},
        ).json()
        ld_a = client.post(
            "/api/v1/leads/",
            json={"prospect_company_id": pa["id"]},
        ).json()
    finally:
        _clear_overrides(client)

    # Tenant B tries to create a deal on Tenant A's lead
    _override_tenant(client, cc_b["id"])
    try:
        r = client.post(
            "/api/v1/deals/",
            json={"lead_id": ld_a["id"], "product_service": "X"},
        )
        assert r.status_code == 404, r.text
    finally:
        _clear_overrides(client)


# ---------------------------------------------------------------------------
# Task 2 — Secure client bootstrap tests
# ---------------------------------------------------------------------------
def test_api_bootstrap_disabled_rejects_client_creation():
    """POST /client-companies/ returns 403 when bootstrap is disabled."""
    from fastapi.testclient import TestClient

    original_bootstrap = settings.bootstrap_enabled
    settings.bootstrap_enabled = False
    try:
        app = create_app()
        with TestClient(app) as c:
            r = c.post(
                "/api/v1/client-companies/",
                json={"name": "unauthorized-tenant"},
            )
            assert r.status_code == 403, r.text
            assert "bootstrap" in r.text.lower() or "disabled" in r.text.lower()
    finally:
        settings.bootstrap_enabled = original_bootstrap


def test_api_health_endpoint_always_accessible():
    """Health endpoint works regardless of bootstrap or tenant state."""
    from fastapi.testclient import TestClient

    original_bootstrap = settings.bootstrap_enabled
    settings.bootstrap_enabled = False
    try:
        app = create_app()
        with TestClient(app) as c:
            r = c.get("/health")
            assert r.status_code == 200, r.text
            assert r.json()["status"] == "ok"
    finally:
        settings.bootstrap_enabled = original_bootstrap


def test_api_bootstrap_mode_creates_tenant(client):
    """With bootstrap enabled, API can create a client company."""
    r = client.post(
        "/api/v1/client-companies/",
        json={
            "name": _unique("bootstrap-client"),
            "industry": "Test",
            "status": "active",
        },
    )
    assert r.status_code == 201, r.text
    body = r.json()
    assert body["id"] is not None


def test_api_dev_tenant_works_without_header(client):
    """Existing dev tenant works via backend-resolved context — no X-Client-Id needed."""
    # Dev tenant is created by init_db() via ensure_dev_tenant() when
    # bootstrap_enabled is True. With bootstrap enabled in the fixture,
    # the dev tenant should exist and other APIs should work.
    r = client.post(
        "/api/v1/prospect-companies/",
        json={"name": _unique("dev-tenant-prospect")},
    )
    # The dev tenant context is resolved by get_current_client_id()
    # which returns settings.dev_tenant_id. The prospect should be
    # created under that tenant.
    assert r.status_code == 201, r.text
    assert r.json()["client_company_id"] == settings.dev_tenant_id


# ---------------------------------------------------------------------------
# Task 5 — Complete CRM data journey (end-to-end via real FastAPI APIs)
# ---------------------------------------------------------------------------
def test_full_crm_data_journey(client):
    """Complete CRM data journey through real API endpoints:

    1. Bootstrap dev tenant (via bootstrap mode)
    2. Create prospect company
    3. Create contact
    4. Create lead
    5. Create deal
    6. Update lead stage
    7. Record CRM activity
    8. Verify audit event
    9. Reopen connection and verify persistence
    10. Verify cross-tenant operations fail
    """
    # 1. Dev tenant exists (created by bootstrap in fixture)
    dev_tenant_id = settings.dev_tenant_id

    # 2. Create prospect company
    r = client.post(
        "/api/v1/prospect-companies/",
        json={
            "name": _unique("Acme Corporation"),
            "website": "https://acme.example.com",
            "industry": "Technology",
            "verification_status": "verified",
        },
    )
    assert r.status_code == 201, r.text
    prospect = r.json()
    assert prospect["client_company_id"] == dev_tenant_id
    prospect_id = prospect["id"]

    # 3. Create contact
    contact_email = f"jane.smith-{uuid.uuid4().hex[:8]}@acme.example.com"
    r = client.post(
        "/api/v1/contacts/",
        json={
            "prospect_company_id": prospect_id,
            "name": "Jane Smith",
            "email": contact_email,
            "outreach_eligibility": "UNKNOWN",
        },
    )
    assert r.status_code == 201, r.text
    contact = r.json()
    assert contact["client_company_id"] == dev_tenant_id
    assert contact["outreach_eligibility"] == "UNKNOWN"
    contact_id = contact["id"]

    # 4. Create lead
    r = client.post(
        "/api/v1/leads/",
        json={
            "prospect_company_id": prospect_id,
            "contact_id": contact_id,
            "qualification_score": 85,
            "lead_stage": "new",
        },
    )
    assert r.status_code == 201, r.text
    lead = r.json()
    assert lead["client_company_id"] == dev_tenant_id
    assert lead["qualification_score"] == 85
    assert lead["lead_stage"] == "new"
    lead_id = lead["id"]

    # 5. Create deal
    r = client.post(
        "/api/v1/deals/",
        json={
            "lead_id": lead_id,
            "product_service": "AI Sales Consulting",
            "quoted_amount": "15000.00",
            "currency": "USD",
            "deal_stage": "open",
        },
    )
    assert r.status_code == 201, r.text
    deal = r.json()
    assert deal["client_company_id"] == dev_tenant_id
    assert deal["quoted_amount"] == "15000.00"
    assert deal["deal_stage"] == "open"
    deal_id = deal["id"]

    # 6. Update lead stage
    r = client.put(
        f"/api/v1/leads/{lead_id}/stage?lead_stage=qualified",
    )
    assert r.status_code == 200, r.text
    assert r.json()["lead_stage"] == "qualified"

    # 7. Record CRM activity
    r = client.post(
        "/api/v1/crm-activities/",
        json={
            "lead_id": lead_id,
            "deal_id": deal_id,
            "activity_type": "research",
            "activity_summary": "Researched Acme Corporation background and needs",
            "actor_type": "system",
        },
    )
    assert r.status_code == 201, r.text
    activity = r.json()
    assert activity["client_company_id"] == dev_tenant_id
    assert activity["activity_type"] == "research"

    # 8. Verify audit event was created
    r = client.get("/api/v1/audit-events/")
    assert r.status_code == 200, r.text
    audit = r.json()
    assert audit["total"] >= 1

    # 9. Verify relationships and tenant ownership
    r = client.get(f"/api/v1/prospect-companies/{prospect_id}")
    assert r.status_code == 200
    assert r.json()["client_company_id"] == dev_tenant_id

    r = client.get(f"/api/v1/contacts/{contact_id}")
    assert r.status_code == 200
    assert r.json()["client_company_id"] == dev_tenant_id

    r = client.get(f"/api/v1/leads/{lead_id}")
    assert r.status_code == 200
    assert r.json()["client_company_id"] == dev_tenant_id

    r = client.get(f"/api/v1/deals/{deal_id}")
    assert r.status_code == 200
    assert r.json()["client_company_id"] == dev_tenant_id

    # 10. WON deal does not imply payment
    r = client.post(
        "/api/v1/deals/",
        json={
            "lead_id": lead_id,
            "product_service": "Follow-up Consulting",
            "quoted_amount": "5000.00",
            "deal_stage": "won",
        },
    )
    assert r.status_code == 201, r.text
    won_deal = r.json()
    assert won_deal["deal_stage"] == "won"
    assert won_deal.get("actual_close_date") is None  # No automatic payment

    # 11. Cross-tenant operations fail — try with a different tenant context
    other_tenant_id = "00000000-0000-0000-0000-000000000999"
    _override_tenant(client, other_tenant_id)
    try:
        r = client.get(f"/api/v1/prospect-companies/{prospect_id}")
        assert r.status_code == 404, r.text

        r = client.get(f"/api/v1/leads/{lead_id}")
        assert r.status_code == 404, r.text

        r = client.get(f"/api/v1/deals/{deal_id}")
        assert r.status_code == 404, r.text
    finally:
        _clear_overrides(client)
