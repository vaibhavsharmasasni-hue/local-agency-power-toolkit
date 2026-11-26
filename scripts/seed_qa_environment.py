"""QA environment provisioning utility (local development only).

Creates synthetic test users and data in an isolated database.
NEVER run against production or the default operational database.
"""

import os
import sys
import argparse

# Ensure backend is on path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "backend"))

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.migrations.manager import run_migrations
from app.crud import client_company
from app.schemas import ClientCompanyCreate
from app.services.auth_security import hash_password
from app.models.reviewer_account import ReviewerAccount


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--db-path", required=True, help="Path to isolated QA SQLite database")
    parser.add_argument("--confirm-qa", action="store_true", help="Confirm this is a QA database")
    args = parser.parse_args()

    if not args.confirm_qa:
        print("ERROR: Must pass --confirm-qa to proceed")
        sys.exit(1)

    db_path = args.db_path
    if "production" in db_path.lower() or db_path == "app.db":
        print("ERROR: Refusing to target production/default database")
        sys.exit(1)

    engine = create_engine(f"sqlite:///{db_path}", connect_args={"check_same_thread": False})
    run_migrations(engine)
    Session = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
    s = Session()

    # Seed tenants
    for tid, tname in (("qa-tenant-a", "QA Tenant A"), ("qa-tenant-b", "QA Tenant B")):
        if client_company.get(s, id=tid) is None:
            obj = client_company.create(s, obj_in=ClientCompanyCreate(name=tname, industry="QA", status="active"))
            obj.id = tid
            s.add(obj)
            s.commit()

    # Seed reviewer accounts
    accounts = [
        ("qa-tenant-a", "qa_operator", "reviewer", "qa-operator-pass"),
        ("qa-tenant-a", "qa_commercial", "import_manager", "qa-commercial-pass"),
        ("qa-tenant-a", "qa_reviewer", "reviewer", "qa-reviewer-pass"),
        ("qa-tenant-b", "qa_tenant_b", "reviewer", "qa-tenantb-pass"),
    ]
    for tenant, username, role, password in accounts:
        existing = s.query(ReviewerAccount).filter_by(client_company_id=tenant, username=username).first()
        if not existing:
            acc = ReviewerAccount(
                client_company_id=tenant,
                username=username,
                password_hash=hash_password(password),
                role=role,
                is_active=True,
            )
            s.add(acc)
            s.commit()

    # Seed product/service catalog
    from app.models.client_product_service import ClientProductServiceCatalog
    import json
    for tid in ("qa-tenant-a",):
        existing = s.query(ClientProductServiceCatalog).filter_by(client_company_id=tid, name="Payroll Management Service").first()
        if not existing:
            cat = ClientProductServiceCatalog(
                id=str(__import__("uuid").uuid4()),
                client_company_id=tid,
                name="Payroll Management Service",
                category="HR",
                description="Payroll management for small businesses",
                version="1.0",
                features=json.dumps(["payroll", "tax", "compliance", "payroll for 100 employees"]),
                approved_benefits=json.dumps(["automated payroll", "tax compliance"]),
                target_customers=json.dumps(["small business"]),
                suitable_use_cases=json.dumps(["payroll management", "payroll for 100 employees"]),
                eligibility_criteria=json.dumps([]),
                deliverables=json.dumps(["monthly payroll"]),
                exclusions=json.dumps([]),
                limitations=json.dumps([]),
                dependencies=json.dumps([]),
                approved_differentiators=json.dumps([]),
                approved_faqs=json.dumps([]),
                supporting_evidence=json.dumps([]),
                approval_status="APPROVED",
                knowledge_lifecycle="APPROVED",
                currency="INR",
                pricing_model="per employee",
                pricing_conditions=json.dumps([]),
                package_inclusions=json.dumps([]),
                package_exclusions=json.dumps([]),
            )
            s.add(cat)
            s.commit()

    s.close()
    print("Test credentials (DO NOT COMMIT):")
    print("  operator: qa_operator / qa-operator-pass")
    print("  commercial: qa_commercial / qa-commercial-pass")
    print("  reviewer: qa_reviewer / qa-reviewer-pass")
    print("  tenant-b: qa_tenant_b / qa-tenantb-pass")


if __name__ == "__main__":
    main()
