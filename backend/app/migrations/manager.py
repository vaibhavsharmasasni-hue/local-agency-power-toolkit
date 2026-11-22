"""Lightweight versioned migration runner.

Reads SQL migration files from backend/migrations/ and applies pending
ones in order. Tracks applied versions in a schema_migrations table.

Migration files are named: <version>_<description>.sql
(e.g. 001_initial_schema.sql, 002_add_contact_email.sql)

Designed for SQLite dev and PostgreSQL production. Migration SQL should
be compatible with both where possible.
"""

import os
import re
from typing import List

from sqlalchemy import create_engine, text, Table, Column, String, MetaData
from sqlalchemy.engine import Engine

MIGRATIONS_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)))

_VERSION_RE = re.compile(r"^(\d+)_.*\.sql$")


def _migration_files() -> List[str]:
    """Return sorted list of migration file paths."""
    if not os.path.isdir(MIGRATIONS_DIR):
        return []
    files = [
        f for f in os.listdir(MIGRATIONS_DIR)
        if _VERSION_RE.match(f)
    ]
    files.sort()
    return [os.path.join(MIGRATIONS_DIR, f) for f in files]


def _ensure_migration_table(engine: Engine) -> None:
    """Create the schema_migrations table if it doesn't exist."""
    with engine.begin() as conn:
        conn.execute(text("""
            CREATE TABLE IF NOT EXISTS schema_migrations (
                version VARCHAR(50) PRIMARY KEY,
                applied_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """))


def _applied_versions(engine: Engine) -> set:
    """Return the set of already-applied migration versions."""
    with engine.connect() as conn:
        result = conn.execute(text("SELECT version FROM schema_migrations"))
        return {row[0] for row in result.fetchall()}


def _record_migration(engine: Engine, version: str) -> None:
    """Record a migration version as applied."""
    with engine.begin() as conn:
        conn.execute(
            text("INSERT INTO schema_migrations (version) VALUES (:v)"),
            {"v": version},
        )


def run_migrations(engine: Engine) -> List[str]:
    """Apply all pending migrations and return the list of applied versions.

    Safe to call multiple times — already-applied migrations are skipped.
    """
    _ensure_migration_table(engine)
    applied = _applied_versions(engine)
    newly_applied: List[str] = []

    for path in _migration_files():
        filename = os.path.basename(path)
        version = _VERSION_RE.match(filename).group(1)
        if version in applied:
            continue

        with open(path, "r", encoding="utf-8") as f:
            sql = f.read()

        with engine.begin() as conn:
            # Execute each statement separated by semicolons
            for statement in sql.split(";"):
                statement = statement.strip()
                if statement:
                    conn.execute(text(statement))
            _record_migration(engine, version)

        newly_applied.append(version)

    return newly_applied


def migration_status(engine: Engine) -> dict:
    """Return migration status information."""
    _ensure_migration_table(engine)
    applied = _applied_versions(engine)
    all_files = _migration_files()
    pending = []
    for path in all_files:
        filename = os.path.basename(path)
        version = _VERSION_RE.match(filename).group(1)
        if version not in applied:
            pending.append(version)
    return {
        "applied": sorted(applied),
        "pending": pending,
        "total_available": len(all_files),
    }
