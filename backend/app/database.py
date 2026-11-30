"""Database session and engine abstraction (synchronous).

Uses SQLite by default via Python's built-in sqlite3 driver — no
greenlet or external async driver required. Designed so the CRM can
transition to PostgreSQL (production) by changing only DATABASE_URL.
"""

from collections.abc import Generator

from sqlalchemy import create_engine, event
from sqlalchemy.orm import Session, sessionmaker

from app.bootstrap import ensure_dev_tenant
from app.core.config import settings
from app.migrations.manager import run_migrations

engine = create_engine(
    settings.database_url.replace("+aiosqlite", ""),
    echo=False,
    future=True,
    connect_args=settings.database_connect_args,
)


@event.listens_for(engine, "connect")
def _set_sqlite_pragma(dbapi_connection, connection_record) -> None:
    """Enable foreign key enforcement for SQLite connections."""
    cursor = dbapi_connection.cursor()
    cursor.execute("PRAGMA foreign_keys=ON")
    cursor.close()


SessionLocal = sessionmaker(
    bind=engine,
    class_=Session,
    autoflush=False,
    expire_on_commit=False,
)


def get_db() -> Generator[Session, None, None]:
    """FastAPI dependency that yields a synchronous database session."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def init_db() -> None:
    """Initialize the database by applying versioned migrations.

    Migrations are the sole source of truth for schema creation and
    upgrades. SQLAlchemy create_all() is intentionally NOT used here to
    avoid duplicate-column conflicts with migration ALTER TABLE statements.

    In development mode, attempts to ensure the dev tenant exists.
    If bootstrap is disabled and the tenant is missing, startup continues
    — the fail-closed behavior is enforced at the route level (all CRM
    operations return 404 when the tenant context does not resolve).

    Safe to call multiple times — already-applied migrations are skipped.
    """
    run_migrations(engine)

    if settings.dev_mode:
        db = SessionLocal()
        try:
            ensure_dev_tenant(db)
        except RuntimeError:
            # Dev tenant missing and bootstrap disabled — fail closed at
            # the route level, not at startup.
            pass
        finally:
            db.close()
