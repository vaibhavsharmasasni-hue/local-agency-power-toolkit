"""Objection Handling SE-06 tests (Week 4, Command 019-R6)."""

import json
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker

from app.api import deps
from app.main import create_app
from app.migrations.manager import run_migrations
from app.schemas import ClientCompanyCreate

TENANT = "dev-client-00000000-0000-0000-0000-000000000001"
TENANT_B = "dev-client-00000000-0000-0000-0000-000000000002"


@pytest.fixture()
def iso_session(tmp_path):
    engine = create_engine(f"sqlite:///{tmp_path / 'oh.db'}", connect_args={"check_same_thread": False})

    @event.listens_for(engine, "connect")
    def _fk(dbapi_connection, connection_record):
        cur = dbapi_connection.cursor()
        cur.execute("PRAGMA foreign_keys=ON")
        cur.close()

    run_migrations(engine)
    Session = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
    s = Session()
    from app.crud import client_company
    for tid, tname in ((TENANT, "tenant-a"), (TENANT_B, "tenant-b")):
        if client_company.get(s, id=tid) is None:
            obj = client_company.create(s, obj_in=ClientCompanyCreate(name=tname, industry="x", status="active"))
            obj.id = tid
            s.add(obj)
    s.commit()
    s.close()
    yield Session
    engine.dispose()


def _make_client(iso_session, tenant_id=TENANT):
    app = create_app()
    session_factory = iso_session
    def override_db():
        db = session_factory()
        try:
            yield db
        finally:
            db.close()
    app.dependency_overrides[deps.get_db] = override_db
    app.dependency_overrides[deps.get_current_client_id] = lambda: tenant_id
    app.dependency_overrides[deps.review_permission] = lambda: {"reviewer_id": "test-reviewer", "role": "reviewer"}
    app.dependency_overrides[deps.require_csrf] = lambda: None
    return TestClient(app)


def test_create_price_objection(iso_session):
    client = _make_client(iso_session)
    resp = client.post("/api/v1/objection-handling/objections", json={"customer_statement": "This is too expensive", "category": "UNKNOWN"})
    assert resp.status_code == 200
    data = resp.json()
    assert data["category"] == "PRICE"
    assert data["response_proposal"] is not None


def test_create_budget_objection(iso_session):
    client = _make_client(iso_session)
    resp = client.post("/api/v1/objection-handling/objections", json={"customer_statement": "We have no budget for this", "category": "UNKNOWN"})
    assert resp.status_code == 200
    data = resp.json()
    assert data["category"] == "BUDGET"


def test_existing_vendor_objection(iso_session):
    client = _make_client(iso_session)
    resp = client.post("/api/v1/objection-handling/objections", json={"customer_statement": "We already use an existing vendor", "category": "UNKNOWN"})
    assert resp.status_code == 200
    data = resp.json()
    assert data["category"] == "EXISTING_VENDOR"


def test_multiple_objections(iso_session):
    client = _make_client(iso_session)
    resp = client.post("/api/v1/objection-handling/objections", json={"customer_statement": "This is too expensive and we already have a vendor", "category": "UNKNOWN"})
    assert resp.status_code == 200
    data = resp.json()
    assert "MULTIPLE" in data["category"] or data["category"] in ("PRICE", "EXISTING_VENDOR")


def test_refusal_overrides(iso_session):
    client = _make_client(iso_session)
    resp = client.post("/api/v1/objection-handling/objections", json={"customer_statement": "No, I'm not interested, stop contacting me", "category": "UNKNOWN"})
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "CONVERSATION_TERMINATED"


def test_unknown_objection(iso_session):
    client = _make_client(iso_session)
    resp = client.post("/api/v1/objection-handling/objections", json={"customer_statement": "Hmm, I'm not sure about this", "category": "UNKNOWN"})
    assert resp.status_code == 200
    data = resp.json()
    assert data["category"] == "UNKNOWN"


def test_resolve_objection(iso_session):
    client = _make_client(iso_session)
    resp = client.post("/api/v1/objection-handling/objections", json={"customer_statement": "Too expensive", "category": "UNKNOWN"})
    oid = resp.json()["id"]
    resp = client.post(f"/api/v1/objection-handling/objections/{oid}/resolve")
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "CUSTOMER_CONFIRMED_RESOLVED"
    assert data["resolution_confirmed_by"] == "test-reviewer"


def test_cross_tenant_denial(iso_session):
    client_a = _make_client(iso_session, TENANT)
    resp = client_a.post("/api/v1/objection-handling/objections", json={"customer_statement": "Too expensive", "category": "UNKNOWN"})
    oid = resp.json()["id"]
    client_b = _make_client(iso_session, TENANT_B)
    resp = client_b.get(f"/api/v1/objection-handling/objections/{oid}")
    assert resp.status_code == 404


def test_classify_endpoint(iso_session):
    client = _make_client(iso_session)
    resp = client.post("/api/v1/objection-handling/objections", json={"customer_statement": "Security concerns about data", "category": "UNKNOWN"})
    oid = resp.json()["id"]
    resp = client.post(f"/api/v1/objection-handling/objections/{oid}/classify")
    assert resp.status_code == 200
    data = resp.json()
    assert "categories" in data


def test_list_objections(iso_session):
    client = _make_client(iso_session)
    client.post("/api/v1/objection-handling/objections", json={"customer_statement": "Too expensive", "category": "UNKNOWN"})
    resp = client.get("/api/v1/objection-handling/objections")
    assert resp.status_code == 200
    data = resp.json()
    assert data["total"] >= 1