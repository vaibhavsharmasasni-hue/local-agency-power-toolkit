"""Database session and engine abstraction (synchronous).

Uses SQLite by default via Python's built-in sqlite3 driver — no
greenlet or external async driver required. Designed so the CRM can
transition to PostgreSQL (production) by changing only DATABASE_URL.
"""

from typing import Generator
from sqlalchemy import create_engine, event
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import settings
from app.models.base import Base  # shared Base — all models register here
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
    """Create all tables defined on Base, then apply pending migrations.

    Intended for development/test use. Production migrations are managed
    separately under backend/migrations. Migration SQL uses IF NOT EXISTS
    so it is safe to run after create_all().
    """
    Base.metadata.create_all(bind=engine)
    run_migrations(engine)
