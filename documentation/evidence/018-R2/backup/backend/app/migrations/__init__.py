"""Schema migration package for the CRM backend.

Provides a lightweight, versioned migration mechanism using SQL files.
No external dependencies beyond SQLAlchemy (already a project dependency).

Migration files are named <version>_<description>.sql and applied in
lexicographic order. Applied versions are recorded in the
schema_migrations table.

Usage:
    from app.migrations.manager import run_migrations
    run_migrations(engine)
"""
