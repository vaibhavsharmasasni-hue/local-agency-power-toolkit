"""Pytest configuration for CRM backend tests.

Uses an isolated SQLite database file under backend/tests/test_data/
so tests do not touch any production data.

Schema is created via versioned migrations (sole source of truth),
not SQLAlchemy create_all().
"""

import os
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pytest
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker

from app.migrations.manager import run_migrations
from app.models import (  # noqa: F401  register all models with Base.metadata
    ClientCompany,
    ProspectCompany,
    Contact,
    Lead,
    Deal,
    CrmActivity,
    AuditEvent,
)
from app.models.base import Base  # noqa: F401  import for conftest compatibility


TEST_DB_PATH = os.path.join(
    os.path.dirname(os.path.abspath(__file__)), "test_data", "test_crm.db"
)


@pytest.fixture(scope="function")
def db_session():
    """Provide an isolated SQLite session for each test."""
    # Use a temporary file to avoid permission issues
    with tempfile.NamedTemporaryFile(suffix='.db', delete=False) as tmp:
        temp_db_path = tmp.name

    try:
        os.makedirs(os.path.dirname(temp_db_path), exist_ok=True)
        # Remove any leftover test db
        if os.path.exists(temp_db_path):
            try:
                os.remove(temp_db_path)
            except PermissionError:
                pass  # Ignore permission errors

        test_engine = create_engine(
            f"sqlite:///{temp_db_path}",
            connect_args={"check_same_thread": False},
        )

        @event.listens_for(test_engine, "connect")
        def _set_sqlite_pragma(dbapi_connection, connection_record) -> None:
            cursor = dbapi_connection.cursor()
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.close()

        run_migrations(test_engine)
        TestSessionLocal = sessionmaker(bind=test_engine)
        db = TestSessionLocal()
        try:
            yield db
        finally:
            db.close()
            test_engine.dispose()
            if os.path.exists(temp_db_path):
                try:
                    os.remove(temp_db_path)
                except PermissionError:
                    pass
    except Exception:
        if os.path.exists(temp_db_path):
            try:
                os.remove(temp_db_path)
            except PermissionError:
                pass
        raise