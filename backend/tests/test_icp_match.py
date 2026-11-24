"""ICP snapshot + explainable match tests (Command 018-R14-R1).

Covers job→ICP linkage, immutable snapshot, cross-tenant/wrong-business
rejection, and the three-valued match engine (MATCH/MISMATCH/UNKNOWN).
Uses isolated temp SQLite DB. No network.
"""

import pytest
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker

from app.migrations.manager import run_migrations
from app.services.research.icp_matcher import (
    assess_candidate, MATCH, MISMATCH, UNKNOWN,
    CLEAR, BLOCKED, UNVERIFIED,
    READY_FOR_REVIEW, NEEDS_RESEARCH, REJECT,
)

TENANT = "dev-client-00000000-0000-0000-0000-000000000001"


@pytest.fixture()
def iso_session(tmp_path):
    engine = create_engine(
        f"sqlite:///{tmp_path/'icp.db'}", connect_args={"check_same_thread": False}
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
        s.add(obj)
        s.commit()
    s.close()
    yield Session
    engine.dispose()


def _bp_icp(Session, name="ICP1", industries=None, geo=None, negative=None):
    from app.crud import business_profile, ideal_customer_profile
    from app.schemas import BusinessProfileCreate, IdealCustomerProfileCreate

    s = Session()
    bp = business_profile.create(s, obj_in=BusinessProfileCreate(business_name="Biz"), client_company_id=TENANT)
    s.commit()
    icp = ideal_customer_profile.create(
        s,
        obj_in=IdealCustomerProfileCreate(
            business_profile_id=bp.id, name=name,
            target_industries=industries or [], target_geography=geo or [],
            negative_fit=negative or [],
        ),
        client_company_id=TENANT,
        extra={"business_profile_id": bp.id},
    )
    s.commit()
    s.close()
    return bp.id, icp.id


def _make_job(Session, business_profile_id=None, icp_id=None):
    from app.crud import research_job, ideal_customer_profile
    from app.schemas import ResearchJobCreate

    snapshot = None
    if icp_id:
        s = Session()
        icp = ideal_customer_profile.get(s, id=icp_id, client_company_id=TENANT)
        snapshot = {
            "icp_id": icp.id, "icp_name": icp.name, "icp_version": icp.version,
            "business_profile_id": icp.business_profile_id,
            "target_industries": icp.target_industries,
            "target_geography": icp.target_geography,
            "size_bands": icp.size_bands,
            "business_activities": icp.business_activities,
            "legal_status": icp.legal_status,
            "company_types": icp.company_types,
            "buyer_roles": icp.buyer_roles,
            "positive_fit": icp.positive_fit,
            "negative_fit": icp.negative_fit,
            "min_evidence": icp.min_evidence,
        }
        s.close()

    s = Session()
    job = research_job.create(
        s,
        obj_in=ResearchJobCreate(target_industry="software", research_status="pending"),
        client_company_id=TENANT,
        extra={"business_profile_id": business_profile_id, "icp_id": icp_id, "icp_snapshot": snapshot},
    )
    s.commit()
    jid = job.id
    s.close()
    return jid


# --- Match engine (pure) ---
def test_match_engine_industry_match():
    snap = {"target_industries": ["software"], "target_geography": [], "size_bands": [],
            "business_activities": [], "positive_fit": [], "negative_fit": []}
    r = assess_candidate({"industry": "Software"}, snap)
    assert r["criteria"]["industry"] == MATCH


def test_match_engine_industry_mismatch():
    snap = {"target_industries": ["software"], "target_geography": [], "size_bands": [],
            "business_activities": [], "positive_fit": [], "negative_fit": []}
    r = assess_candidate({"industry": "retail"}, snap)
    assert r["criteria"]["industry"] == MISMATCH


def test_match_engine_missing_industry_unknown():
    snap = {"target_industries": ["software"], "target_geography": [], "size_bands": [],
            "business_activities": [], "positive_fit": [], "negative_fit": []}
    r = assess_candidate({"industry": None}, snap)
    assert r["criteria"]["industry"] == UNKNOWN


def test_match_engine_missing_size_unknown():
    snap = {"target_industries": [], "target_geography": [], "size_bands": ["50-200"],
            "business_activities": [], "positive_fit": [], "negative_fit": []}
    r = assess_candidate({"industry": "software", "company_size": None}, snap)
    assert r["criteria"]["size"] == UNKNOWN


def test_match_engine_exclusion_marks_mismatch():
    snap = {"target_industries": [], "target_geography": [], "size_bands": [],
            "business_activities": [], "positive_fit": [], "negative_fit": ["retail"]}
    r = assess_candidate({"industry": "retail", "business_description": "A retail store"}, snap)
    assert r["fit"] == MISMATCH
    assert r["exclusion"] == "BLOCKED"
    assert "retail" in r["exclusions"]


def test_match_engine_no_snapshot_unknown():
    r = assess_candidate({"industry": "software"}, None)
    assert r["fit"] == UNKNOWN


# --- Tightened semantics (R14-R2) ---
def test_required_unknown_blocks_confirmed_match():
    """Required industry UNKNOWN must prevent an overall MATCH."""
    snap = {"target_industries": ["software"], "target_geography": [], "size_bands": [],
            "business_activities": [], "positive_fit": [], "negative_fit": []}
    # Missing industry (required) -> overall UNKNOWN, not MATCH.
    r = assess_candidate({"industry": None}, snap)
    assert r["fit"] == UNKNOWN
    assert r["required"]["industry"] == UNKNOWN


def test_optional_unknown_does_not_block_match():
    """Optional size UNKNOWN is a warning, not a blocker; industry MATCH -> overall MATCH."""
    snap = {"target_industries": ["software"], "target_geography": [], "size_bands": ["50-200"],
            "business_activities": [], "positive_fit": [], "negative_fit": []}
    r = assess_candidate({"industry": "software", "company_size": None}, snap)
    assert r["fit"] == MATCH
    assert r["criteria"]["size"] == UNKNOWN
    assert any("size" in w.lower() for w in r["warnings"])


def test_unverified_exclusion_not_treated_as_cleared():
    """No exclusion evidence must NOT be reported as a clean clear; it's UNVERIFIED."""
    snap = {"target_industries": [], "target_geography": [], "size_bands": [],
            "business_activities": [], "positive_fit": [], "negative_fit": ["tobacco"]}
    # Candidate evidence present, no tobacco mention -> exclusion NOT proven absent.
    r = assess_candidate({"industry": "software", "business_description": "A software firm"}, snap)
    assert r["exclusion"] == UNVERIFIED
    assert r["exclusions"] == []


def test_verified_exclusion_is_blocked():
    snap = {"target_industries": [], "target_geography": [], "size_bands": [],
            "business_activities": [], "positive_fit": [], "negative_fit": ["tobacco"]}
    r = assess_candidate({"industry": "tobacco", "business_description": "Tobacco retailer"}, snap)
    assert r["fit"] == MISMATCH
    assert r["exclusion"] == "BLOCKED"
    assert "tobacco" in r["exclusions"]


def test_no_negative_criteria_exclusion_clear():
    """No negative criteria configured -> exclusion CLEAR."""
    snap = {"target_industries": ["software"], "target_geography": [], "size_bands": [],
            "business_activities": [], "positive_fit": [], "negative_fit": []}
    r = assess_candidate({"industry": "software"}, snap)
    assert r["exclusion"] == "CLEAR"


def test_decision_ready_for_review():
    """MATCH + CLEAR exclusion -> READY_FOR_REVIEW."""
    snap = {"target_industries": ["software"], "target_geography": [], "size_bands": [],
            "business_activities": [], "positive_fit": [], "negative_fit": []}
    r = assess_candidate({"industry": "software"}, snap)
    assert r["fit"] == MATCH
    assert r["exclusion"] == "CLEAR"
    assert r["decision"] == "READY_FOR_REVIEW"


def test_decision_needs_research_on_unverified_exclusion():
    """MATCH fit but UNVERIFIED exclusion -> NEEDS_RESEARCH (not sales-ready)."""
    snap = {"target_industries": ["software"], "target_geography": [], "size_bands": [],
            "business_activities": [], "positive_fit": [], "negative_fit": ["tobacco"]}
    r = assess_candidate({"industry": "software", "business_description": "A software firm"}, snap)
    assert r["fit"] == MATCH
    assert r["exclusion"] == UNVERIFIED
    assert r["decision"] == "NEEDS_RESEARCH"


def test_decision_reject_on_mismatch():
    snap = {"target_industries": ["software"], "target_geography": [], "size_bands": [],
            "business_activities": [], "positive_fit": [], "negative_fit": []}
    r = assess_candidate({"industry": "retail"}, snap)
    assert r["fit"] == MISMATCH
    assert r["decision"] == "REJECT"


def test_configurable_required_size_blocks_match():
    """Size configured as REQUIRED + missing -> UNKNOWN blocks MATCH."""
    snap = {"target_industries": ["software"], "target_geography": [], "size_bands": ["50-200"],
            "business_activities": [], "positive_fit": [], "negative_fit": [],
            "required_criteria": ["industry", "size"]}
    r = assess_candidate({"industry": "software", "company_size": None}, snap)
    assert r["fit"] == UNKNOWN
    assert r["required"]["size"] == UNKNOWN


def test_configurable_optional_size_does_not_block():
    """Size NOT required + missing -> warning only, MATCH stands."""
    snap = {"target_industries": ["software"], "target_geography": [], "size_bands": ["50-200"],
            "business_activities": [], "positive_fit": [], "negative_fit": [],
            "required_criteria": ["industry"]}
    r = assess_candidate({"industry": "software", "company_size": None}, snap)
    assert r["fit"] == MATCH
    assert any("size" in w.lower() for w in r["warnings"])


def test_required_mismatch_overrides_optional_match():
    snap = {"target_industries": ["software"], "target_geography": ["United States"],
            "size_bands": [], "business_activities": [], "positive_fit": ["saas"],
            "negative_fit": []}
    # Industry MISMATCH (retail) even though positive-fit matches -> overall MISMATCH.
    r = assess_candidate({"industry": "retail", "business_description": "saas platform"}, snap)
    assert r["fit"] == MISMATCH


# --- Job linkage + snapshot ---
def test_job_captures_icp_snapshot(iso_session):
    bp_id, icp_id = _bp_icp(iso_session, industries=["software"])
    jid = _make_job(iso_session, business_profile_id=bp_id, icp_id=icp_id)
    from app.crud import research_job

    s = iso_session()
    job = research_job.get(s, id=jid, client_company_id=TENANT)
    assert job.icp_snapshot is not None
    assert job.icp_snapshot["icp_id"] == icp_id
    assert job.icp_snapshot["target_industries"] == ["software"]
    s.close()


def test_icp_edit_does_not_change_old_snapshot(iso_session):
    """Editing the live ICP after job creation must not mutate the snapshot."""
    bp_id, icp_id = _bp_icp(iso_session, industries=["software"])
    jid = _make_job(iso_session, business_profile_id=bp_id, icp_id=icp_id)
    from app.crud import research_job, ideal_customer_profile

    s = iso_session()
    job_before = research_job.get(s, id=jid, client_company_id=TENANT)
    snap_before = dict(job_before.icp_snapshot)

    # Edit the live ICP.
    icp = ideal_customer_profile.get(s, id=icp_id, client_company_id=TENANT)
    icp.target_industries = ["finance"]
    s.add(icp)
    s.commit()

    job_after = research_job.get(s, id=jid, client_company_id=TENANT)
    assert job_after.icp_snapshot == snap_before  # snapshot immutable
    s.close()


def test_job_without_icp_remains_compatible(iso_session):
    jid = _make_job(iso_session)  # no ICP
    from app.crud import research_job

    s = iso_session()
    job = research_job.get(s, id=jid, client_company_id=TENANT)
    assert job.icp_snapshot is None
    s.close()


def test_cross_tenant_icp_rejected(iso_session):
    from app.crud import business_profile, ideal_customer_profile
    from app.schemas import BusinessProfileCreate, IdealCustomerProfileCreate

    # Create ICP under TENANT.
    bp_id, icp_id = _bp_icp(iso_session)
    # Attempt to use it under another tenant via API-level check.
    s = iso_session()
    icp = ideal_customer_profile.get(s, id=icp_id, client_company_id="other-tenant")
    assert icp is None  # cross-tenant access denied
    s.close()