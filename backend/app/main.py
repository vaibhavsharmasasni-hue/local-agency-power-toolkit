"""AI Sales Agency FastAPI application (CRM foundation).

Wires together:
- Database session management (SQLite dev, PostgreSQL-ready)
- Versioned CRM API routes under /api/v1
- Application lifecycle (migrations on startup for dev)

No outreach, calling, payment, or AI agent logic is implemented here.
"""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from slowapi import _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from slowapi.middleware import SlowAPIMiddleware

from app.api.v1 import api_router
from app.core.rate_limit import limiter
from app.database import init_db
from app.security_hardening.headers import SecurityHeadersMiddleware


def _register_api_routes(app: FastAPI) -> None:
    """Register all API routes from api_router with /api/v1 prefix.
    
    FastAPI's include_router doesn't recursively flatten nested _IncludedRouter
    objects, so we manually extract routes with their prefixes and register
    them directly on the app's router.
    """
    for included in api_router.routes:
        if hasattr(included, 'include_context'):
            ctx = included.include_context
            prefix = ctx.prefix
            orig_router = ctx.included_router
            
            for route in orig_router.routes:
                if hasattr(route, 'path') and hasattr(route, 'methods'):
                    app.router.add_api_route(
                        path="/api/v1" + prefix + route.path,
                        endpoint=route.endpoint,
                        methods=route.methods,
                        response_model=route.response_model,
                        status_code=route.status_code,
                        tags=route.tags,
                        summary=route.summary,
                        description=route.description,
                        response_description=route.response_description,
                        responses=route.responses,
                        deprecated=route.deprecated,
                        operation_id=route.operation_id,
                        response_class=route.response_class,
                        name=route.name,
                        include_in_schema=route.include_in_schema,
                    )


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

    # Security headers middleware
    app.add_middleware(SecurityHeadersMiddleware)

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

    # Register API routes directly (bypasses include_router nesting issue)
    _register_api_routes(app)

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
