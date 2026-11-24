"""Stable evidence ID propagation + same-URL collision test (Command 018-R26, Task 01)."""

import pytest
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker

from app.migrations.manager import run_migrations

TENANT = "dev-client-00000000-0000-0000-0000-000000000001"


@pytest.fixture()
def iso_session(tmp_path):
    engine = create_engine(
        f"sqlite:///{tmp_path/'evid.db'}", connect_args={"check_same_thread": False}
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


def test_same_url_evidence_remains_distinct(iso_session):
    """Two evidence records sharing a URL keep distinct IDs and are both retrievable."""
    from app.crud import research_job, research_candidate, research_evidence
    from app.schemas import ResearchJobCreate, ResearchCandidateCreate, ResearchEvidenceCreate
    from app.services.research.evidence_refs import evidence_refs

    s = iso_session()
    job = research_job.create(s, obj_in=ResearchJobCreate(target_industry="x", research_status="pending"), client_company_id=TENANT)
    s.commit()
    cand = research_candidate.create(s, obj_in=ResearchCandidateCreate(company_name="Ev Co"), client_company_id=TENANT, extra={"research_job_id": job.id})
    s.commit()
    # Two distinct evidence records with the SAME source URL.
    ev1 = research_evidence.create(s, obj_in=ResearchEvidenceCreate(
        source_url="https://same.example.com/page", fact_supported="Fact one",
        confidence="medium", verification_outcome="verified"), client_company_id=TENANT, extra={"candidate_id": cand.id})
    s.commit()
    ev2 = research_evidence.create(s, obj_in=ResearchEvidenceCreate(
        source_url="https://same.example.com/page", fact_supported="Fact two",
        confidence="medium", verification_outcome="verified"), client_company_id=TENANT, extra={"candidate_id": cand.id})
    s.commit()

    # Distinct IDs.
    assert str(ev1.id) != str(ev2.id)

    evs = research_evidence.get_by_candidate(s, client_company_id=TENANT, candidate_id=cand.id)
    assert len(evs) == 2

    # evidence_refs preserves both distinct IDs.
    refs = evidence_refs(evs)
    ids = {r["evidence_id"] for r in refs}
    assert str(ev1.id) in ids
    assert str(ev2.id) in ids
    assert len(ids) == 2
    # Both share the same source_url but remain distinct.
    assert all(r["source_url"] == "https://same.example.com/page" for r in refs)
    s.close()


def test_evidence_refs_carry_lineage(iso_session):
    """evidence_refs include evidence_id, candidate_id, source_url, fact, timestamp."""
    from app.crud import research_job, research_candidate, research_evidence
    from app.schemas import ResearchJobCreate, ResearchCandidateCreate, ResearchEvidenceCreate
    from app.services.research.evidence_refs import evidence_refs

    s = iso_session()
    job = research_job.create(s, obj_in=ResearchJobCreate(target_industry="x", research_status="pending"), client_company_id=TENANT)
    s.commit()
    cand = research_candidate.create(s, obj_in=ResearchCandidateCreate(company_name="Lineage Co"), client_company_id=TENANT, extra={"research_job_id": job.id})
    s.commit()
    research_evidence.create(s, obj_in=ResearchEvidenceCreate(
        source_url="https://lineage.example.com/a", fact_supported="Lineage fact",
        confidence="high", verification_outcome="verified"), client_company_id=TENANT, extra={"candidate_id": cand.id})
    s.commit()

    evs = research_evidence.get_by_candidate(s, client_company_id=TENANT, candidate_id=cand.id)
    refs = evidence_refs(evs)
    r = refs[0]
    assert r["evidence_id"]
    assert r["source_url"] == "https://lineage.example.com/a"
    assert r["fact_supported"] == "Lineage fact"
    assert "observation_timestamp" in r
    s.close()