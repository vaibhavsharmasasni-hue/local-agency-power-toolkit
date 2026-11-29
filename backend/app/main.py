"""AI Sales Agency FastAPI application (CRM foundation).

Wires together:
- Database session management (SQLite dev, PostgreSQL-ready)
- Versioned CRM API routes under /api/v1
- Application lifecycle (migrations on startup for dev)

No outreach, calling, payment, or AI agent logic is implemented here.
"""

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from slowapi import _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from slowapi.middleware import SlowAPIMiddleware

from app.api.v1 import api_router
from app.core.config import settings
from app.core.rate_limit import limiter
from app.database import init_db


def create_app() -> FastAPI:
    """Create and configure the FastAPI application."""
    app = FastAPI(
        title="AI Sales Agency Backend",
        version="0.2.0-crm-foundation",
        description="CRM backend foundation for the AI Sales Agency project. "
        "NOT PRODUCTION READY — local development only.",
    )

    # Add rate limiter — single canonical instance shared by all route modules
    app.state.limiter = limiter
    app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)
    app.add_middleware(SlowAPIMiddleware)

    # CORS is restricted to trusted localhost development origins only.
    # No wildcard production access is permitted.
    app.add_middleware(
        CORSMiddleware,
        allow_origins=[
            "http://localhost:3000",
            "http://localhost:5173",
            "http://localhost:5174",
            "http://127.0.0.1:3000",
            "http://127.0.0.1:5173",
            "http://127.0.0.1:5174",
        ],
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
        allow_headers=["Content-Type", "Authorization", "X-Client-Id", "X-CSRF-Token"],
    )

    @app.on_event("startup")
    def _startup() -> None:
        """Run database migrations on startup (development convenience)."""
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
