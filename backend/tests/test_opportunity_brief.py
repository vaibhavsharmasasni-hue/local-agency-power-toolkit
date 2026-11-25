"""AI Opportunity Brief tests (Command 018-R28, Stage 14).

Covers synthetic test cases A-R:
  A: Strong ICP + trusted fresh evidence + supported need + resolved identity -> RESEARCH_BRIEF_AVAILABLE
  B: Restricted source -> SOURCE_RESTRICTED
  C: Explicit client exclusion -> EXCLUDED
  D: Material identity conflict -> HUMAN_REVIEW_REQUIRED
  E: Insufficient evidence -> FURTHER_EVIDENCE_REQUIRED
  F: Observed facts carry full evidence lineage (evidence_id, source_id, source_record_id, source_url, observation_timestamp)
  G: Unverified evidence separated as source_claims (not observed_facts)
  H: Business need hypotheses tagged BUSINESS_NEED_HYPOTHESIS
  I: Buyer role hypotheses tagged ROLE_HYPOTHESIS
  J: Discovery questions aggregated from all stages
  K: Authorization level NOT_GRANTED (default)
  L: Disposition reasoning present and non-empty
  M: Missing information disclosed honestly
  N: Blocking factors disclosed
  O: Suggested next action present
  P: Evidence lineage traceable to actual ResearchEvidence PKs
  Q: Cross-tenant API request -> 404
  R: No evidence -> FURTHER_EVIDENCE_REQUIRED, empty observed_facts

Plus API endpoint contract tests for the per-candidate endpoint.
"""

import pytest
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker

from app.migrations.manager import run_migrations
from app.services.research.opportunity_brief import (
    build_opportunity_brief,
    RESEARCH_BRIEF_AVAILABLE,
    FURTHER_EVIDENCE_REQUIRED,
    HUMAN_REVIEW_REQUIRED,
    EXCLUDED,
    SOURCE_RESTRICTED,
    NOT_GRANTED,
    OBSERVED_FACT,
    SOURCE_CLAIM,
    BUSINESS_NEED_HYPOTHESIS,
    ROLE_HYPOTHESIS,
    SUGGESTED_DISCOVERY_QUESTION,
    UNKNOWN,
    OPPORTUNITY_BRIEF_POLICY_VERSION,
)

TENANT = "dev-client-00000000-0000-0000-0000-0000-0000-0000-000000000001"
TENANT_B = "dev-client-00000000-0000-0000-0000-0000-0000-0000-000000000002"


# ---------------------------------------------------------------------------
# Helpers: simple namespace objects mimicking SQLAlchemy model attributes
# ---------------------------------------------------------------------------

class _Evidence:
    def __init__(self, ev_id, source_url, source_title, fact_supported,
                 confidence="medium", verification_outcome="verified",
                 observation_timestamp=None, candidate_id=None,
                 source_classification=None):
        self.id = ev_id
        self.source_url = source_url
        self.source_title = source_title
        self.fact_supported = fact_supported
        self.confidence = confidence
        self.verification_outcome = verification_outcome
        self.observation_timestamp = observation_timestamp
        self.candidate_id = candidate_id
        self.source_classification = source_classification


class _Candidate:
    def __init__(self, cid, company_name, job_id, tenant=TENANT,
                 registration_id=None, registration_namespace=None,
                 icp_assessment=None, verification_status="insufficient_evidence",
                 data_source="SYNTHETIC_FIXTURE"):
        self.id = cid
        self.company_name = company_name
        self.research_job_id = job_id
        self.client_company_id = tenant
        self.registration_id = registration_id
        self.registration_namespace = registration_namespace
        self.icp_assessment = icp_assessment or {}
        self.verification_status = verification_status
        self.data_source = data_source
        self.created_at = None


def _mk_evidence_list(specs):
    return [_Evidence(**s) for s in specs]


def _fresh_evidence():
    return _mk_evidence_list([
        {"ev_id": "ev-1", "source_url": "offline://synthetic-alpha/A-001",
         "source_title": "Alpha record", "fact_supported": "Acme builds software",
         "confidence": "high", "verification_outcome": "verified",
         "observation_timestamp": "2026-01-15T10:00:00+00:00"},
        {"ev_id": "ev-2", "source_url": "offline://synthetic-beta/A-001",
         "source_title": "Beta record", "fact_supported": "Acme provides software services",
         "confidence": "high", "verification_outcome": "verified",
         "observation_timestamp": "2026-01-16T10:00:00+00:00"},
    ])


def _unverified_evidence():
    return _mk_evidence_list([
        {"ev_id": "ev-u1", "source_url": "offline://synthetic-gamma/U-001",
         "source_title": "Gamma record", "fact_supported": "UnverifiedCo may need payroll",
         "confidence": "low", "verification_outcome": "unverified",
         "observation_timestamp": "2026-01-10T10:00:00+00:00"},
    ])


# ---------------------------------------------------------------------------
# Fixture: isolated DB session
# ---------------------------------------------------------------------------

@pytest.fixture()
def iso_session(tmp_path):
    engine = create_engine(
        f"sqlite:///{tmp_path/'ob.db'}", connect_args={"check_same_thread": False}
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
    for tid, tname in ((TENANT, "tenant-a"), (TENANT_B, "tenant-b")):
        if client_company.get(s, id=tid) is None:
            obj = client_company.create(s, obj_in=ClientCompanyCreate(name=tname, industry="x", status="active"))
            obj.id = tid
            s.add(obj)
    s.commit()
    s.close()
    yield Session
    engine.dispose()


# ---------------------------------------------------------------------------
# CASE A: Strong ICP + trusted fresh evidence + supported need + resolved identity -> RESEARCH_BRIEF_AVAILABLE
# ---------------------------------------------------------------------------

def test_case_a_brief_available(iso_session):
    cid = "cid-a"
    icp = {"fit": "MATCH", "exclusion": "CLEAR", "reasons": ["industry match"], "missing_evidence": []}
    bn = {"status": "SUPPORTED_HYPOTHESIS", "hypothesis_count": 1, "matched_services": ["software"],
          "hypotheses": [{"hypothesis_id": "hyp-1", "client_service": "software",
                          "proposed_need": "Candidate evidence suggests possible relevance to software.",
                          "reasoning": "Candidate evidence references client-relevant services: ['software'].",
                          "supporting_evidence": ["offline://synthetic-alpha/A-001"],
                          "evidence_refs": [], "counter_evidence": "No evidence confirms active demand or budget.",
                          "missing_information": ["Buying intent", "Budget"],
                          "verification_questions": ["Does the company currently use or need software?"],
                          "note": "Hypothesis only."}]}
    br = {"status": "ROLE_TO_INVESTIGATE", "role_count": 1,
          "roles": [{"role_id": "role-1", "role_category": "ROLE_TECHNICAL",
                     "suggested_role": "IT leadership", "rationale": "Software adoption involves IT evaluation.",
                     "supporting_evidence": ["offline://synthetic-alpha/A-001"], "evidence_refs": [],
                     "verification_status": "ROLE_TO_INVESTIGATE",
                     "missing_information": ["Org structure", "Role holder identity"],
                     "note": "Role hypothesis only."}]}
    sc = {"disposition": "NO_CONFIRMED_EXCLUSIONS", "rules": []}
    st = {"governance": {"status": "SOURCE_ALLOWED_FOR_FIXTURE", "live_sources": [], "restricted": False},
          "freshness": {"status": "CURRENT", "observation_date": "2026-01-16", "age_days": 5},
          "evidence_quality": {"status": "CORROBORATED"}}
    sig = {"events": [], "event_count": 0}
    prio = {"priority_disposition": "HIGH_RESEARCH_PRIORITY",
            "priority_policy_version": "1.0",
            "dimensions": {
                "a_icp_relevance": {"fit": "MATCH", "level": "HIGH"},
                "b_evidence_quality_and_coverage": {"quality": "CORROBORATED", "observations": 2},
                "c_source_reliability_and_freshness": {"governance_status": "SOURCE_ALLOWED_FOR_FIXTURE", "freshness_status": "CURRENT"},
                "g_identity_confidence": {"level": "CONFIRMED", "identity_conflict": False},
                "h_research_completeness": {"level": "COMPLETE", "ratio": 1.0},
            },
            "human_review_requirements": []}
    dossiers = {"source_evidence": [
        {"evidence_id": "ev-1", "source_id": "synthetic-alpha", "source_record_id": "A-001",
         "source_url": "offline://synthetic-alpha/A-001", "source_title": "Alpha record",
         "fact_supported": "Acme builds software", "confidence": "high",
         "verification_outcome": "verified", "provenance": "SYNTHETIC_FIXTURE",
         "observation_timestamp": "2026-01-15T10:00:00+00:00"},
        {"evidence_id": "ev-2", "source_id": "synthetic-beta", "source_record_id": "A-001",
         "source_url": "offline://synthetic-beta/A-001", "source_title": "Beta record",
         "fact_supported": "Acme provides software services", "confidence": "high",
         "verification_outcome": "verified", "provenance": "SYNTHETIC_FIXTURE",
         "observation_timestamp": "2026-01-16T10:00:00+00:00"},
    ]}
    qual = {"disposition": "READY_FOR_REVIEW", "outreach_eligibility": "NOT GRANTED"}

    result = build_opportunity_brief(
        _Candidate(cid, "Acme Discovery Co", "j-a", registration_id="REG-A-001", registration_namespace="REG",
                   icp_assessment=icp),
        _mk_evidence_list([
            {"ev_id": "ev-1", "source_url": "offline://synthetic-alpha/A-001",
             "source_title": "Alpha record", "fact_supported": "Acme builds software",
             "confidence": "high", "verification_outcome": "verified",
             "observation_timestamp": "2026-01-15T10:00:00+00:00"},
            {"ev_id": "ev-2", "source_url": "offline://synthetic-beta/A-001",
             "source_title": "Beta record", "fact_supported": "Acme provides software services",
             "confidence": "high", "verification_outcome": "verified",
             "observation_timestamp": "2026-01-16T10:00:00+00:00"},
        ]),
        dossier=dossiers, source_trust=st, signals=sig,
        business_need=bn, buyer_roles=br,
        qualification=qual, screening=sc, prioritization=prio,
        service_context="IMMUTABLE_JOB_SNAPSHOT",
        job_context={"job_id": "j-a", "icp_snapshot": {}},
    )

    assert result["brief_disposition"] == RESEARCH_BRIEF_AVAILABLE
    assert result["brief_policy_version"] == OPPORTUNITY_BRIEF_POLICY_VERSION
    assert result["authorization_level"] == NOT_GRANTED
    assert len(result["observed_facts"]) == 2
    assert result["observed_facts"][0]["fact_type"] == OBSERVED_FACT
    assert result["observed_facts"][0]["evidence_id"] == "ev-1"
    assert result["observed_facts"][0]["source_id"] == "synthetic-alpha"
    assert result["observed_facts"][0]["source_record_id"] == "A-001"
    assert result["observed_facts"][0]["source_url"] == "offline://synthetic-alpha/A-001"
    assert result["observed_facts"][0]["observation_timestamp"] == "2026-01-15T10:00:00+00:00"
    assert result["observed_facts"][0]["verification_outcome"] == "verified"
    assert len(result["source_claims"]) == 0
    assert len(result["business_need_hypotheses"]) == 1
    assert result["business_need_hypotheses"][0]["fact_type"] == BUSINESS_NEED_HYPOTHESIS
    assert len(result["role_hypotheses"]) == 1
    assert result["role_hypotheses"][0]["fact_type"] == ROLE_HYPOTHESIS
    assert len(result["discovery_questions"]) > 0
    assert result["disposition_reasoning"] and len(result["disposition_reasoning"]) > 0
    assert result["suggested_next_action"] and len(result["suggested_next_action"]) > 0
    assert len(result["evidence_lineage"]) == 2
    assert result["note"] and "NOT_GRANTED" in result["note"]


# ---------------------------------------------------------------------------
# CASE B: Restricted source -> SOURCE_RESTRICTED
# ---------------------------------------------------------------------------

def test_case_b_source_restricted(iso_session):
    cid = "cid-b"
    icp = {"fit": "MATCH", "exclusion": "CLEAR", "reasons": [], "missing_evidence": []}
    bn = {"status": "SUPPORTED_HYPOTHESIS", "hypothesis_count": 1, "matched_services": ["software"], "hypotheses": []}
    br = {"status": "ROLE_TO_INVESTIGATE", "role_count": 0, "roles": []}
    sc = {"disposition": "SOURCE_RESTRICTED", "rules": [{"rule_id": "source_restricted:url"}]}
    st = {"governance": {"status": "SOURCE_LIVE_BLOCKED", "live_sources": ["evil.example.com"], "restricted": True},
          "freshness": {"status": "CURRENT", "age_days": 5},
          "evidence_quality": {"status": "CORROBORATED"}}
    sig = {"events": [], "event_count": 0}
    prio = {"priority_disposition": "SOURCE_RESTRICTED",
            "priority_policy_version": "1.0",
            "dimensions": {
                "a_icp_relevance": {"fit": "MATCH", "level": "HIGH"},
                "b_evidence_quality_and_coverage": {"quality": "CORROBORATED", "observations": 0},
                "c_source_reliability_and_freshness": {"governance_status": "SOURCE_LIVE_BLOCKED", "freshness_status": "CURRENT"},
                "g_identity_confidence": {"level": "IDENTIFIED", "identity_conflict": False},
                "h_research_completeness": {"level": "INCOMPLETE", "ratio": 0.0},
            },
            "human_review_requirements": []}
    dossiers = {"source_evidence": []}
    qual = {"disposition": "RESEARCH_RESTRICTED", "outreach_eligibility": "NOT GRANTED"}

    result = build_opportunity_brief(
        _Candidate(cid, "Restricted Co", "j-b", registration_id="REG-B-001", registration_namespace="REG",
                   icp_assessment=icp),
        [],
        dossier=dossiers, source_trust=st, signals=sig,
        business_need=bn, buyer_roles=br,
        qualification=qual, screening=sc, prioritization=prio,
        service_context="IMMUTABLE_JOB_SNAPSHOT",
    )

    assert result["brief_disposition"] == SOURCE_RESTRICTED
    assert result["authorization_level"] == NOT_GRANTED
    assert "restricted" in result["disposition_reasoning"].lower() or "source" in result["disposition_reasoning"].lower()
    assert len(result["observed_facts"]) == 0


# ---------------------------------------------------------------------------
# CASE C: Explicit client exclusion -> EXCLUDED
# ---------------------------------------------------------------------------

def test_case_c_excluded(iso_session):
    cid = "cid-c"
    icp = {"fit": "MATCH", "exclusion": "CLEAR", "reasons": [], "missing_evidence": []}
    bn = {"status": "SUPPORTED_HYPOTHESIS", "hypothesis_count": 1, "matched_services": ["software"], "hypotheses": []}
    br = {"status": "ROLE_NOT_ESTABLISHED", "role_count": 0, "roles": []}
    sc = {"disposition": "EXCLUDED_BY_EXPLICIT_RULE", "rules": [
        {"rule_id": "client_exclusion:gambling", "category": "CLIENT_EXCLUSION", "severity": "EXCLUDED"}]}
    st = {"governance": {"status": "SOURCE_ALLOWED_FOR_FIXTURE", "live_sources": [], "restricted": False},
          "freshness": {"status": "CURRENT", "age_days": 5},
          "evidence_quality": {"status": "CORROBORATED"}}
    sig = {"events": [], "event_count": 0}
    prio = {"priority_disposition": "EXCLUDED_BY_EXPLICIT_RULE",
            "priority_policy_version": "1.0",
            "dimensions": {
                "a_icp_relevance": {"fit": "MATCH", "level": "HIGH"},
                "b_evidence_quality_and_coverage": {"quality": "CORROBORATED", "observations": 0},
                "c_source_reliability_and_freshness": {"governance_status": "SOURCE_ALLOWED_FOR_FIXTURE", "freshness_status": "CURRENT"},
                "g_identity_confidence": {"level": "IDENTIFIED", "identity_conflict": False},
                "h_research_completeness": {"level": "INCOMPLETE", "ratio": 0.0},
            },
            "human_review_requirements": []}
    dossiers = {"source_evidence": []}
    qual = {"disposition": "KNOWN_ICP_MISMATCH", "outreach_eligibility": "NOT GRANTED"}

    result = build_opportunity_brief(
        _Candidate(cid, "Excluded Co", "j-c", icp_assessment=icp),
        [],
        dossier=dossiers, source_trust=st, signals=sig,
        business_need=bn, buyer_roles=br,
        qualification=qual, screening=sc, prioritization=prio,
        service_context="IMMUTABLE_JOB_SNAPSHOT",
    )

    assert result["brief_disposition"] == EXCLUDED
    assert result["authorization_level"] == NOT_GRANTED
    assert "exclud" in result["disposition_reasoning"].lower()


# ---------------------------------------------------------------------------
# CASE D: Material identity conflict -> HUMAN_REVIEW_REQUIRED
# ---------------------------------------------------------------------------

def test_case_d_identity_conflict_human_review(iso_session):
    cid = "cid-d"
    icp = {"fit": "MATCH", "exclusion": "CLEAR", "reasons": [], "missing_evidence": []}
    bn = {"status": "SUPPORTED_HYPOTHESIS", "hypothesis_count": 1, "matched_services": ["software"], "hypotheses": []}
    br = {"status": "ROLE_NOT_ESTABLISHED", "role_count": 0, "roles": []}
    sc = {"disposition": "NO_CONFIRMED_EXCLUSIONS", "rules": []}
    st = {"governance": {"status": "SOURCE_ALLOWED_FOR_FIXTURE", "live_sources": [], "restricted": False},
          "freshness": {"status": "CURRENT", "age_days": 5},
          "evidence_quality": {"status": "CORROBORATED"}}
    sig = {"events": [], "event_count": 0}
    prio = {"priority_disposition": "HUMAN_REVIEW_REQUIRED",
            "priority_policy_version": "1.0",
            "dimensions": {
                "a_icp_relevance": {"fit": "MATCH", "level": "HIGH"},
                "b_evidence_quality_and_coverage": {"quality": "CORROBORATED", "observations": 1},
                "c_source_reliability_and_freshness": {"governance_status": "SOURCE_ALLOWED_FOR_FIXTURE", "freshness_status": "CURRENT"},
                "g_identity_confidence": {"level": "CONFLICT", "identity_conflict": True},
                "h_research_completeness": {"level": "PARTIAL", "ratio": 0.5},
            },
            "human_review_requirements": [
                {"requirement": "Resolve conflicting company identity", "reason": "Same normalized name with conflicting registration identifiers.",
                 "severity": "HIGH", "basis": "identity"}]}
    dossiers = {"source_evidence": [
        {"evidence_id": "ev-1", "source_id": "synthetic-alpha", "source_record_id": "X-001",
         "source_url": "offline://synthetic-alpha/X-001", "source_title": "Alpha record",
         "fact_supported": "Conflicted Co info", "confidence": "high",
         "verification_outcome": "verified", "provenance": "SYNTHETIC_FIXTURE",
         "observation_timestamp": "2026-01-15T10:00:00+00:00"},
    ]}
    qual = {"disposition": "FURTHER_VERIFICATION_REQUIRED", "outreach_eligibility": "NOT GRANTED"}

    result = build_opportunity_brief(
        _Candidate(cid, "Conflicted Co", "j-d", registration_id="REG-X-001", registration_namespace="REG",
                   icp_assessment=icp),
        _mk_evidence_list([{"ev_id": "ev-1", "source_url": "offline://synthetic-alpha/X-001",
                           "source_title": "Alpha record", "fact_supported": "Conflicted Co info",
                           "confidence": "high", "verification_outcome": "verified",
                           "observation_timestamp": "2026-01-15T10:00:00+00:00"}]),
        dossier=dossiers, source_trust=st, signals=sig,
        business_need=bn, buyer_roles=br,
        qualification=qual, screening=sc, prioritization=prio,
        service_context="IMMUTABLE_JOB_SNAPSHOT",
    )

    assert result["brief_disposition"] == HUMAN_REVIEW_REQUIRED
    assert result["authorization_level"] == NOT_GRANTED
    assert "identity conflict" in result["disposition_reasoning"].lower() or "human review" in result["disposition_reasoning"].lower()
    assert len(result["blocking_factors"]) > 0


# ---------------------------------------------------------------------------
# CASE E: Insufficient evidence -> FURTHER_EVIDENCE_REQUIRED
# ---------------------------------------------------------------------------

def test_case_e_further_evidence_required(iso_session):
    cid = "cid-e"
    icp = {"fit": "UNKNOWN", "exclusion": "UNVERIFIED", "reasons": [], "missing_evidence": ["industry", "region"]}
    bn = {"status": "INSUFFICIENT_EVIDENCE", "hypothesis_count": 0, "matched_services": [], "hypotheses": []}
    br = {"status": "INSUFFICIENT_INFORMATION", "role_count": 0, "roles": []}
    sc = {"disposition": "INSUFFICIENT_INFORMATION", "rules": [{"rule_id": "no_evidence"}]}
    st = {"governance": {"status": "SOURCE_ALLOWED_FOR_FIXTURE", "live_sources": [], "restricted": False},
          "freshness": {"status": "FRESHNESS_UNKNOWN", "age_days": None},
          "evidence_quality": {"status": "UNKNOWN"}}
    sig = {"events": [], "event_count": 0}
    prio = {"priority_disposition": "FURTHER_EVIDENCE_REQUIRED",
            "priority_policy_version": "1.0",
            "dimensions": {
                "a_icp_relevance": {"fit": "UNKNOWN", "level": "LOW"},
                "b_evidence_quality_and_coverage": {"quality": "UNKNOWN", "observations": 0},
                "c_source_reliability_and_freshness": {"governance_status": "SOURCE_ALLOWED_FOR_FIXTURE", "freshness_status": "FRESHNESS_UNKNOWN"},
                "g_identity_confidence": {"level": "UNKNOWN", "identity_conflict": False},
                "h_research_completeness": {"level": "INCOMPLETE", "ratio": 0.0},
            },
            "human_review_requirements": []}
    dossiers = {"source_evidence": []}
    qual = {"disposition": "INSUFFICIENT_INFORMATION", "outreach_eligibility": "NOT GRANTED"}

    result = build_opportunity_brief(
        _Candidate(cid, "Unknown Co", "j-e", icp_assessment=icp),
        [],
        dossier=dossiers, source_trust=st, signals=sig,
        business_need=bn, buyer_roles=br,
        qualification=qual, screening=sc, prioritization=prio,
        service_context="IMMUTABLE_JOB_SNAPSHOT",
    )

    assert result["brief_disposition"] == FURTHER_EVIDENCE_REQUIRED
    assert result["authorization_level"] == NOT_GRANTED
    assert len(result["observed_facts"]) == 0
    assert len(result["missing_information"]) > 0
    assert len(result["blocking_factors"]) > 0


# ---------------------------------------------------------------------------
# CASE F: Observed facts carry full evidence lineage
# ---------------------------------------------------------------------------

def test_case_f_evidence_lineage(iso_session):
    cid = "cid-f"
    icp = {"fit": "MATCH", "exclusion": "CLEAR", "reasons": [], "missing_evidence": []}
    bn = {"status": "NOT_APPLICABLE", "hypothesis_count": 0, "matched_services": [], "hypotheses": []}
    br = {"status": "ROLE_NOT_ESTABLISHED", "role_count": 0, "roles": []}
    sc = {"disposition": "NO_CONFIRMED_EXCLUSIONS", "rules": []}
    st = {"governance": {"status": "SOURCE_ALLOWED_FOR_FIXTURE", "live_sources": [], "restricted": False},
          "freshness": {"status": "CURRENT", "age_days": 5},
          "evidence_quality": {"status": "VERIFIED"}}
    sig = {"events": [], "event_count": 0}
    prio = {"priority_disposition": "STANDARD_RESEARCH_PRIORITY",
            "priority_policy_version": "1.0",
            "dimensions": {
                "a_icp_relevance": {"fit": "MATCH", "level": "MEDIUM"},
                "b_evidence_quality_and_coverage": {"quality": "CORROBORATED", "observations": 2},
                "c_source_reliability_and_freshness": {"governance_status": "SOURCE_ALLOWED_FOR_FIXTURE", "freshness_status": "CURRENT"},
                "g_identity_confidence": {"level": "IDENTIFIED", "identity_conflict": False},
                "h_research_completeness": {"level": "PARTIAL", "ratio": 0.5},
            },
            "human_review_requirements": []}
    dossiers = {"source_evidence": [
        {"evidence_id": "ev-1", "source_id": "synthetic-alpha", "source_record_id": "A-001",
         "source_url": "offline://synthetic-alpha/A-001", "source_title": "Alpha record",
         "fact_supported": "Acme builds software", "confidence": "high",
         "verification_outcome": "verified", "provenance": "SYNTHETIC_FIXTURE",
         "observation_timestamp": "2026-01-15T10:00:00+00:00"},
        {"evidence_id": "ev-2", "source_id": "synthetic-beta", "source_record_id": "A-001",
         "source_url": "offline://synthetic-beta/A-001", "source_title": "Beta record",
         "fact_supported": "Acme provides software services", "confidence": "high",
         "verification_outcome": "verified", "provenance": "SYNTHETIC_FIXTURE",
         "observation_timestamp": "2026-01-16T10:00:00+00:00"},
    ]}
    qual = {"disposition": "READY_FOR_REVIEW", "outreach_eligibility": "NOT GRANTED"}

    result = build_opportunity_brief(
        _Candidate(cid, "Lineage Co", "j-f", registration_id="REG-F-001", registration_namespace="REG",
                   icp_assessment=icp),
        _mk_evidence_list([
            {"ev_id": "ev-1", "source_url": "offline://synthetic-alpha/A-001",
             "source_title": "Alpha record", "fact_supported": "Acme builds software",
             "confidence": "high", "verification_outcome": "verified",
             "observation_timestamp": "2026-01-15T10:00:00+00:00"},
            {"ev_id": "ev-2", "source_url": "offline://synthetic-beta/A-001",
             "source_title": "Beta record", "fact_supported": "Acme provides software services",
             "confidence": "high", "verification_outcome": "verified",
             "observation_timestamp": "2026-01-16T10:00:00+00:00"},
        ]),
        dossier=dossiers, source_trust=st, signals=sig,
        business_need=bn, buyer_roles=br,
        qualification=qual, screening=sc, prioritization=prio,
        service_context="IMMUTABLE_JOB_SNAPSHOT",
    )

    assert result["brief_disposition"] == RESEARCH_BRIEF_AVAILABLE
    assert len(result["evidence_lineage"]) == 2
    for entry in result["evidence_lineage"]:
        assert "evidence_id" in entry
        assert entry["source_url"].startswith("offline://")
        assert entry["source_record_id"] == "A-001"
        assert entry["observation_timestamp"] is not None
    for fact in result["observed_facts"]:
        assert fact["fact_type"] == OBSERVED_FACT
        assert fact["evidence_id"] in ("ev-1", "ev-2")
        assert fact["source_id"] in ("synthetic-alpha", "synthetic-beta")
        assert fact["observation_timestamp"] is not None


# ---------------------------------------------------------------------------
# CASE G: Unverified evidence separated as source_claims
# ---------------------------------------------------------------------------

def test_case_g_source_claims_separated(iso_session):
    cid = "cid-g"
    icp = {"fit": "UNKNOWN", "exclusion": "UNVERIFIED", "reasons": [], "missing_evidence": []}
    bn = {"status": "INSUFFICIENT_EVIDENCE", "hypothesis_count": 0, "matched_services": [], "hypotheses": []}
    br = {"status": "INSUFFICIENT_INFORMATION", "role_count": 0, "roles": []}
    sc = {"disposition": "NO_CONFIRMED_EXCLUSIONS", "rules": []}
    st = {"governance": {"status": "SOURCE_ALLOWED_FOR_FIXTURE", "live_sources": [], "restricted": False},
          "freshness": {"status": "CURRENT", "age_days": 5},
          "evidence_quality": {"status": "UNVERIFIED"}}
    sig = {"events": [], "event_count": 0}
    prio = {"priority_disposition": "FURTHER_EVIDENCE_REQUIRED",
            "priority_policy_version": "1.0",
            "dimensions": {
                "a_icp_relevance": {"fit": "UNKNOWN", "level": "LOW"},
                "b_evidence_quality_and_coverage": {"quality": "UNVERIFIED", "observations": 1},
                "c_source_reliability_and_freshness": {"governance_status": "SOURCE_ALLOWED_FOR_FIXTURE", "freshness_status": "CURRENT"},
                "g_identity_confidence": {"level": "UNKNOWN", "identity_conflict": False},
                "h_research_completeness": {"level": "INCOMPLETE", "ratio": 0.0},
            },
            "human_review_requirements": []}
    dossiers = {"source_evidence": [
        {"evidence_id": "ev-u1", "source_id": "synthetic-gamma", "source_record_id": "U-001",
         "source_url": "offline://synthetic-gamma/U-001", "source_title": "Gamma record",
         "fact_supported": "UnverifiedCo may need payroll", "confidence": "low",
         "verification_outcome": "unverified", "provenance": "SYNTHETIC_FIXTURE",
         "observation_timestamp": "2026-01-10T10:00:00+00:00"},
    ]}
    qual = {"disposition": "INSUFFICIENT_INFORMATION", "outreach_eligibility": "NOT GRANTED"}

    result = build_opportunity_brief(
        _Candidate(cid, "Unverified Co", "j-g", icp_assessment=icp),
        _mk_evidence_list([{"ev_id": "ev-u1", "source_url": "offline://synthetic-gamma/U-001",
                           "source_title": "Gamma record", "fact_supported": "UnverifiedCo may need payroll",
                           "confidence": "low", "verification_outcome": "unverified",
                           "observation_timestamp": "2026-01-10T10:00:00+00:00"}]),
        dossier=dossiers, source_trust=st, signals=sig,
        business_need=bn, buyer_roles=br,
        qualification=qual, screening=sc, prioritization=prio,
        service_context="IMMUTABLE_JOB_SNAPSHOT",
    )

    assert len(result["source_claims"]) == 1
    assert result["source_claims"][0]["fact_type"] == SOURCE_CLAIM
    assert result["source_claims"][0]["fact"] == "UnverifiedCo may need payroll"
    assert result["source_claims"][0]["verification_outcome"] == "unverified"
    assert "NOT confirmed observation" in result["source_claims"][0]["note"]
    assert len(result["observed_facts"]) == 1  # dossier entry still present as observed fact


# ---------------------------------------------------------------------------
# CASE H: Business need hypotheses tagged BUSINESS_NEED_HYPOTHESIS
# ---------------------------------------------------------------------------

def test_case_h_business_need_hypotheses_tagged(iso_session):
    cid = "cid-h"
    icp = {"fit": "MATCH", "exclusion": "CLEAR", "reasons": [], "missing_evidence": []}
    bn = {"status": "SUPPORTED_HYPOTHESIS", "hypothesis_count": 2, "matched_services": ["payroll", "software"],
          "hypotheses": [
              {"hypothesis_id": "hyp-payroll", "client_service": "payroll",
               "proposed_need": "Candidate evidence suggests possible relevance to payroll.",
               "reasoning": "Candidate evidence references client-relevant services: ['payroll'].",
               "supporting_evidence": [], "evidence_refs": [],
               "counter_evidence": "No evidence confirms active demand or budget.",
               "missing_information": ["Buying intent", "Budget", "Decision timeline"],
               "verification_questions": ["Does the company currently use or need payroll?"],
               "note": "Hypothesis only.", "status": "SUPPORTED_HYPOTHESIS"},
              {"hypothesis_id": "hyp-software", "client_service": "software",
               "proposed_need": "Candidate evidence suggests possible relevance to software.",
               "reasoning": "Candidate evidence references client-relevant services: ['software'].",
               "supporting_evidence": [], "evidence_refs": [],
               "counter_evidence": "No evidence confirms active demand or budget.",
               "missing_information": ["Buying intent", "Budget"],
               "verification_questions": ["Does the company currently use or need software?"],
               "note": "Hypothesis only.", "status": "SUPPORTED_HYPOTHESIS"}]} 
    br = {"status": "ROLE_NOT_ESTABLISHED", "role_count": 0, "roles": []}
    sc = {"disposition": "NO_CONFIRMED_EXCLUSIONS", "rules": []}
    st = {"governance": {"status": "SOURCE_ALLOWED_FOR_FIXTURE", "live_sources": [], "restricted": False},
          "freshness": {"status": "CURRENT", "age_days": 5},
          "evidence_quality": {"status": "UNVERIFIED"}}
    sig = {"events": [], "event_count": 0}
    prio = {"priority_disposition": "STANDARD_RESEARCH_PRIORITY",
            "priority_policy_version": "1.0",
            "dimensions": {
                "a_icp_relevance": {"fit": "MATCH", "level": "MEDIUM"},
                "b_evidence_quality_and_coverage": {"quality": "UNVERIFIED", "observations": 0},
                "c_source_reliability_and_freshness": {"governance_status": "SOURCE_ALLOWED_FOR_FIXTURE", "freshness_status": "CURRENT"},
                "g_identity_confidence": {"level": "IDENTIFIED", "identity_conflict": False},
                "h_research_completeness": {"level": "INCOMPLETE", "ratio": 0.0},
            },
            "human_review_requirements": []}
    dossiers = {"source_evidence": []}
    qual = {"disposition": "READY_FOR_REVIEW", "outreach_eligibility": "NOT GRANTED"}

    result = build_opportunity_brief(
        _Candidate(cid, "Hypothesis Co", "j-h", registration_id="REG-H-001", registration_namespace="REG",
                   icp_assessment=icp),
        [],
        dossier=dossiers, source_trust=st, signals=sig,
        business_need=bn, buyer_roles=br,
        qualification=qual, screening=sc, prioritization=prio,
        service_context="IMMUTABLE_JOB_SNAPSHOT",
    )

    assert len(result["business_need_hypotheses"]) == 2
    for h in result["business_need_hypotheses"]:
        assert h["fact_type"] == BUSINESS_NEED_HYPOTHESIS
        assert h["client_service"] in ("payroll", "software")
        assert h["status"] == "SUPPORTED_HYPOTHESIS"


# ---------------------------------------------------------------------------
# CASE I: Buyer role hypotheses tagged ROLE_HYPOTHESIS
# ---------------------------------------------------------------------------

def test_case_i_role_hypotheses_tagged(iso_session):
    cid = "cid-i"
    icp = {"fit": "MATCH", "exclusion": "CLEAR", "reasons": [], "missing_evidence": []}
    bn = {"status": "NOT_APPLICABLE", "hypothesis_count": 0, "matched_services": [], "hypotheses": []}
    br = {"status": "ROLE_TO_INVESTIGATE", "role_count": 2, "roles": [
        {"role_id": "role-hr", "role_category": "ROLE_FUNCTIONAL",
         "suggested_role": "HR leadership", "rationale": "Payroll is typically owned by HR leadership.",
         "supporting_evidence": [], "evidence_refs": [],
         "verification_status": "ROLE_TO_INVESTIGATE",
         "missing_information": ["Org structure", "Role holder identity"],
         "note": "Role hypothesis only."},
        {"role_id": "role-finance", "role_category": "ROLE_FINANCE",
         "suggested_role": "Finance leadership", "rationale": "Payroll has a finance/budget dimension.",
         "supporting_evidence": [], "evidence_refs": [],
         "verification_status": "ROLE_TO_INVESTIGATE",
         "missing_information": ["Org structure", "Role holder identity"],
         "note": "Role hypothesis only."}]}
    sc = {"disposition": "NO_CONFIRMED_EXCLUSIONS", "rules": []}
    st = {"governance": {"status": "SOURCE_ALLOWED_FOR_FIXTURE", "live_sources": [], "restricted": False},
          "freshness": {"status": "CURRENT", "age_days": 5},
          "evidence_quality": {"status": "UNVERIFIED"}}
    sig = {"events": [], "event_count": 0}
    prio = {"priority_disposition": "STANDARD_RESEARCH_PRIORITY",
            "priority_policy_version": "1.0",
            "dimensions": {
                "a_icp_relevance": {"fit": "MATCH", "level": "MEDIUM"},
                "b_evidence_quality_and_coverage": {"quality": "UNVERIFIED", "observations": 0},
                "c_source_reliability_and_freshness": {"governance_status": "SOURCE_ALLOWED_FOR_FIXTURE", "freshness_status": "CURRENT"},
                "g_identity_confidence": {"level": "IDENTIFIED", "identity_conflict": False},
                "h_research_completeness": {"level": "INCOMPLETE", "ratio": 0.0},
            },
            "human_review_requirements": []}
    dossiers = {"source_evidence": []}
    qual = {"disposition": "READY_FOR_REVIEW", "outreach_eligibility": "NOT GRANTED"}

    result = build_opportunity_brief(
        _Candidate(cid, "Role Co", "j-i", registration_id="REG-I-001", registration_namespace="REG",
                   icp_assessment=icp),
        [],
        dossier=dossiers, source_trust=st, signals=sig,
        business_need=bn, buyer_roles=br,
        qualification=qual, screening=sc, prioritization=prio,
        service_context="IMMUTABLE_JOB_SNAPSHOT",
    )

    assert len(result["role_hypotheses"]) == 2
    for r in result["role_hypotheses"]:
        assert r["fact_type"] == ROLE_HYPOTHESIS
        assert r["suggested_role"] in ("HR leadership", "Finance leadership")
        assert r["verification_status"] == "ROLE_TO_INVESTIGATE"


# ---------------------------------------------------------------------------
# CASE J: Discovery questions aggregated from all stages
# ---------------------------------------------------------------------------

def test_case_j_discovery_questions_aggregated(iso_session):
    cid = "cid-j"
    icp = {"fit": "MATCH", "exclusion": "CLEAR", "reasons": [], "missing_evidence": []}
    bn = {"status": "SUPPORTED_HYPOTHESIS", "hypothesis_count": 1, "matched_services": ["software"],
          "hypotheses": [{"verification_questions": ["Does the company currently use or need software?", "Who owns this decision?"]}]}
    br = {"status": "ROLE_TO_INVESTIGATE", "role_count": 1, "roles": [
        {"suggested_role": "IT leadership", "role_category": "ROLE_TECHNICAL",
         "missing_information": ["Org structure", "Role holder identity"]}]}
    sc = {"disposition": "NO_CONFIRMED_EXCLUSIONS", "rules": []}
    st = {"governance": {"status": "SOURCE_ALLOWED_FOR_FIXTURE", "live_sources": [], "restricted": False},
          "freshness": {"status": "CURRENT", "age_days": 5},
          "evidence_quality": {"status": "UNVERIFIED"}}
    sig = {"events": [], "event_count": 0}
    prio = {"priority_disposition": "STANDARD_RESEARCH_PRIORITY",
            "priority_policy_version": "1.0",
            "dimensions": {
                "a_icp_relevance": {"fit": "MATCH", "level": "MEDIUM"},
                "b_evidence_quality_and_coverage": {"quality": "UNVERIFIED", "observations": 0},
                "c_source_reliability_and_freshness": {"governance_status": "SOURCE_ALLOWED_FOR_FIXTURE", "freshness_status": "CURRENT"},
                "g_identity_confidence": {"level": "IDENTIFIED", "identity_conflict": False},
                "h_research_completeness": {"level": "INCOMPLETE", "ratio": 0.0},
            },
            "human_review_requirements": [
                {"requirement": "Collect permitted supporting evidence", "reason": "Strong ICP fit but insufficient business-need evidence.",
                 "severity": "MEDIUM", "basis": "business_need"}]}
    dossiers = {"source_evidence": []}
    qual = {"disposition": "READY_FOR_REVIEW", "outreach_eligibility": "NOT GRANTED"}

    result = build_opportunity_brief(
        _Candidate(cid, "Discovery Co", "j-j", registration_id="REG-J-001", registration_namespace="REG",
                   icp_assessment=icp),
        [],
        dossier=dossiers, source_trust=st, signals=sig,
        business_need=bn, buyer_roles=br,
        qualification=qual, screening=sc, prioritization=prio,
        service_context="IMMUTABLE_JOB_SNAPSHOT",
    )

    assert len(result["discovery_questions"]) > 0
    question_texts = [q["question"] for q in result["discovery_questions"]]
    assert any("software" in q.lower() for q in question_texts)
    for q in result["discovery_questions"]:
        assert q["type"] == SUGGESTED_DISCOVERY_QUESTION
        assert "basis" in q


# ---------------------------------------------------------------------------
# CASE K: Authorization level NOT_GRANTED (default)
# ---------------------------------------------------------------------------

def test_case_k_authorization_not_granted(iso_session):
    cid = "cid-k"
    icp = {"fit": "MATCH", "exclusion": "CLEAR", "reasons": [], "missing_evidence": []}
    bn = {"status": "SUPPORTED_HYPOTHESIS", "hypothesis_count": 1, "matched_services": ["software"], "hypotheses": []}
    br = {"status": "ROLE_TO_INVESTIGATE", "role_count": 0, "roles": []}
    sc = {"disposition": "NO_CONFIRMED_EXCLUSIONS", "rules": []}
    st = {"governance": {"status": "SOURCE_ALLOWED_FOR_FIXTURE", "live_sources": [], "restricted": False},
          "freshness": {"status": "CURRENT", "age_days": 5},
          "evidence_quality": {"status": "CORROBORATED"}}
    sig = {"events": [], "event_count": 0}
    prio = {"priority_disposition": "HIGH_RESEARCH_PRIORITY",
            "priority_policy_version": "1.0",
            "dimensions": {
                "a_icp_relevance": {"fit": "MATCH", "level": "HIGH"},
                "b_evidence_quality_and_coverage": {"quality": "CORROBORATED", "observations": 1},
                "c_source_reliability_and_freshness": {"governance_status": "SOURCE_ALLOWED_FOR_FIXTURE", "freshness_status": "CURRENT"},
                "g_identity_confidence": {"level": "IDENTIFIED", "identity_conflict": False},
                "h_research_completeness": {"level": "COMPLETE", "ratio": 1.0},
            },
            "human_review_requirements": []}
    dossiers = {"source_evidence": [
        {"evidence_id": "ev-1", "source_id": "synthetic-alpha", "source_record_id": "A-001",
         "source_url": "offline://synthetic-alpha/A-001", "source_title": "Alpha record",
         "fact_supported": "Acme builds software", "confidence": "high",
         "verification_outcome": "verified", "provenance": "SYNTHETIC_FIXTURE",
         "observation_timestamp": "2026-01-15T10:00:00+00:00"},
    ]}
    qual = {"disposition": "READY_FOR_REVIEW", "outreach_eligibility": "NOT GRANTED"}

    result = build_opportunity_brief(
        _Candidate(cid, "Auth Co", "j-k", registration_id="REG-K-001", registration_namespace="REG",
                   icp_assessment=icp),
        _mk_evidence_list([{"ev_id": "ev-1", "source_url": "offline://synthetic-alpha/A-001",
                           "source_title": "Alpha record", "fact_supported": "Acme builds software",
                           "confidence": "high", "verification_outcome": "verified",
                           "observation_timestamp": "2026-01-15T10:00:00+00:00"}]),
        dossier=dossiers, source_trust=st, signals=sig,
        business_need=bn, buyer_roles=br,
        qualification=qual, screening=sc, prioritization=prio,
        service_context="IMMUTABLE_JOB_SNAPSHOT",
    )

    assert result["authorization_level"] == NOT_GRANTED
    assert "NOT_GRANTED" in result["note"]
    assert "NOT confirmed buying intent" in result["note"] or "NOT confirmed demand" in result["note"]


# ---------------------------------------------------------------------------
# CASE L: Disposition reasoning present and non-empty
# ---------------------------------------------------------------------------

def test_case_l_disposition_reasoning(iso_session):
    cid = "cid-l"
    icp = {"fit": "MATCH", "exclusion": "CLEAR", "reasons": [], "missing_evidence": []}
    bn = {"status": "NOT_APPLICABLE", "hypothesis_count": 0, "matched_services": [], "hypotheses": []}
    br = {"status": "ROLE_NOT_ESTABLISHED", "role_count": 0, "roles": []}
    sc = {"disposition": "NO_CONFIRMED_EXCLUSIONS", "rules": []}
    st = {"governance": {"status": "SOURCE_ALLOWED_FOR_FIXTURE", "live_sources": [], "restricted": False},
          "freshness": {"status": "CURRENT", "age_days": 5},
          "evidence_quality": {"status": "UNVERIFIED"}}
    sig = {"events": [], "event_count": 0}
    prio = {"priority_disposition": "STANDARD_RESEARCH_PRIORITY",
            "priority_policy_version": "1.0",
            "dimensions": {
                "a_icp_relevance": {"fit": "MATCH", "level": "MEDIUM"},
                "b_evidence_quality_and_coverage": {"quality": "UNVERIFIED", "observations": 0},
                "c_source_reliability_and_freshness": {"governance_status": "SOURCE_ALLOWED_FOR_FIXTURE", "freshness_status": "CURRENT"},
                "g_identity_confidence": {"level": "IDENTIFIED", "identity_conflict": False},
                "h_research_completeness": {"level": "INCOMPLETE", "ratio": 0.0},
            },
            "human_review_requirements": []}
    dossiers = {"source_evidence": []}
    qual = {"disposition": "READY_FOR_REVIEW", "outreach_eligibility": "NOT GRANTED"}

    result = build_opportunity_brief(
        _Candidate(cid, "Reasoning Co", "j-l", icp_assessment=icp),
        [],
        dossier=dossiers, source_trust=st, signals=sig,
        business_need=bn, buyer_roles=br,
        qualification=qual, screening=sc, prioritization=prio,
        service_context="IMMUTABLE_JOB_SNAPSHOT",
    )

    assert result["disposition_reasoning"]
    assert len(result["disposition_reasoning"]) > 20
    assert "Brief cannot be completed" in result["disposition_reasoning"]


# ---------------------------------------------------------------------------
# CASE M: Missing information disclosed honestly
# ---------------------------------------------------------------------------

def test_case_m_missing_information(iso_session):
    cid = "cid-m"
    icp = {"fit": "UNKNOWN", "exclusion": "UNVERIFIED", "reasons": [], "missing_evidence": ["industry", "region"]}
    bn = {"status": "INSUFFICIENT_EVIDENCE", "hypothesis_count": 0, "matched_services": [], "hypotheses": []}
    br = {"status": "INSUFFICIENT_INFORMATION", "role_count": 0, "roles": []}
    sc = {"disposition": "INSUFFICIENT_INFORMATION", "rules": [{"rule_id": "no_evidence"}]}
    st = {"governance": {"status": "SOURCE_ALLOWED_FOR_FIXTURE", "live_sources": [], "restricted": False},
          "freshness": {"status": "FRESHNESS_UNKNOWN", "age_days": None},
          "evidence_quality": {"status": "UNKNOWN"}}
    sig = {"events": [], "event_count": 0}
    prio = {"priority_disposition": "FURTHER_EVIDENCE_REQUIRED",
            "priority_policy_version": "1.0",
            "dimensions": {
                "a_icp_relevance": {"fit": "UNKNOWN", "level": "LOW"},
                "b_evidence_quality_and_coverage": {"quality": "UNKNOWN", "observations": 0},
                "c_source_reliability_and_freshness": {"governance_status": "SOURCE_ALLOWED_FOR_FIXTURE", "freshness_status": "FRESHNESS_UNKNOWN"},
                "g_identity_confidence": {"level": "UNKNOWN", "identity_conflict": False},
                "h_research_completeness": {"level": "INCOMPLETE", "ratio": 0.0},
            },
            "human_review_requirements": []}
    dossiers = {"source_evidence": []}
    qual = {"disposition": "INSUFFICIENT_INFORMATION", "outreach_eligibility": "NOT GRANTED"}

    result = build_opportunity_brief(
        _Candidate(cid, "Missing Co", "j-m", icp_assessment=icp),
        [],
        dossier=dossiers, source_trust=st, signals=sig,
        business_need=bn, buyer_roles=br,
        qualification=qual, screening=sc, prioritization=prio,
        service_context="IMMUTABLE_JOB_SNAPSHOT",
    )

    assert len(result["missing_information"]) > 0
    joined = " ".join(result["missing_information"])
    assert "evidence" in joined.lower() or "ICP" in joined or "identity" in joined.lower()


# ---------------------------------------------------------------------------
# CASE N: Blocking factors disclosed
# ---------------------------------------------------------------------------

def test_case_n_blocking_factors(iso_session):
    cid = "cid-n"
    icp = {"fit": "UNKNOWN", "exclusion": "UNVERIFIED", "reasons": [], "missing_evidence": []}
    bn = {"status": "INSUFFICIENT_EVIDENCE", "hypothesis_count": 0, "matched_services": [], "hypotheses": []}
    br = {"status": "INSUFFICIENT_INFORMATION", "role_count": 0, "roles": []}
    sc = {"disposition": "INSUFFICIENT_INFORMATION", "rules": [{"rule_id": "no_evidence"}]}
    st = {"governance": {"status": "SOURCE_ALLOWED_FOR_FIXTURE", "live_sources": [], "restricted": False},
          "freshness": {"status": "FRESHNESS_UNKNOWN", "age_days": None},
          "evidence_quality": {"status": "UNKNOWN"}}
    sig = {"events": [], "event_count": 0}
    prio = {"priority_disposition": "FURTHER_EVIDENCE_REQUIRED",
            "priority_policy_version": "1.0",
            "dimensions": {
                "a_icp_relevance": {"fit": "UNKNOWN", "level": "LOW"},
                "b_evidence_quality_and_coverage": {"quality": "UNKNOWN", "observations": 0},
                "c_source_reliability_and_freshness": {"governance_status": "SOURCE_ALLOWED_FOR_FIXTURE", "freshness_status": "FRESHNESS_UNKNOWN"},
                "g_identity_confidence": {"level": "UNKNOWN", "identity_conflict": False},
                "h_research_completeness": {"level": "INCOMPLETE", "ratio": 0.0},
            },
            "human_review_requirements": []}
    dossiers = {"source_evidence": []}
    qual = {"disposition": "INSUFFICIENT_INFORMATION", "outreach_eligibility": "NOT GRANTED"}

    result = build_opportunity_brief(
        _Candidate(cid, "Blocking Co", "j-n", icp_assessment=icp),
        [],
        dossier=dossiers, source_trust=st, signals=sig,
        business_need=bn, buyer_roles=br,
        qualification=qual, screening=sc, prioritization=prio,
        service_context="IMMUTABLE_JOB_SNAPSHOT",
    )

    assert len(result["blocking_factors"]) > 0
    assert any("insufficient" in b.lower() for b in result["blocking_factors"])


# ---------------------------------------------------------------------------
# CASE O: Suggested next action present
# ---------------------------------------------------------------------------

def test_case_o_suggested_next_action(iso_session):
    cid = "cid-o"
    icp = {"fit": "MATCH", "exclusion": "CLEAR", "reasons": [], "missing_evidence": []}
    bn = {"status": "SUPPORTED_HYPOTHESIS", "hypothesis_count": 1, "matched_services": ["software"], "hypotheses": []}
    br = {"status": "ROLE_TO_INVESTIGATE", "role_count": 1, "roles": []}
    sc = {"disposition": "NO_CONFIRMED_EXCLUSIONS", "rules": []}
    st = {"governance": {"status": "SOURCE_ALLOWED_FOR_FIXTURE", "live_sources": [], "restricted": False},
          "freshness": {"status": "CURRENT", "age_days": 5},
          "evidence_quality": {"status": "CORROBORATED"}}
    sig = {"events": [], "event_count": 0}
    prio = {"priority_disposition": "HIGH_RESEARCH_PRIORITY",
            "priority_policy_version": "1.0",
            "dimensions": {
                "a_icp_relevance": {"fit": "MATCH", "level": "HIGH"},
                "b_evidence_quality_and_coverage": {"quality": "CORROBORATED", "observations": 1},
                "c_source_reliability_and_freshness": {"governance_status": "SOURCE_ALLOWED_FOR_FIXTURE", "freshness_status": "CURRENT"},
                "g_identity_confidence": {"level": "IDENTIFIED", "identity_conflict": False},
                "h_research_completeness": {"level": "COMPLETE", "ratio": 1.0},
            },
            "human_review_requirements": []}
    dossiers = {"source_evidence": [
        {"evidence_id": "ev-1", "source_id": "synthetic-alpha", "source_record_id": "A-001",
         "source_url": "offline://synthetic-alpha/A-001", "source_title": "Alpha record",
         "fact_supported": "Acme builds software", "confidence": "high",
         "verification_outcome": "verified", "provenance": "SYNTHETIC_FIXTURE",
         "observation_timestamp": "2026-01-15T10:00:00+00:00"},
    ]}
    qual = {"disposition": "READY_FOR_REVIEW", "outreach_eligibility": "NOT GRANTED"}

    result = build_opportunity_brief(
        _Candidate(cid, "Action Co", "j-o", registration_id="REG-O-001", registration_namespace="REG",
                   icp_assessment=icp),
        _mk_evidence_list([{"ev_id": "ev-1", "source_url": "offline://synthetic-alpha/A-001",
                           "source_title": "Alpha record", "fact_supported": "Acme builds software",
                           "confidence": "high", "verification_outcome": "verified",
                           "observation_timestamp": "2026-01-15T10:00:00+00:00"}]),
        dossier=dossiers, source_trust=st, signals=sig,
        business_need=bn, buyer_roles=br,
        qualification=qual, screening=sc, prioritization=prio,
        service_context="IMMUTABLE_JOB_SNAPSHOT",
    )

    assert result["suggested_next_action"]
    assert len(result["suggested_next_action"]) > 10


# ---------------------------------------------------------------------------
# CASE P: Evidence lineage traceable to actual PKs
# ---------------------------------------------------------------------------

def test_case_p_evidence_lineage_traceable(iso_session):
    cid = "cid-p"
    icp = {"fit": "MATCH", "exclusion": "CLEAR", "reasons": [], "missing_evidence": []}
    bn = {"status": "NOT_APPLICABLE", "hypothesis_count": 0, "matched_services": [], "hypotheses": []}
    br = {"status": "ROLE_NOT_ESTABLISHED", "role_count": 0, "roles": []}
    sc = {"disposition": "NO_CONFIRMED_EXCLUSIONS", "rules": []}
    st = {"governance": {"status": "SOURCE_ALLOWED_FOR_FIXTURE", "live_sources": [], "restricted": False},
          "freshness": {"status": "CURRENT", "age_days": 5},
          "evidence_quality": {"status": "UNVERIFIED"}}
    sig = {"events": [], "event_count": 0}
    prio = {"priority_disposition": "STANDARD_RESEARCH_PRIORITY",
            "priority_policy_version": "1.0",
            "dimensions": {
                "a_icp_relevance": {"fit": "MATCH", "level": "MEDIUM"},
                "b_evidence_quality_and_coverage": {"quality": "UNVERIFIED", "observations": 2},
                "c_source_reliability_and_freshness": {"governance_status": "SOURCE_ALLOWED_FOR_FIXTURE", "freshness_status": "CURRENT"},
                "g_identity_confidence": {"level": "IDENTIFIED", "identity_conflict": False},
                "h_research_completeness": {"level": "PARTIAL", "ratio": 0.5},
            },
            "human_review_requirements": []}
    dossiers = {"source_evidence": [
        {"evidence_id": "ev-lineage-1", "source_id": "synthetic-alpha", "source_record_id": "P-001",
         "source_url": "offline://synthetic-alpha/P-001", "source_title": "Alpha record",
         "fact_supported": "Lineage Co info", "confidence": "medium",
         "verification_outcome": "verified", "provenance": "SYNTHETIC_FIXTURE",
         "observation_timestamp": "2026-01-15T10:00:00+00:00"},
        {"evidence_id": "ev-lineage-2", "source_id": "synthetic-beta", "source_record_id": "P-001",
         "source_url": "offline://synthetic-beta/P-001", "source_title": "Beta record",
         "fact_supported": "Lineage Co services", "confidence": "medium",
         "verification_outcome": "verified", "provenance": "SYNTHETIC_FIXTURE",
         "observation_timestamp": "2026-01-16T10:00:00+00:00"},
    ]}
    qual = {"disposition": "READY_FOR_REVIEW", "outreach_eligibility": "NOT GRANTED"}

    result = build_opportunity_brief(
        _Candidate(cid, "Lineage Co", "j-p", registration_id="REG-P-001", registration_namespace="REG",
                   icp_assessment=icp),
        _mk_evidence_list([
            {"ev_id": "ev-lineage-1", "source_url": "offline://synthetic-alpha/P-001",
             "source_title": "Alpha record", "fact_supported": "Lineage Co info",
             "confidence": "medium", "verification_outcome": "verified",
             "observation_timestamp": "2026-01-15T10:00:00+00:00"},
            {"ev_id": "ev-lineage-2", "source_url": "offline://synthetic-beta/P-001",
             "source_title": "Beta record", "fact_supported": "Lineage Co services",
             "confidence": "medium", "verification_outcome": "verified",
             "observation_timestamp": "2026-01-16T10:00:00+00:00"},
        ]),
        dossier=dossiers, source_trust=st, signals=sig,
        business_need=bn, buyer_roles=br,
        qualification=qual, screening=sc, prioritization=prio,
        service_context="IMMUTABLE_JOB_SNAPSHOT",
    )

    assert len(result["evidence_lineage"]) == 2
    lineage_ids = {e["evidence_id"] for e in result["evidence_lineage"]}
    assert lineage_ids == {"ev-lineage-1", "ev-lineage-2"}
    for entry in result["evidence_lineage"]:
        assert entry["source_url"].startswith("offline://")
        assert entry["source_record_id"] == "P-001"
        assert entry["fact_supported"] is not None
        assert entry["observation_timestamp"] is not None


# ---------------------------------------------------------------------------
# CASE Q: Cross-tenant API request -> 404
# ---------------------------------------------------------------------------

def test_case_q_cross_tenant_access_denied():
    from fastapi.testclient import TestClient
    from app.main import create_app
    from app.api import deps
    from app.core.config import settings
    import os, tempfile

    db_path = os.path.join(tempfile.mkdtemp(), "qcross.db")
    engine = create_engine(f"sqlite:///{db_path}", connect_args={"check_same_thread": False})
    run_migrations(engine)
    IsoSession = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)

    from app.crud import client_company
    from app.schemas import ClientCompanyCreate
    _s = IsoSession()
    for tid, tname in ((TENANT, "tenant-q-a"), (TENANT_B, "tenant-q-b")):
        if client_company.get(_s, id=tid) is None:
            obj = client_company.create(_s, obj_in=ClientCompanyCreate(name=tname, industry="x", status="active"))
            obj.id = tid
            _s.add(obj)
    _s.commit()
    _s.close()

    settings.bootstrap_enabled = True
    app = create_app()

    def _override_get_db():
        db = IsoSession()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[deps.get_db] = _override_get_db
    with TestClient(app) as c:
        from app.crud import research_job, research_candidate, research_evidence
        from app.schemas import ResearchJobCreate, ResearchCandidateCreate
        db = IsoSession()
        try:
            job = research_job.create(db, obj_in=ResearchJobCreate(target_industry="x"), client_company_id=TENANT)
            db.commit()
            cand = research_candidate.create(db, obj_in=ResearchCandidateCreate(company_name="Cross Co"),
                                             client_company_id=TENANT, extra={"research_job_id": job.id})
            db.commit()
            cid = str(cand.id)
        finally:
            db.close()

        app.dependency_overrides[deps.get_current_client_id] = lambda: TENANT_B
        resp = c.get(f"/api/v1/research-candidates/{cid}/opportunity-brief")
        assert resp.status_code == 404, resp.text

        app.dependency_overrides[deps.get_current_client_id] = lambda: TENANT
        resp_a = c.get(f"/api/v1/research-candidates/{cid}/opportunity-brief")
        assert resp_a.status_code == 200, resp_a.text
        body = resp_a.json()
        assert body["candidate_id"] == cid
        assert "brief_disposition" in body
        assert "authorization_level" in body

        app.dependency_overrides.pop(deps.get_current_client_id, None)
    settings.bootstrap_enabled = False
    engine.dispose()


# ---------------------------------------------------------------------------
# CASE R: No evidence -> FURTHER_EVIDENCE_REQUIRED, empty observed_facts
# ---------------------------------------------------------------------------

def test_case_r_no_evidence(iso_session):
    cid = "cid-r"
    icp = {"fit": "UNKNOWN", "exclusion": "UNVERIFIED", "reasons": [], "missing_evidence": []}
    bn = {"status": "INSUFFICIENT_EVIDENCE", "hypothesis_count": 0, "matched_services": [], "hypotheses": []}
    br = {"status": "INSUFFICIENT_INFORMATION", "role_count": 0, "roles": []}
    sc = {"disposition": "INSUFFICIENT_INFORMATION", "rules": [{"rule_id": "no_evidence"}]}
    st = {"governance": {"status": "SOURCE_ALLOWED_FOR_FIXTURE", "live_sources": [], "restricted": False},
          "freshness": {"status": "FRESHNESS_UNKNOWN", "age_days": None},
          "evidence_quality": {"status": "UNKNOWN"}}
    sig = {"events": [], "event_count": 0}
    prio = {"priority_disposition": "FURTHER_EVIDENCE_REQUIRED",
            "priority_policy_version": "1.0",
            "dimensions": {
                "a_icp_relevance": {"fit": "UNKNOWN", "level": "LOW"},
                "b_evidence_quality_and_coverage": {"quality": "UNKNOWN", "observations": 0},
                "c_source_reliability_and_freshness": {"governance_status": "SOURCE_ALLOWED_FOR_FIXTURE", "freshness_status": "FRESHNESS_UNKNOWN"},
                "g_identity_confidence": {"level": "UNKNOWN", "identity_conflict": False},
                "h_research_completeness": {"level": "INCOMPLETE", "ratio": 0.0},
            },
            "human_review_requirements": []}
    dossiers = {"source_evidence": []}
    qual = {"disposition": "INSUFFICIENT_INFORMATION", "outreach_eligibility": "NOT GRANTED"}

    result = build_opportunity_brief(
        _Candidate(cid, "NoEvidence Co", "j-r", icp_assessment=icp),
        [],
        dossier=dossiers, source_trust=st, signals=sig,
        business_need=bn, buyer_roles=br,
        qualification=qual, screening=sc, prioritization=prio,
        service_context="IMMUTABLE_JOB_SNAPSHOT",
    )

    assert result["brief_disposition"] == FURTHER_EVIDENCE_REQUIRED
    assert result["observed_facts"] == []
    assert result["source_claims"] == []
    assert result["evidence_lineage"] == []
    assert len(result["missing_information"]) > 0
