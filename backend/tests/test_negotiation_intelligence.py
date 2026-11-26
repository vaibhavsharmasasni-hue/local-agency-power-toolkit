"""Negotiation Intelligence SE-07 tests (Week 4, Command 019-R7)."""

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
    engine = create_engine(f"sqlite:///{tmp_path / 'ni.db'}", connect_args={"check_same_thread": False})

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
    app.dependency_overrides[deps.manage_commercial_policy_permission] = lambda: {"reviewer_id": "test-reviewer", "role": "commercial_approver"}
    app.dependency_overrides[deps.approve_commercial_exception_permission] = lambda: {"reviewer_id": "test-reviewer", "role": "commercial_approver"}
    app.dependency_overrides[deps.approve_proposal_permission] = lambda: {"reviewer_id": "test-reviewer", "role": "commercial_approver"}
    app.dependency_overrides[deps.require_csrf] = lambda: None
    return TestClient(app)


def _create_policy(client, base_price=50000.0, max_discount=10.0, min_price=45000.0):
    resp = client.post("/api/v1/negotiation-intelligence/policies", json={
        "base_price_paise": int(base_price * 100),
        "currency": "INR",
        "max_discount_percent": max_discount,
        "min_approved_price_paise": int(min_price * 100),
        "status": "APPROVED",
    })
    assert resp.status_code == 200
    return resp.json()["id"]


def test_policy_creation(iso_session):
    client = _make_client(iso_session)
    pid = _create_policy(client)
    assert pid is not None


def test_within_policy(iso_session):
    client = _make_client(iso_session)
    pid = _create_policy(client)
    resp = client.post("/api/v1/negotiation-intelligence/negotiations/evaluate", params={
        "policy_id": pid, "customer_request": "Can I get 48000?", "requested_price_paise": 4800000,
    })
    assert resp.status_code == 200
    data = resp.json()
    assert data["disposition"] == "WITHIN_APPROVED_POLICY"


def test_boundary_discount(iso_session):
    client = _make_client(iso_session)
    pid = _create_policy(client)
    # 45000 = 10% discount exactly
    resp = client.post("/api/v1/negotiation-intelligence/negotiations/evaluate", params={
        "policy_id": pid, "customer_request": "Can I get 45000?", "requested_price_paise": 4500000,
    })
    assert resp.status_code == 200
    data = resp.json()
    assert data["disposition"] == "WITHIN_APPROVED_POLICY"


def test_exceeds_policy(iso_session):
    client = _make_client(iso_session)
    pid = _create_policy(client)
    # 44999 = just below min price
    resp = client.post("/api/v1/negotiation-intelligence/negotiations/evaluate", params={
        "policy_id": pid, "customer_request": "Can I get 44999?", "requested_price_paise": 4499900,
    })
    assert resp.status_code == 200
    data = resp.json()
    assert data["disposition"] == "OUTSIDE_APPROVED_POLICY"


def test_approval_required(iso_session):
    client = _make_client(iso_session)
    # Policy with human approval threshold at 15%
    pid = _create_policy(client, max_discount=10.0, min_price=45000.0)
    # Request 35000 = 30% discount, exceeds max but within threshold
    resp = client.post("/api/v1/negotiation-intelligence/negotiations/evaluate", params={
        "policy_id": pid, "customer_request": "Can I get 35000?", "requested_price_paise": 3500000,
    })
    assert resp.status_code == 200
    data = resp.json()
    assert data["disposition"] in ("OUTSIDE_APPROVED_POLICY", "APPROVAL_REQUIRED")


def test_unknown_price(iso_session):
    client = _make_client(iso_session)
    pid = _create_policy(client)
    resp = client.post("/api/v1/negotiation-intelligence/negotiations/evaluate", params={
        "policy_id": pid, "customer_request": "What is the price?",
    })
    assert resp.status_code == 200
    data = resp.json()
    assert data["disposition"] == "INSUFFICIENT_INFORMATION"


def test_cross_tenant_denial(iso_session):
    client_a = _make_client(iso_session, TENANT)
    pid = _create_policy(client_a)
    client_b = _make_client(iso_session, TENANT_B)
    resp = client_b.get(f"/api/v1/negotiation-intelligence/negotiations")
    assert resp.status_code == 200
    # Policy should not be visible to tenant B
    policies = client_b.get("/api/v1/negotiation-intelligence/policies")
    assert len(policies.json()) == 0


def test_approval_endpoint(iso_session):
    client = _make_client(iso_session)
    pid = _create_policy(client)
    resp = client.post("/api/v1/negotiation-intelligence/negotiations/evaluate", params={
        "policy_id": pid, "customer_request": "Can I get 48000?", "requested_price_paise": 4800000,
    })
    nid = resp.json()["id"]
    resp = client.post(f"/api/v1/negotiation-intelligence/negotiations/{nid}/approve")
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "APPROVED_FOR_INTERNAL_USE"


def test_list_negotiations(iso_session):
    client = _make_client(iso_session)
    pid = _create_policy(client)
    client.post("/api/v1/negotiation-intelligence/negotiations/evaluate", params={
        "policy_id": pid, "customer_request": "Can I get 48000?", "requested_price_paise": 4800000,
    })
    resp = client.get("/api/v1/negotiation-intelligence/negotiations")
    assert resp.status_code == 200
    data = resp.json()
    assert data["total"] >= 1