"""AI Sales Agency FastAPI application (CRM foundation).

Wires together:
- Database session management (SQLite dev, PostgreSQL-ready)
- Versioned CRM API routes under /api/v1
- Application lifecycle (create tables on startup for dev)

No outreach, calling, payment, or AI agent logic is implemented here.
"""

from fastapi import FastAPI

from app.api.v1 import api_router
from app.database import init_db


def create_app() -> FastAPI:
    """Create and configure the FastAPI application."""
    app = FastAPI(
        title="AI Sales Agency Backend",
        version="0.2.0-crm-foundation",
        description="CRM backend foundation for the AI Sales Agency project. "
        "NOT PRODUCTION READY — local development only.",
    )

    @app.on_event("startup")
    def _startup() -> None:
        """Create database tables on startup (development convenience)."""
        init_db()

    app.include_router(api_router, prefix="/api/v1")

    @app.get("/health", tags=["health"])
    def health() -> dict:
        """Health check endpoint.

        Returns service identity only. Does not assert database,
        agent, voice, or telephony health.
        """
        return {
            "status": "ok",
            "service": "ai-sales-agency-backend",
            "stage": "crm-foundation",
        }

    return app


app = create_app()
