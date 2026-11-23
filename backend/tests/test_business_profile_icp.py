"""Business DNA (Stage 01) + ICP (Stage 02) API tests (Command 018-R14).

Tenant-scoped CRUD, versioning, exclusion criteria, unknown-field handling,
cross-tenant denial. Uses an isolated temp SQLite DB via get_db override.
"""

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker

from app.api import deps
from app.core.config import settings
from app.main import create_app
from app.migrations.manager import run_migrations

TENANT = "dev-client-00000000-0000-0000-0000-000000000001"


@pytest.fixture()
def client(tmp_path):
    engine = create_engine(
        f"sqlite:///{tmp_path/'dna.db'}", connect_args={"check_same_thread": False}
    )

    @event.listens_for(engine, "connect")
    def _fk(dbapi_connection, connection_record):
        cur = dbapi_connection.cursor()
        cur.execute("PRAGMA foreign_keys=ON")
        cur.close()

    run_migrations(engine)
    Session = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)

    s = Session()
    from app.crud import client_company
    from app.schemas import ClientCompanyCreate

    if client_company.get(s, id=TENANT) is None:
        obj = client_company.create(s, obj_in=ClientCompanyCreate(name="t", industry="x", status="active"))
        obj.id = TENANT
        s.add(obj)
        s.commit()
    s.close()

    original_mode = settings.dev_mode
    settings.dev_mode = True
    app = create_app()

    def _override_get_db():
        db = Session()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[deps.get_db] = _override_get_db
    with TestClient(app) as c:
        c._iso_session = Session
        yield c
    settings.dev_mode = original_mode
    engine.dispose()


def test_business_profile_missing_returns_404(client):
    r = client.get("/api/v1/business-profile")
    assert r.status_code == 404


def test_create_business_profile(client):
    payload = {
        "business_name": "Acme AI Agency",
        "product_categories": ["Lead Gen", "Sales Automation"],
        "offerings": ["AI research", "CRM enrichment"],
        "problems_solved": ["Manual prospecting"],
        "target_markets": ["B2B SaaS"],
        "target_geography": ["India", "US"],
        "positioning": "Automation-first",
        "value_propositions": ["Save 10 hrs/week"],
        "exclusions": ["No consumer sales"],
        "delivery_constraints": ["English only"],
        "differentiators": ["24x7"],
        "required_qualifications": ["Budget > $1k"],
        "missing_fields": [],
    }
    r = client.post("/api/v1/business-profile", json=payload)
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["business_name"] == "Acme AI Agency"
    assert body["version"] == 1

    # Persists across "reconnect".
    g = client.get("/api/v1/business-profile")
    assert g.status_code == 200
    assert g.json()["business_name"] == "Acme AI Agency"


def test_update_business_profile_increments_version(client):
    client.post("/api/v1/business-profile", json={"business_name": "Acme"})
    r = client.put("/api/v1/business-profile", json={"positioning": "Premium"})
    assert r.status_code == 200
    assert r.json()["positioning"] == "Premium"
    assert r.json()["version"] == 2


def test_create_icp(client):
    bp = client.post("/api/v1/business-profile", json={"business_name": "Acme"}).json()
    icp_payload = {
        "business_profile_id": bp["id"],
        "name": "Mid-market SaaS",
        "target_industries": ["software"],
        "target_geography": ["US"],
        "size_bands": ["50-200"],
        "buyer_roles": ["VP Sales"],
        "positive_fit": ["Has sales team"],
        "negative_fit": ["Consumer app"],
        "min_evidence": "2 sources",
    }
    r = client.post("/api/v1/icp", json=icp_payload)
    assert r.status_code == 201, r.text
    icp = r.json()
    assert icp["name"] == "Mid-market SaaS"
    assert icp["version"] == 1

    # Multiple ICP segments.
    icp2 = dict(icp_payload)
    icp2["name"] = "Enterprise"
    r2 = client.post("/api/v1/icp", json=icp2)
    assert r2.status_code == 201

    listing = client.get(f"/api/v1/icp?business_profile_id={bp['id']}")
    assert len(listing.json()) == 2


def test_icp_update_versions(client):
    bp = client.post("/api/v1/business-profile", json={"business_name": "Acme"}).json()
    icp = client.post("/api/v1/icp", json={
        "business_profile_id": bp["id"], "name": "ICP1",
        "negative_fit": ["consumer"],
    }).json()
    r = client.put(f"/api/v1/icp/{icp['id']}", json={"negative_fit": ["consumer", "too small"]})
    assert r.status_code == 200
    assert r.json()["version"] == 2
    assert "too small" in r.json()["negative_fit"]


def test_icp_invalid_business_profile_rejected(client):
    r = client.post("/api/v1/icp", json={
        "business_profile_id": "nonexistent", "name": "Bad",
    })
    assert r.status_code == 400


def test_cross_tenant_icp_denied(client):
    bp = client.post("/api/v1/business-profile", json={"business_name": "Acme"}).json()
    icp = client.post("/api/v1/icp", json={
        "business_profile_id": bp["id"], "name": "ICP1",
    }).json()
    # Override tenant to another.
    client.app.dependency_overrides[deps.get_current_client_id] = lambda: "other-tenant-000"
    try:
        g = client.get(f"/api/v1/icp/{icp['id']}")
        assert g.status_code == 404
    finally:
        client.app.dependency_overrides.pop(deps.get_current_client_id, None)


def test_unknown_fields_stay_unknown(client):
    """Omitted fields remain empty lists (UNKNOWN), not fabricated."""
    r = client.post("/api/v1/business-profile", json={"business_name": "Minimal"})
    body = r.json()
    assert body["offerings"] == []
    assert body["value_propositions"] == []
    assert body["positioning"] is None


def test_exclusion_criteria_persisted(client):
    r = client.post("/api/v1/business-profile", json={
        "business_name": "Acme",
        "exclusions": ["No gambling", "No tobacco"],
    })
    assert r.json()["exclusions"] == ["No gambling", "No tobacco"]