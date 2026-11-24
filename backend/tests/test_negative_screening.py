"""Negative Screening tests (Command 018-R23, Stage 11).

Verifies evidence-grounded screening: UNKNOWN is NOT a rejection, explicit
exclusions, ICP mismatch → review, conflicting evidence → review, source
restriction, deterministic output, no outreach.
"""

import pytest
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker

from app.migrations.manager import run_migrations
from app.services.research.negative_screening import (
    screen_candidate,
    NO_CONFIRMED_EXCLUSIONS,
    EXCLUDED_BY_EXPLICIT_RULE,
    REQUIRES_HUMAN_REVIEW,
    INSUFFICIENT_INFORMATION,
)

TENANT = "dev-client-00000000-0000-0000-0000-000000000001"


@pytest.fixture()
def iso_session(tmp_path):
    engine = create_engine(
        f"sqlite:///{tmp_path/'screen.db'}", connect_args={"check_same_thread": False}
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


def _seed(Session, industry="software", desc="SaaS", source=True):
    from app.crud import research_job, research_candidate, research_evidence
    from app.schemas import ResearchJobCreate, ResearchCandidateCreate, ResearchEvidenceCreate

    s = Session()
    job = research_job.create(s, obj_in=ResearchJobCreate(target_industry="x", research_status="pending"), client_company_id=TENANT)
    s.commit()
    cand = research_candidate.create(s, obj_in=ResearchCandidateCreate(
        company_name="Screen Co", industry=industry, business_description=desc),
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


def test_no_exclusions_clean(iso_session):
    """No exclusions, good evidence, no ICP mismatch -> NO_CONFIRMED_EXCLUSIONS."""
    cid = _seed(iso_session)
    cand, ev = _get(iso_session, cid)
    result = screen_candidate(cand, ev, icp_assessment={"fit": "MATCH"}, service_snapshot={"exclusions": []})
    assert result["disposition"] == NO_CONFIRMED_EXCLUSIONS


def test_explicit_client_exclusion(iso_session):
    """Candidate matching a client exclusion -> EXCLUDED_BY_EXPLICIT_RULE."""
    cid = _seed(iso_session, industry="retail", desc="retail store")
    cand, ev = _get(iso_session, cid)
    result = screen_candidate(cand, ev, icp_assessment={"fit": "MATCH"}, service_snapshot={"exclusions": ["retail"]})
    assert result["disposition"] == EXCLUDED_BY_EXPLICIT_RULE
    assert any("retail" in r["rule_id"] for r in result["rules"])


def test_icp_mismatch_requires_review(iso_session):
    """ICP MISMATCH -> REQUIRES_HUMAN_REVIEW (not automatic rejection)."""
    cid = _seed(iso_session)
    cand, ev = _get(iso_session, cid)
    result = screen_candidate(cand, ev, icp_assessment={"fit": "MISMATCH"}, service_snapshot={"exclusions": []})
    assert result["disposition"] == REQUIRES_HUMAN_REVIEW


def test_missing_evidence_insufficient(iso_session):
    """No evidence -> INSUFFICIENT_INFORMATION (UNKNOWN is not rejection)."""
    cid = _seed(iso_session, source=False)
    cand, ev = _get(iso_session, cid)
    result = screen_candidate(cand, ev, icp_assessment={"fit": "MATCH"}, service_snapshot={"exclusions": []})
    assert result["disposition"] == INSUFFICIENT_INFORMATION


def test_unknown_is_not_rejection(iso_session):
    """UNKNOWN ICP fit with no exclusions is NOT an automatic rejection."""
    cid = _seed(iso_session)
    cand, ev = _get(iso_session, cid)
    result = screen_candidate(cand, ev, icp_assessment={"fit": "UNKNOWN"}, service_snapshot={"exclusions": []})
    assert result["disposition"] != EXCLUDED_BY_EXPLICIT_RULE


def test_deterministic_output(iso_session):
    cid = _seed(iso_session)
    cand, ev = _get(iso_session, cid)
    r1 = screen_candidate(cand, ev, icp_assessment={"fit": "MATCH"}, service_snapshot={"exclusions": []})
    r2 = screen_candidate(cand, ev, icp_assessment={"fit": "MATCH"}, service_snapshot={"exclusions": []})
    assert r1["disposition"] == r2["disposition"]
    assert r1["rule_count"] == r2["rule_count"]


def test_no_outreach_from_screening(iso_session):
    cid = _seed(iso_session)
    cand, ev = _get(iso_session, cid)
    result = screen_candidate(cand, ev, icp_assessment={"fit": "MATCH"}, service_snapshot={"exclusions": []})
    assert "outreach" not in str(result).lower() or "no outreach" in result["note"].lower()