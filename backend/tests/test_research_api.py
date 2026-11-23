"""Research API integration tests: job -> candidate -> evidence -> review.

Exercises the real FastAPI routes against an ISOLATED temporary SQLite
database (never crm_dev.db) via a get_db dependency override:

- create research job, verify persistence, re-fetch after reconnect
- job appears in the list endpoint (plain array contract)
- create synthetic candidate via trusted CRUD, verify candidate detail
- evidence endpoint returns stored provenance with timestamps
- candidate appears in the review queue (review_ready/qualified)
- missing / invalid candidate ids return 404 (no fake data)
- approval / import remain 403 for ordinary unauthenticated HTTP
- no outreach permission is created on import
- existing CRM records are unaffected

No third-party network access. No real businesses contacted.
"""

import uuid

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker

from app.api import deps
from app.core.config import settings
from app.main import create_app
from app.migrations.manager import run_migrations


@pytest.fixture()
def iso_db_path(tmp_path):
    return str(tmp_path / "iso_research_api.db")


@pytest.fixture()
def iso_session(iso_db_path):
    engine = create_engine(
        f"sqlite:///{iso_db_path}",
        connect_args={"check_same_thread": False},
    )

    @event.listens_for(engine, "connect")
    def _fk(dbapi_connection, connection_record):
        cur = dbapi_connection.cursor()
        cur.execute("PRAGMA foreign_keys=ON")
        cur.close()

    run_migrations(engine)
    Session = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)

    # Seed dev tenant so FK constraints resolve.
    from app.crud import client_company
    from app.schemas import ClientCompanyCreate

    s = Session()
    try:
        if client_company.get(s, id=settings.dev_tenant_id) is None:
            obj = client_company.create(
                s,
                obj_in=ClientCompanyCreate(
                    name="dev-tenant", industry="Technology", status="active"
                ),
            )
            obj.id = settings.dev_tenant_id
            s.add(obj)
            s.commit()
    finally:
        s.close()

    yield Session
    engine.dispose()


@pytest.fixture()
def client(iso_session):
    original_bootstrap = settings.bootstrap_enabled
    settings.bootstrap_enabled = True
    app = create_app()

    def _override_get_db():
        db = iso_session()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[deps.get_db] = _override_get_db
    with TestClient(app) as c:
        c._iso_session = iso_session  # type: ignore[attr-defined]
        yield c
    settings.bootstrap_enabled = original_bootstrap


def _tenant():
    return settings.dev_tenant_id


def _make_candidate(client: TestClient, name: str, status: str = "discovered"):
    from app.crud import research_candidate, research_job
    from app.schemas import ResearchCandidateCreate, ResearchJobCreate

    db = client._iso_session()
    try:
        job = research_job.create(
            db,
            obj_in=ResearchJobCreate(target_industry="software"),
            client_company_id=_tenant(),
        )
        db.commit()
        cand = research_candidate.create(
            db,
            obj_in=ResearchCandidateCreate(company_name=name),
            client_company_id=_tenant(),
            extra={"research_job_id": job.id},
        )
        db.commit()
        if status != "discovered":
            cand.research_status = status
            db.add(cand)
            db.commit()
        return cand.id
    finally:
        db.close()


def test_create_job_persists_and_lists(client):
    resp = client.post(
        "/api/v1/research-jobs/",
        json={
            "target_industry": "fintech",
            "target_geography": "US",
            "target_product_service": "payments",
            "max_candidates": 10,
            "research_status": "pending",
            "error_details": None,
        },
    )
    assert resp.status_code == 201, resp.text
    job = resp.json()
    assert job["target_industry"] == "fintech"
    assert job["research_status"] == "pending"

    # List returns a plain array (contract), containing the new job.
    listing = client.get("/api/v1/research-jobs/")
    assert listing.status_code == 200
    items = listing.json()
    assert isinstance(items, list)
    assert any(j["id"] == job["id"] for j in items)

    # Re-fetch after "reconnect" (new request).
    again = client.get(f"/api/v1/research-jobs/{job['id']}")
    assert again.status_code == 200
    assert again.json()["id"] == job["id"]


def test_candidate_list_contract_is_array(client):
    _make_candidate(client, "Array Contract Co")
    listing = client.get("/api/v1/research-candidates/")
    assert listing.status_code == 200
    assert isinstance(listing.json(), list)


def test_candidate_detail_and_evidence(client):
    cand_id = _make_candidate(client, "Evidence Co")
    detail = client.get(f"/api/v1/research-candidates/{cand_id}")
    assert detail.status_code == 200
    assert detail.json()["company_name"] == "Evidence Co"

    # Attach fixture evidence via trusted CRUD.
    from app.crud import research_evidence
    from app.schemas import ResearchEvidenceCreate

    db = client._iso_session()
    try:
        research_evidence.create(
            db,
            obj_in=ResearchEvidenceCreate(
                source_url="https://evidence.example.com/proof",
                source_title="Proof",
                fact_supported="Evidence Co manufactures widgets",
                confidence="high",
                verification_outcome="verified",
            ),
            client_company_id=_tenant(),
            extra={"candidate_id": cand_id},
        )
        db.commit()
    finally:
        db.close()

    ev = client.get(f"/api/v1/research-candidates/{cand_id}/evidence/")
    assert ev.status_code == 200
    items = ev.json()
    assert isinstance(items, list)
    assert len(items) == 1
    assert items[0]["source_url"] == "https://evidence.example.com/proof"
    assert items[0]["observation_timestamp"] is not None


def test_missing_candidate_returns_404(client):
    assert client.get("/api/v1/research-candidates/does-not-exist").status_code == 404
    assert (
        client.get("/api/v1/research-candidates/does-not-exist/evidence/").status_code
        == 404
    )


def test_review_queue_shows_review_ready(client):
    _make_candidate(client, "Review Queue Co", status="review_ready")
    listing = client.get("/api/v1/research-candidates/")
    items = listing.json()
    ready = [c for c in items if c["research_status"] == "review_ready"]
    assert any(c["company_name"] == "Review Queue Co" for c in ready)


def test_approval_and_import_remain_403(client):
    cand_id = _make_candidate(client, "Blocked Co", status="review_ready")
    r1 = client.post(
        f"/api/v1/research-candidates/{cand_id}/reviews/",
        json={"reviewer_actor": "attacker", "decision": "approved"},
    )
    # Unauthenticated -> 401 (authentication now required).
    assert r1.status_code == 401
    r2 = client.post(f"/api/v1/research-candidates/{cand_id}/import/")
    assert r2.status_code == 401


def test_no_outreach_permission_on_forbidden_import(client):
    """Even a blocked import must not mutate candidate outreach state."""
    cand_id = _make_candidate(client, "No Outreach Co", status="review_ready")
    client.post(f"/api/v1/research-candidates/{cand_id}/import/")  # 403
    detail = client.get(f"/api/v1/research-candidates/{cand_id}")
    body = detail.json()
    # Candidate must NOT be marked imported.
    assert body["is_imported_to_crm"] is False


def test_existing_crm_records_unaffected(client):
    from app.crud import prospect_company
    from app.schemas import ProspectCompanyCreate

    db = client._iso_session()
    try:
        p = prospect_company.create(
            db,
            obj_in=ProspectCompanyCreate(name="Existing Prospect Co"),
            client_company_id=_tenant(),
        )
        db.commit()
        existing_id = p.id
    finally:
        db.close()

    _make_candidate(client, "Another Co")
    still = client.get(f"/api/v1/prospect-companies/{existing_id}")
    assert still.status_code == 200
    assert still.json()["name"] == "Existing Prospect Co"