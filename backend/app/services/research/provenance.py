"""Source provenance classification for research candidates (Command 018-R7).

Distinguishes synthetic fixture data from real observed public-source
evidence so synthetic candidates can never be mistaken for real companies.

Classification is stored in the existing candidate ``data_source`` column
(no destructive migration required). UI and tests rely on these values.
"""

from __future__ import annotations

from enum import Enum


class Provenance(str, Enum):
    SYNTHETIC_FIXTURE = "SYNTHETIC_FIXTURE"
    REAL_PUBLIC_SOURCE = "REAL_PUBLIC_SOURCE"
    UNKNOWN_OR_UNVERIFIED = "UNKNOWN_OR_UNVERIFIED"


# Human-facing banner shown whenever synthetic data is displayed.
SYNTHETIC_BANNER = "SYNTHETIC DEMO — NOT REAL BUSINESS LEADS"


def classify_data_source(raw: str | None) -> Provenance:
    """Map a raw data_source value to a provenance classification.

    Conservative: anything not explicitly a known real public source is
    treated as UNKNOWN_OR_UNVERIFIED. Fixture sources are SYNTHETIC_FIXTURE.
    """
    if not raw:
        return Provenance.UNKNOWN_OR_UNVERIFIED
    value = raw.strip().lower()
    if value in ("fixture", "synthetic", "synthetic_fixture"):
        return Provenance.SYNTHETIC_FIXTURE
    if value in ("website", "public_source", "official_registry", "registry"):
        return Provenance.REAL_PUBLIC_SOURCE
    return Provenance.UNKNOWN_OR_UNVERIFIED