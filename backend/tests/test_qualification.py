"""Multi-Dimensional Qualification tests (Command 018-R22, Stage 10).

Verifies separate explainable dimensions, no false composite certainty,
dispositions, and no fabricated intent/outreach.
"""

import pytest
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker

from app.migrations.manager import run_migrations
from app.services.research.qualification import (
    qualify_candidate,
    READY_FOR_REVIEW,
    KNOWN_ICP_MISMATCH,
    INSUFFICIENT_INFORMATION,
    FURTHER_VERIFICATION_REQUIRED,
)

TENANT = "dev-client-00000000-0000-0000-0000-000000000001"


@pytest.fixture()
def iso_session(tmp_path):
    engine = create_engine(
        f"sqlite:///{tmp_path/'qual.db'}", connect_args={"check_same_thread": False}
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


def _seed(Session, desc="SaaS", source=True):
    from app.crud import research_job, research_candidate, research_evidence
    from app.schemas import ResearchJobCreate, ResearchCandidateCreate, ResearchEvidenceCreate

    s = Session()
    job = research_job.create(s, obj_in=ResearchJobCreate(target_industry="x", research_status="pending"), client_company_id=TENANT)
    s.commit()
    cand = research_candidate.create(s, obj_in=ResearchCandidateCreate(
        company_name="Qual Co", industry="software", region="US", business_description=desc),
        client_company_id=TENANT, extra={"research_job_id": job.id})
    s.commit()
    if source:
        research_evidence.create(s, obj_in=ResearchEvidenceCreate(
            source_url="https://evidence.example.com/r1", fact_supported=desc,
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


def test_match_ready_for_review(iso_session):
    cid = _seed(iso_session)
    cand, ev = _get(iso_session, cid)
    result = qualify_candidate(cand, ev, icp_assessment={"fit": "MATCH"})
    assert result["dimensions"]["icp_fit"]["status"] == "MATCH"
    assert result["outreach_eligibility"] == "NOT GRANTED"


def test_icp_mismatch(iso_session):
    cid = _seed(iso_session)
    cand, ev = _get(iso_session, cid)
    result = qualify_candidate(cand, ev, icp_assessment={"fit": "MISMATCH"})
    assert result["disposition"] == KNOWN_ICP_MISMATCH


def test_unknown_industry_insufficient(iso_session):
    cid = _seed(iso_session, source=False)
    cand, ev = _get(iso_session, cid)
    result = qualify_candidate(cand, ev, icp_assessment={"fit": "UNKNOWN"})
    assert result["disposition"] in (INSUFFICIENT_INFORMATION, FURTHER_VERIFICATION_REQUIRED)


def test_separate_dimensions(iso_session):
    """Each dimension is separate; no single composite certainty."""
    cid = _seed(iso_session)
    cand, ev = _get(iso_session, cid)
    result = qualify_candidate(cand, ev, icp_assessment={"fit": "MATCH"})
    dims = result["dimensions"]
    assert "icp_fit" in dims
    assert "evidence_quality" in dims
    assert "source_freshness" in dims
    assert "business_need" in dims
    assert "buyer_role_readiness" in dims
    assert "preliminary_risk" in dims


def test_no_outreach_from_qualification(iso_session):
    cid = _seed(iso_session)
    cand, ev = _get(iso_session, cid)
    result = qualify_candidate(cand, ev, icp_assessment={"fit": "MATCH"})
    assert result["outreach_eligibility"] == "NOT GRANTED"
    assert "NOT verified buying intent" in result["note"]


def test_conflicting_evidence(iso_session):
    """Conflicted evidence → risk factor, not silently resolved."""
    cid = _seed(iso_session)
    cand, ev = _get(iso_session, cid)
    # Mark one evidence conflicted.
    from app.crud import research_evidence
    s = iso_session()
    evs = research_evidence.get_by_candidate(s, client_company_id=TENANT, candidate_id=cid)
    if evs:
        evs[0].verification_outcome = "conflicted"
        s.add(evs[0]); s.commit()
    s.close()
    cand, ev = _get(iso_session, cid)
    result = qualify_candidate(cand, ev, icp_assessment={"fit": "MATCH"})
    assert result["dimensions"]["evidence_quality"]["status"] == "CONFLICTED"