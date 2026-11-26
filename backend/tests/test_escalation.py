import pytest
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker
from fastapi.testclient import TestClient

from app.main import create_app
from app.api import deps
from app.migrations.manager import run_migrations

TENANT = "tenant-a"


@pytest.fixture()
def iso_session(tmp_path):
    engine = create_engine(f"sqlite:///{tmp_path / 'esc.db'}", connect_args={"check_same_thread": False})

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


def test_escalation_create(iso_session):
    client = _make_client(iso_session)
    resp = client.post("/api/v1/escalations", json={
        "originating_workflow": "proposal",
        "escalation_category": "MISSING_INFO",
        "reason": "Tax unknown",
        "requested_action": "PROVIDE_TAX",
        "required_permission": "REVIEW_CANDIDATE",
    })
    assert resp.status_code == 200
    assert resp.json()["status"] == "OPEN"


def test_escalation_invalid_transition(iso_session):
    client = _make_client(iso_session)
    resp = client.post("/api/v1/escalations", json={
        "originating_workflow": "proposal",
        "escalation_category": "MISSING_INFO",
        "reason": "Tax unknown",
        "requested_action": "PROVIDE_TAX",
        "required_permission": "REVIEW_CANDIDATE",
    })
    eid = resp.json()["id"]
    # OPEN -> RESOLVED is invalid
    resp = client.post(f"/api/v1/escalations/{eid}/transition?status=RESOLVED")
    assert resp.status_code == 400


def test_escalation_valid_transition(iso_session):
    client = _make_client(iso_session)
    resp = client.post("/api/v1/escalations", json={
        "originating_workflow": "proposal",
        "escalation_category": "MISSING_INFO",
        "reason": "Tax unknown",
        "requested_action": "PROVIDE_TAX",
        "required_permission": "REVIEW_CANDIDATE",
    })
    eid = resp.json()["id"]
    resp = client.post(f"/api/v1/escalations/{eid}/transition?status=PENDING_REVIEW")
    assert resp.status_code == 200
    assert resp.json()["status"] == "PENDING_REVIEW"


def test_cross_tenant_denial(iso_session):
    client_a = _make_client(iso_session, "tenant-a")
    resp = client_a.post("/api/v1/escalations", json={
        "originating_workflow": "proposal",
        "escalation_category": "MISSING_INFO",
        "reason": "Tax unknown",
        "requested_action": "PROVIDE_TAX",
        "required_permission": "REVIEW_CANDIDATE",
    })
    eid = resp.json()["id"]
    # tenant-b cannot see it
    app2 = create_app()
    sf = iso_session
    def od():
        db = sf(); 
        try: yield db
        finally: db.close()
    app2.dependency_overrides[deps.get_db] = od
    app2.dependency_overrides[deps.get_current_client_id] = lambda: "tenant-b"
    app2.dependency_overrides[deps.review_permission] = lambda: {"reviewer_id": "r", "role": "reviewer"}
    app2.dependency_overrides[deps.require_csrf] = lambda: None
    c2 = TestClient(app2)
    resp = c2.get("/api/v1/escalations/pending")
    assert resp.status_code == 200
    assert all(e["id"] != eid for e in resp.json())
