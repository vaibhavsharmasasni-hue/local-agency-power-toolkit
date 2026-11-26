"""Set up isolated QA database with reviewer + candidates for browser testing."""
import os
import sys
import uuid
import tempfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

DB_PATH = os.path.join(tempfile.mkdtemp(), "qa_review.db")
DATABASE_URL = f"sqlite+aiosqlite:///{DB_PATH}"

os.environ["DATABASE_URL"] = DATABASE_URL
os.environ["DEV_MODE"] = "true"
os.environ["DEV_TENANT_ID"] = "dev-client-00000000-0000-0000-0000-000000000001"
os.environ["BOOTSTRAP_ENABLED"] = "false"
os.environ["REVIEWER_AUTH_ENABLED"] = "true"
os.environ["REVIEWER_SESSION_SECRET"] = "qa-test-secret-do-not-use-in-production"
os.environ["RESEARCH_FIXTURE_MODE_ENABLED"] = "false"

from app.migrations.manager import run_migrations
from app.database import engine as _engine, SessionLocal
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

# Run migrations on the QA database
sync_engine = create_engine(DATABASE_URL.replace("+aiosqlite", ""), connect_args={"check_same_thread": False})
run_migrations(sync_engine)

Session = sessionmaker(bind=sync_engine, autoflush=False, expire_on_commit=False)
s = Session()

from app.crud import client_company, reviewer_account, research_job, research_candidate
from app.schemas import ClientCompanyCreate, ResearchJobCreate, ResearchCandidateCreate
from app.services.auth_security import hash_password
from app.models.research_candidate import ResearchCandidate
from app.services.research.opportunity_review import OpportunityReview, PENDING_REVIEW

TENANT = "dev-client-00000000-0000-0000-0000-0000-0000-0000-000000000001"

# Ensure tenant exists
if client_company.get(s, id=TENANT) is None:
    obj = client_company.create(s, obj_in=ClientCompanyCreate(name="QA Tenant", industry="x", status="active"))
    obj.id = TENANT
    s.add(obj)
s.commit()

# Enroll QA reviewer
existing = reviewer_account.get_by_username(s, client_company_id=TENANT, username="qa_reviewer")
if existing is None:
    reviewer_account.create_account(
        s,
        client_company_id=TENANT,
        username="qa_reviewer",
        password_hash=hash_password("QaTestPass123!"),
        role="reviewer",
    )
    s.commit()
    print("Created reviewer: qa_reviewer")

# Enroll import_manager reviewer
existing_im = reviewer_account.get_by_username(s, client_company_id=TENANT, username="qa_import")
if existing_im is None:
    reviewer_account.create_account(
        s,
        client_company_id=TENANT,
        username="qa_import",
        password_hash=hash_password("QaTestPass123!"),
        role="import_manager",
    )
    s.commit()
    print("Created reviewer: qa_import")

# Seed candidates in various states
candidates_to_seed = [
    ("QA Eligible Co", PENDING_REVIEW),
    ("QA Restricted Co", PENDING_REVIEW),
    ("QA Excluded Co", PENDING_REVIEW),
]

for name, status in candidates_to_seed:
    existing_cand = s.query(ResearchCandidate).filter(
        ResearchCandidate.company_name == name,
        ResearchCandidate.client_company_id == TENANT,
    ).first()
    if existing_cand is None:
        job = research_job.create(s, obj_in=ResearchJobCreate(target_industry="x"), client_company_id=TENANT)
        s.commit()
        cand = research_candidate.create(
            s,
            obj_in=ResearchCandidateCreate(company_name=name),
            client_company_id=TENANT,
            extra={"research_job_id": str(job.id), "research_status": status},
        )
        s.commit()
        print(f"Seeded candidate: {name} (status={status})")

s.close()
sync_engine.dispose()

# Print QA database path for reference
print(f"QA_DATABASE_URL={DATABASE_URL}")
print(f"QA_DB_PATH={DB_PATH}")
