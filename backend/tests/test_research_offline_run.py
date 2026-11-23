"""Offline research execution pipeline tests (Command 018-R6).

Verifies the end-to-end offline fixture execution:

- POST /research-jobs/{id}/run drives the job through every stage
- job status transitions are persisted (pending -> ... -> completed)
- synthetic candidates are generated and persisted
- evidence records with provenance and timestamps are stored
- qualification score + explanation are stored
- candidates appear in the review queue (review_ready)
- approval / import remain 403 (no bypass from execution)
- re-running a completed job is rejected (400)
- no network access is performed (fixtures only)

Uses an isolated temporary SQLite DB. No real businesses contacted.
"""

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
    return str(tmp_path / "iso_offline_run.db")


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
    original_fixture_mode = settings.research_fixture_mode_enabled
    settings.bootstrap_enabled = True
    # Enable fixture mode for offline execution tests.
    settings.research_fixture_mode_enabled = True
    app = create_app()

    def _override_get_db():
        db = iso_session()
        try:
            yield db
        finally:
            db.close()

    # Test-only trusted execution authorization (in-process override only).
    app.dependency_overrides[deps.get_db] = _override_get_db
    app.dependency_overrides[deps.require_research_execution] = (
        lambda: "trusted-test-executor"
    )
    with TestClient(app) as c:
        c._iso_session = iso_session  # type: ignore[attr-defined]
        yield c
    settings.bootstrap_enabled = original_bootstrap
    settings.research_fixture_mode_enabled = original_fixture_mode


def _tenant():
    return settings.dev_tenant_id


def _create_job(client: TestClient) -> str:
    resp = client.post(
        "/api/v1/research-jobs/",
        json={
            "target_industry": "software",
            "target_geography": "US",
            "target_product_service": "CRM",
            "max_candidates": 10,
            "research_status": "pending",
            "error_details": None,
        },
    )
    assert resp.status_code == 201, resp.text
    return resp.json()["id"]


def test_offline_run_transitions_and_generates_candidates(client):
    job_id = _create_job(client)

    run = client.post(f"/api/v1/research-jobs/{job_id}/run")
    assert run.status_code == 200, run.text
    body = run.json()

    # Final status completed.
    assert body["final_status"] == "completed"
    # Every stage transition recorded in order.
    assert body["transitions"] == [
        "discovery",
        "validation",
        "extraction",
        "verification",
        "deduplication",
        "qualification",
        "review_ready",
        "completed",
    ]
    # Synthetic candidates generated (fixtures: 3).
    assert body["candidate_count"] == 3
    assert len(body["candidate_ids"]) == 3

    # Job status persisted as completed on re-fetch.
    job = client.get(f"/api/v1/research-jobs/{job_id}")
    assert job.status_code == 200
    assert job.json()["research_status"] == "completed"


def test_offline_run_persists_candidates_evidence_qualification(client):
    job_id = _create_job(client)
    run = client.post(f"/api/v1/research-jobs/{job_id}/run")
    assert run.status_code == 200, run.text
    candidate_ids = run.json()["candidate_ids"]

    # Candidates list is a plain array and contains our candidates.
    listing = client.get("/api/v1/research-candidates/")
    assert listing.status_code == 200
    items = listing.json()
    listed_ids = {c["id"] for c in items}
    for cid in candidate_ids:
        assert cid in listed_ids

    # Each candidate has evidence with provenance + timestamp and a score.
    for cid in candidate_ids:
        detail = client.get(f"/api/v1/research-candidates/{cid}")
        assert detail.status_code == 200
        cbody = detail.json()
        assert cbody["company_name"]  # non-empty synthetic name
        assert cbody["qualification_score"] is not None
        assert cbody["qualification_explanation"]  # explanation present

        ev = client.get(f"/api/v1/research-candidates/{cid}/evidence/")
        assert ev.status_code == 200
        evidence = ev.json()
        assert len(evidence) >= 1
        assert evidence[0]["source_url"].startswith("https://")
        assert evidence[0]["observation_timestamp"] is not None


def test_offline_candidates_appear_in_review_queue(client):
    job_id = _create_job(client)
    client.post(f"/api/v1/research-jobs/{job_id}/run")

    listing = client.get("/api/v1/research-candidates/")
    items = listing.json()
    ready = [c for c in items if c["research_status"] == "review_ready"]
    assert len(ready) == 3


def test_offline_run_does_not_authorize_import(client):
    job_id = _create_job(client)
    run = client.post(f"/api/v1/research-jobs/{job_id}/run")
    cid = run.json()["candidate_ids"][0]

    # Approval/import still fail-closed after execution (401 unauthenticated).
    r1 = client.post(
        f"/api/v1/research-candidates/{cid}/reviews/",
        json={"reviewer_actor": "attacker", "decision": "approved"},
    )
    assert r1.status_code == 401
    r2 = client.post(f"/api/v1/research-candidates/{cid}/import/")
    assert r2.status_code == 401

    # Candidate not marked imported.
    detail = client.get(f"/api/v1/research-candidates/{cid}")
    assert detail.json()["is_imported_to_crm"] is False


def test_completed_job_cannot_be_rerun(client):
    job_id = _create_job(client)
    first = client.post(f"/api/v1/research-jobs/{job_id}/run")
    assert first.status_code == 200
    second = client.post(f"/api/v1/research-jobs/{job_id}/run")
    assert second.status_code == 400


def test_run_missing_job_returns_404(client):
    assert client.post("/api/v1/research-jobs/does-not-exist/run").status_code == 404


def test_offline_uses_fixture_data_source(client):
    job_id = _create_job(client)
    run = client.post(f"/api/v1/research-jobs/{job_id}/run")
    cid = run.json()["candidate_ids"][0]
    detail = client.get(f"/api/v1/research-candidates/{cid}")
    # Evidence provenance points at synthetic fixture (example.com) URLs.
    ev = client.get(f"/api/v1/research-candidates/{cid}/evidence/")
    evidence = ev.json()
    assert len(evidence) >= 1
    assert "example.com" in evidence[0]["source_url"]
    # Candidate carries a data_source value (no fabrication of real sources).
    assert detail.json()["data_source"] is not None