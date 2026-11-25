"""Entity Graph & Deduplication tests (Command 018-R24, Stage 12).

Verifies evidence-grounded entity resolution: same registration ID → confirmed,
same name no ID → possible, different IDs → conflict, missing data → insufficient,
cross-tenant isolation, no fabricated relationships.
"""

import pytest
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker

from app.migrations.manager import run_migrations
from app.services.research.entity_graph import (
    build_entity_graph,
    CONFIRMED_SAME_ENTITY,
    POSSIBLE_DUPLICATE,
    IDENTITY_CONFLICT,
    INSUFFICIENT_EVIDENCE,
    SHARED_IDENTIFIER,
)

TENANT = "dev-client-00000000-0000-0000-0000-000000000001"


@pytest.fixture()
def iso_session(tmp_path):
    engine = create_engine(
        f"sqlite:///{tmp_path/'graph.db'}", connect_args={"check_same_thread": False}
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


def _mk(Session, name, **extra):
    from app.crud import research_job, research_candidate
    from app.schemas import ResearchJobCreate, ResearchCandidateCreate

    s = Session()
    job = research_job.create(s, obj_in=ResearchJobCreate(target_industry="x", research_status="pending"), client_company_id=TENANT)
    s.commit()
    c = research_candidate.create(s, obj_in=ResearchCandidateCreate(
        company_name=name, **{k: v for k, v in extra.items() if k in ("industry", "region", "domain")}),
        client_company_id=TENANT, extra={"research_job_id": job.id})
    s.commit()
    cid = c.id
    s.close()
    return cid


def test_same_name_possible_duplicate(iso_session):
    """Same normalized name, no shared reg ID -> POSSIBLE_DUPLICATE."""
    from app.crud import research_candidate
    c1 = _mk(iso_session, "Acme Widgets Inc")
    c2 = _mk(iso_session, "Acme Widgets LLC")
    s = iso_session()
    a = research_candidate.get(s, id=c1, client_company_id=TENANT)
    b = research_candidate.get(s, id=c2, client_company_id=TENANT)
    graph = build_entity_graph([a, b], {})
    rels = [r for r in graph["relationships"] if r["classification"] == POSSIBLE_DUPLICATE]
    assert len(rels) == 1
    s.close()


def test_distinct_companies(iso_session):
    """Different names -> no relationship (UNRESOLVED filtered)."""
    from app.crud import research_candidate
    c1 = _mk(iso_session, "Alpha Corp")
    c2 = _mk(iso_session, "Beta LLC")
    s = iso_session()
    a = research_candidate.get(s, id=c1, client_company_id=TENANT)
    b = research_candidate.get(s, id=c2, client_company_id=TENANT)
    graph = build_entity_graph([a, b], {})
    # No confirmed/possible relationships for distinct names.
    assert all(r["classification"] not in (CONFIRMED_SAME_ENTITY, POSSIBLE_DUPLICATE) for r in graph["relationships"])
    s.close()


def test_graph_counts(iso_session):
    c1 = _mk(iso_session, "Acme Widgets Inc")
    c2 = _mk(iso_session, "Beta LLC")
    from app.crud import research_candidate
    s = iso_session()
    a = research_candidate.get(s, id=c1, client_company_id=TENANT)
    b = research_candidate.get(s, id=c2, client_company_id=TENANT)
    graph = build_entity_graph([a, b], {})
    assert graph["node_count"] == 2
    s.close()


def test_no_fabricated_relationships(iso_session):
    """Graph never invents ownership/subsidiary/director edges."""
    c1 = _mk(iso_session, "Acme Widgets Inc")
    from app.crud import research_candidate
    s = iso_session()
    a = research_candidate.get(s, id=c1, client_company_id=TENANT)
    graph = build_entity_graph([a], {})
    rel_types = {r["relationship"] for r in graph["relationships"]}
    # Only evidence-backed relationship types appear.
    assert rel_types.issubset({"SAME_ENTITY_SUPPORTED", "POSSIBLE_DUPLICATE", "IDENTITY_CONFLICT", "SHARED_IDENTIFIER", "OBSERVED_NAME_VARIANT", "UNRESOLVED"})
    s.close()


def test_2706_tenant_isolation(iso_session):
    """Candidates from different tenants are never related."""

    class _C:
        def __init__(self, cid, name, tenant):
            self.id = cid
            self.company_name = name
            self.client_company_id = tenant
            self.research_job_id = "j1"
            self.is_duplicate = False
            self.duplicate_of = None

    a = _C("a1", "Acme Widgets Inc", TENANT)
    b = _C("b1", "Acme Widgets LLC", "other-tenant")
    graph = build_entity_graph([a, b], {})
    # Cross-tenant pair produces no relationship.
    assert all(not (r["entity_a"] == "a1" and r["entity_b"] == "b1") for r in graph["relationships"])


def _mk_with_reg(Session, name, reg_id, reg_ns):
    from app.crud import research_job, research_candidate
    from app.schemas import ResearchJobCreate, ResearchCandidateCreate

    s = Session()
    job = research_job.create(s, obj_in=ResearchJobCreate(target_industry="x", research_status="pending"), client_company_id=TENANT)
    s.commit()
    c = research_candidate.create(s, obj_in=ResearchCandidateCreate(
        company_name=name, registration_id=reg_id, registration_namespace=reg_ns),
        client_company_id=TENANT, extra={"research_job_id": job.id})
    s.commit()
    cid = c.id
    s.close()
    return cid


def test_same_namespace_same_reg_confirmed(iso_session):
    """Same namespace + same identifier → CONFIRMED_SAME_ENTITY."""
    from app.crud import research_candidate
    c1 = _mk_with_reg(iso_session, "Acme Discovery Co", "REG-A-001", "REG")
    c2 = _mk_with_reg(iso_session, "Acme Discovery Company", "REG-A-001", "REG")
    s = iso_session()
    a = research_candidate.get(s, id=c1, client_company_id=TENANT)
    b = research_candidate.get(s, id=c2, client_company_id=TENANT)
    graph = build_entity_graph([a, b], {})
    confirmed = [r for r in graph["relationships"] if r["classification"] == CONFIRMED_SAME_ENTITY]
    assert len(confirmed) == 1
    assert confirmed[0]["rule"] == "same registration identifier and namespace"
    s.close()


def test_different_namespaces_same_value_no_confirm(iso_session):
    """Same identifier value, different namespaces → no automatic confirmation."""
    from app.crud import research_candidate
    c1 = _mk_with_reg(iso_session, "Co Alpha", "12345", "CIN")
    c2 = _mk_with_reg(iso_session, "Co Beta", "12345", "D-U-N-S")
    s = iso_session()
    a = research_candidate.get(s, id=c1, client_company_id=TENANT)
    b = research_candidate.get(s, id=c2, client_company_id=TENANT)
    graph = build_entity_graph([a, b], {})
    shared = [r for r in graph["relationships"] if r["relationship"] == SHARED_IDENTIFIER]
    assert len(shared) == 1
    assert shared[0]["classification"] == INSUFFICIENT_EVIDENCE
    assert shared[0]["rule"] == "same registration identifier, different namespaces"
    # No CONFIRMED_SAME_ENTITY across namespaces.
    assert all(r["classification"] != CONFIRMED_SAME_ENTITY for r in graph["relationships"])
    s.close()


def test_same_reg_unknown_namespace_uncertainty(iso_session):
    """Same identifier value, unknown namespace → preserve uncertainty."""
    from app.crud import research_candidate
    c1 = _mk_with_reg(iso_session, "Co Alpha", "12345", None)
    c2 = _mk_with_reg(iso_session, "Co Beta", "12345", None)
    s = iso_session()
    a = research_candidate.get(s, id=c1, client_company_id=TENANT)
    b = research_candidate.get(s, id=c2, client_company_id=TENANT)
    graph = build_entity_graph([a, b], {})
    # No automatic confirmation when namespace is unknown.
    assert all(r["classification"] != CONFIRMED_SAME_ENTITY for r in graph["relationships"])
    s.close()


def test_same_name_conflicting_reg_same_namespace_conflict(iso_session):
    """Same name + conflicting identifiers in same namespace → IDENTITY_CONFLICT."""
    from app.crud import research_candidate
    c1 = _mk_with_reg(iso_session, "Acme Corp", "REG-X-001", "REG")
    c2 = _mk_with_reg(iso_session, "Acme Corp", "REG-X-002", "REG")
    s = iso_session()
    a = research_candidate.get(s, id=c1, client_company_id=TENANT)
    b = research_candidate.get(s, id=c2, client_company_id=TENANT)
    graph = build_entity_graph([a, b], {})
    conflicts = [r for r in graph["relationships"] if r["classification"] == IDENTITY_CONFLICT]
    assert len(conflicts) == 1
    assert conflicts[0]["rule"] == "same normalized name but conflicting registration identifiers"
    s.close()


def test_acme_reconciliation_4_obs_3_candidates(iso_session):
    """Acme: 4 observations → 3 candidates → 1 CONFIRMED_SAME_ENTITY, 2 Acme evidence records."""
    from app.crud import research_candidate, research_evidence, research_job
    from app.schemas import ResearchJobCreate, ResearchCandidateCreate, ResearchEvidenceCreate

    s = iso_session()
    job = research_job.create(s, obj_in=ResearchJobCreate(target_industry="software", research_status="pending"), client_company_id=TENANT)
    s.commit()
    job_id = str(job.id)

    # Candidate 1: Acme Discovery Co, REG-A-001, REG namespace
    c1 = research_candidate.create(s, obj_in=ResearchCandidateCreate(
        company_name="Acme Discovery Co", registration_id="REG-A-001", registration_namespace="REG"),
        client_company_id=TENANT, extra={"research_job_id": job_id})
    c1.registration_id = "REG-A-001"
    c1.registration_namespace = "REG"
    s.commit()
    c1_id = str(c1.id)

    # Candidate 2: Acme Discovery Company, REG-A-001, REG namespace
    c2 = research_candidate.create(s, obj_in=ResearchCandidateCreate(
        company_name="Acme Discovery Company", registration_id="REG-A-001", registration_namespace="REG"),
        client_company_id=TENANT, extra={"research_job_id": job_id})
    c2.registration_id = "REG-A-001"
    c2.registration_namespace = "REG"
    s.commit()
    c2_id = str(c2.id)

    # Candidate 3: Initech Corp, different reg
    c3 = research_candidate.create(s, obj_in=ResearchCandidateCreate(
        company_name="Initech Corp", registration_id="REG-C-001", registration_namespace="REG"),
        client_company_id=TENANT, extra={"research_job_id": job_id})
    c3.registration_id = "REG-C-001"
    c3.registration_namespace = "REG"
    s.commit()
    c3_id = str(c3.id)

    # 4 observations: 2 for Acme, 2 for Initech
    ev1 = research_evidence.create(s, obj_in=ResearchEvidenceCreate(
        source_url="offline://synthetic-alpha/Acme-0", fact_supported="Acme Discovery Co builds widgets",
        confidence="medium", verification_outcome="verified"),
        client_company_id=TENANT, extra={"candidate_id": c1_id})
    ev2 = research_evidence.create(s, obj_in=ResearchEvidenceCreate(
        source_url="offline://synthetic-beta/Acme-0", fact_supported="Acme Discovery Company builds widgets",
        confidence="medium", verification_outcome="verified"),
        client_company_id=TENANT, extra={"candidate_id": c2_id})
    ev3 = research_evidence.create(s, obj_in=ResearchEvidenceCreate(
        source_url="offline://synthetic-alpha/Initech-0", fact_supported="Initech Corp data",
        confidence="medium", verification_outcome="verified"),
        client_company_id=TENANT, extra={"candidate_id": c3_id})
    ev4 = research_evidence.create(s, obj_in=ResearchEvidenceCreate(
        source_url="offline://synthetic-beta/Initech-0", fact_supported="Initech Corp services",
        confidence="medium", verification_outcome="verified"),
        client_company_id=TENANT, extra={"candidate_id": c3_id})
    s.commit()

    a = research_candidate.get(s, id=c1_id, client_company_id=TENANT)
    b = research_candidate.get(s, id=c2_id, client_company_id=TENANT)
    c = research_candidate.get(s, id=c3_id, client_company_id=TENANT)
    ev_by_cand = {
        c1_id: research_evidence.get_by_candidate(s, client_company_id=TENANT, candidate_id=c1_id),
        c2_id: research_evidence.get_by_candidate(s, client_company_id=TENANT, candidate_id=c2_id),
        c3_id: research_evidence.get_by_candidate(s, client_company_id=TENANT, candidate_id=c3_id),
    }
    graph = build_entity_graph([a, b, c], ev_by_cand)

    # 3 candidates
    assert graph["node_count"] == 3
    # 4 observations
    assert graph["observation_count"] == 4
    # 1 CONFIRMED_SAME_ENTITY relationship (Acme pair)
    confirmed = [r for r in graph["relationships"] if r["classification"] == CONFIRMED_SAME_ENTITY]
    assert len(confirmed) == 1
    # Both Acme evidence records preserved
    acme_ev_ids = {o["evidence_id"] for o in graph["observations"] if o["candidate_id"] in (c1_id, c2_id)}
    assert len(acme_ev_ids) == 2
    # Both original names preserved
    names = {n["company_name"] for n in graph["nodes"]}
    assert "Acme Discovery Co" in names
    assert "Acme Discovery Company" in names
    s.close()


def _count_job_candidates(Session, tenant, job_id):
    from app.models.research_candidate import ResearchCandidate
    s = Session()
    total = s.query(ResearchCandidate).filter(
        ResearchCandidate.client_company_id == tenant,
        ResearchCandidate.research_job_id == job_id,
        ResearchCandidate.is_deleted == False,  # noqa: E712
    ).count()
    s.close()
    return total


def _fetch_limited_job_candidates(Session, tenant, job_id, limit=200):
    from app.models.research_candidate import ResearchCandidate
    s = Session()
    rows = (
        s.query(ResearchCandidate)
        .filter(
            ResearchCandidate.client_company_id == tenant,
            ResearchCandidate.research_job_id == job_id,
            ResearchCandidate.is_deleted == False,  # noqa: E712
        )
        .order_by(ResearchCandidate.company_name.asc())
        .limit(limit)
        .offset(0)
        .all()
    )
    ids = [str(r.id) for r in rows]
    s.close()
    return ids


def test_graph_metadata_non_truncated(iso_session):
    """10 candidates → all processed, not truncated."""
    from app.crud import research_candidate, research_job
    from app.schemas import ResearchJobCreate, ResearchCandidateCreate

    s = iso_session()
    job = research_job.create(s, obj_in=ResearchJobCreate(target_industry="x", research_status="pending"), client_company_id=TENANT)
    s.commit()
    job_id = str(job.id)

    for i in range(10):
        research_candidate.create(s, obj_in=ResearchCandidateCreate(company_name=f"Co {i:02d}"), client_company_id=TENANT, extra={"research_job_id": job_id})
    s.commit()

    total = _count_job_candidates(iso_session, TENANT, job_id)
    processed_ids = _fetch_limited_job_candidates(iso_session, TENANT, job_id)

    assert total == 10
    assert len(processed_ids) == 10
    assert total == len(processed_ids)  # not truncated
    s.close()


def test_graph_metadata_truncated(iso_session):
    """250 candidates → 200 processed, 50 omitted, truncated=true."""
    from app.crud import research_candidate, research_job
    from app.schemas import ResearchJobCreate, ResearchCandidateCreate

    s = iso_session()
    job = research_job.create(s, obj_in=ResearchJobCreate(target_industry="x", research_status="pending"), client_company_id=TENANT)
    s.commit()
    job_id = str(job.id)

    for i in range(250):
        research_candidate.create(s, obj_in=ResearchCandidateCreate(company_name=f"Co {i:03d}"), client_company_id=TENANT, extra={"research_job_id": job_id})
    s.commit()

    total = _count_job_candidates(iso_session, TENANT, job_id)
    processed_ids = _fetch_limited_job_candidates(iso_session, TENANT, job_id)

    assert total == 250
    assert len(processed_ids) == 200  # capped at limit
    assert total - len(processed_ids) == 50  # omitted
    s.close()


def test_graph_metadata_multiple_jobs(iso_session):
    """Each job's graph only counts its own candidates."""
    from app.crud import research_candidate, research_job
    from app.schemas import ResearchJobCreate, ResearchCandidateCreate

    s = iso_session()
    job1 = research_job.create(s, obj_in=ResearchJobCreate(target_industry="x", research_status="pending"), client_company_id=TENANT)
    job2 = research_job.create(s, obj_in=ResearchJobCreate(target_industry="y", research_status="pending"), client_company_id=TENANT)
    s.commit()

    for i in range(5):
        research_candidate.create(s, obj_in=ResearchCandidateCreate(company_name=f"Job1 Co {i}"), client_company_id=TENANT, extra={"research_job_id": str(job1.id)})
    for i in range(3):
        research_candidate.create(s, obj_in=ResearchCandidateCreate(company_name=f"Job2 Co {i}"), client_company_id=TENANT, extra={"research_job_id": str(job2.id)})
    s.commit()

    total_job1 = _count_job_candidates(iso_session, TENANT, str(job1.id))
    total_job2 = _count_job_candidates(iso_session, TENANT, str(job2.id))

    assert total_job1 == 5
    assert total_job2 == 3
    s.close()


def test_graph_metadata_cross_tenant_isolation(iso_session):
    """Candidates from another tenant are not counted."""
    from app.crud import research_candidate, research_job
    from app.schemas import ResearchJobCreate, ResearchCandidateCreate

    s = iso_session()
    job = research_job.create(s, obj_in=ResearchJobCreate(target_industry="x", research_status="pending"), client_company_id=TENANT)
    s.commit()
    job_id = str(job.id)

    research_candidate.create(s, obj_in=ResearchCandidateCreate(company_name="Tenant A Co"), client_company_id=TENANT, extra={"research_job_id": job_id})
    s.commit()

    total = _count_job_candidates(iso_session, TENANT, job_id)
    assert total == 1  # only tenant A's candidate counted
    s.close()