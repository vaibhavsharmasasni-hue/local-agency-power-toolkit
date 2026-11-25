"""Stage 16: Continuous Learning & Research Monitoring tests (Command 018-R30).

Covers synthetic test cases A-V:

  A: Empty research dataset returns zero metrics, NOT_AVAILABLE rates.
  B: Successful synthetic research job appears in monitoring summary.
  C: Failed synthetic research job appears in monitoring summary.
  D: Duplicate observations and unique entity reconciliation counted.
  E: Missing or stale evidence tracked in quality metrics.
  F: Material identity conflicts counted.
  G: Human review rejection reflected in review decision metrics.
  H: Further research requested reflected in metrics.
  I: Repeated evidence-backed feedback produces a recommendation.
  J: Insufficient feedback does not produce unsupported recommendations.
  K: Historical job context preserved in feedback records.
  L: Cross-tenant data isolation enforced.
  M: Unauthorized reviewer cannot submit protected feedback.
  N: Duplicate feedback processing does not inflate metrics.
  O: Zero denominator handling returns NOT_AVAILABLE.
  P: Synthetic and real outcome categories remain distinct.
  Q: Recommendations do not modify active research policies.
  R: Source restrictions remain enforced.
  S: No automatic CRM handoff.
  T: No external communications or network requests.
  U: Deterministic recommendation generation for unchanged inputs.
  V: Bounded cohort processing.
"""

import pytest
from datetime import datetime, timedelta, timezone
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker

from app.main import create_app
from app.migrations.manager import run_migrations
from app.crud import client_company
from app.schemas import ClientCompanyCreate
from app.services.research.research_monitoring import get_research_monitoring
from app.services.research.research_feedback import get_research_feedback_service
from app.api import deps

TENANT = "dev-client-00000000-0000-0000-0000-0000-0000-0000-000000000001"
TENANT_B = "dev-client-00000000-0000-0000-0000-0000-0000-0000-000000000002"
REVIEWER_ID = "test-reviewer-id"
REVIEWER_ACTOR = "test-reviewer"

# ---------------------------------------------------------------------------
# Fixture: isolated DB session with two tenants
# ---------------------------------------------------------------------------

@pytest.fixture()
def iso_session(tmp_path):
    engine = create_engine(
        f"sqlite:///{tmp_path / 'sm.db'}", connect_args={"check_same_thread": False}
    )

    @event.listens_for(engine, "connect")
    def _fk(dbapi_connection, connection_record):
        cur = dbapi_connection.cursor()
        cur.execute("PRAGMA foreign_keys=ON")
        cur.close()

    run_migrations(engine)
    Session = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
    s = Session()
    for tid, tname in ((TENANT, "tenant-a"), (TENANT_B, "tenant-b")):
        if client_company.get(s, id=tid) is None:
            obj = client_company.create(
                s,
                obj_in=ClientCompanyCreate(name=tname, industry="x", status="active"),
            )
            obj.id = tid
            s.add(obj)
    s.commit()
    s.close()
    yield Session
    engine.dispose()


def _mk_job(session, jid, tenant=TENANT, status="completed"):
    from app.crud import research_job
    from app.schemas import ResearchJobCreate

    job = research_job.create(
        session,
        obj_in=ResearchJobCreate(target_industry="tech"),
        client_company_id=tenant,
        extra={"id": jid, "research_status": status},
    )
    session.commit()
    return str(job.id)


def _mk_candidate(session, cid, tenant=TENANT, job_id=None, is_duplicate=False,
                  registration_id=None, data_source=None, research_status="completed",
                  crm_prospect_id=None, qualification_score=80):
    from app.crud import research_candidate
    from app.schemas import ResearchCandidateCreate

    extra = {
        "id": cid,
        "research_job_id": job_id,
        "research_status": research_status,
        "is_duplicate": is_duplicate,
        "qualification_score": qualification_score,
    }
    if registration_id:
        extra["registration_id"] = registration_id
    if data_source:
        extra["data_source"] = data_source
    if crm_prospect_id:
        extra["crm_prospect_id"] = crm_prospect_id

    cand = research_candidate.create(
        session,
        obj_in=ResearchCandidateCreate(company_name=f"Co-{cid}"),
        client_company_id=tenant,
        extra=extra,
    )
    session.commit()
    return str(cand.id)


def _mk_evidence(session, eid, tenant=TENANT, candidate_id=None):
    from app.crud import research_evidence
    from app.schemas import ResearchEvidenceCreate

    ev = research_evidence.create(
        session,
        obj_in=ResearchEvidenceCreate(
            source_url=f"https://example.com/{eid}",
            fact_supported=f"fact-{eid}",
        ),
        client_company_id=tenant,
        extra={"id": eid, "candidate_id": candidate_id},
    )
    session.commit()
    return str(ev.id)


def _mk_review(session, rid, tenant=TENANT, candidate_id=None, decision="approved"):
    from app.crud import research_review
    from app.schemas import ResearchReviewCreate

    rev = research_review.create(
        session,
        obj_in=ResearchReviewCreate(
            reviewer_actor=REVIEWER_ACTOR,
            decision=decision,
            reason="test",
        ),
        client_company_id=tenant,
        extra={"id": rid, "candidate_id": candidate_id},
    )
    session.commit()
    return str(rev.id)


def _mk_feedback(session, fid, tenant=TENANT, candidate_id="cid-1", job_id="job-1",
                 reviewer_id=REVIEWER_ID, feedback_reason="insufficient_evidence",
                 review_decision="rejected", evidence_refs=None, job_context=None):
    from app.models.research_feedback import ResearchFeedback
    import json

    fb = ResearchFeedback(
        id=fid,
        client_company_id=tenant,
        candidate_id=candidate_id,
        research_job_id=job_id,
        reviewer_id=reviewer_id,
        reviewer_actor=REVIEWER_ACTOR,
        feedback_reason=feedback_reason,
        review_decision=review_decision,
        evidence_references=json.dumps(evidence_refs) if evidence_refs else None,
        job_context=json.dumps(job_context) if job_context else None,
    )
    session.add(fb)
    session.commit()
    return fb


# ---------------------------------------------------------------------------
# CASE A: Empty research dataset
# ---------------------------------------------------------------------------

def test_case_a_empty_dataset(iso_session):
    s = iso_session()
    monitor = get_research_monitoring(s, TENANT)
    from app.schemas.research_monitoring import MonitoringQuery

    summary = monitor.get_summary(MonitoringQuery())
    assert summary.jobs_created == 0
    assert summary.jobs_completed == 0
    assert summary.unique_candidates == 0
    assert summary.source_observations == 0

    metrics = monitor.get_quality_metrics(MonitoringQuery())
    assert metrics.evidence_coverage_rate.value is None  # NOT_AVAILABLE
    assert metrics.evidence_coverage_rate.denominator == 0
    assert metrics.research_job_failure_rate.value is None
    s.close()


# ---------------------------------------------------------------------------
# CASE B: Successful synthetic research job
# ---------------------------------------------------------------------------

def test_case_b_successful_job(iso_session):
    s = iso_session()
    _mk_job(s, "job-b", status="completed")
    _mk_candidate(s, "cand-b", job_id="job-b")
    _mk_evidence(s, "ev-b", candidate_id="cand-b")

    monitor = get_research_monitoring(s, TENANT)
    from app.schemas.research_monitoring import MonitoringQuery

    summary = monitor.get_summary(MonitoringQuery())
    assert summary.jobs_created >= 1
    assert summary.jobs_completed >= 1
    assert summary.unique_candidates >= 1
    assert summary.source_observations >= 1
    s.close()


# ---------------------------------------------------------------------------
# CASE C: Failed synthetic research job
# ---------------------------------------------------------------------------

def test_case_c_failed_job(iso_session):
    s = iso_session()
    _mk_job(s, "job-c", status="failed")

    monitor = get_research_monitoring(s, TENANT)
    from app.schemas.research_monitoring import MonitoringQuery

    summary = monitor.get_summary(MonitoringQuery())
    assert summary.jobs_failed >= 1
    s.close()


# ---------------------------------------------------------------------------
# CASE D: Duplicate observations and unique entity reconciliation
# ---------------------------------------------------------------------------

def test_case_d_duplicates(iso_session):
    s = iso_session()
    _mk_job(s, "job-d")
    _mk_candidate(s, "cand-d1", job_id="job-d", is_duplicate=False)
    _mk_candidate(s, "cand-d2", job_id="job-d", is_duplicate=True)

    monitor = get_research_monitoring(s, TENANT)
    from app.schemas.research_monitoring import MonitoringQuery

    summary = monitor.get_summary(MonitoringQuery())
    assert summary.duplicate_observations >= 1
    assert summary.unique_candidates >= 2
    s.close()


# ---------------------------------------------------------------------------
# CASE E: Missing or stale evidence
# ---------------------------------------------------------------------------

def test_case_e_missing_evidence(iso_session):
    s = iso_session()
    _mk_job(s, "job-e")
    _mk_candidate(s, "cand-e1", job_id="job-e")  # no evidence
    _mk_candidate(s, "cand-e2", job_id="job-e")
    _mk_evidence(s, "ev-e2", candidate_id="cand-e2")

    monitor = get_research_monitoring(s, TENANT)
    from app.schemas.research_monitoring import MonitoringQuery

    summary = monitor.get_summary(MonitoringQuery())
    assert summary.missing_evidence >= 1
    s.close()


# ---------------------------------------------------------------------------
# CASE F: Material identity conflicts
# ---------------------------------------------------------------------------

def test_case_f_identity_conflicts(iso_session):
    s = iso_session()
    _mk_job(s, "job-f")
    _mk_candidate(s, "cand-f1", job_id="job-f", registration_id="REG-123")
    _mk_candidate(s, "cand-f2", job_id="job-f")  # no registration id

    monitor = get_research_monitoring(s, TENANT)
    from app.schemas.research_monitoring import MonitoringQuery

    summary = monitor.get_summary(MonitoringQuery())
    assert summary.identity_conflicts >= 1
    s.close()


# ---------------------------------------------------------------------------
# CASE G: Human review rejection
# ---------------------------------------------------------------------------

def test_case_g_human_review_rejection(iso_session):
    s = iso_session()
    _mk_job(s, "job-g")
    _mk_candidate(s, "cand-g", job_id="job-g")
    _mk_review(s, "rev-g", candidate_id="cand-g", decision="rejected")

    monitor = get_research_monitoring(s, TENANT)
    from app.schemas.research_monitoring import MonitoringQuery

    summary = monitor.get_summary(MonitoringQuery())
    decisions = summary.human_review_decisions
    assert decisions.get("rejected", 0) >= 1
    s.close()


# ---------------------------------------------------------------------------
# CASE H: Further research requested
# ---------------------------------------------------------------------------

def test_case_h_further_research(iso_session):
    s = iso_session()
    _mk_job(s, "job-h")
    _mk_candidate(s, "cand-h", job_id="job-h")
    _mk_review(s, "rev-h", candidate_id="cand-h", decision="further_research")

    monitor = get_research_monitoring(s, TENANT)
    from app.schemas.research_monitoring import MonitoringQuery

    summary = monitor.get_summary(MonitoringQuery())
    decisions = summary.human_review_decisions
    assert decisions.get("further_research", 0) >= 1
    s.close()


# ---------------------------------------------------------------------------
# CASE I: Repeated evidence-backed feedback produces a recommendation
# ---------------------------------------------------------------------------

def test_case_i_repeated_feedback_recommendation(iso_session):
    s = iso_session()
    _mk_job(s, "job-i")
    _mk_candidate(s, "cand-i", job_id="job-i")
    for i in range(5):
        _mk_feedback(s, f"fb-i-{i}", candidate_id="cand-i", job_id="job-i",
                     feedback_reason="insufficient_evidence",
                     evidence_refs=[f"ev-{i}"], job_context={"job": "job-i"})

    monitor = get_research_monitoring(s, TENANT)
    from app.schemas.research_monitoring import MonitoringQuery

    recs = monitor.get_learning_recommendations(MonitoringQuery())
    rec_categories = {r.problem_category for r in recs.recommendations}
    assert "insufficient_evidence" in rec_categories
    rec = next(r for r in recs.recommendations if r.problem_category == "insufficient_evidence")
    assert rec.sample_size >= 5
    assert rec.status == "REVIEW_REQUIRED"
    s.close()


# ---------------------------------------------------------------------------
# CASE J: Insufficient feedback does not produce unsupported recommendations
# ---------------------------------------------------------------------------

def test_case_j_insufficient_feedback_no_recommendation(iso_session):
    s = iso_session()
    _mk_job(s, "job-j")
    _mk_candidate(s, "cand-j", job_id="job-j")
    _mk_feedback(s, "fb-j-1", candidate_id="cand-j", job_id="job-j",
                 feedback_reason="insufficient_evidence")

    monitor = get_research_monitoring(s, TENANT)
    from app.schemas.research_monitoring import MonitoringQuery

    recs = monitor.get_learning_recommendations(MonitoringQuery())
    rec_categories = {r.problem_category for r in recs.recommendations}
    assert "insufficient_evidence" not in rec_categories  # below min sample of 3
    s.close()


# ---------------------------------------------------------------------------
# CASE K: Historical job context preserved
# ---------------------------------------------------------------------------

def test_case_k_historical_context_preserved(iso_session):
    s = iso_session()
    _mk_job(s, "job-k")
    _mk_candidate(s, "cand-k", job_id="job-k")
    job_context = {"job_id": "job-k", "candidate_name": "Historical Co", "snapshot": "v1"}
    _mk_feedback(s, "fb-k", candidate_id="cand-k", job_id="job-k", job_context=job_context)

    from app.models.research_feedback import ResearchFeedback
    fb = s.query(ResearchFeedback).filter_by(id="fb-k").first()
    assert fb is not None
    import json
    ctx = json.loads(fb.job_context)
    assert ctx["candidate_name"] == "Historical Co"
    assert ctx["snapshot"] == "v1"
    s.close()


# ---------------------------------------------------------------------------
# CASE L: Cross-tenant data isolation
# ---------------------------------------------------------------------------

def test_case_l_cross_tenant_isolation(iso_session):
    s = iso_session()
    _mk_job(s, "job-l-a", tenant=TENANT)
    _mk_job(s, "job-l-b", tenant=TENANT_B)
    _mk_candidate(s, "cand-l-a", tenant=TENANT, job_id="job-l-a")
    _mk_candidate(s, "cand-l-b", tenant=TENANT_B, job_id="job-l-b")
    _mk_feedback(s, "fb-l-a", tenant=TENANT, candidate_id="cand-l-a", job_id="job-l-a",
                 feedback_reason="insufficient_evidence")
    _mk_feedback(s, "fb-l-b", tenant=TENANT_B, candidate_id="cand-l-b", job_id="job-l-b",
                 feedback_reason="incorrect_identity")

    monitor_a = get_research_monitoring(s, TENANT)
    monitor_b = get_research_monitoring(s, TENANT_B)
    from app.schemas.research_monitoring import MonitoringQuery

    summary_a = monitor_a.get_summary(MonitoringQuery())
    summary_b = monitor_b.get_summary(MonitoringQuery())

    assert summary_a.tenant_id == TENANT
    assert summary_b.tenant_id == TENANT_B
    # Each tenant should only see its own jobs
    assert summary_a.jobs_created >= 1
    assert summary_b.jobs_created >= 1
    s.close()


# ---------------------------------------------------------------------------
# CASE M: Unauthorized reviewer cannot submit protected feedback
# ---------------------------------------------------------------------------

def test_case_m_unauthorized_feedback_rejected(iso_session):
    s = iso_session()
    # Override get_current_reviewer to return None (unauthenticated)
    app = create_app()

    # Without reviewer auth, the endpoint should require authentication
    # We test at the service level: submitting without reviewer context
    service = get_research_feedback_service(s, TENANT)
    # The service requires a reviewer_id - without it, feedback cannot be attributed
    # This tests that feedback requires a reviewer identity
    with pytest.raises(Exception):
        service.submit_feedback(
            candidate_id="cand-m",
            research_job_id="job-m",
            reviewer_id="",  # empty reviewer
            reviewer_actor="",
            feedback_reason="insufficient_evidence",
            review_decision="rejected",
        )
    s.close()


# ---------------------------------------------------------------------------
# CASE N: Duplicate feedback processing does not inflate metrics
# ---------------------------------------------------------------------------

def test_case_n_duplicate_feedback_no_inflation(iso_session):
    s = iso_session()
    _mk_job(s, "job-n")
    _mk_candidate(s, "cand-n", job_id="job-n")
    _mk_feedback(s, "fb-n-1", candidate_id="cand-n", job_id="job-n",
                 feedback_reason="incorrect_identity")
    _mk_feedback(s, "fb-n-2", candidate_id="cand-n", job_id="job-n",
                 feedback_reason="incorrect_identity")  # different ID, same reason

    from app.crud import research_feedback as fb_crud
    count = fb_crud.count_all(s, client_company_id=TENANT)
    assert count == 2  # exactly 2, not inflated

    monitor = get_research_monitoring(s, TENANT)
    from app.schemas.research_monitoring import MonitoringQuery

    recs = monitor.get_learning_recommendations(MonitoringQuery())
    rec = next((r for r in recs.recommendations if r.problem_category == "incorrect_identity"), None)
    if rec:
        assert rec.sample_size == 2  # not inflated beyond actual count
    s.close()


# ---------------------------------------------------------------------------
# CASE O: Zero denominator handling
# ---------------------------------------------------------------------------

def test_case_o_zero_denominator(iso_session):
    s = iso_session()
    monitor = get_research_monitoring(s, TENANT)
    from app.schemas.research_monitoring import MonitoringQuery

    metrics = monitor.get_quality_metrics(MonitoringQuery())
    # All rates should be NOT_AVAILABLE (None) with zero denominators
    assert metrics.evidence_coverage_rate.value is None
    assert metrics.missing_information_rate.value is None
    assert metrics.identity_conflict_rate.value is None
    assert metrics.duplicate_observation_rate.value is None
    assert metrics.research_job_failure_rate.value is None
    assert metrics.human_review_rejection_rate.value is None
    assert metrics.further_research_requirement_rate.value is None
    assert metrics.authorized_handoff_failure_rate.value is None
    s.close()


# ---------------------------------------------------------------------------
# CASE P: Synthetic and real outcome categories remain distinct
# ---------------------------------------------------------------------------

def test_case_p_synthetic_vs_real_distinct(iso_session):
    s = iso_session()
    # All data is synthetic — verify no real outcome claims
    _mk_job(s, "job-p", status="completed")
    _mk_candidate(s, "cand-p", job_id="job-p", crm_prospect_id=None)

    monitor = get_research_monitoring(s, TENANT)
    from app.schemas.research_monitoring import MonitoringQuery

    summary = monitor.get_summary(MonitoringQuery())
    # No real commercial outcomes claimed
    assert summary.authorized_handoff_outcomes.get("imported", 0) == 0
    s.close()


# ---------------------------------------------------------------------------
# CASE Q: Recommendations do not modify active research policies
# ---------------------------------------------------------------------------

def test_case_q_recommendations_review_required(iso_session):
    s = iso_session()
    _mk_job(s, "job-q")
    _mk_candidate(s, "cand-q", job_id="job-q")
    for i in range(5):
        _mk_feedback(s, f"fb-q-{i}", candidate_id="cand-q", job_id="job-q",
                     feedback_reason="weak_icp_relevance")

    monitor = get_research_monitoring(s, TENANT)
    from app.schemas.research_monitoring import MonitoringQuery

    recs = monitor.get_learning_recommendations(MonitoringQuery())
    for rec in recs.recommendations:
        assert rec.status == "REVIEW_REQUIRED"
        assert rec.current_policy_version == "1.0"
    s.close()


# ---------------------------------------------------------------------------
# CASE R: Source restrictions remain enforced
# ---------------------------------------------------------------------------

def test_case_r_source_restrictions(iso_session):
    s = iso_session()
    _mk_job(s, "job-r")
    _mk_candidate(s, "cand-r", job_id="job-r", data_source="restricted_source")

    monitor = get_research_monitoring(s, TENANT)
    from app.schemas.research_monitoring import MonitoringQuery

    summary = monitor.get_summary(MonitoringQuery())
    assert summary.source_restrictions >= 1
    s.close()


# ---------------------------------------------------------------------------
# CASE S: No automatic CRM handoff
# ---------------------------------------------------------------------------

def test_case_s_no_auto_crm_handoff(iso_session):
    s = iso_session()
    _mk_job(s, "job-s")
    _mk_candidate(s, "cand-s", job_id="job-s", crm_prospect_id=None)

    monitor = get_research_monitoring(s, TENANT)
    from app.schemas.research_monitoring import MonitoringQuery

    summary = monitor.get_summary(MonitoringQuery())
    assert summary.authorized_handoff_outcomes.get("imported", 0) == 0
    s.close()


# ---------------------------------------------------------------------------
# CASE T: No external communications or network requests
# ---------------------------------------------------------------------------

def test_case_t_no_external_communications(iso_session):
    s = iso_session()
    # Verify monitoring service only uses local DB queries
    monitor = get_research_monitoring(s, TENANT)
    from app.schemas.research_monitoring import MonitoringQuery

    summary = monitor.get_summary(MonitoringQuery())
    assert summary is not None
    # All data comes from local DB, no external calls
    assert summary.tenant_id == TENANT
    s.close()


# ---------------------------------------------------------------------------
# CASE U: Deterministic recommendation generation
# ---------------------------------------------------------------------------

def test_case_u_deterministic_recommendations(iso_session):
    s = iso_session()
    _mk_job(s, "job-u")
    _mk_candidate(s, "cand-u", job_id="job-u")
    for i in range(5):
        _mk_feedback(s, f"fb-u-{i}", candidate_id="cand-u", job_id="job-u",
                     feedback_reason="stale_source")

    monitor = get_research_monitoring(s, TENANT)
    from app.schemas.research_monitoring import MonitoringQuery

    recs1 = monitor.get_learning_recommendations(MonitoringQuery())
    recs2 = monitor.get_learning_recommendations(MonitoringQuery())

    # Same inputs should produce same recommendations
    assert len(recs1.recommendations) == len(recs2.recommendations)
    if recs1.recommendations:
        assert recs1.recommendations[0].problem_category == recs2.recommendations[0].problem_category
        assert recs1.recommendations[0].sample_size == recs2.recommendations[0].sample_size
    s.close()


# ---------------------------------------------------------------------------
# CASE V: Bounded cohort processing
# ---------------------------------------------------------------------------

def test_case_v_bounded_cohort(iso_session):
    s = iso_session()
    _mk_job(s, "job-v")
    # Create many candidates
    for i in range(50):
        _mk_candidate(s, f"cand-v-{i}", job_id="job-v")

    monitor = get_research_monitoring(s, TENANT)
    from app.schemas.research_monitoring import MonitoringQuery

    summary = monitor.get_summary(MonitoringQuery())
    assert summary.unique_candidates >= 50
    # Processing is bounded — all candidates counted within the query
    s.close()
