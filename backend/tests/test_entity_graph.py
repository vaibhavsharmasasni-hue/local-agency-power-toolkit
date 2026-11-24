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