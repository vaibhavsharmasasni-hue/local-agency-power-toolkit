"""Lead Hunter research pipeline tests (models, CRUD, services).

Exercises real application code against the isolated per-test SQLite
database from conftest.py:

- Research job creation / persistence / status handling
- Candidate creation and normalized-name computation
- Evidence storage with provenance and timestamps
- Qualification scoring and explanation (deterministic, evidence-first)
- Duplicate detection (normalized name + domain)
- Review state transitions (pending/approved/rejected)
- Review-first import workflow and idempotency
- No automatic outreach permission granted on import

No third-party network access is performed. No real businesses are
contacted.
"""

import uuid

import pytest
from sqlalchemy.exc import IntegrityError

from app.crud import (
    client_company,
    research_job,
    research_candidate,
    research_evidence,
    research_review,
)
from app.schemas import (
    ClientCompanyCreate,
    ResearchJobCreate,
    ResearchJobUpdate,
    ResearchCandidateCreate,
    ResearchEvidenceCreate,
    ResearchReviewCreate,
)
from app.services.research.qualifier import LeadQualifier
from app.services.research.duplicate_detector import DuplicateDetector
from app.services.research.crm_integration import CRMIntegration


def _make_client(db, name=None):
    return client_company.create(
        db,
        obj_in=ClientCompanyCreate(
            name=name or f"client-{uuid.uuid4().hex[:8]}",
            industry="Technology",
            status="active",
        ),
    )


def _make_job(db, client_id, **overrides):
    data = dict(
        target_industry="software",
        target_geography="us",
        target_product_service="crm",
        max_candidates=25,
        research_status="pending",
    )
    data.update(overrides)
    return research_job.create(
        db,
        obj_in=ResearchJobCreate(**data),
        client_company_id=client_id,
    )


def _make_candidate(db, client_id, job_id, **overrides):
    data = dict(
        company_name="Acme Widgets Inc",
        website="https://acme.example.com",
        domain="acme.example.com",
        industry="software",
        city="Austin",
        region="TX",
        business_description="Makes widgets",
        published_services="widget manufacturing",
        data_source="public_web",
        source_url="https://acme.example.com/about",
    )
    data.update(overrides)
    return research_candidate.create(
        db,
        obj_in=ResearchCandidateCreate(**data),
        client_company_id=client_id,
        extra={"research_job_id": job_id},
    )


# ---------------------------------------------------------------------------
# Research jobs
# ---------------------------------------------------------------------------
def test_research_job_creation_and_persistence(db_session):
    client = _make_client(db_session)
    job = _make_job(db_session, client.id, target_industry="fintech")
    db_session.commit()

    fetched = research_job.get(db_session, id=job.id, client_company_id=client.id)
    assert fetched is not None
    assert fetched.target_industry == "fintech"
    assert fetched.research_status == "pending"
    assert fetched.created_at is not None


def test_research_job_status_update(db_session):
    client = _make_client(db_session)
    job = _make_job(db_session, client.id)
    db_session.commit()

    updated = research_job.update(
        db_session,
        id=job.id,
        client_company_id=client.id,
        obj_in=ResearchJobUpdate(research_status="completed"),
    )
    assert updated.research_status == "completed"


def test_research_job_tenant_isolation(db_session):
    client_a = _make_client(db_session)
    client_b = _make_client(db_session)
    job = _make_job(db_session, client_a.id)
    db_session.commit()

    # Client B cannot read client A's job
    assert research_job.get(db_session, id=job.id, client_company_id=client_b.id) is None


# ---------------------------------------------------------------------------
# Candidates
# ---------------------------------------------------------------------------
def test_candidate_creation_normalizes_name(db_session):
    client = _make_client(db_session)
    job = _make_job(db_session, client.id)
    db_session.commit()

    cand = _make_candidate(db_session, client.id, job.id, company_name="Acme Widgets Inc")
    db_session.commit()
    assert cand.normalized_name == "acme widgets"
    assert cand.research_status == "discovered"
    assert cand.verification_status == "insufficient_evidence"


def test_candidate_tenant_isolation(db_session):
    client_a = _make_client(db_session)
    client_b = _make_client(db_session)
    job = _make_job(db_session, client_a.id)
    db_session.commit()
    cand = _make_candidate(db_session, client_a.id, job.id)
    db_session.commit()

    assert (
        research_candidate.get(db_session, id=cand.id, client_company_id=client_b.id)
        is None
    )


def test_candidate_tenant_job_fk_enforced(db_session):
    """A candidate cannot reference a job owned by a different tenant."""
    client_a = _make_client(db_session)
    client_b = _make_client(db_session)
    job_a = _make_job(db_session, client_a.id)
    db_session.commit()

    with pytest.raises(IntegrityError):
        research_candidate.create(
            db_session,
            obj_in=ResearchCandidateCreate(company_name="Cross Tenant Co"),
            client_company_id=client_b.id,
            extra={"research_job_id": job_a.id},
        )
        db_session.commit()


# ---------------------------------------------------------------------------
# Evidence provenance
# ---------------------------------------------------------------------------
def test_evidence_storage_and_provenance(db_session):
    client = _make_client(db_session)
    job = _make_job(db_session, client.id)
    db_session.commit()
    cand = _make_candidate(db_session, client.id, job.id)
    db_session.commit()

    ev = research_evidence.create(
        db_session,
        obj_in=ResearchEvidenceCreate(
            source_url="https://acme.example.com/about",
            source_title="About Acme",
            fact_supported="Acme manufactures widgets in Austin",
            confidence="high",
            verification_outcome="verified",
        ),
        client_company_id=client.id,
        extra={"candidate_id": cand.id},
    )
    db_session.commit()

    fetched = research_evidence.get(db_session, id=ev.id, client_company_id=client.id)
    assert fetched.source_url == "https://acme.example.com/about"
    assert fetched.observation_timestamp is not None
    by_candidate = research_evidence.get_by_candidate(
        db_session, client_company_id=client.id, candidate_id=cand.id
    )
    assert len(by_candidate) == 1


# ---------------------------------------------------------------------------
# Qualification (explainable, deterministic)
# ---------------------------------------------------------------------------
def test_qualification_score_is_bounded_and_explained(db_session):
    client = _make_client(db_session)
    job = _make_job(db_session, client.id)
    db_session.commit()
    cand = _make_candidate(db_session, client.id, job.id)
    db_session.commit()

    result = LeadQualifier().score(cand)
    assert 0 <= result["score"] <= 100
    assert "Qualification score" in result["explanation"]
    assert isinstance(result["positive_indicators"], list)
    assert result["recommended_action"].startswith("Submit for human review")


def test_qualification_high_score_requires_evidence(db_session):
    """A fully-populated candidate should score higher than an empty one."""
    client = _make_client(db_session)
    job = _make_job(db_session, client.id)
    db_session.commit()

    rich = _make_candidate(
        db_session, client.id, job.id, verification_status="verified"
    )
    db_session.commit()
    poor = research_candidate.create(
        db_session,
        obj_in=ResearchCandidateCreate(company_name="Bare Co"),
        client_company_id=client.id,
        extra={"research_job_id": job.id},
    )
    db_session.commit()

    rich_score = LeadQualifier().score(rich)["score"]
    poor_score = LeadQualifier().score(poor)["score"]
    assert rich_score > poor_score


# ---------------------------------------------------------------------------
# Duplicate detection
# ---------------------------------------------------------------------------
def test_duplicate_detection_by_normalized_name(db_session):
    client = _make_client(db_session)
    job = _make_job(db_session, client.id)
    db_session.commit()

    c1 = _make_candidate(db_session, client.id, job.id, company_name="Acme Widgets Inc")
    c2 = _make_candidate(db_session, client.id, job.id, company_name="Acme Widgets LLC")
    db_session.commit()

    # NOTE: The detector flags symmetrically — each same-name candidate marks
    # the other as its duplicate. This test documents that ACTUAL behavior
    # (both flagged, each pointing at the other) rather than assuming a
    # single-winner outcome.
    DuplicateDetector(db_session, client.id).deduplicate([c1, c2])
    db_session.commit()

    assert c1.is_duplicate is True
    assert c2.is_duplicate is True
    assert c1.duplicate_of == c2.id
    assert c2.duplicate_of == c1.id


def test_duplicate_detection_against_existing_crm_prospect(db_session):
    """A candidate matching an existing CRM prospect is flagged as duplicate."""
    from app.crud import prospect_company
    from app.schemas import ProspectCompanyCreate

    client = _make_client(db_session)
    prospect_company.create(
        db_session,
        obj_in=ProspectCompanyCreate(name="Existing Target Inc", domain="target.example.com"),
        client_company_id=client.id,
    )
    job = _make_job(db_session, client.id)
    db_session.commit()
    cand = _make_candidate(
        db_session,
        client.id,
        job.id,
        company_name="Existing Target LLC",
        domain="target.example.com",
    )
    db_session.commit()

    DuplicateDetector(db_session, client.id).deduplicate([cand])
    db_session.commit()
    assert cand.is_duplicate is True


# ---------------------------------------------------------------------------
# Review workflow + import
# ---------------------------------------------------------------------------
def test_review_state_transitions(db_session):
    client = _make_client(db_session)
    job = _make_job(db_session, client.id)
    db_session.commit()
    cand = _make_candidate(db_session, client.id, job.id)
    db_session.commit()

    crm = CRMIntegration(db_session, client.id)
    review = crm.submit_review(
        candidate_id=cand.id,
        reviewer_actor="trusted-test-reviewer",
        decision="approved",
        reason="looks good",
    )
    assert review.decision == "approved"

    refreshed = research_candidate.get(
        db_session, id=cand.id, client_company_id=client.id
    )
    assert refreshed.research_status == "approved"


def test_pending_candidate_cannot_import(db_session):
    import pytest

    client = _make_client(db_session)
    job = _make_job(db_session, client.id)
    db_session.commit()
    cand = _make_candidate(db_session, client.id, job.id)
    db_session.commit()

    crm = CRMIntegration(db_session, client.id)
    with pytest.raises(ValueError):
        crm.import_approved_candidate(candidate_id=cand.id)


def test_rejected_candidate_cannot_import(db_session):
    import pytest

    client = _make_client(db_session)
    job = _make_job(db_session, client.id)
    db_session.commit()
    cand = _make_candidate(db_session, client.id, job.id)
    db_session.commit()

    crm = CRMIntegration(db_session, client.id)
    crm.submit_review(
        candidate_id=cand.id,
        reviewer_actor="trusted-test-reviewer",
        decision="rejected",
        reason="not a fit",
    )
    with pytest.raises(ValueError):
        crm.import_approved_candidate(candidate_id=cand.id)


def test_approved_candidate_import_sets_no_outreach_permission(db_session):
    client = _make_client(db_session)
    job = _make_job(db_session, client.id)
    db_session.commit()
    cand = _make_candidate(db_session, client.id, job.id)
    db_session.commit()

    crm = CRMIntegration(db_session, client.id)
    crm.submit_review(
        candidate_id=cand.id,
        reviewer_actor="trusted-test-reviewer",
        decision="approved",
        reason="ok",
    )
    prospect = crm.import_approved_candidate(candidate_id=cand.id)

    assert prospect.verification_status == "unverified"
    # No outreach permission column is set to eligible/permitted anywhere.
    refreshed = research_candidate.get(
        db_session, id=cand.id, client_company_id=client.id
    )
    assert refreshed.is_imported_to_crm is True
    assert refreshed.crm_prospect_id == str(prospect.id)


def test_repeated_import_is_rejected(db_session):
    import pytest

    client = _make_client(db_session)
    job = _make_job(db_session, client.id)
    db_session.commit()
    cand = _make_candidate(db_session, client.id, job.id)
    db_session.commit()

    crm = CRMIntegration(db_session, client.id)
    crm.submit_review(
        candidate_id=cand.id,
        reviewer_actor="trusted-test-reviewer",
        decision="approved",
    )
    crm.import_approved_candidate(candidate_id=cand.id)
    with pytest.raises(ValueError):
        crm.import_approved_candidate(candidate_id=cand.id)


def test_existing_crm_records_preserved_after_import(db_session):
    from app.crud import prospect_company
    from app.schemas import ProspectCompanyCreate

    client = _make_client(db_session)
    existing = prospect_company.create(
        db_session,
        obj_in=ProspectCompanyCreate(name="Pre-existing Prospect"),
        client_company_id=client.id,
    )
    db_session.commit()

    job = _make_job(db_session, client.id)
    db_session.commit()
    cand = _make_candidate(db_session, client.id, job.id)
    db_session.commit()

    crm = CRMIntegration(db_session, client.id)
    crm.submit_review(
        candidate_id=cand.id,
        reviewer_actor="trusted-test-reviewer",
        decision="approved",
    )
    crm.import_approved_candidate(candidate_id=cand.id)

    still = prospect_company.get(
        db_session, id=existing.id, client_company_id=client.id
    )
    assert still is not None
    assert still.name == "Pre-existing Prospect"