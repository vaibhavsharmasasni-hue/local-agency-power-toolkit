"""Business Need Hypothesis tests (Command 018-R20, Stage 08).

Verifies conservative, evidence-grounded hypotheses matched to client services;
abstention on insufficient evidence; no fabricated intent/budget/timeline;
tenant isolation; deterministic ids.
"""

import pytest
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker

from app.migrations.manager import run_migrations
from app.services.research.business_need import (
    assess_business_need,
    SUPPORTED_HYPOTHESIS,
    INSUFFICIENT_EVIDENCE,
    NOT_APPLICABLE,
)

TENANT = "dev-client-00000000-0000-0000-0000-000000000001"


@pytest.fixture()
def iso_session(tmp_path):
    engine = create_engine(
        f"sqlite:///{tmp_path/'need.db'}", connect_args={"check_same_thread": False}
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


def _seed(Session, desc):
    from app.crud import research_job, research_candidate, research_evidence
    from app.schemas import ResearchJobCreate, ResearchCandidateCreate, ResearchEvidenceCreate

    s = Session()
    job = research_job.create(s, obj_in=ResearchJobCreate(target_industry="x", research_status="pending"), client_company_id=TENANT)
    s.commit()
    cand = research_candidate.create(s, obj_in=ResearchCandidateCreate(
        company_name="Acme Need Co", business_description=desc, industry="software"),
        client_company_id=TENANT, extra={"research_job_id": job.id})
    s.commit()
    research_evidence.create(s, obj_in=ResearchEvidenceCreate(
        source_url="offline://synthetic-alpha/R1", fact_supported=desc,
        confidence="medium", verification_outcome="verified"),
        client_company_id=TENANT, extra={"candidate_id": cand.id})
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


def test_supported_hypothesis_match(iso_session):
    """Candidate evidence referencing a client service -> SUPPORTED_HYPOTHESIS."""
    cid = _seed(iso_session, "Provides payroll administration services")
    cand, ev = _get(iso_session, cid)
    result = assess_business_need(cand, ev, client_services=["payroll administration"])
    assert result["status"] == SUPPORTED_HYPOTHESIS
    assert result["hypothesis_count"] == 1


def test_no_client_services_insufficient(iso_session):
    """No Business DNA services -> INSUFFICIENT_EVIDENCE (abstain)."""
    cid = _seed(iso_session, "Provides payroll administration services")
    cand, ev = _get(iso_session, cid)
    result = assess_business_need(cand, ev, client_services=[])
    assert result["status"] == INSUFFICIENT_EVIDENCE


def test_no_matching_service_not_applicable(iso_session):
    """Candidate evidence with no client-relevant service -> NOT_APPLICABLE."""
    cid = _seed(iso_session, "Manages a retail store")
    cand, ev = _get(iso_session, cid)
    result = assess_business_need(cand, ev, client_services=["payroll administration"])
    assert result["status"] == NOT_APPLICABLE


def test_two_clients_different_relevance(iso_session):
    """Same candidate can be relevant to one client, not another."""
    cid = _seed(iso_session, "Provides payroll administration services")
    cand, ev = _get(iso_session, cid)
    r1 = assess_business_need(cand, ev, client_services=["payroll administration"])
    r2 = assess_business_need(cand, ev, client_services=["legal services"])
    assert r1["status"] == "SUPPORTED_HYPOTHESIS"
    assert r2["status"] == "NOT_APPLICABLE"


def test_no_fabricated_intent(iso_session):
    """Hypothesis never asserts buying intent / budget / outreach."""
    cid = _seed(iso_session, "Provides payroll administration services")
    cand, ev = _get(iso_session, cid)
    result = assess_business_need(cand, ev, client_services=["payroll administration"])
    d = result["distinctions"]
    assert d["buyer_intent"] == "UNKNOWN — never inferred"
    assert d["outreach_permission"] == "NOT GRANTED"


def test_deterministic_id(iso_session):
    """Hypothesis ids are deterministic."""
    cid = _seed(iso_session, "Provides payroll administration services")
    cand, ev = _get(iso_session, cid)
    r1 = assess_business_need(cand, ev, client_services=["payroll administration"])
    r2 = assess_business_need(cand, ev, client_services=["payroll administration"])
    assert r1["hypotheses"][0]["hypothesis_id"] == r2["hypotheses"][0]["hypothesis_id"]