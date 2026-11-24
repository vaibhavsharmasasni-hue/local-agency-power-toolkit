"""Market Opportunity Mapping tests (Command 018-R15, Stage 03).

Verifies evidence-grounded segment intelligence from persisted candidates:
unique counts, dedup adjustment, fit distribution, exclusion clearance,
evidence coverage, small-sample warnings, tenant isolation. No network.
"""

import pytest
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker

from app.migrations.manager import run_migrations
from app.services.research.market_mapping import compute_segments, compare_segments

TENANT = "dev-client-00000000-0000-0000-0000-000000000001"


@pytest.fixture()
def iso_session(tmp_path):
    engine = create_engine(
        f"sqlite:///{tmp_path/'market.db'}", connect_args={"check_same_thread": False}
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
        s.add(obj)
        s.commit()
    yield Session
    engine.dispose()


def _shared_job(Session) -> str:
    """Create (or reuse) a single research job so candidates share a cohort."""
    from app.crud import research_job
    from app.schemas import ResearchJobCreate

    s = Session()
    job = research_job.create(s, obj_in=ResearchJobCreate(target_industry="x", research_status="pending"), client_company_id=TENANT)
    s.commit()
    jid = job.id
    s.close()
    return jid


def _mk_candidate(Session, name, industry, region, *, fit=None, exclusion=None, duplicate=False, source=True, job_id=None):
    from app.crud import research_candidate, research_job
    from app.schemas import ResearchCandidateCreate, ResearchJobCreate

    s = Session()
    if job_id is None:
        job = research_job.create(s, obj_in=ResearchJobCreate(target_industry="x", research_status="pending"), client_company_id=TENANT)
        s.commit()
        job_id = job.id
    c = research_candidate.create(s, obj_in=ResearchCandidateCreate(
        company_name=name, industry=industry, region=region,
        data_source="SYNTHETIC_FIXTURE",
        source_url="https://x.example.com/" if source else None,
    ), client_company_id=TENANT, extra={"research_job_id": job_id})
    c.is_duplicate = duplicate
    if fit or exclusion:
        a = {}
        if fit: a["fit"] = fit
        if exclusion: a["exclusion"] = exclusion
        a.setdefault("decision", "NEEDS_RESEARCH")
        c.icp_assessment = a
    s.add(c); s.commit(); s.close()


def test_empty_state(iso_session):
    s = iso_session()
    try:
        segs = compute_segments(s, client_company_id=TENANT)
        assert segs == []
    finally:
        s.close()


def test_unique_counts_and_fit_distribution(iso_session):
    jid = _shared_job(iso_session)
    _mk_candidate(iso_session, "A", "software", "delhi", fit="MATCH", exclusion="CLEAR", job_id=jid)
    _mk_candidate(iso_session, "B", "software", "delhi", fit="MISMATCH", exclusion="BLOCKED", job_id=jid)
    _mk_candidate(iso_session, "C", "software", "delhi", fit="UNKNOWN", exclusion="UNVERIFIED", job_id=jid)

    s = iso_session()
    try:
        segs = compute_segments(s, client_company_id=TENANT)
        assert len(segs) == 1
        seg = segs[0]
        assert seg["unique_companies"] == 3
        assert seg["fit"]["MATCH"] == 1
        assert seg["fit"]["MISMATCH"] == 1
        assert seg["fit"]["UNKNOWN"] == 1
        assert seg["exclusion"]["BLOCKED"] == 1
    finally:
        s.close()


def test_duplicate_excluded_from_unique(iso_session):
    jid = _shared_job(iso_session)
    _mk_candidate(iso_session, "A", "software", "delhi", fit="MATCH", job_id=jid)
    _mk_candidate(iso_session, "A-dup", "software", "delhi", fit="MATCH", duplicate=True, job_id=jid)

    s = iso_session()
    try:
        segs = compute_segments(s, client_company_id=TENANT)
        assert segs[0]["unique_companies"] == 1
        assert segs[0]["duplicates_excluded"] == 1
    finally:
        s.close()


def test_small_sample_insufficient(iso_session):
    _mk_candidate(iso_session, "A", "software", "delhi", fit="MATCH")
    s = iso_session()
    try:
        segs = compute_segments(s, client_company_id=TENANT)
        assert segs[0]["status"] == "INSUFFICIENT_EVIDENCE"
    finally:
        s.close()


def test_tenant_isolation(iso_session):
    _mk_candidate(iso_session, "A", "software", "delhi", fit="MATCH")
    s = iso_session()
    try:
        segs = compute_segments(s, client_company_id="other-tenant")
        assert segs == []
    finally:
        s.close()


def test_industry_filter(iso_session):
    _mk_candidate(iso_session, "A", "software", "delhi", fit="MATCH")
    _mk_candidate(iso_session, "B", "retail", "delhi", fit="MATCH")
    s = iso_session()
    try:
        segs = compute_segments(s, client_company_id=TENANT, industry="software")
        assert all(sg["industry"] == "software" for sg in segs)
    finally:
        s.close()


def test_comparison_hypotheses_cautious(iso_session):
    jid = _shared_job(iso_session)
    for i in range(3):
        _mk_candidate(iso_session, f"S{i}", "software", "delhi", fit="MATCH", job_id=jid)
    s = iso_session()
    try:
        segs = compute_segments(s, client_company_id=TENANT)
        comp = compare_segments(segs)
        assert comp["evidence_tier"] == "OBSERVED_RESEARCH_SAMPLE"
        assert "market-size estimate" in comp["disclaimer"].lower()
    finally:
        s.close()


def test_same_job_segments_comparable(iso_session):
    """Same job, different industry/geography -> comparable within job."""
    jid = _shared_job(iso_session)
    for i in range(3):
        _mk_candidate(iso_session, f"S{i}", "software", "delhi", fit="MATCH", job_id=jid)
    for i in range(3):
        _mk_candidate(iso_session, f"M{i}", "manufacturing", "mumbai", fit="MATCH", job_id=jid)
    s = iso_session()
    try:
        segs = compute_segments(s, client_company_id=TENANT)
        comp = compare_segments(segs)
        # All in same job -> no incomparable_jobs flag.
        assert comp.get("incomparable_jobs") == []
        assert len(comp["comparable_segments"]) == 2
    finally:
        s.close()


def test_cross_job_segments_incomparable(iso_session):
    """Different jobs (different ICP snapshots) -> marked INCOMPARABLE, not ranked together."""
    jid1 = _shared_job(iso_session)
    jid2 = _shared_job(iso_session)
    for i in range(3):
        _mk_candidate(iso_session, f"A{i}", "software", "delhi", fit="MATCH", job_id=jid1)
    for i in range(3):
        _mk_candidate(iso_session, f"B{i}", "retail", "mumbai", fit="MATCH", job_id=jid2)
    s = iso_session()
    try:
        segs = compute_segments(s, client_company_id=TENANT)
        comp = compare_segments(segs)
        # Two distinct jobs -> incomparable_jobs populated.
        assert len(comp.get("incomparable_jobs", [])) == 2
        # No single cross-job ranking hypothesis (each job compared separately).
        assert any("NOT directly comparable" in h for h in comp["hypotheses"])
    finally:
        s.close()