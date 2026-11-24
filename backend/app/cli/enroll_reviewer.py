"""Trusted local reviewer enrollment CLI (Command 018-R8).

Creates a reviewer account with a bcrypt-hashed password. Intended for
LOCAL DEVELOPMENT only. Never prints or logs the password. Never creates
a default account automatically — an operator must run this explicitly.

Usage:
    python -m app.cli.enroll_reviewer --username alice --role reviewer
    python -m app.cli.enroll_reviewer --username bob --role import_manager

The password is read securely via getpass (not echoed).
"""

from __future__ import annotations

import argparse
import getpass
import sys

from app.core.config import settings
from app.crud import reviewer_account
from app.database import SessionLocal
from app.migrations.manager import run_migrations
from app.services.auth_security import hash_password


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Enroll a local reviewer account")
    parser.add_argument("--username", required=True)
    parser.add_argument(
        "--role",
        default="reviewer",
        choices=["reviewer", "import_manager", "research_executor"],
    )
    parser.add_argument(
        "--tenant",
        default=settings.dev_tenant_id,
        help="Tenant (client company) id; defaults to dev tenant",
    )
    args = parser.parse_args(argv)

    if not settings.research_fixture_mode_enabled and settings.app_env == "production":
        print(
            "Refusing to enroll: production environment requires a reviewed "
            "identity provider, not this local CLI.",
            file=sys.stderr,
        )
        return 2

    password = getpass.getpass("New reviewer password: ")
    if not password:
        print("Password must not be empty.", file=sys.stderr)
        return 1
    confirm = getpass.getpass("Confirm password: ")
    if password != confirm:
        print("Passwords do not match.", file=sys.stderr)
        return 1

    db = SessionLocal()
    try:
        run_migrations(db.get_bind())
        existing = reviewer_account.get_by_username(
            db, client_company_id=args.tenant, username=args.username
        )
        if existing is not None:
            print(
                f"Reviewer '{args.username}' already exists for tenant {args.tenant}.",
                file=sys.stderr,
            )
            return 1
        reviewer_account.create_account(
            db,
            client_company_id=args.tenant,
            username=args.username,
            password_hash=hash_password(password),
            role=args.role,
        )
        db.commit()
        # Never print the password or hash.
        print(f"Created reviewer '{args.username}' (role: {args.role}).")
        return 0
    finally:
        db.close()


if __name__ == "__main__":
    raise SystemExit(main())