"""Buying-Signal Watchtower tests (Command 018-R19, Stage 07).

Verifies conservative, evidence-backed event detection: no fabricated intent,
conflicting locations → UNVERIFIED, deterministic event ids, tenant isolation,
no outreach permission.
"""

import uuid
from datetime import datetime, timezone

import pytest
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker

from app.migrations.manager import run_migrations
from app.services.research.signal_watchtower import (
    assess_signals,
    detect_events,
    EVENT_LOCATION_CHANGE,
    UNVERIFIED_CLAIM,
    OBSERVED_EVENT,
)

TENANT = "dev-client-00000000-0000-0000-0000-000000000001"


@pytest.fixture()
def iso_session(tmp_path):
    engine = create_engine(
        f"sqlite:///{tmp_path/'signals.db'}", connect_args={"check_same_thread": False}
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


def _seed(Session, evidence_specs):
    from app.crud import research_job, research_candidate, research_evidence
    from app.schemas import ResearchJobCreate, ResearchCandidateCreate, ResearchEvidenceCreate

    s = Session()
    job = research_job.create(s, obj_in=ResearchJobCreate(target_industry="x", research_status="pending"), client_company_id=TENANT)
    s.commit()
    cand = research_candidate.create(s, obj_in=ResearchCandidateCreate(company_name="Acme Signals Co"), client_company_id=TENANT, extra={"research_job_id": job.id})
    s.commit()
    for url, fact in evidence_specs:
        research_evidence.create(s, obj_in=ResearchEvidenceCreate(
            source_url=url, fact_supported=fact, confidence="medium",
            verification_outcome="verified"), client_company_id=TENANT, extra={"candidate_id": cand.id})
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


def test_conflicting_locations_unverified(iso_session):
    """Two sources reporting different locations -> UNVERIFIED_CLAIM (not a confirmed move)."""
    cid = _seed(iso_session, [
        ("offline://synthetic-alpha/R1", "Located in Noida"),
        ("offline://synthetic-beta/R2", "Located in Gurugram"),
    ])
    cand, ev = _get(iso_session, cid)
    events = detect_events(cand, ev)
    loc = [e for e in events if e["event_type"] == EVENT_LOCATION_CHANGE]
    assert len(loc) == 1
    assert loc[0]["verification"] == UNVERIFIED_CLAIM


def test_no_events_no_fabrication(iso_session):
    """No conflicting evidence -> no fabricated events."""
    cid = _seed(iso_session, [("offline://synthetic-alpha/R1", "Located in Noida")])
    cand, ev = _get(iso_session, cid)
    events = detect_events(cand, ev)
    # No location conflict; status event may be present but no false location change.
    loc = [e for e in events if e["event_type"] == EVENT_LOCATION_CHANGE]
    assert len(loc) == 0


def test_deterministic_event_id(iso_session):
    """Event ids are deterministic for idempotency."""
    cid = _seed(iso_session, [
        ("offline://synthetic-alpha/R1", "Located in Noida"),
        ("offline://synthetic-beta/R2", "Located in Gurugram"),
    ])
    cand, ev = _get(iso_session, cid)
    r1 = assess_signals(cand, ev)
    r2 = assess_signals(cand, ev)
    ids1 = [e["event_id"] for e in r1["events"]]
    ids2 = [e["event_id"] for e in r2["events"]]
    assert ids1 == ids2  # idempotent


def test_no_buying_intent(iso_session):
    """Signal assessment never asserts buying intent / outreach."""
    cid = _seed(iso_session, [("offline://synthetic-alpha/R1", "Located in Noida")])
    cand, ev = _get(iso_session, cid)
    result = assess_signals(cand, ev)
    assert result["distinctions"]["buying_intent"] == "UNKNOWN — never inferred from events"
    assert result["distinctions"]["outreach_permission"] == "NOT GRANTED"


def test_tenant_isolation(iso_session):
    from app.crud import research_candidate
    cid = _seed(iso_session, [("offline://synthetic-alpha/R1", "fact")])
    s = iso_session()
    assert research_candidate.get(s, id=cid, client_company_id="other-tenant") is None
    s.close()