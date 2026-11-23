"""Lead Hunter security tests: SSRF, tenant isolation, reviewer trust.

Exercises real application code against an ISOLATED temporary SQLite
database (never crm_dev.db):

SSRF (source_adapter.is_safe_public_url):
- public http/https URLs allowed
- private / loopback / link-local / metadata addresses rejected
- non-http schemes rejected
- localhost rejected

Reviewer authorization (fail-closed):
- the real app dependency get_research_reviewer rejects (403)
- a client-supplied reviewer_actor in the body grants nothing
- read-only inspection endpoints remain reachable

Tenant isolation:
- cross-tenant review and import are rejected / not found

No third-party network access is performed. No real businesses are
contacted. Existing development records are preserved.
"""

import os

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker

from app.api import deps
from app.core.config import settings
from app.main import create_app
from app.migrations.manager import run_migrations
from app.services.research.source_adapter import is_safe_public_url


# ---------------------------------------------------------------------------
# SSRF: is_safe_public_url
# ---------------------------------------------------------------------------
@pytest.mark.parametrize(
    "url",
    [
        "http://127.0.0.1/",
        "http://localhost/",
        "http://localhost.localdomain/",
        "http://10.0.0.1/",
        "http://172.16.0.1/",
        "http://192.168.1.1/",
        "http://169.254.169.254/latest/meta-data/",
        "http://100.64.0.1/",
        "http://0.0.0.0/",
        "http://[::1]/",
        "http://metadata.google.internal/",
        "http://metadata.azure.com/",
        "ftp://example.com/file",
        "file:///etc/passwd",
        "gopher://example.com/",
    ],
)
def test_ssrf_rejects_internal_and_dangerous_urls(url):
    assert is_safe_public_url(url) is False


@pytest.mark.parametrize(
    "url",
    [
        "https://example.com/",
        "http://example.com/about",
        "https://sub.example.co.uk/path?q=1",
        "https://8.8.8.8/",
    ],
)
def test_ssrf_allows_public_urls(url):
    assert is_safe_public_url(url) is True


# ---------------------------------------------------------------------------
# Isolated app + DB for route tests
# ---------------------------------------------------------------------------
@pytest.fixture()
def iso_db_path(tmp_path):
    return str(tmp_path / "iso_security.db")


@pytest.fixture()
def client(iso_db_path):
    """TestClient bound to an isolated SQLite DB via get_db override."""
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
    IsoSession = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)

    # Seed the dev tenant row so FK constraints resolve in the isolated DB.
    from app.crud import client_company
    from app.schemas import ClientCompanyCreate

    _seed = IsoSession()
    try:
        if client_company.get(_seed, id=settings.dev_tenant_id) is None:
            obj = client_company.create(
                _seed,
                obj_in=ClientCompanyCreate(
                    name="dev-tenant",
                    industry="Technology",
                    status="active",
                ),
            )
            # Force the deterministic dev tenant id expected by routes.
            obj.id = settings.dev_tenant_id
            _seed.add(obj)
            _seed.commit()
    finally:
        _seed.close()

    original_bootstrap = settings.bootstrap_enabled
    settings.bootstrap_enabled = True
    app = create_app()

    def _override_get_db():
        db = IsoSession()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[deps.get_db] = _override_get_db
    with TestClient(app) as c:
        c._iso_session = IsoSession  # type: ignore[attr-defined]
        yield c
    settings.bootstrap_enabled = original_bootstrap
    engine.dispose()


def _seed_job(client: TestClient, tenant_id: str) -> str:
    from app.crud import research_job
    from app.schemas import ResearchJobCreate

    db = client._iso_session()
    try:
        job = research_job.create(
            db,
            obj_in=ResearchJobCreate(target_industry="software"),
            client_company_id=tenant_id,
        )
        db.commit()
        return job.id
    finally:
        db.close()


def _seed_candidate(client: TestClient, tenant_id: str, job_id: str, name: str):
    from app.crud import research_candidate
    from app.schemas import ResearchCandidateCreate

    db = client._iso_session()
    try:
        cand = research_candidate.create(
            db,
            obj_in=ResearchCandidateCreate(company_name=name),
            client_company_id=tenant_id,
            extra={"research_job_id": job_id},
        )
        db.commit()
        return cand.id
    finally:
        db.close()


def test_real_review_endpoint_is_fail_closed(client):
    """Without a trusted reviewer override, review submission is rejected (403)."""
    tenant = settings.dev_tenant_id
    job_id = _seed_job(client, tenant)
    cand_id = _seed_candidate(client, tenant, job_id, "Fail Closed Co")

    resp = client.post(
        f"/api/v1/research-candidates/{cand_id}/reviews/",
        json={"reviewer_actor": "attacker-supplied", "decision": "approved"},
    )
    assert resp.status_code == 403


def test_real_import_endpoint_is_fail_closed(client):
    """Without a trusted reviewer override, import is rejected (403)."""
    tenant = settings.dev_tenant_id
    job_id = _seed_job(client, tenant)
    cand_id = _seed_candidate(client, tenant, job_id, "Fail Closed Import Co")

    resp = client.post(f"/api/v1/research-candidates/{cand_id}/import/")
    assert resp.status_code == 403


def test_client_supplied_reviewer_actor_grants_nothing(client):
    """A caller cannot self-authorize by setting reviewer_actor in the body."""
    tenant = settings.dev_tenant_id
    job_id = _seed_job(client, tenant)
    cand_id = _seed_candidate(client, tenant, job_id, "Self Authorize Co")

    resp = client.post(
        f"/api/v1/research-candidates/{cand_id}/reviews/",
        json={"reviewer_actor": "admin", "decision": "approved"},
    )
    assert resp.status_code == 403


def test_trusted_reviewer_override_allows_review_and_import(client):
    """Test-only dependency override enables the trusted reviewer path.

    Proves synthetic authorization is reachable ONLY through an in-process
    dependency override — never through any HTTP-controlled header, query
    flag, or body field.
    """
    tenant = settings.dev_tenant_id
    job_id = _seed_job(client, tenant)
    cand_id = _seed_candidate(client, tenant, job_id, "Trusted Import Co")

    client.app.dependency_overrides[deps.get_research_reviewer] = (
        lambda: "trusted-test-reviewer"
    )
    try:
        review = client.post(
            f"/api/v1/research-candidates/{cand_id}/reviews/",
            json={"reviewer_actor": "ignored-body-value", "decision": "approved"},
        )
        assert review.status_code == 201, review.text
        # The server-resolved trusted identity wins over the body value.
        assert review.json()["reviewer_actor"] == "trusted-test-reviewer"

        imported = client.post(f"/api/v1/research-candidates/{cand_id}/import/")
        assert imported.status_code == 200, imported.text
        body = imported.json()
        assert body["verification_status"] == "unverified"
        assert "no outreach permission" in body["message"].lower()

        again = client.post(f"/api/v1/research-candidates/{cand_id}/import/")
        assert again.status_code == 400
    finally:
        client.app.dependency_overrides.clear()


def test_read_only_candidate_inspection_stays_open(client):
    """Read-only inspection endpoints do NOT require reviewer auth."""
    tenant = settings.dev_tenant_id
    job_id = _seed_job(client, tenant)
    cand_id = _seed_candidate(client, tenant, job_id, "Readable Co")

    resp = client.get(f"/api/v1/research-candidates/{cand_id}")
    assert resp.status_code == 200
    assert resp.json()["company_name"] == "Readable Co"

    reviews = client.get(f"/api/v1/research-candidates/{cand_id}/reviews/")
    assert reviews.status_code == 200


def test_cross_tenant_review_is_not_found(client):
    """A candidate owned by another tenant cannot be reviewed."""
    tenant_a = settings.dev_tenant_id
    job_id = _seed_job(client, tenant_a)
    cand_id = _seed_candidate(client, tenant_a, job_id, "Tenant A Only Co")

    client.app.dependency_overrides[deps.get_research_reviewer] = (
        lambda: "trusted-test-reviewer"
    )
    client.app.dependency_overrides[deps.get_current_client_id] = (
        lambda: "other-tenant-00000000-0000-0000-0000-000000000099"
    )
    try:
        resp = client.post(
            f"/api/v1/research-candidates/{cand_id}/reviews/",
            json={"reviewer_actor": "x", "decision": "approved"},
        )
        assert resp.status_code == 404
    finally:
        client.app.dependency_overrides.clear()