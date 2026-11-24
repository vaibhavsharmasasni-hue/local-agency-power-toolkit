"""Buyer Role Mapping tests (Command 018-R21, Stage 09).

Verifies conservative, evidence-grounded ROLE mapping: payroll/staffing/IT
role hypotheses, different client contexts, abstention, no fabricated
people/contacts/authority, tenant isolation, deterministic ids.
"""

import pytest
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker

from app.migrations.manager import run_migrations
from app.services.research.buyer_role_mapping import (
    assess_buyer_roles,
    ROLE_TO_INVESTIGATE,
    ROLE_NOT_ESTABLISHED,
    INSUFFICIENT_INFORMATION,
)

TENANT = "dev-client-00000000-0000-0000-0000-000000000001"


@pytest.fixture()
def iso_session(tmp_path):
    engine = create_engine(
        f"sqlite:///{tmp_path/'roles.db'}", connect_args={"check_same_thread": False}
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
        company_name="Acme Role Co", business_description=desc, industry="software"),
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


def test_payroll_roles(iso_session):
    """Payroll service -> HR/finance role hypotheses."""
    cid = _seed(iso_session, "Provides payroll administration services")
    cand, ev = _get(iso_session, cid)
    result = assess_buyer_roles(cand, ev, client_services=["payroll administration"])
    roles = " ".join(r["suggested_role"] for r in result["roles"])
    assert "HR" in roles or "Finance" in roles
    assert result["status"] == ROLE_TO_INVESTIGATE


def test_staffing_roles(iso_session):
    cid = _seed(iso_session, "Provides staffing and recruitment")
    cand, ev = _get(iso_session, cid)
    result = assess_buyer_roles(cand, ev, client_services=["staffing"])
    roles = " ".join(r["suggested_role"] for r in result["roles"])
    assert "Talent" in roles or "HR" in roles


def test_no_client_services_insufficient(iso_session):
    cid = _seed(iso_session, "Provides payroll administration services")
    cand, ev = _get(iso_session, cid)
    result = assess_buyer_roles(cand, ev, client_services=[])
    assert result["status"] == INSUFFICIENT_INFORMATION


def test_no_match_not_established(iso_session):
    cid = _seed(iso_session, "Manages a retail store")
    cand, ev = _get(iso_session, cid)
    result = assess_buyer_roles(cand, ev, client_services=["payroll administration"])
    assert result["status"] == ROLE_NOT_ESTABLISHED


def test_two_clients_different_roles(iso_session):
    """Same candidate can map to different roles per client service."""
    cid = _seed(iso_session, "Provides payroll administration and IT systems")
    cand, ev = _get(iso_session, cid)
    r1 = assess_buyer_roles(cand, ev, client_services=["payroll administration"])
    r2 = assess_buyer_roles(cand, ev, client_services=["IT services"])
    assert r1["roles"] != r2["roles"] or r1["matched_services"] != r2["matched_services"]


def test_no_fabricated_person_or_contact(iso_session):
    """Role mapping never invents person names, emails, or outreach."""
    cid = _seed(iso_session, "Provides payroll administration services")
    cand, ev = _get(iso_session, cid)
    result = assess_buyer_roles(cand, ev, client_services=["payroll administration"])
    d = result["distinctions"]
    assert "NOT performed" in d["person_identification"]
    assert d["outreach_permission"] == "NOT GRANTED"
    for r in result["roles"]:
        assert "email" not in str(r).lower() or "@" not in str(r)
        assert r["verification_status"] == ROLE_TO_INVESTIGATE


def test_deterministic_role_id(iso_session):
    cid = _seed(iso_session, "Provides payroll administration services")
    cand, ev = _get(iso_session, cid)
    r1 = assess_buyer_roles(cand, ev, client_services=["payroll administration"])
    r2 = assess_buyer_roles(cand, ev, client_services=["payroll administration"])
    assert [x["role_id"] for x in r1["roles"]] == [x["role_id"] for x in r2["roles"]]


def test_tenant_isolation(iso_session):
    from app.crud import research_candidate
    cid = _seed(iso_session, "Provides payroll administration services")
    s = iso_session()
    assert research_candidate.get(s, id=cid, client_company_id="other-tenant") is None
    s.close()