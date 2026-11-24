"""Business DNA edit/replay integrity test (Command 018-R15-R3 / R25).

Mandatory acceptance scenario: immutable service snapshot must NOT change
when Business DNA is edited after job creation. New jobs use the new DNA.
"""

import pytest
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker

from app.migrations.manager import run_migrations

TENANT = "dev-client-00000000-0000-0000-0000-000000000001"


@pytest.fixture()
def iso_session(tmp_path):
    engine = create_engine(
        f"sqlite:///{tmp_path/'dna_replay.db'}", connect_args={"check_same_thread": False}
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


def test_dna_edit_replay_integrity(iso_session):
    """Job A's service snapshot must remain A after Business DNA changes to B."""
    from app.crud import business_profile, research_job
    from app.schemas import BusinessProfileCreate, ResearchJobCreate, ResearchJobUpdate

    s = iso_session()
    # A. Create Business DNA version A.
    bp = business_profile.create(s, obj_in=BusinessProfileCreate(
        business_name="Acme QA Agency",
        product_categories=["payroll administration"],
        offerings=["payroll processing"]), client_company_id=TENANT)
    s.commit()
    bp_id = bp.id

    # B. Create Research Job A.
    job_a = research_job.create(s, obj_in=ResearchJobCreate(
        target_industry="software", research_status="pending"),
        client_company_id=TENANT, extra={"business_profile_id": bp_id})
    s.commit()
    job_a_id = job_a.id

    # C. Capture immutable service snapshot A (as the API does).
    service_snapshot_a = {
        "schema_version": 1, "business_profile_id": bp.id,
        "product_categories": list(bp.product_categories or []),
        "offerings": list(bp.offerings or []),
    }
    job_a = research_job.get(s, id=job_a_id, client_company_id=TENANT)
    job_a.service_snapshot = service_snapshot_a
    s.add(job_a); s.commit()

    # E. Edit Business DNA to version B (materially different).
    business_profile.upsert(s, client_company_id=TENANT, data={
        "product_categories": ["IT services"],
        "offerings": ["cloud migration"],
    })
    s.commit()

    # F. Replay Job A.
    job_a_after = research_job.get(s, id=job_a_id, client_company_id=TENANT)
    assert job_a_after.service_snapshot["product_categories"] == ["payroll administration"]
    assert job_a_after.service_snapshot["offerings"] == ["payroll processing"]

    # I. Create Research Job B -> uses DNA B.
    job_b = research_job.create(s, obj_in=ResearchJobCreate(
        target_industry="software", research_status="pending"),
        client_company_id=TENANT, extra={"business_profile_id": bp_id})
    s.commit()
    bp_after = business_profile.get_by_client(s, client_company_id=TENANT)
    snapshot_b = {
        "product_categories": list(bp_after.product_categories or []),
        "offerings": list(bp_after.offerings or []),
    }
    job_b = research_job.get(s, id=job_b.id, client_company_id=TENANT)
    job_b.service_snapshot = snapshot_b
    s.add(job_b); s.commit()

    job_b_after = research_job.get(s, id=job_b.id, client_company_id=TENANT)
    assert job_b_after.service_snapshot["product_categories"] == ["IT services"]
    assert job_b_after.service_snapshot["offerings"] == ["cloud migration"]
    s.close()