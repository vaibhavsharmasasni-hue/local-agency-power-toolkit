"""Proposal Intelligence SE-08 tests (Week 4, Command 019-R8)."""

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
    engine = create_engine(f"sqlite:///{tmp_path / 'pi.db'}", connect_args={"check_same_thread": False})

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
    app.dependency_overrides[deps.approve_proposal_permission] = lambda: {"reviewer_id": "test-reviewer", "role": "commercial_approver"}
    app.dependency_overrides[deps.require_csrf] = lambda: None
    return TestClient(app)


def test_create_proposal(iso_session):
    client = _make_client(iso_session)
    resp = client.post("/api/v1/proposal-intelligence/proposals", json={
        "title": "Test Proposal",
        "line_items": [{"name": "Service A", "quantity": 2, "unit_price_paise": 2500000}],
    })
    assert resp.status_code == 200
    data = resp.json()
    assert data["title"] == "Test Proposal"
    assert data["subtotal_paise"] == 5000000
    assert data["total_paise"] is None


def test_list_proposals(iso_session):
    client = _make_client(iso_session)
    client.post("/api/v1/proposal-intelligence/proposals", json={"title": "P1"})
    resp = client.get("/api/v1/proposal-intelligence/proposals")
    assert resp.status_code == 200
    data = resp.json()
    assert data["total"] >= 1


def test_cross_tenant_denial(iso_session):
    client_a = _make_client(iso_session, TENANT)
    resp = client_a.post("/api/v1/proposal-intelligence/proposals", json={"title": "P1"})
    pid = resp.json()["id"]
    client_b = _make_client(iso_session, TENANT_B)
    resp = client_b.get(f"/api/v1/proposal-intelligence/proposals/{pid}")
    assert resp.status_code == 404


def test_approve_proposal(iso_session):
    client = _make_client(iso_session)
    resp = client.post("/api/v1/proposal-intelligence/proposals", json={"title": "P2", "line_items": [{"name": "A", "quantity": 1, "unit_price_paise": 1000}], "total_paise": 1000})
    pid = resp.json()["id"]
    resp = client.post(f"/api/v1/proposal-intelligence/proposals/{pid}/approve")
    assert resp.status_code == 409