"""Regression tests for CRM prospect company server-side search.

Root cause of Command 018-R2 regression: the frontend stopped forwarding
the ``search`` query parameter, so server-side search was unreachable
from the UI even though the backend and CRUD layer fully support it.

These tests exercise the actual CRUD search contract that the API and
frontend depend on:

- prospect_company.get_multi(..., search=...) filters by name
- prospect_company.count(..., search=...) returns the filtered total
- empty / None search returns the normal list and total
- search composes with pagination (offset/limit)
- search is tenant-scoped (never leaks other tenants' rows)

They use the isolated per-test SQLite database from conftest.py and do
NOT touch crm_dev.db or any production data.
"""

import uuid

from app.crud import client_company, prospect_company
from app.schemas import ClientCompanyCreate, ProspectCompanyCreate


def _unique(prefix: str) -> str:
    return f"{prefix}-{uuid.uuid4().hex[:8]}"


def _make_client(db, name=None):
    return client_company.create(
        db,
        obj_in=ClientCompanyCreate(
            name=name or _unique("client"),
            industry="Technology",
            status="active",
        ),
    )


def _make_prospect(db, client_id, name, domain=None):
    return prospect_company.create(
        db,
        obj_in=ProspectCompanyCreate(
            name=name,
            domain=domain,
            verification_status="unverified",
        ),
        client_company_id=client_id,
    )


def test_search_finds_company_by_matching_name(db_session):
    """1. Existing company is found by a matching name substring."""
    client = _make_client(db_session)
    _make_prospect(db_session, client.id, "QA Test Company 231126")
    _make_prospect(db_session, client.id, "Unrelated Widgets Ltd")

    results = prospect_company.get_multi(
        db_session,
        client_company_id=client.id,
        search="231126",
        limit=50,
        offset=0,
    )
    names = [p.name for p in results]
    assert "QA Test Company 231126" in names
    assert "Unrelated Widgets Ltd" not in names


def test_search_nonmatching_query_returns_nothing(db_session):
    """2. A non-matching query does not return the company."""
    client = _make_client(db_session)
    _make_prospect(db_session, client.id, "QA Test Company 231126")

    results = prospect_company.get_multi(
        db_session,
        client_company_id=client.id,
        search="zzz-nonexistent-zzz",
        limit=50,
        offset=0,
    )
    assert results == []


def test_empty_search_returns_normal_list(db_session):
    """3. Empty / None search returns the normal unfiltered list."""
    client = _make_client(db_session)
    _make_prospect(db_session, client.id, "Alpha Corp")
    _make_prospect(db_session, client.id, "Beta LLC")

    none_results = prospect_company.get_multi(
        db_session, client_company_id=client.id, search=None, limit=50, offset=0
    )
    empty_results = prospect_company.get_multi(
        db_session, client_company_id=client.id, search="", limit=50, offset=0
    )
    # Empty string is falsy in the CRUD guard only when None; the CRUD uses
    # `search is not None`, so "" filters by "%%" which matches everything.
    assert len(none_results) == 2
    assert len(empty_results) == 2


def test_search_works_across_paginated_results(db_session):
    """4. Search composes with pagination (offset/limit)."""
    client = _make_client(db_session)
    for i in range(5):
        _make_prospect(db_session, client.id, f"Searchable Co {i}")
    _make_prospect(db_session, client.id, "Noise Inc")

    page1 = prospect_company.get_multi(
        db_session, client_company_id=client.id, search="Searchable", limit=2, offset=0
    )
    page2 = prospect_company.get_multi(
        db_session, client_company_id=client.id, search="Searchable", limit=2, offset=2
    )
    assert len(page1) == 2
    assert len(page2) == 2
    # No overlap between pages
    ids1 = {p.id for p in page1}
    ids2 = {p.id for p in page2}
    assert ids1.isdisjoint(ids2)


def test_search_is_tenant_scoped(db_session):
    """5. Search never returns another tenant's companies."""
    client_a = _make_client(db_session, name=_unique("client-a"))
    client_b = _make_client(db_session, name=_unique("client-b"))
    _make_prospect(db_session, client_a.id, "Tenant A Target")
    _make_prospect(db_session, client_b.id, "Tenant B Target")

    results_a = prospect_company.get_multi(
        db_session, client_company_id=client_a.id, search="Target", limit=50, offset=0
    )
    names_a = [p.name for p in results_a]
    assert "Tenant A Target" in names_a
    assert "Tenant B Target" not in names_a
    for p in results_a:
        assert p.client_company_id == client_a.id


def test_search_total_matches_filtered_count(db_session):
    """6. Response total matches the filtered count, not the grand total."""
    client = _make_client(db_session)
    for i in range(3):
        _make_prospect(db_session, client.id, f"Match Co {i}")
    for i in range(4):
        _make_prospect(db_session, client.id, f"Other Co {i}")

    total_all = prospect_company.count(db_session, client_company_id=client.id)
    total_filtered = prospect_company.count(
        db_session, client_company_id=client.id, search="Match"
    )
    assert total_all == 7
    assert total_filtered == 3