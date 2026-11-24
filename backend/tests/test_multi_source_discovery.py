"""Multi-source discovery tests (Command 018-R16, Stage 04).

Verifies source governance, two-source discovery with distinct field formats,
normalization, deduplication (confirmed/possible/distinct/insufficient),
and provenance. No network. No real businesses.
"""

import pytest

from app.services.research.discovery import (
    discover_from_sources,
    list_sources,
    resolve_duplicate,
    normalize_record,
    is_source_available,
    CONFIRMED_DUPLICATE,
    POSSIBLE_DUPLICATE,
    DISTINCT,
    INSUFFICIENT_EVIDENCE,
)
from app.services.research.provenance import Provenance


def test_source_registry_default_deny():
    """No source is approved for LIVE access."""
    for s in list_sources():
        assert s["live_access_allowed"] is False


def test_two_source_discovery_normalizes():
    """Source A and B have different formats; both normalize uniformly."""
    res = discover_from_sources(["synthetic-alpha", "synthetic-beta"])
    assert res["total"] == 4
    for r in res["records"]:
        assert "company_name" in r
        assert "industry" in r
        assert "registration_id" in r
        assert r["provenance"] == Provenance.SYNTHETIC_FIXTURE.value


def test_strong_identifier_duplicate_confirmed():
    """Same registration_id across sources -> CONFIRMED_DUPLICATE."""
    res = discover_from_sources(["synthetic-alpha", "synthetic-beta"])
    # Acme appears in A (REG-A-001) and B (REG-A-001) -> confirmed duplicate.
    acme = [r for r in res["records"] if "Acme" in (r["company_name"] or "")]
    assert len(acme) == 2
    assert any(r["duplicate_status"] == CONFIRMED_DUPLICATE for r in acme)


def test_distinct_records_counted():
    res = discover_from_sources(["synthetic-alpha", "synthetic-beta"])
    assert res["distinct"] >= 3


def test_missing_fields_stay_unknown():
    """Records with missing fields do not fabricate values."""
    rec = normalize_record({"company_name": "", "industry": None, "registration_id": ""})
    assert rec["company_name"] is None
    assert rec["industry"] is None


def test_insufficient_evidence():
    cls, _ = resolve_duplicate([], {"company_name": None, "registration_id": None})
    assert cls == INSUFFICIENT_EVIDENCE


def test_possible_duplicate_by_name():
    existing = [{"company_name": "Acme Widgets Inc", "registration_id": "R1", "source_record_id": "s1"}]
    cand = {"company_name": "Acme Widgets LLC", "registration_id": None}
    cls, matched = resolve_duplicate(existing, cand)
    assert cls == POSSIBLE_DUPLICATE
    assert matched == "s1"


def test_distinct_by_name_and_id():
    existing = [{"company_name": "Acme Widgets Inc", "registration_id": "R1", "source_record_id": "s1"}]
    cand = {"company_name": "Globex Software", "registration_id": "R2"}
    cls, _ = resolve_duplicate(existing, cand)
    assert cls == DISTINCT


def test_unknown_source_rejected():
    assert is_source_available("evil.example.com") is False
    res = discover_from_sources(["evil.example.com"])
    assert res["total"] == 0


def test_no_outreach_fields():
    """Discovery records never carry outreach/contact/intent fields."""
    res = discover_from_sources(["synthetic-alpha", "synthetic-beta"])
    forbidden = {"email", "phone", "buying_intent", "outreach_eligible", "contact"}
    for r in res["records"]:
        assert not (forbidden & set(r.keys()))