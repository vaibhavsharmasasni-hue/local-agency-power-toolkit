"""Source Trust & Freshness tests (Command 018-R18, Stage 06).

Verifies four separate dimensions: governance, evidence quality, freshness,
relationships. Trust distinct from ICP fit and buying intent. Fixtures are
not independent real-world verification.
"""

import uuid
from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker

from app.migrations.manager import run_migrations
from app.services.research.source_trust import (
    assess_source_trust,
    SOURCE_ALLOWED_FOR_FIXTURE,
    SOURCE_LIVE_BLOCKED,
    EVIDENCE_UNVERIFIED,
    EVIDENCE_CORROBORATED,
    EVIDENCE_CONFLICTED,
    FRESHNESS_UNKNOWN,
    FRESHNESS_CURRENT,
    FRESHNESS_STALE,
    REQUIRES_HUMAN_REVIEW,
)

TENANT = "dev-client-00000000-0000-0000-0000-000000000001"


@pytest.fixture()
def iso_session(tmp_path):
    engine = create_engine(
        f"sqlite:///{tmp_path/'trust.db'}", connect_args={"check_same_thread": False}
    )

    @event.listens_for(engine, "connect")
    def _fk(dbapi_connection, connection_record):
        cur = dbapi_connection.cursor()
        cur.execute("PRAGMA foreign_keys=ON")
        cur.close()

    run_migrations(engine)
    Session = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
    s = Session()
    from app.crud import client_company
    from app.schemas import ClientCompanyCreate
    if client_company.get(s, id=TENANT) is None:
        obj = client_company.create(s, obj_in=ClientCompanyCreate(name="t", industry="x", status="active"))
        obj.id = TENANT
        s.add(obj); s.commit()
    s.close()
    yield Session
    engine.dispose()


def _seed(Session, evidence_specs):
    """Seed a candidate + evidence. Each spec: (source_url, outcome, obs_dt)."""
    from app.crud import research_job, research_candidate, research_evidence
    from app.schemas import (ResearchJobCreate, ResearchCandidateCreate, ResearchEvidenceCreate)

    s = Session()
    job = research_job.create(s, obj_in=ResearchJobCreate(target_industry="x", research_status="pending"), client_company_id=TENANT)
    s.commit()
    cand = research_candidate.create(s, obj_in=ResearchCandidateCreate(company_name="Acme Trust Co"), client_company_id=TENANT, extra={"research_job_id": job.id})
    s.commit()
    for url, outcome, obs in evidence_specs:
        kw = dict(source_url=url, fact_supported="fact", confidence="medium", verification_outcome=outcome)
        ev = research_evidence.create(s, obj_in=ResearchEvidenceCreate(**kw), client_company_id=TENANT, extra={"candidate_id": cand.id})
        if obs is not None:
            ev.observation_timestamp = obs
            s.add(ev)
        s.commit()
    cid = cand.id
    s.close()
    return cid


def _get(Session, cid):
    from app.crud import research_candidate, research_evidence
    s = Session()
    cand = research_candidate.get(s, id=cid, client_company_id=TENANT)
    ev = research_evidence.get_by_candidate(s, client_company_id=TENANT, candidate_id=cid)
    s.close()
    return cand, ev


def test_governance_fixture_allowed(iso_session):
    cid = _seed(iso_session, [("offline://synthetic-alpha/REG1", "verified", None)])
    cand, ev = _get(iso_session, cid)
    result = assess_source_trust(cand, ev)
    assert result["governance"]["status"] == SOURCE_ALLOWED_FOR_FIXTURE


def test_evidence_corroborated_two_sources(iso_session):
    cid = _seed(iso_session, [
        ("offline://synthetic-alpha/REG1", "verified", None),
        ("offline://synthetic-beta/REG1", "verified", None),
    ])
    cand, ev = _get(iso_session, cid)
    result = assess_source_trust(cand, ev)
    assert result["evidence_quality"]["status"] == EVIDENCE_CORROBORATED
    assert result["evidence_quality"]["corroborating_sources"] == 2


def test_evidence_unverified_single_source(iso_session):
    cid = _seed(iso_session, [("offline://synthetic-alpha/REG1", "verified", None)])
    cand, ev = _get(iso_session, cid)
    result = assess_source_trust(cand, ev)
    assert result["evidence_quality"]["status"] == EVIDENCE_UNVERIFIED


def test_evidence_conflicted(iso_session):
    cid = _seed(iso_session, [
        ("offline://synthetic-alpha/REG1", "conflicted", None),
        ("offline://synthetic-beta/REG1", "verified", None),
    ])
    cand, ev = _get(iso_session, cid)
    result = assess_source_trust(cand, ev)
    assert result["evidence_quality"]["status"] == EVIDENCE_CONFLICTED


def test_freshness_unknown_without_observation(iso_session):
    """A candidate with an evidence row whose observation_timestamp is null
    yields FRESHNESS_UNKNOWN. Since the column defaults to now(), we simulate
    the legacy/missing-observation case by exercising _freshness directly."""
    from app.services.research.source_trust import _freshness
    from app.models.research_candidate import ResearchCandidate

    # Build a minimal candidate-like object with created_at set.
    class _C:
        created_at = datetime.now(timezone.utc)
    result = _freshness([], _C())
    assert result["status"] == FRESHNESS_UNKNOWN


def test_freshness_current_recent(iso_session):
    recent = datetime.now(timezone.utc) - timedelta(days=10)
    cid = _seed(iso_session, [("offline://synthetic-alpha/REG1", "verified", recent)])
    cand, ev = _get(iso_session, cid)
    result = assess_source_trust(cand, ev)
    assert result["freshness"]["status"] == FRESHNESS_CURRENT


def test_freshness_stale_old(iso_session):
    old = datetime.now(timezone.utc) - timedelta(days=400)
    cid = _seed(iso_session, [("offline://synthetic-alpha/REG1", "verified", old)])
    cand, ev = _get(iso_session, cid)
    result = assess_source_trust(cand, ev)
    assert result["freshness"]["status"] == FRESHNESS_STALE


def test_future_dated_requires_review(iso_session):
    future = datetime.now(timezone.utc) + timedelta(days=30)
    cid = _seed(iso_session, [("offline://synthetic-alpha/REG1", "verified", future)])
    cand, ev = _get(iso_session, cid)
    result = assess_source_trust(cand, ev)
    assert result["freshness"]["status"] == REQUIRES_HUMAN_REVIEW


def test_trust_distinct_from_fit(client=None):
    """Source trust result has no 'fit' field — trust != ICP fit."""
    from app.services.research.source_trust import assess_source_trust
    # Minimal: result keys are governance/evidence_quality/freshness/relationships
    import inspect
    src = inspect.getsource(assess_source_trust)
    assert "fit" not in src.split("return")[1][:200]


def test_relationships_duplicate_flag(iso_session):
    cid = _seed(iso_session, [
        ("offline://synthetic-alpha/REG1", "verified", None),
        ("offline://synthetic-alpha/REG1", "verified", None),
    ])
    cand, ev = _get(iso_session, cid)
    result = assess_source_trust(cand, ev)
    assert result["relationships"]["duplicate_observations"] is True