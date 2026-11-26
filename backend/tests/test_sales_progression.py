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
    engine = create_engine(f"sqlite:///{tmp_path / 'sp.db'}", connect_args={"check_same_thread": False})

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


def test_valid_transition(iso_session):
    client = _make_client(iso_session)
    resp = client.post("/api/v1/sales-progression/transition", json={
        "opportunity_id": "opp-1",
        "current_stage": "DISCOVERY_ACTIVE",
        "transition_reason": "Started discovery",
    })
    assert resp.status_code == 200
    assert resp.json()["current_stage"] == "DISCOVERY_ACTIVE"


def test_invalid_transition_denied(iso_session):
    client = _make_client(iso_session)
    client.post("/api/v1/sales-progression/transition", json={
        "opportunity_id": "opp-2",
        "current_stage": "DISCOVERY_ACTIVE",
    })
    resp = client.post("/api/v1/sales-progression/transition", json={
        "opportunity_id": "opp-2",
        "current_stage": "WON",
    })
    assert resp.status_code == 400


def test_won_requires_evidence(iso_session):
    client = _make_client(iso_session)
    # Progress to CLOSING_READY
    client.post("/api/v1/sales-progression/transition", json={"opportunity_id": "opp-3", "current_stage": "DISCOVERY_ACTIVE"})
    client.post("/api/v1/sales-progression/transition", json={"opportunity_id": "opp-3", "current_stage": "REQUIREMENTS_CONFIRMED"})
    client.post("/api/v1/sales-progression/transition", json={"opportunity_id": "opp-3", "current_stage": "SOLUTION_MATCHED"})
    client.post("/api/v1/sales-progression/transition", json={"opportunity_id": "opp-3", "current_stage": "COMMERCIAL_DISCUSSION"})
    client.post("/api/v1/sales-progression/transition", json={"opportunity_id": "opp-3", "current_stage": "PROPOSAL_DRAFT"})
    client.post("/api/v1/sales-progression/transition", json={"opportunity_id": "opp-3", "current_stage": "INTERNAL_REVIEW_REQUIRED"})
    client.post("/api/v1/sales-progression/transition", json={"opportunity_id": "opp-3", "current_stage": "CUSTOMER_DECISION_PENDING"})
    client.post("/api/v1/sales-progression/transition", json={"opportunity_id": "opp-3", "current_stage": "CLOSING_READY"})
    resp = client.post("/api/v1/sales-progression/transition", json={
        "opportunity_id": "opp-3",
        "current_stage": "WON",
    })
    assert resp.status_code == 400


def test_transition_history_preserved(iso_session):
    client = _make_client(iso_session)
    client.post("/api/v1/sales-progression/transition", json={"opportunity_id": "opp-4", "current_stage": "DISCOVERY_ACTIVE"})
    client.post("/api/v1/sales-progression/transition", json={"opportunity_id": "opp-4", "current_stage": "REQUIREMENTS_CONFIRMED"})
    resp = client.get("/api/v1/sales-progression/history/opp-4")
    assert resp.status_code == 200
    assert len(resp.json()) == 2


def test_cross_tenant_denial(iso_session):
    from fastapi.testclient import TestClient
    app = create_app()
    # tenant-a writes
    sf = iso_session
    def od():
        db = sf(); 
        try: yield db
        finally: db.close()
    app.dependency_overrides[deps.get_db] = od
    app.dependency_overrides[deps.get_current_client_id] = lambda: "tenant-a"
    app.dependency_overrides[deps.review_permission] = lambda: {"reviewer_id": "r", "role": "reviewer"}
    app.dependency_overrides[deps.require_csrf] = lambda: None
    c = TestClient(app)
    c.post("/api/v1/sales-progression/transition", json={"opportunity_id": "opp-5", "current_stage": "DISCOVERY_ACTIVE"})
    # tenant-b reads
    app2 = create_app()
    def od2():
        db = sf(); 
        try: yield db
        finally: db.close()
    app2.dependency_overrides[deps.get_db] = od2
    app2.dependency_overrides[deps.get_current_client_id] = lambda: "tenant-b"
    app2.dependency_overrides[deps.review_permission] = lambda: {"reviewer_id": "r", "role": "reviewer"}
    app2.dependency_overrides[deps.require_csrf] = lambda: None
    c2 = TestClient(app2)
    resp = c2.get("/api/v1/sales-progression/history/opp-5")
    assert resp.status_code == 200
    assert len(resp.json()) == 0
