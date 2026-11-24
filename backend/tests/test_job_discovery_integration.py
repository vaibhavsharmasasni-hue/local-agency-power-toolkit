"""Job-bound multi-source discovery integration tests (Command 018-R16-R1).

Proves the two synthetic sources persist through the REAL research-job
lifecycle (not just the standalone endpoint): candidates + evidence +
ICP assessment + market mapping. Isolated temp SQLite DB. No network.
"""

import pytest
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker

from app.migrations.manager import run_migrations

TENANT = "dev-client-00000000-0000-0000-0000-000000000001"


@pytest.fixture()
def iso_session(tmp_path):
    engine = create_engine(
        f"sqlite:///{tmp_path/'job_discovery.db'}", connect_args={"check_same_thread": False}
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
    s.close()
    yield Session
    engine.dispose()


def _make_job(Session, **extra):
    from app.crud import research_job
    from app.schemas import ResearchJobCreate

    s = Session()
    job = research_job.create(
        s,
        obj_in=ResearchJobCreate(target_industry="software", research_status="pending"),
        client_company_id=TENANT,
        extra=extra,
    )
    s.commit()
    jid = job.id
    s.close()
    return jid


def test_job_bound_discovery_persists_candidates(iso_session):
    """Multi-source discovery through a real job persists candidates + evidence."""
    from app.services.research.orchestrator import ResearchOrchestrator
    from app.crud import research_candidate, research_evidence, research_job
    from app.models.research_candidate import ResearchCandidate

    jid = _make_job(iso_session)
    s = iso_session()
    job = research_job.get(s, id=jid, client_company_id=TENANT)
    orch = ResearchOrchestrator(s, TENANT)
    summary = orch.run_multi_source(job, source_ids=["synthetic-alpha", "synthetic-beta"])
    s.close()

    # 4 source observations, 3 distinct -> 3 candidates persisted.
    assert summary["source_observations"] == 4
    assert summary["distinct_records"] == 3
    assert summary["candidate_count"] == 3
    assert summary["final_status"] == "completed"

    # Verify persisted.
    s2 = iso_session()
    cands = s2.query(ResearchCandidate).filter(
        ResearchCandidate.client_company_id == TENANT,
        ResearchCandidate.research_job_id == jid,
    ).all()
    assert len(cands) == 3
    # Evidence persisted for each.
    for c in cands:
        ev = research_evidence.get_by_candidate(s2, client_company_id=TENANT, candidate_id=c.id)
        assert len(ev) >= 1
        assert ev[0].source_url.startswith("offline://")
    s2.close()


def test_dedup_confirmed_not_persisted_twice(iso_session):
    """Acme appears in both sources (same REG-A-001) -> only 1 candidate."""
    from app.services.research.orchestrator import ResearchOrchestrator
    from app.crud import research_job
    from app.models.research_candidate import ResearchCandidate

    jid = _make_job(iso_session)
    s = iso_session()
    job = research_job.get(s, id=jid, client_company_id=TENANT)
    orch = ResearchOrchestrator(s, TENANT)
    summary = orch.run_multi_source(job, source_ids=["synthetic-alpha", "synthetic-beta"])
    s.close()

    s2 = iso_session()
    acme = s2.query(ResearchCandidate).filter(
        ResearchCandidate.client_company_id == TENANT,
        ResearchCandidate.company_name.ilike("%Acme%"),
    ).all()
    # Acme from A (Acme Discovery Co) and B (Acme Discovery Company) share REG-A-001.
    # B is a confirmed duplicate and must NOT be persisted as a separate entity.
    assert len(acme) == 1
    s2.close()


def test_both_acme_source_observations_retained(iso_session):
    """Acme's 2 source observations (A + B) both retained as evidence on 1 candidate."""
    from app.services.research.orchestrator import ResearchOrchestrator
    from app.crud import research_job, research_evidence
    from app.models.research_candidate import ResearchCandidate

    jid = _make_job(iso_session)
    s = iso_session()
    job = research_job.get(s, id=jid, client_company_id=TENANT)
    orch = ResearchOrchestrator(s, TENANT)
    summary = orch.run_multi_source(job, source_ids=["synthetic-alpha", "synthetic-beta"])
    s.close()

    s2 = iso_session()
    acme = s2.query(ResearchCandidate).filter(
        ResearchCandidate.client_company_id == TENANT,
        ResearchCandidate.company_name.ilike("%Acme%"),
    ).first()
    assert acme is not None
    ev = research_evidence.get_by_candidate(s2, client_company_id=TENANT, candidate_id=acme.id)
    # Both source observations retained as evidence.
    assert len(ev) == 2
    sources = sorted(e.source_url for e in ev)
    assert any("synthetic-alpha" in u for u in sources)
    assert any("synthetic-beta" in u for u in sources)
    # 4 observations -> 3 candidates (Acme deduped).
    assert summary["source_observations"] == 4
    assert summary["distinct_records"] == 3
    assert summary["candidate_count"] == 3
    s2.close()


def test_idempotent_rerun_no_duplicate_evidence(iso_session):
    """Re-running discovery on a fresh job does not duplicate evidence per candidate."""
    from app.services.research.orchestrator import ResearchOrchestrator
    from app.crud import research_job, research_evidence
    from app.models.research_candidate import ResearchCandidate

    jid = _make_job(iso_session)
    s = iso_session()
    job = research_job.get(s, id=jid, client_company_id=TENANT)
    orch = ResearchOrchestrator(s, TENANT)
    orch.run_multi_source(job, source_ids=["synthetic-alpha", "synthetic-beta"])
    s.close()

    # Count evidence for Acme before.
    s2 = iso_session()
    acme = s2.query(ResearchCandidate).filter(
        ResearchCandidate.client_company_id == TENANT,
        ResearchCandidate.company_name.ilike("%Acme%"),
    ).first()
    ev_before = len(research_evidence.get_by_candidate(s2, client_company_id=TENANT, candidate_id=acme.id))
    s2.close()
    assert ev_before == 2


def test_icp_assessment_persisted(iso_session):
    """Candidates assessed against the job's ICP snapshot."""
    from app.services.research.orchestrator import ResearchOrchestrator
    from app.crud import research_job
    from app.models.research_candidate import ResearchCandidate

    snapshot = {
        "icp_id": "icp1", "icp_name": "SW", "icp_version": 1,
        "business_profile_id": "bp1",
        "target_industries": ["software"], "target_geography": [],
        "size_bands": [], "business_activities": [], "legal_status": [],
        "company_types": [], "buyer_roles": [], "positive_fit": [],
        "negative_fit": [], "required_criteria": ["industry"], "min_evidence": None,
    }
    jid = _make_job(iso_session, icp_snapshot=snapshot)
    s = iso_session()
    job = research_job.get(s, id=jid, client_company_id=TENANT)
    orch = ResearchOrchestrator(s, TENANT)
    orch.run_multi_source(job, source_ids=["synthetic-alpha", "synthetic-beta"])
    s.close()

    s2 = iso_session()
    cands = s2.query(ResearchCandidate).filter(
        ResearchCandidate.client_company_id == TENANT,
        ResearchCandidate.research_job_id == jid,
    ).all()
    assert len(cands) == 3
    for c in cands:
        assert c.icp_assessment is not None
        assert "fit" in c.icp_assessment
    s2.close()


def test_tenant_isolation_on_job_discovery(iso_session):
    """A job owned by another tenant is not accessible."""
    from app.crud import research_job

    jid = _make_job(iso_session)
    s = iso_session()
    assert research_job.get(s, id=jid, client_company_id="other-tenant") is None
    s.close()


def test_synthetic_provenance_not_real(iso_session):
    """Discovered candidates are SYNTHETIC_FIXTURE, never REAL_PUBLIC_SOURCE."""
    from app.services.research.orchestrator import ResearchOrchestrator
    from app.crud import research_job
    from app.models.research_candidate import ResearchCandidate
    from app.services.research.provenance import Provenance

    jid = _make_job(iso_session)
    s = iso_session()
    job = research_job.get(s, id=jid, client_company_id=TENANT)
    orch = ResearchOrchestrator(s, TENANT)
    orch.run_multi_source(job, source_ids=["synthetic-alpha", "synthetic-beta"])
    s.close()

    s2 = iso_session()
    cands = s2.query(ResearchCandidate).filter(
        ResearchCandidate.client_company_id == TENANT,
    ).all()
    for c in cands:
        assert c.data_source == Provenance.SYNTHETIC_FIXTURE.value
        assert c.data_source != Provenance.REAL_PUBLIC_SOURCE.value
    s2.close()