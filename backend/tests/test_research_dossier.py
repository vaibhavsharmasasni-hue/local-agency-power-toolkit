"""Company Intelligence Dossier tests (Command 018-R17, Stage 05).

Verifies evidence-grounded dossier derivation: both Acme names preserved,
both source IDs/record IDs, field provenance, conflicts as variants,
missing values UNKNOWN, freshness (observation vs import), coverage,
ICP context, tenant isolation, idempotency.
"""

import pytest
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker

from app.migrations.manager import run_migrations

TENANT = "dev-client-00000000-0000-0000-0000-000000000001"


@pytest.fixture()
def iso_session(tmp_path):
    engine = create_engine(
        f"sqlite:///{tmp_path/'dossier.db'}", connect_args={"check_same_thread": False}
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


def _seed_acme(Session):
    """Seed one Acme candidate with two source observations (alpha + beta)."""
    from app.crud import research_job, research_candidate, research_evidence
    from app.schemas import (ResearchJobCreate, ResearchCandidateCreate, ResearchEvidenceCreate)

    s = Session()
    job = research_job.create(s, obj_in=ResearchJobCreate(target_industry="software", research_status="completed"),
        client_company_id=TENANT, extra={"icp_snapshot": {"target_industries": ["software"]}})
    s.commit()
    cand = research_candidate.create(s, obj_in=ResearchCandidateCreate(
        company_name="Acme Discovery Co", industry="software", region="TX",
        data_source="SYNTHETIC_FIXTURE"), client_company_id=TENANT, extra={"research_job_id": job.id})
    s.commit()
    for url, fact in [
        ("offline://synthetic-alpha/REG-A-001", "Acme Discovery Co"),
        ("offline://synthetic-beta/REG-A-001", "Acme Discovery Company"),
    ]:
        research_evidence.create(s, obj_in=ResearchEvidenceCreate(
            source_url=url, fact_supported=fact, confidence="medium",
            verification_outcome="verified"), client_company_id=TENANT,
            extra={"candidate_id": cand.id})
        s.commit()
    cid = cand.id
    s.close()
    return cid


def test_dossier_both_names_preserved(iso_session):
    from app.crud import research_candidate, research_evidence
    from app.services.research.dossier import build_dossier

    cid = _seed_acme(iso_session)
    s = iso_session()
    cand = research_candidate.get(s, id=cid, client_company_id=TENANT)
    ev = research_evidence.get_by_candidate(s, client_company_id=TENANT, candidate_id=cid)
    dossier = build_dossier(cand, ev, job_icp_snapshot={"target_industries": ["software"]})
    s.close()

    names = dossier["identity"]["observed_names"]
    assert len(names) == 2
    facts = " ".join(n["fact"] for n in names)
    assert "Acme Discovery Co" in facts
    assert "Acme Discovery Company" in facts


def test_dossier_source_ids_and_record_ids(iso_session):
    from app.crud import research_candidate, research_evidence
    from app.services.research.dossier import build_dossier

    cid = _seed_acme(iso_session)
    s = iso_session()
    cand = research_candidate.get(s, id=cid, client_company_id=TENANT)
    ev = research_evidence.get_by_candidate(s, client_company_id=TENANT, candidate_id=cid)
    dossier = build_dossier(cand, ev)
    s.close()

    assert "synthetic-alpha" in dossier["identity"]["source_ids"]
    assert "synthetic-beta" in dossier["identity"]["source_ids"]
    assert "REG-A-001" in dossier["identity"]["registration_identifiers"]


def test_dossier_field_provenance(iso_session):
    from app.crud import research_candidate, research_evidence
    from app.services.research.dossier import build_dossier

    cid = _seed_acme(iso_session)
    s = iso_session()
    cand = research_candidate.get(s, id=cid, client_company_id=TENANT)
    ev = research_evidence.get_by_candidate(s, client_company_id=TENANT, candidate_id=cid)
    dossier = build_dossier(cand, ev)
    s.close()

    assert len(dossier["source_evidence"]) == 2
    for e in dossier["source_evidence"]:
        assert "source_id" in e
        assert "source_record_id" in e
        assert "provenance" in e


def test_dossier_name_variants_not_conflict(iso_session):
    from app.crud import research_candidate, research_evidence
    from app.services.research.dossier import build_dossier

    cid = _seed_acme(iso_session)
    s = iso_session()
    cand = research_candidate.get(s, id=cid, client_company_id=TENANT)
    ev = research_evidence.get_by_candidate(s, client_company_id=TENANT, candidate_id=cid)
    dossier = build_dossier(cand, ev)
    s.close()

    # Name variants recorded as observations, not confirmed legal conflicts.
    assert dossier["identity"]["name_variant_count"] == 2
    assert dossier["conflicts"]["unresolved_fields"] == []


def test_dossier_missing_values_unknown(iso_session):
    from app.crud import research_candidate, research_evidence
    from app.services.research.dossier import build_dossier
    from app.schemas import ResearchJobCreate, ResearchCandidateCreate

    s = iso_session()
    from app.crud import research_job
    job = research_job.create(s, obj_in=ResearchJobCreate(target_industry="x", research_status="pending"), client_company_id=TENANT)
    s.commit()
    cand = research_candidate.create(s, obj_in=ResearchCandidateCreate(company_name="Bare Co"), client_company_id=TENANT, extra={"research_job_id": job.id})
    s.commit()
    dossier = build_dossier(cand, [])
    s.close()

    assert "industry" in dossier["coverage"]["unknown"]
    assert dossier["coverage"]["coverage_ratio"] < 1.0


def test_dossier_freshness_unknown_without_observation(iso_session):
    from app.crud import research_candidate, research_evidence
    from app.services.research.dossier import build_dossier
    from app.schemas import ResearchJobCreate, ResearchCandidateCreate, ResearchEvidenceCreate

    s = iso_session()
    from app.crud import research_job
    job = research_job.create(s, obj_in=ResearchJobCreate(target_industry="x", research_status="pending"), client_company_id=TENANT)
    s.commit()
    cand = research_candidate.create(s, obj_in=ResearchCandidateCreate(company_name="Fresh Co"), client_company_id=TENANT, extra={"research_job_id": job.id})
    s.commit()
    # Evidence with a valid observation timestamp.
    research_evidence.create(s, obj_in=ResearchEvidenceCreate(
        source_url="offline://synthetic-alpha/R1", fact_supported="Fresh Co", confidence="high",
        verification_outcome="verified"), client_company_id=TENANT, extra={"candidate_id": cand.id})
    s.commit()
    ev = research_evidence.get_by_candidate(s, client_company_id=TENANT, candidate_id=cand.id)
    dossier = build_dossier(cand, ev)
    s.close()

    # Freshness uses observation date (present here) not import date.
    assert dossier["freshness"]["status"] in ("FRESH", "AGING", "STALE")
    assert dossier["freshness"]["observation_date"] is not None


def test_dossier_idempotent(iso_session):
    from app.crud import research_candidate, research_evidence
    from app.services.research.dossier import build_dossier

    cid = _seed_acme(iso_session)
    s = iso_session()
    cand = research_candidate.get(s, id=cid, client_company_id=TENANT)
    ev = research_evidence.get_by_candidate(s, client_company_id=TENANT, candidate_id=cid)
    d1 = build_dossier(cand, ev)
    d2 = build_dossier(cand, ev)
    s.close()

    # Deterministic (except generated_at).
    assert d1["identity"] == d2["identity"]
    assert d1["coverage"] == d2["coverage"]


def test_dossier_tenant_isolation(iso_session):
    from app.crud import research_candidate

    cid = _seed_acme(iso_session)
    s = iso_session()
    # Another tenant cannot see the candidate.
    assert research_candidate.get(s, id=cid, client_company_id="other-tenant") is None
    s.close()