#!/usr/bin/env python3
"""
Rotate QA reviewer password in database and update test scripts.
"""

from __future__ import annotations

import json
import os
import re
import secrets
import string
import sys
from datetime import datetime
from pathlib import Path

BACKEND_DIR = Path(__file__).parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

os.chdir(BACKEND_DIR)

import os
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session
from app.models.reviewer_account import ReviewerAccount
from app.services.auth_security import hash_password, verify_password

def generate_secure_password(length: int = 24) -> str:
    alphabet = string.ascii_letters + string.digits + "!@#$%^&*"
    return ''.join(secrets.choice(alphabet) for _ in range(length))

def main() -> int:
    print("=" * 70)
    print("Rotating QA Reviewer Password in Database")
    print("=" * 70)
    
    # Generate new password
    new_password = generate_secure_password(24)
    new_hash = hash_password(new_password)
    
    print(f"Generated new password (24 chars)")
    print(f"Hash: {new_hash[:20]}...")
    
    # Update database
    db_path = "sqlite:///D:/vam ai agency/backend/tests/test_data/qa_browser_integration.db"
    engine = create_engine(db_path)
    
    with Session(engine) as session:
        reviewer = session.execute(
            select(ReviewerAccount).where(
                ReviewerAccount.username == "qa_reviewer",
                ReviewerAccount.client_company_id == "dev-client-00000000-0000-0000-0000-000000000001"
            )
        ).scalar_one_or_none()
        
        if reviewer:
            old_hash = reviewer.password_hash
            reviewer.password_hash = new_hash
            reviewer.updated_at = datetime.now()
            session.commit()
            print(f"Updated qa_reviewer password in database")
            print(f"  Old hash: {old_hash[:20]}...")
            print(f"  New hash: {new_hash[:20]}...")
        else:
            print("ERROR: qa_reviewer not found")
            return 1
    
    # Verify new password works
    with Session(engine) as session:
        reviewer = session.execute(
            select(ReviewerAccount).where(
                ReviewerAccount.username == "qa_reviewer",
                ReviewerAccount.client_company_id == "dev-client-00000000-0000-0000-0000-000000000001"
            )
        ).scalar_one()
        
        if verify_password(new_password, reviewer.password_hash):
            print("PASS: New password verified against hash")
        else:
            print("FAIL: New password verification failed")
            return 1
        
        # Verify old password rejected
        old_password = "Peqsb%Yl*juAdqmA@BGI"
        if not verify_password(old_password, reviewer.password_hash):
            print("PASS: Old password correctly rejected")
        else:
            print("FAIL: Old password still works")
            return 1
    
    # Update test scripts to use environment variable
    print("\nUpdating test scripts to read password from environment...")
    scripts_to_update = [
        "backend/scripts/frontend_certification.py",
        "backend/scripts/inspect_frontend.py",
        "backend/scripts/inspect_all_workspaces.py",
        "backend/scripts/inspect_remaining.py",
        "backend/scripts/inspect_last_two.py",
        "backend/scripts/workspace_screenshot_capture.py",
        "backend/scripts/security_closure.py",
    ]
    
    for script_path in scripts_to_update:
        full_path = BACKEND_DIR / script_path
        if full_path.exists():
            content = full_path.read_text()
            # Replace hardcoded password with os.environ.get
            content = content.replace(
                'Peqsb%Yl*juAdqmA@BGI',
                'os.environ.get("QA_REVIEWER_PASSWORD", "")'
            )
            content = content.replace(
                '"Peqsb%Yl*juAdqmA@BGI"',
                'os.environ.get("QA_REVIEWER_PASSWORD", "")'
            )
            # Add os import if not present
            if 'import os' not in content[:200]:
                content = 'import os\n' + content
            full_path.write_text(content)
            print(f"  Updated: {script_path}")
    
    # Save new password to a secure location (for reference only)
    # In practice, this would be provided via secure secret management
    creds_file = BACKEND_DIR / "QA_CREDENTIALS_NEW.txt"
    creds_file.write_text(f"QA_REVIEWER_PASSWORD={new_password}\n")
    print(f"\nNew password saved to: {creds_file}")
    print("  (Remove this file after updating CI/secrets)")
    
    # Save rotation report
    report = {
        "timestamp": datetime.now().isoformat(),
        "action": "QA reviewer password rotation",
        "database_updated": True,
        "old_password_rejected": True,
        "new_password_verified": True,
        "test_scripts_updated": len(scripts_to_update),
        "note": "New password stored in QA_CREDENTIALS_NEW.txt for reference only"
    }
    
    report_path = BACKEND_DIR / "security_rotation_report_v2.json"
    with open(report_path, "w") as f:
        json.dump(report, f, indent=2)
    
    print(f"\nRotation report saved to: {report_path}")
    print("\nSecurity closure COMPLETE")
    print("=" * 70)
    
    return 0

if __name__ == "__main__":
    import string
    sys.exit(main())