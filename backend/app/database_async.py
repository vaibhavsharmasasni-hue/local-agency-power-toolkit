"""Async database session for testing and async operations."""

from collections.abc import AsyncGenerator

from sqlalchemy import event
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.core.config import settings

# Create async engine
# Convert sync URL to async URL if needed
async_database_url = settings.database_url
if async_database_url.startswith("sqlite:///"):
    async_database_url = async_database_url.replace("sqlite:///", "sqlite+aiosqlite:///")
elif async_database_url.startswith("postgresql://"):
    async_database_url = async_database_url.replace("postgresql://", "postgresql+asyncpg://")

async_engine = create_async_engine(
    async_database_url,
    echo=False,
    future=True,
    connect_args=settings.database_connect_args,
)


@event.listens_for(async_engine.sync_engine, "connect")
def _set_sqlite_pragma(dbapi_connection, connection_record) -> None:
    """Enable foreign key enforcement for SQLite connections."""
    if hasattr(dbapi_connection, 'cursor'):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()


AsyncSessionLocal = async_sessionmaker(
    bind=async_engine,
    class_=AsyncSession,
    autoflush=False,
    expire_on_commit=False,
)


async def get_db_session() -> AsyncGenerator[AsyncSession, None]:
    """FastAPI dependency that yields an async database session."""
    async with AsyncSessionLocal() as session:
        try:
            yield session
        finally:
            await session.close()


async def init_async_db() -> None:
    """Initialize the async database by applying versioned migrations."""
    from app.migrations.manager import run_migrations
    # Run migrations on sync engine
    run_migrations(async_engine.sync_engine)

    if settings.dev_mode:
        async with AsyncSessionLocal() as session:
            try:
                from app.bootstrap import ensure_dev_tenant
                await ensure_dev_tenant(session)
            except RuntimeError:
                pass