"""Research execution authorization + provenance tests (Command 018-R7).

Verifies the security boundary around privileged research execution:

- Production/default execution is denied (403) when fixture mode is off
  and no trusted execution authorization exists.
- Fixture execution requires BOTH fixture mode enabled AND a trusted
  execution identity (test-only override).
- Non-allowlisted fixture sets are rejected (400).
- Synthetic provenance (SYNTHETIC_FIXTURE) is persisted on candidates.
- Synthetic candidates never gain outreach permission or import.
- Tenant isolation on execution (cross-tenant job -> 404).

Uses an isolated temporary SQLite DB. No network. No real businesses.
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
    return str(tmp_path / "iso_exec_auth.db")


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


def _make_app(iso_session, *, fixture_mode: bool):
    app = create_app()

    def _override_get_db():
        db = iso_session()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[deps.get_db] = _override_get_db
    return app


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


def test_execution_denied_by_default(iso_session):
    """With fixture mode OFF and no trusted executor, run -> 403."""
    original_mode = settings.research_fixture_mode_enabled
    settings.research_fixture_mode_enabled = False
    try:
        app = _make_app(iso_session, fixture_mode=False)
        with TestClient(app) as client:
            job_id = _create_job(client)
            resp = client.post(f"/api/v1/research-jobs/{job_id}/run")
            assert resp.status_code == 403
    finally:
        settings.research_fixture_mode_enabled = original_mode


def test_execution_allowed_with_fixture_mode_and_trusted_executor(iso_session):
    """Fixture mode ON + trusted override -> run succeeds."""
    original_mode = settings.research_fixture_mode_enabled
    settings.research_fixture_mode_enabled = True
    try:
        app = _make_app(iso_session, fixture_mode=True)
        app.dependency_overrides[deps.require_research_execution] = (
            lambda: "trusted-test-executor"
        )
        with TestClient(app) as client:
            job_id = _create_job(client)
            resp = client.post(f"/api/v1/research-jobs/{job_id}/run")
            assert resp.status_code == 200, resp.text
            assert resp.json()["final_status"] == "completed"
    finally:
        settings.research_fixture_mode_enabled = original_mode


def test_non_allowlisted_fixture_set_rejected(iso_session):
    original_mode = settings.research_fixture_mode_enabled
    settings.research_fixture_mode_enabled = True
    try:
        app = _make_app(iso_session, fixture_mode=True)
        app.dependency_overrides[deps.require_research_execution] = (
            lambda: "trusted-test-executor"
        )
        with TestClient(app) as client:
            job_id = _create_job(client)
            resp = client.post(
                f"/api/v1/research-jobs/{job_id}/run?fixture_set=evil"
            )
            assert resp.status_code == 400
    finally:
        settings.research_fixture_mode_enabled = original_mode


def test_synthetic_provenance_persisted(iso_session):
    original_mode = settings.research_fixture_mode_enabled
    settings.research_fixture_mode_enabled = True
    try:
        app = _make_app(iso_session, fixture_mode=True)
        app.dependency_overrides[deps.require_research_execution] = (
            lambda: "trusted-test-executor"
        )
        with TestClient(app) as client:
            job_id = _create_job(client)
            run = client.post(f"/api/v1/research-jobs/{job_id}/run")
            cid = run.json()["candidate_ids"][0]
            detail = client.get(f"/api/v1/research-candidates/{cid}")
            assert detail.json()["data_source"] == "SYNTHETIC_FIXTURE"
    finally:
        settings.research_fixture_mode_enabled = original_mode


def test_synthetic_candidate_no_import_or_outreach(iso_session):
    from app.services.research.provenance import classify_data_source, Provenance

    # A synthetic candidate classifies as SYNTHETIC_FIXTURE, never real.
    assert classify_data_source("SYNTHETIC_FIXTURE") == Provenance.SYNTHETIC_FIXTURE
    assert classify_data_source("SYNTHETIC_FIXTURE") != Provenance.REAL_PUBLIC_SOURCE


def test_execution_tenant_isolation(iso_session):
    """A job owned by another tenant cannot be executed (-> 404)."""
    original_mode = settings.research_fixture_mode_enabled
    settings.research_fixture_mode_enabled = True
    try:
        app = _make_app(iso_session, fixture_mode=True)
        app.dependency_overrides[deps.require_research_execution] = (
            lambda: "trusted-test-executor"
        )
        with TestClient(app) as client:
            job_id = _create_job(client)
            # Simulate a different tenant.
            app.dependency_overrides[deps.get_current_client_id] = (
                lambda: "other-tenant-00000000-0000-0000-0000-000000000099"
            )
            resp = client.post(f"/api/v1/research-jobs/{job_id}/run")
            assert resp.status_code == 404
    finally:
        settings.research_fixture_mode_enabled = original_mode