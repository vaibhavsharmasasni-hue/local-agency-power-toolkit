"""Customer Discovery SE-03 tests (Week 4, Command 019-R3)."""

import json
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker

from app.api import deps
from app.core.config import settings
from app.main import create_app
from app.migrations.manager import run_migrations
from app.schemas import ClientCompanyCreate

TENANT = "dev-client-00000000-0000-0000-0000-000000000001"
TENANT_B = "dev-client-00000000-0000-0000-0000-000000000002"


@pytest.fixture()
def iso_session(tmp_path):
    engine = create_engine(f"sqlite:///{tmp_path / 'cd.db'}", connect_args={"check_same_thread": False})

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


SAMPLE_DISCOVERY = {
    "business_situation": {"current_operations": "manual lead gen", "existing_arrangements": "none"},
    "business_problems": {"pain_points": ["low conversion"], "business_consequences": ["lost revenue"]},
    "requirements": {"mandatory_requirements": ["automated research"], "preferred_requirements": ["CRM sync"]},
    "commercial_context": {"budget": "5000", "decision_maker": "CEO", "timeline": "Q1"},
}


def test_create_discovery(iso_session):
    client = _make_client(iso_session)
    resp = client.post("/api/v1/customer-discovery/discoveries", json=SAMPLE_DISCOVERY)
    assert resp.status_code == 200
    data = resp.json()
    assert data["discovery_readiness"] == "DISCOVERY_NOT_STARTED"
    assert data["version"] == 1


def test_generate_questions(iso_session):
    client = _make_client(iso_session)
    resp = client.post("/api/v1/customer-discovery/discoveries", json={})
    did = resp.json()["id"]
    resp = client.post(f"/api/v1/customer-discovery/discoveries/{did}/questions")
    assert resp.status_code == 200
    data = resp.json()
    assert len(data["questions"]) > 0
    assert len(data["spin_questions"]) > 0
    assert len(data["bant_questions"]) > 0


def test_discovery_readiness(iso_session):
    client = _make_client(iso_session)
    resp = client.post("/api/v1/customer-discovery/discoveries", json=SAMPLE_DISCOVERY)
    did = resp.json()["id"]
    resp = client.post(f"/api/v1/customer-discovery/discoveries/{did}/readiness")
    assert resp.status_code == 200
    data = resp.json()
    assert data["discovery_readiness"] == "READY_FOR_SOLUTION_MATCHING"


def test_cross_tenant_denial(iso_session):
    client_a = _make_client(iso_session, TENANT)
    resp = client_a.post("/api/v1/customer-discovery/discoveries", json=SAMPLE_DISCOVERY)
    did = resp.json()["id"]
    client_b = _make_client(iso_session, TENANT_B)
    resp = client_b.get(f"/api/v1/customer-discovery/discoveries/{did}")
    assert resp.status_code == 404


def test_unknown_budget_stays_unknown(iso_session):
    client = _make_client(iso_session)
    disc = dict(SAMPLE_DISCOVERY)
    disc["commercial_context"] = {"decision_maker": "CEO", "timeline": "Q1"}
    resp = client.post("/api/v1/customer-discovery/discoveries", json=disc)
    did = resp.json()["id"]
    resp = client.get(f"/api/v1/customer-discovery/discoveries/{did}")
    data = resp.json()
    assert data["commercial_context"].get("budget") is None


def test_version_history(iso_session):
    client = _make_client(iso_session)
    resp = client.post("/api/v1/customer-discovery/discoveries", json=SAMPLE_DISCOVERY)
    did = resp.json()["id"]
    client.put(f"/api/v1/customer-discovery/discoveries/{did}", json={"business_situation": {"current_operations": "updated"}})
    resp = client.get(f"/api/v1/customer-discovery/discoveries/{did}")
    data = resp.json()
    assert data["version"] == 2
    assert len(data["version_history"]) >= 2