"""AI Sales Agency FastAPI application foundation.

Minimal application factory exposing a health endpoint only.
No database, agents, voice, telephony, or payments are wired at this stage.
"""

from fastapi import FastAPI


def create_app() -> FastAPI:
    """Create and configure the FastAPI application."""
    app = FastAPI(
        title="AI Sales Agency Backend",
        version="0.1.0-foundation",
        description="Foundation scaffold for the AI Sales Agency project.",
    )

    @app.get("/health", tags=["health"])
    def health() -> dict:
        """Health check endpoint.

        Returns service identity only. Does not assert database, agent,
        voice, or telephony health.
        """
        return {
            "status": "ok",
            "service": "ai-sales-agency-backend",
            "stage": "foundation",
        }

    return app


app = create_app()
