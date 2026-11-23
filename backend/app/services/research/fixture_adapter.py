"""Offline fixture source adapter for Lead Hunter research execution.

Provides a concrete SourceAdapter that serves SYNTHETIC, bundled fixture
HTML — it performs NO network access. This lets the research pipeline run
end-to-end (discovery -> validation -> extraction -> verification ->
deduplication -> qualification -> review-ready) using controlled local
data for development, demos, and tests.

Safety properties:
- No sockets, no HTTP, no DNS. validate_source uses string-only SSRF
  checks (is_safe_public_url) so fixtures never trigger resolution.
- Every fixture uses example.com-style domains and clearly synthetic data.
- provenance records mark data_source as 'fixture' and evidence as such.
"""

from __future__ import annotations

from typing import Optional

from app.services.research.provenance import Provenance
from app.services.research.source_adapter import (
    ExtractedCompany,
    SourceAdapter,
    SourceFetchResult,
    is_safe_public_url,
)


# Synthetic fixture content keyed by URL. These are NOT real businesses.
DEFAULT_FIXTURES: dict[str, dict] = {
    "https://acme-fixture.example.com/": {
        "title": "Acme Fixture Manufacturing Co",
        "industry": "manufacturing",
        "city": "Austin",
        "region": "TX",
        "description": "Acme Fixture Manufacturing Co builds industrial widgets for the US market.",
        "services": "industrial widget manufacturing",
    },
    "https://globex-fixture.example.com/": {
        "title": "Globex Fixture Software Inc",
        "industry": "software",
        "city": "Seattle",
        "region": "WA",
        "description": "Globex Fixture Software Inc provides a SaaS CRM platform for mid-market teams.",
        "services": "SaaS CRM platform",
    },
    "https://initech-fixture.example.com/": {
        "title": "Initech Fixture Analytics LLC",
        "industry": "software",
        "city": "Boston",
        "region": "MA",
        "description": "Initech Fixture Analytics LLC delivers data analytics and reporting tools.",
        "services": "data analytics platform",
    },
}


def _render_html(url: str, data: dict) -> str:
    """Render deterministic synthetic HTML for a fixture record."""
    title = data.get("title", "")
    industry = data.get("industry", "")
    city = data.get("city", "")
    region = data.get("region", "")
    description = data.get("description", "")
    services = data.get("services", "")
    return (
        f"<html><head><title>{title}</title></head><body>"
        f"<h1>{title}</h1>"
        f"<p class='industry'>Industry: {industry}</p>"
        f"<p class='location'>Location: {city}, {region}</p>"
        f"<p class='description'>{description}</p>"
        f"<p class='services'>Services: {services}</p>"
        f"</body></html>"
    )


class FixtureSourceAdapter(SourceAdapter):
    """Concrete adapter serving bundled synthetic HTML — never the network."""

    adapter_name = "fixture"
    source_classification = "business_directory"

    def __init__(self, fixtures: Optional[dict[str, dict]] = None):
        self._fixtures = fixtures if fixtures is not None else DEFAULT_FIXTURES

    def can_fetch(self, url: str) -> bool:
        return url in self._fixtures

    def validate_source(self, url: str) -> bool:
        # Offline fixtures: string-only SSRF check, no DNS resolution.
        return url in self._fixtures and is_safe_public_url(url)

    def fetch(self, url: str) -> SourceFetchResult:
        data = self._fixtures.get(url)
        if data is None:
            return SourceFetchResult(
                url=url, success=False, error_message="fixture not found"
            )
        return SourceFetchResult(
            url=url,
            success=True,
            html_content=_render_html(url, data),
            source_title=data.get("title"),
            status_code=200,
        )

    def extract(self, html_content: str, url: str) -> ExtractedCompany:
        data = self._fixtures.get(url, {})
        return ExtractedCompany(
            company_name=data.get("title", ""),
            website=url,
            domain=url.split("//", 1)[-1].rstrip("/"),
            industry=data.get("industry"),
            city=data.get("city"),
            region=data.get("region"),
            business_description=data.get("description"),
            published_services=data.get("services"),
            data_source=Provenance.SYNTHETIC_FIXTURE.value,
            source_url=url,
            source_title=data.get("title"),
            facts=[data.get("description", "")] if data.get("description") else [],
            confidence="medium",
            verification_outcome="verified",
        )

    def seed_urls(self) -> list[str]:
        return list(self._fixtures.keys())


# Registry of named fixture sets. Only allowlisted names may be executed.
FIXTURE_REGISTRY: dict[str, dict[str, dict]] = {
    "default": DEFAULT_FIXTURES,
}


def get_fixture_set(name: str) -> dict[str, dict] | None:
    """Return the fixture set for an allowlisted name, else None."""
    return FIXTURE_REGISTRY.get(name)