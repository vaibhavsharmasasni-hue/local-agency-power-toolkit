#!/usr/bin/env python3
"""
Kilo Improvement #2: Cross-Module Persistence and Migration Validation (ARCHITECTURE)

Verifies that every SQLAlchemy model class with a __table__ has a corresponding
table in the database after migrations are run. Detects models that exist in
code but lack migration coverage.

Usage:
    python scripts/migration_validation.py
"""

from __future__ import annotations

import os
import sys

from sqlalchemy import create_engine, inspect
from sqlalchemy.orm import declarative_base

BACKEND_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BACKEND_DIR)

# Import all model modules to register them with Base.metadata
import app.models.base  # noqa: F401
import app.models.client_company  # noqa: F401
import app.models.prospect_company  # noqa: F401
import app.models.contact  # noqa: F401
import app.models.lead  # noqa: F401
import app.models.deal  # noqa: F401
import app.models.crm_activity  # noqa: F401
import app.models.audit_event  # noqa: F401
import app.models.campaign  # noqa: F401
import app.models.scheduler  # noqa: F401
import app.models.consent  # noqa: F401
import app.models.call_history  # noqa: F401

from app.models.base import Base


def get_model_tables() -> set[str]:
    """Get all table names from SQLAlchemy model metadata."""
    return {table.name for table in Base.metadata.tables.values()}


def get_database_tables(engine) -> set[str]:
    """Get all table names from the database."""
    inspector = inspect(engine)
    return set(inspector.get_table_names())


def main() -> int:
    print("=== Kilo Improvement #2: Migration Validation ===\n")

    # Create a temp database and run migrations
    import tempfile
    tmp = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
    tmp.close()
    db_path = tmp.name

    try:
        engine = create_engine(f"sqlite:///{db_path}")
        from app.migrations.manager import run_migrations
        run_migrations(engine)

        model_tables = get_model_tables()
        db_tables = get_database_tables(engine)
        engine.dispose()

        missing_from_db = model_tables - db_tables
        extra_in_db = db_tables - model_tables

        errors = 0

        if missing_from_db:
            print(f"[FAIL] {len(missing_from_db)} model table(s) missing from database:")
            for table in sorted(missing_from_db):
                print(f"  {table}")
            errors += len(missing_from_db)
        else:
            print("[PASS] All model tables exist in database after migrations")

        if extra_in_db:
            print(f"[INFO] {len(extra_in_db)} table(s) in database not in models:")
            for table in sorted(extra_in_db):
                print(f"  {table}")
        else:
            print("[PASS] No extra tables in database")

        if errors:
            print(f"\nRESULT: {errors} migration gap(s) detected")
            return 1

        print("\nRESULT: All model tables covered by migrations")
        return 0

    finally:
        if os.path.exists(db_path):
            try:
                os.remove(db_path)
            except PermissionError:
                pass


if __name__ == "__main__":
    sys.exit(main())
