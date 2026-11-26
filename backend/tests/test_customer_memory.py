import pytest
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker
from fastapi.testclient import TestClient

from app.main import create_app
from app.api import deps
from app.migrations.manager import run_migrations

TENANT = "tenant-a"
TENANT_B = "tenant-b"


@pytest.fixture()
def iso_session(tmp_path):
    engine = create_engine(f"sqlite:///{tmp_path / 'cm.db'}", connect_args={"check_same_thread": False})

    @event.listens_for(engine, "connect")
    def _fk(dbapi_connection, connection_record):
        cur = dbapi_connection.cursor()
        cur.execute("PRAGMA foreign_keys=ON")
        cur.close()

    run_migrations(engine)
    Session = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
    return Session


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


def test_memory_create_and_retrieve(iso_session):
    client = _make_client(iso_session)
    resp = client.post("/api/v1/customer-memory/memories", json={
        "customer_id": "cust-1",
        "memory_category": "REQUIREMENT",
        "memory_content": "Payroll for 100 employees",
        "source_type": "CONVERSATION",
        "verification_status": "CUSTOMER_STATED",
    })
    assert resp.status_code == 200
    data = resp.json()
    assert data["memory_content"] == "Payroll for 100 employees"

    resp = client.get("/api/v1/customer-memory/memories/cust-1")
    assert resp.status_code == 200
    assert len(resp.json()) == 1


def test_customer_correction_preserves_history(iso_session):
    client = _make_client(iso_session)
    resp = client.post("/api/v1/customer-memory/memories", json={
        "customer_id": "cust-2",
        "memory_category": "REQUIREMENT",
        "memory_content": "Payroll for 100 employees",
        "source_type": "CONVERSATION",
        "verification_status": "CUSTOMER_STATED",
    })
    rid = resp.json()["id"]
    resp = client.post(f"/api/v1/customer-memory/correct/{rid}", json={
        "customer_id": "cust-2",
        "memory_category": "REQUIREMENT",
        "memory_content": "Payroll for 150 employees",
        "source_type": "CONVERSATION",
        "verification_status": "CUSTOMER_STATED",
    })
    assert resp.status_code == 200
    assert resp.json()["memory_content"] == "Payroll for 150 employees"

    resp = client.get("/api/v1/customer-memory/memories/cust-2")
    statuses = [r["verification_status"] for r in resp.json()]
    assert "SUPERSEDED" in statuses


def test_refusal_persistence(iso_session):
    client = _make_client(iso_session)
    client.post("/api/v1/customer-memory/memories", json={
        "customer_id": "cust-3",
        "memory_category": "REFUSAL_RESTRICTION",
        "memory_content": "Customer refused further communication",
        "source_type": "CONVERSATION",
        "verification_status": "CONFIRMED_FACT",
    })
    resp = client.get("/api/v1/customer-memory/context/cust-3")
    assert resp.status_code == 200
    assert len(resp.json()["restrictions"]) == 1


def test_cross_tenant_denial(iso_session):
    client_a = _make_client(iso_session, TENANT)
    client_b = _make_client(iso_session, TENANT_B)
    client_a.post("/api/v1/customer-memory/memories", json={
        "customer_id": "cust-4",
        "memory_category": "REQUIREMENT",
        "memory_content": "Secret",
        "source_type": "CONVERSATION",
    })
    resp = client_b.get("/api/v1/customer-memory/memories/cust-4")
    assert resp.status_code == 200
    assert len(resp.json()) == 0


def test_hypothesis_does_not_overwrite_confirmed(iso_session):
    client = _make_client(iso_session)
    client.post("/api/v1/customer-memory/memories", json={
        "customer_id": "cust-5",
        "memory_category": "REQUIREMENT",
        "memory_content": "Confirmed 100 employees",
        "source_type": "CONVERSATION",
        "verification_status": "CONFIRMED_FACT",
    })
    client.post("/api/v1/customer-memory/memories", json={
        "customer_id": "cust-5",
        "memory_category": "REQUIREMENT",
        "memory_content": "Hypothesis 200 employees",
        "source_type": "AI_INFERENCE",
        "verification_status": "HYPOTHESIS",
    })
    resp = client.get("/api/v1/customer-memory/context/cust-5")
    confirmed = resp.json()["confirmed_facts"]
    assert any("100 employees" in r["memory_content"] for r in confirmed)
