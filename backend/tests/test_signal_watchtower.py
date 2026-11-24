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
    EVENT_STATUS_CHANGE,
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


def _seed(Session, evidence_specs, verification_status=None):
    from app.crud import research_job, research_candidate, research_evidence
    from app.schemas import ResearchJobCreate, ResearchCandidateCreate, ResearchEvidenceCreate

    s = Session()
    job = research_job.create(s, obj_in=ResearchJobCreate(target_industry="x", research_status="pending"), client_company_id=TENANT)
    s.commit()
    extra = {"research_job_id": job.id}
    if verification_status is not None:
        extra["verification_status"] = verification_status
    cand = research_candidate.create(s, obj_in=ResearchCandidateCreate(company_name="Acme Signals Co"), client_company_id=TENANT, extra=extra)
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


# ── Regression A: evidence_refs are actual PKs, distinct per observation ──
def test_evidence_refs_are_distinct_actual_pks(iso_session):
    """Conflicting locations across two sources -> event with evidence_refs that are actual distinct PKs."""
    cid = _seed(iso_session, [
        ("offline://synthetic-alpha/R1", "Located in Noida"),
        ("offline://synthetic-beta/R2", "Located in Gurugram"),
    ])
    cand, ev = _get(iso_session, cid)
    events = detect_events(cand, ev)
    loc = [e for e in events if e["event_type"] == EVENT_LOCATION_CHANGE]
    assert len(loc) == 1
    # supporting_evidence = the specific conflicting records that drive this event.
    refs = loc[0].get("supporting_evidence", [])
    assert len(refs) == 2, f"expected 2 supporting refs, got {len(refs)}: {refs}"
    ids = {r["evidence_id"] for r in refs}
    assert len(ids) == 2, f"evidence_ids should be distinct, got {ids}"
    # No ref should contain a bare source identifier as its evidence_id.
    for r in refs:
        assert r["evidence_id"] != "synthetic-alpha"
        assert r["evidence_id"] != "synthetic-beta"
        assert r["evidence_id"] != r["source_url"]
    # contextual_evidence should be empty (all evidence is supporting for location conflict).
    assert loc[0].get("contextual_evidence", []) == []


# ── Regression B: Multiple observations → multiple evidence refs on status event ──
def test_multiple_observations_multiple_events(iso_session):
    """Multiple observations for the same candidate produce evidence_refs covering all observations."""
    cid = _seed(iso_session, [
        ("offline://synthetic-alpha/R1", "Located in Noida"),
        ("offline://synthetic-beta/R2", "Located in Noida"),
    ], verification_status="verified")
    cand, ev = _get(iso_session, cid)
    result = assess_signals(cand, ev)
    status_events = [e for e in result["events"] if e["event_type"] == EVENT_STATUS_CHANGE]
    assert len(status_events) == 1, f"expected 1 status_change event, got {len(status_events)}: {result['events']}"
    # supporting_evidence must be empty (verification status is internal metadata, not evidence-supported).
    assert status_events[0].get("supporting_evidence", []) == []
    # contextual_evidence covers all observations as context only.
    refs = status_events[0].get("contextual_evidence", [])
    assert len(refs) == 2, f"expected 2 contextual refs for 2 observations, got {len(refs)}"


# ── Regression C: evidence_refs returns actual PKs, not source identifiers ──
def test_evidence_refs_are_actual_pks(iso_session):
    """evidence_refs contains actual ResearchEvidence PKs, not source URL fragments."""
    cid = _seed(iso_session, [
        ("offline://synthetic-alpha/R1", "Located in Noida"),
    ])
    cand, ev = _get(iso_session, cid)
    from app.services.research.evidence_refs import evidence_refs
    refs = evidence_refs(ev)
    assert len(refs) == 1
    r = refs[0]
    # evidence_id must be a UUID-like PK, not a source identifier.
    assert r["evidence_id"] != "synthetic-alpha"
    assert r["evidence_id"] != "R1"
    assert r["evidence_id"] != ev[0].source_url
    assert r["candidate_id"] == str(cand.id)
    assert r["source_url"] == ev[0].source_url


# ── Regression D: Multi-job pagination — filter by job BEFORE limit/offset ──
def test_job_signals_pagination_filters_by_job_first(iso_session):
    """job_signals paginates within a single job, not across all candidates."""
    from app.crud import research_job, research_candidate, research_evidence
    from app.schemas import ResearchJobCreate, ResearchCandidateCreate, ResearchEvidenceCreate
    from fastapi.testclient import TestClient
    from app.api import deps
    from app.main import create_app

    s = iso_session()
    # Two jobs, each with 3 candidates.
    job_a = research_job.create(s, obj_in=ResearchJobCreate(target_industry="x", research_status="pending"), client_company_id=TENANT)
    job_b = research_job.create(s, obj_in=ResearchJobCreate(target_industry="y", research_status="pending"), client_company_id=TENANT)
    s.commit()

    def _mk(job_id, name):
        c = research_candidate.create(s, obj_in=ResearchCandidateCreate(company_name=name), client_company_id=TENANT, extra={"research_job_id": job_id})
        research_evidence.create(s, obj_in=ResearchEvidenceCreate(source_url="offline://synthetic-alpha/R1", fact_supported="fact", confidence="medium", verification_outcome="verified"), client_company_id=TENANT, extra={"candidate_id": c.id})
        s.commit()
        return c.id

    for i in range(3):
        _mk(job_a.id, f"JobA Cand{i}")
    for i in range(3):
        _mk(job_b.id, f"JobB Cand{i}")
    s.close()

    app = create_app()
    def _override_get_db():
        db = iso_session()
        try:
            yield db
        finally:
            db.close()
    app.dependency_overrides[deps.get_db] = _override_get_db
    try:
        client = TestClient(app)
        # Page 1 of job_a, limit=2.
        r = client.get(f"/api/v1/research-jobs/{job_a.id}/signals?limit=2&offset=0")
        assert r.status_code == 200, r.text
        body = r.json()
        assert body["total_candidates"] == 3, body
        assert body["candidate_count"] == 2, body
        assert body["limit"] == 2 and body["offset"] == 0
        # All events on page 1 belong to JobA candidates only.
        for ev in body["events"]:
            assert ev.get("company_name", "").startswith("JobA"), ev
        # Page 2 of job_a, limit=2, offset=2.
        r2 = client.get(f"/api/v1/research-jobs/{job_a.id}/signals?limit=2&offset=2")
        body2 = r2.json()
        assert body2["candidate_count"] == 1, body2
        assert body2["total_candidates"] == 3, body2
        # Requesting job_b should NOT return JobA candidates.
        rb = client.get(f"/api/v1/research-jobs/{job_b.id}/signals?limit=10&offset=0")
        bodyb = rb.json()
        assert bodyb["total_candidates"] == 3, bodyb
        for ev in bodyb["events"]:
            assert ev.get("company_name", "").startswith("JobB"), ev
    finally:
        app.dependency_overrides.pop(deps.get_db, None)


# ── Regression E: Cross-tenant evidence refs ──
def test_cross_tenant_evidence_refs_isolation(iso_session):
    """evidence_refs for one tenant never leak another tenant's evidence_ids."""
    cid = _seed(iso_session, [("offline://synthetic-alpha/R1", "Located in Noida")])
    cand, ev = _get(iso_session, cid)
    from app.services.research.evidence_refs import evidence_refs
    refs = evidence_refs(ev)
    assert len(refs) == 1
    # evidence_id belongs to this tenant's candidate.
    assert refs[0]["candidate_id"] == str(cand.id)
    assert refs[0]["evidence_id"] == str(ev[0].id)


# ── Regression F: DNA replay / determinism ──
def test_dna_replay_deterministic(iso_session):
    """Same inputs produce identical events and evidence_refs across replays."""
    cid = _seed(iso_session, [
        ("offline://synthetic-alpha/R1", "Located in Noida"),
        ("offline://synthetic-beta/R2", "Located in Gurugram"),
    ])
    cand, ev = _get(iso_session, cid)
    r1 = assess_signals(cand, ev)
    r2 = assess_signals(cand, ev)
    assert [e["event_id"] for e in r1["events"]] == [e["event_id"] for e in r2["events"]]
    for e1, e2 in zip(r1["events"], r2["events"]):
        assert e1.get("supporting_evidence") == e2.get("supporting_evidence")
        assert e1.get("contextual_evidence") == e2.get("contextual_evidence")


# ── Regression G: Cross-stage evidence_id propagation ──
def test_cross_stage_evidence_id_propagation(iso_session):
    """evidence_id flows from watchtower → dossier → business_need → buyer_role."""
    cid = _seed(iso_session, [
        ("offline://synthetic-alpha/R1", "Located in Noida"),
    ])
    cand, ev = _get(iso_session, cid)

    # Stage 07: watchtower events carry supporting_evidence / contextual_evidence with actual PKs.
    result = assess_signals(cand, ev)
    for e in result["events"]:
        for ref_key in ("supporting_evidence", "contextual_evidence"):
            for r in e.get(ref_key, []):
                assert "evidence_id" in r and r["evidence_id"]
                assert r["evidence_id"] != "synthetic-alpha"

    # Stage 05: dossier evidence_entries carry evidence_id.
    from app.services.research.dossier import build_dossier
    dossier = build_dossier(cand, ev)
    for entry in dossier["source_evidence"]:
        assert "evidence_id" in entry and entry["evidence_id"]
        assert entry["evidence_id"] != "synthetic-alpha"

    # Stage 08: business_need supporting_evidence uses evidence_refs (actual PKs).
    from app.services.research.business_need import assess_business_need
    bn = assess_business_need(cand, ev, client_services=["consulting"])
    for h in bn["hypotheses"]:
        for r in h.get("supporting_evidence", []):
            assert "evidence_id" in r and r["evidence_id"]
            assert r["evidence_id"] != "synthetic-alpha"

    # Stage 09: buyer_role supporting_evidence uses evidence_refs (actual PKs).
    from app.services.research.buyer_role_mapping import assess_buyer_roles
    br = assess_buyer_roles(cand, ev, client_services=["consulting"])
    for r in br["roles"]:
        for ref in r.get("supporting_evidence", []):
            assert "evidence_id" in ref and ref["evidence_id"]
            assert ref["evidence_id"] != "synthetic-alpha"


# ── Regression H: Missing evidence → empty supporting_evidence, no events ──
def test_missing_evidence_no_events(iso_session):
    """No evidence → no watchtower events and empty supporting_evidence across stages."""
    from app.crud import research_candidate
    s = iso_session()
    cand = research_candidate.get(s, id=cid, client_company_id=TENANT) if False else None
    # Create a candidate with NO evidence and empty verification_status to avoid status_change event.
    from app.crud import research_job
    from app.schemas import ResearchJobCreate, ResearchCandidateCreate
    job = research_job.create(s, obj_in=ResearchJobCreate(target_industry="x", research_status="pending"), client_company_id=TENANT)
    s.commit()
    cand2 = research_candidate.create(s, obj_in=ResearchCandidateCreate(company_name="No Evidence Co"), client_company_id=TENANT, extra={"research_job_id": job.id, "verification_status": ""})
    s.commit()
    s.close()

    cand2_db, ev2 = _get(iso_session, cand2.id)
    assert ev2 == []
    result = assess_signals(cand2_db, ev2)
    # No evidence -> no location_change events; status_change may fire from default verification_status.
    loc_events = [e for e in result["events"] if e["event_type"] == EVENT_LOCATION_CHANGE]
    assert loc_events == []

    from app.services.research.business_need import assess_business_need
    bn = assess_business_need(cand2_db, ev2, client_services=["consulting"])
    for h in bn["hypotheses"]:
        assert h["supporting_evidence"] == []

    from app.services.research.buyer_role_mapping import assess_buyer_roles
    br = assess_buyer_roles(cand2_db, ev2, client_services=["consulting"])
    for r in br["roles"]:
        assert r["supporting_evidence"] == []


# ── Regression I: No fabricated buying intent ──
def test_no_fabricated_buying_intent(iso_session):
    """Signal assessment never asserts buying intent, budget, or outreach permission."""
    cid = _seed(iso_session, [("offline://synthetic-alpha/R1", "Located in Noida")])
    cand, ev = _get(iso_session, cid)
    result = assess_signals(cand, ev)
    assert result["distinctions"]["buying_intent"] == "UNKNOWN — never inferred from events"
    assert result["distinctions"]["outreach_permission"] == "NOT GRANTED"
    for e in result["events"]:
        assert "buying_intent" not in e or e.get("verification") in ("UNVERIFIED_CLAIM", "OBSERVED_EVENT")


# ── Regression J: Observation timestamps & freshness present ──
def test_observation_timestamps_and_freshness(iso_session):
    """Events carry observation_timestamp and freshness; evidence refs carry observation_timestamp."""
    cid = _seed(iso_session, [
        ("offline://synthetic-alpha/R1", "Located in Noida"),
    ])
    cand, ev = _get(iso_session, cid)
    result = assess_signals(cand, ev)
    for e in result["events"]:
        assert "observation_timestamp" in e
        assert "freshness" in e
        assert e["freshness"]["status"] in ("FRESHNESS_CURRENT", "FRESHNESS_STALE", "FRESHNESS_UNKNOWN", "REQUIRES_HUMAN_REVIEW")
        for ref_key in ("supporting_evidence", "contextual_evidence"):
            for r in e.get(ref_key, []):
                assert "observation_timestamp" in r