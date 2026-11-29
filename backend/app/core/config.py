"""Application configuration.

All runtime configuration is sourced from environment variables with
sensible development defaults. No secrets are stored in this file.
"""

from functools import lru_cache
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    app_name: str = "ai-sales-agency-backend"
    app_env: str = "development"
    debug: bool = True
    testing: bool = False

    # Database. Defaults to SQLite stored inside the project directory.
    # Override with DATABASE_URL for PostgreSQL in production.
    database_url: str = "sqlite:////sessions/friendly-practical-cannon/mnt/vam ai agency/crm_dev.db"

    # Development tenant configuration.
    # In development mode, the backend resolves tenant identity from this
    # server-configured value — NEVER from an arbitrary request header.
    # Set DEV_MODE=false to disable development tenant resolution (fail closed).
    dev_mode: bool = True
    dev_tenant_id: str = "dev-client-00000000-0000-0000-0000-000000000001"

    # Bootstrap mode controls whether the public POST /client-companies/ API
    # can create new tenants. In local development this may be enabled for
    # convenience. In production it must remain False — tenant creation is
    # handled by a controlled administrative process, not a public endpoint.
    bootstrap_enabled: bool = False

    # Research execution controls (Command 018-R7).
    # Fixture execution is an OFFLINE, synthetic-data path. It must be
    # explicitly enabled and is intended for local development / demos only.
    # Production must keep this False so privileged execution fails closed.
    research_fixture_mode_enabled: bool = False

    # Allowlist of fixture set identifiers permitted for fixture execution.
    # Caller-supplied fixture IDs must match one of these; arbitrary paths /
    # URLs are rejected. Empty allowlist disables fixture execution entirely.
    research_fixture_allowlist: str = "default"

    # Bounds to prevent runaway execution.
    research_max_candidates_per_job: int = 100

    # Reviewer authentication (Command 018-R8).
    # LOCAL-DEVELOPMENT ONLY. Disabled by default => all review/import and
    # login routes fail closed. Production must keep this False until a
    # reviewed identity provider, session controls and role enforcement exist.
    reviewer_auth_enabled: bool = False

    # HMAC secret for signing session tokens. MUST be set via env in any
    # real use; when empty and auth is enabled the app refuses to issue
    # tokens (fail closed). Never commit a real secret.
    reviewer_session_secret: str = ""

    # Session lifetime and login throttling.
    reviewer_session_ttl_seconds: int = 3600
    reviewer_login_max_attempts: int = 5
    reviewer_login_window_seconds: int = 300

    @property
    def fixture_allowlist(self) -> set[str]:
        return {
            x.strip()
            for x in self.research_fixture_allowlist.split(",")
            if x.strip()
        }

    @property
    def database_connect_args(self) -> dict:
        if self.database_url.startswith("sqlite"):
            return {"check_same_thread": False}
        return {}

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"


@lru_cache()
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
