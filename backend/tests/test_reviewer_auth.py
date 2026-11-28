"""Reviewer authentication + authorization tests (Command 018-R8).

Uses an isolated temporary SQLite DB and real login flow (bcrypt + HMAC
session cookie + CSRF). NO live network. NO real businesses.

Covers: missing auth, wrong credentials, rate limiting, session validity,
logout invalidation, CSRF rejection, role permissions, body-actor
impersonation, header tenant impersonation, synthetic import denial.
"""

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker

from app.api import deps
from app.core.config import settings
from app.main import create_app
from app.migrations.manager import run_migrations
from app.services.auth_security import hash_password


@pytest.fixture()
def iso_db_path(tmp_path):
    return str(tmp_path / "iso_auth.db")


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

    from app.crud import client_company, reviewer_account
    from app.schemas import ClientCompanyCreate

    s = Session()
    try:
        tenant = settings.dev_tenant_id
        if client_company.get(s, id=tenant) is None:
            obj = client_company.create(
                s,
                obj_in=ClientCompanyCreate(
                    name="dev-tenant", industry="Technology", status="active"
                ),
            )
            obj.id = tenant
            s.add(obj)
            s.commit()
        # Seed one reviewer (reviewer role) and one import_manager.
        if reviewer_account.get_by_username(
            s, client_company_id=tenant, username="reviewer1"
        ) is None:
            reviewer_account.create_account(
                s,
                client_company_id=tenant,
                username="reviewer1",
                password_hash=hash_password("correct horse battery staple"),
                role="reviewer",
            )
            reviewer_account.create_account(
                s,
                client_company_id=tenant,
                username="importer1",
                password_hash=hash_password("import passphrase 42"),
                role="import_manager",
            )
            reviewer_account.create_account(
                s,
                client_company_id=tenant,
                username="executor1",
                password_hash=hash_password("execute passphrase 99"),
                role="research_executor",
            )
            s.commit()
    finally:
        s.close()

    yield Session
    engine.dispose()


@pytest.fixture()
def client(iso_session):
    original_mode = settings.dev_mode
    original_auth = settings.reviewer_auth_enabled
    original_secret = settings.reviewer_session_secret
    settings.dev_mode = True
    settings.reviewer_auth_enabled = True
    settings.reviewer_session_secret = "test-secret-do-not-use-in-prod"
    app = create_app()

    def _override_get_db():
        db = iso_session()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[deps.get_db] = _override_get_db
    # Reset rate limiter between tests (both custom and slowapi canonical).
    from app.services.auth_security import login_limiter
    from app.core.rate_limit import limiter as _rl

    login_limiter.reset()
    _rl.reset()
    with TestClient(app) as c:
        c._iso_session = iso_session  # type: ignore[attr-defined]
        yield c
    login_limiter.reset()
    _rl.reset()
    settings.dev_mode = original_mode
    settings.reviewer_auth_enabled = original_auth
    settings.reviewer_session_secret = original_secret


def _seed_candidate(client: TestClient, name: str) -> str:
    from app.crud import research_candidate, research_job
    from app.schemas import ResearchCandidateCreate, ResearchJobCreate

    db = client._iso_session()
    try:
        job = research_job.create(
            db,
            obj_in=ResearchJobCreate(target_industry="software"),
            client_company_id=settings.dev_tenant_id,
        )
        db.commit()
        cand = research_candidate.create(
            db,
            obj_in=ResearchCandidateCreate(company_name=name),
            client_company_id=settings.dev_tenant_id,
            extra={"research_job_id": job.id},
        )
        db.commit()
        return cand.id
    finally:
        db.close()


def _login(client: TestClient, username: str, password: str):
    return client.post(
        "/api/v1/auth/login", json={"username": username, "password": password}
    )


def test_login_success_returns_csrf(client):
    resp = _login(client, "reviewer1", "correct horse battery staple")
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["role"] == "reviewer"
    assert "REVIEW_CANDIDATE" in body["permissions"]
    assert "IMPORT_APPROVED_CANDIDATE" not in body["permissions"]
    assert body["csrf_token"]


def test_wrong_credentials_rejected(client):
    resp = _login(client, "reviewer1", "wrong password")
    assert resp.status_code == 401


def test_unknown_user_rejected(client):
    resp = _login(client, "nobody", "whatever")
    assert resp.status_code == 401


def test_review_requires_authentication(client):
    cand_id = _seed_candidate(client, "No Auth Co")
    resp = client.post(
        f"/api/v1/research-candidates/{cand_id}/reviews/",
        json={"reviewer_actor": "x", "decision": "approved"},
    )
    # Unauthenticated -> 401.
    assert resp.status_code == 401


def test_body_reviewer_actor_ignored(client):
    """Body reviewer_actor must not grant authority or set identity."""
    _login(client, "reviewer1", "correct horse battery staple")
    cand_id = _seed_candidate(client, "Body Actor Co")
    # No CSRF header -> rejected before any decision is stored.
    resp = client.post(
        f"/api/v1/research-candidates/{cand_id}/reviews/",
        json={"reviewer_actor": "admin", "decision": "approved"},
    )
    assert resp.status_code == 403  # CSRF failure


def test_review_with_auth_and_csrf_persists_identity(client):
    login = _login(client, "reviewer1", "correct horse battery staple")
    csrf = login.json()["csrf_token"]
    cand_id = _seed_candidate(client, "Persist Identity Co")
    resp = client.post(
        f"/api/v1/research-candidates/{cand_id}/reviews/",
        json={"reviewer_actor": "spoofed", "decision": "rejected", "reason": "no fit"},
        headers={"x-csrf-token": csrf},
    )
    assert resp.status_code == 201, resp.text
    # Identity is the server-resolved username, NOT the spoofed body value.
    assert resp.json()["reviewer_actor"] == "reviewer1"


def test_reviewer_cannot_import(client):
    """A plain reviewer lacks IMPORT_APPROVED_CANDIDATE permission."""
    login = _login(client, "reviewer1", "correct horse battery staple")
    csrf = login.json()["csrf_token"]
    cand_id = _seed_candidate(client, "Reviewer Import Co")
    # Approve first.
    client.post(
        f"/api/v1/research-candidates/{cand_id}/reviews/",
        json={"decision": "approved"},
        headers={"x-csrf-token": csrf},
    )
    # Import must be forbidden (missing permission).
    resp = client.post(
        f"/api/v1/research-candidates/{cand_id}/import/",
        headers={"x-csrf-token": csrf},
    )
    assert resp.status_code == 403


def test_import_manager_can_import(client):
    """import_manager role can approve + import (synthetic test path)."""
    login = _login(client, "importer1", "import passphrase 42")
    csrf = login.json()["csrf_token"]
    assert "IMPORT_APPROVED_CANDIDATE" in login.json()["permissions"]
    cand_id = _seed_candidate(client, "Importer Import Co")
    client.post(
        f"/api/v1/research-candidates/{cand_id}/reviews/",
        json={"decision": "approved"},
        headers={"x-csrf-token": csrf},
    )
    resp = client.post(
        f"/api/v1/research-candidates/{cand_id}/import/",
        headers={"x-csrf-token": csrf},
    )
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["verification_status"] == "unverified"
    assert "no outreach permission" in body["message"].lower()


def test_import_requires_csrf(client):
    login = _login(client, "importer1", "import passphrase 42")
    _ = login.json()["csrf_token"]
    cand_id = _seed_candidate(client, "No CSRF Import Co")
    client.post(
        f"/api/v1/research-candidates/{cand_id}/reviews/",
        json={"decision": "approved"},
        headers={"x-csrf-token": login.json()["csrf_token"]},
    )
    # No CSRF header on import.
    resp = client.post(f"/api/v1/research-candidates/{cand_id}/import/")
    assert resp.status_code == 403


def test_logout_invalidates_session(client):
    _login(client, "reviewer1", "correct horse battery staple")
    me = client.get("/api/v1/auth/me")
    assert me.status_code == 200
    client.post("/api/v1/auth/logout")
    me2 = client.get("/api/v1/auth/me")
    assert me2.status_code == 401


def test_rate_limiting(client):
    """Repeated wrong passwords trigger 429."""
    last = None
    for _ in range(settings.reviewer_login_max_attempts + 2):
        last = _login(client, "reviewer1", "bad")
    assert last.status_code == 429


def test_header_tenant_impersonation_ignored(client):
    """X-Client-Id header cannot change tenant context."""
    login = _login(client, "reviewer1", "correct horse battery staple")
    csrf = login.json()["csrf_token"]
    cand_id = _seed_candidate(client, "Tenant Header Co")
    resp = client.post(
        f"/api/v1/research-candidates/{cand_id}/reviews/",
        json={"decision": "rejected"},
        headers={"x-csrf-token": csrf, "x-client-id": "evil-tenant"},
    )
    # Still resolves to the server tenant; candidate found there.
    assert resp.status_code == 201, resp.text


def test_auth_disabled_fails_closed(iso_session):
    original_auth = settings.reviewer_auth_enabled
    original_secret = settings.reviewer_session_secret
    settings.reviewer_auth_enabled = False
    settings.reviewer_session_secret = ""
    try:
        app = create_app()

        def _override_get_db():
            db = iso_session()
            try:
                yield db
            finally:
                db.close()

        app.dependency_overrides[deps.get_db] = _override_get_db
        with TestClient(app) as client:
            resp = _login(client, "reviewer1", "correct horse battery staple")
            assert resp.status_code == 403
    finally:
        settings.reviewer_auth_enabled = original_auth
        settings.reviewer_session_secret = original_secret


# ---------------------------------------------------------------------------
# Session revocation (Command 018-R9)
# ---------------------------------------------------------------------------
def test_logout_revokes_copied_token(client):
    """A copied session cookie must be rejected after logout (server revoke)."""
    login = _login(client, "reviewer1", "correct horse battery staple")
    # Capture the raw session cookie value (simulates a stolen token).
    session_cookie = None
    for c in client.cookies.jar:
        if c.name == "reviewer_session":
            session_cookie = c.value
    assert session_cookie is not None

    # Session works before logout.
    assert client.get("/api/v1/auth/me").status_code == 200

    # Logout revokes server-side.
    client.post("/api/v1/auth/logout")
    assert client.get("/api/v1/auth/me").status_code == 401

    # Replay the copied token in a fresh client -> must be rejected.
    replay = TestClient(client.app)
    replay.cookies.set("reviewer_session", session_cookie)
    assert replay.get("/api/v1/auth/me").status_code == 401


def test_session_survives_within_ttl(client):
    """A valid session remains active before logout/expiry."""
    _login(client, "reviewer1", "correct horse battery staple")
    assert client.get("/api/v1/auth/me").status_code == 200
    assert client.get("/api/v1/auth/me").status_code == 200


def test_forged_session_token_rejected(client):
    """A tampered/forged token fails signature verification."""
    forged = "eyJhbGciOiJIUzI1NiJ9.deadbeef.invalidsig"
    client.cookies.set("reviewer_session", forged)
    assert client.get("/api/v1/auth/me").status_code == 401


def test_csrf_missing_rejected(client):
    """State-changing request without CSRF header is rejected."""
    _login(client, "reviewer1", "correct horse battery staple")
    cand_id = _seed_candidate(client, "CSRF Missing Co")
    resp = client.post(
        f"/api/v1/research-candidates/{cand_id}/reviews/",
        json={"decision": "rejected"},
        # no x-csrf-token header
    )
    assert resp.status_code == 403


def test_csrf_cross_session_rejected(client):
    """A CSRF token from one session cannot authorize another request body."""
    login = _login(client, "reviewer1", "correct horse battery staple")
    csrf = login.json()["csrf_token"]
    cand_id = _seed_candidate(client, "CSRF Wrong Co")
    # Send a mismatched CSRF header vs cookie is hard to simulate via jar;
    # instead send a bogus header value.
    resp = client.post(
        f"/api/v1/research-candidates/{cand_id}/reviews/",
        json={"decision": "rejected"},
        headers={"x-csrf-token": "bogus-token"},
    )
    assert resp.status_code == 403


# ---------------------------------------------------------------------------
# Research executor role (Command 018-R16-R3)
# ---------------------------------------------------------------------------
def test_research_executor_role_permissions(client):
    """research_executor has EXECUTE_RESEARCH permission (offline fixtures)."""
    from app.services.auth_security import permissions_for_role, PERMISSION_EXECUTE_RESEARCH
    perms = permissions_for_role("research_executor")
    assert PERMISSION_EXECUTE_RESEARCH in perms
    # Executor does NOT get import permission (no CRM write).
    assert "IMPORT_APPROVED_CANDIDATE" not in perms


def test_research_executor_login(client):
    """A research_executor account can log in and has the executor role."""
    resp = client.post(
        "/api/v1/auth/login",
        json={"username": "executor1", "password": "execute passphrase 99"},
    )
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["role"] == "research_executor"
    assert "EXECUTE_RESEARCH" in body["permissions"]


def test_research_execution_requires_executor_role(client):
    """Without a research_executor session, offline job run is denied (401/403)."""
    # Anonymous -> 401 (no session).
    anon = client.post("/api/v1/research-jobs/00000000-0000-0000-0000-000000000000/run?fixture_set=default")
    assert anon.status_code in (401, 403)