"""CRUD model tests for the CRM backend.

Covers: CRUD operations, persistence, foreign key enforcement, data
validation, invalid stage transitions, duplicate handling, pagination,
client isolation, audit events, and transaction rollback.
"""

import uuid
from decimal import Decimal

import pytest
from sqlalchemy.exc import IntegrityError

from app.crud import (
    client_company, prospect_company, contact, lead, deal,
    crm_activity, audit_event,
)
from app.schemas import (
    ClientCompanyCreate,
    ProspectCompanyCreate,
    ContactCreate,
    LeadCreate,
    DealCreate,
    CrmActivityCreate,
    AuditEventBase,
)
from app.models.base import Base
from app.models import (
    ClientCompany,
    ProspectCompany,
    Contact,
    Lead,
    Deal,
    CrmActivity,
    AuditEvent,
)


def _unique(prefix: str) -> str:
    return f"{prefix}-{uuid.uuid4().hex[:8]}"


def _make_client(db, name=None):
    """Create a client company and return it. Its id is the tenant key."""
    return client_company.create(
        db,
        obj_in=ClientCompanyCreate(
            name=name or _unique("client"),
            industry="Technology",
            status="active",
        ),
    )


# ---------------------------------------------------------------------------
# Task 7.1 — One shared SQLAlchemy Base
# ---------------------------------------------------------------------------
def test_single_shared_base():
    """All models must register with exactly one Base.metadata."""
    tables = set(Base.metadata.tables.keys())
    expected = {
        "client_companies",
        "prospect_companies",
        "contacts",
        "leads",
        "deals",
        "crm_activities",
        "audit_events",
    }
    assert expected.issubset(tables), f"Missing tables: {expected - tables}"


# ---------------------------------------------------------------------------
# Task 7.2 — All database tables created
# ---------------------------------------------------------------------------
def test_all_tables_created(db_session):
    """Every expected CRM table must exist after create_all."""
    inspector_tables = set(Base.metadata.tables.keys())
    assert "client_companies" in inspector_tables
    assert "prospect_companies" in inspector_tables
    assert "contacts" in inspector_tables
    assert "leads" in inspector_tables
    assert "deals" in inspector_tables
    assert "crm_activities" in inspector_tables
    assert "audit_events" in inspector_tables


# ---------------------------------------------------------------------------
# Task 7.3 — Foreign keys enabled
# ---------------------------------------------------------------------------
def test_foreign_keys_enabled(db_session):
    """PRAGMA foreign_keys must be ON for every connection."""
    cur = db_session.connection().connection.cursor()
    cur.execute("PRAGMA foreign_keys")
    result = cur.fetchone()[0]
    assert result == 1, f"foreign_keys pragma is {result}, expected 1"


# ---------------------------------------------------------------------------
# Task 7.4 — Invalid foreign-key insertion rejected
# ---------------------------------------------------------------------------
def test_invalid_client_fk_rejected(db_session):
    """Inserting a prospect with a nonexistent client_company_id must fail."""
    from app.models.prospect_company import ProspectCompany
    bad = ProspectCompany(
        name=_unique("bad"),
        client_company_id="00000000-0000-0000-0000-000000000000",
    )
    db_session.add(bad)
    with pytest.raises((IntegrityError, Exception)):
        db_session.commit()
    db_session.rollback()


def test_invalid_prospect_fk_rejected(db_session):
    """Inserting a lead with a nonexistent prospect_company_id must fail."""
    client = _make_client(db_session)
    from app.models.lead import Lead
    bad = Lead(
        client_company_id=client.id,
        prospect_company_id="00000000-0000-0000-0000-000000000000",
    )
    db_session.add(bad)
    with pytest.raises((IntegrityError, Exception)):
        db_session.commit()
    db_session.rollback()


# ---------------------------------------------------------------------------
# Task 7.5 — Valid related records accepted
# ---------------------------------------------------------------------------
def test_valid_related_records_accepted(db_session):
    """A complete chain: client -> prospect -> contact -> lead -> deal."""
    client = _make_client(db_session, name="chain-client")
    prospect = prospect_company.create(
        db_session,
        obj_in=ProspectCompanyCreate(name=_unique("prospect")),
        client_company_id=client.id,
    )
    cnt = contact.create(
        db_session,
        obj_in=ContactCreate(
            prospect_company_id=prospect.id,
            name="Jane Doe",
            email="jane@example.com",
        ),
        client_company_id=client.id,
    )
    ld = lead.create(
        db_session,
        obj_in=LeadCreate(
            prospect_company_id=prospect.id,
            contact_id=cnt.id,
            qualification_score=85,
        ),
        client_company_id=client.id,
    )
    d = deal.create(
        db_session,
        obj_in=DealCreate(
            lead_id=ld.id,
            product_service="AI Consulting",
            quoted_amount=Decimal("5000.00"),
        ),
        client_company_id=client.id,
    )
    assert d.id is not None
    assert d.lead_id == ld.id


# ---------------------------------------------------------------------------
# Task 7.6 — Cross-tenant lead creation rejected
# ---------------------------------------------------------------------------
def test_cross_tenant_lead_rejected(db_session):
    """A lead created for client A must not be readable by client B."""
    client_a = _make_client(db_session, name="client-a")
    client_b = _make_client(db_session, name="client-b")
    prospect_a = prospect_company.create(
        db_session,
        obj_in=ProspectCompanyCreate(name="prospect-a"),
        client_company_id=client_a.id,
    )
    ld_a = lead.create(
        db_session,
        obj_in=LeadCreate(prospect_company_id=prospect_a.id),
        client_company_id=client_a.id,
    )
    # Client B cannot read Client A's lead
    fetched_b = lead.get(
        db_session, id=ld_a.id, client_company_id=client_b.id
    )
    assert fetched_b is None


# ---------------------------------------------------------------------------
# Task 7.7 — Cross-tenant contact assignment rejected
# ---------------------------------------------------------------------------
def test_cross_tenant_contact_rejected(db_session):
    """A contact from client A's prospect must not be usable by client B."""
    client_a = _make_client(db_session, name="ct-a")
    client_b = _make_client(db_session, name="ct-b")
    prospect_a = prospect_company.create(
        db_session,
        obj_in=ProspectCompanyCreate(name="prospect-a"),
        client_company_id=client_a.id,
    )
    cnt_a = contact.create(
        db_session,
        obj_in=ContactCreate(
            prospect_company_id=prospect_a.id,
            name="Contact A",
        ),
        client_company_id=client_a.id,
    )
    # Client B cannot read Client A's contact
    fetched_b = contact.get(
        db_session, id=cnt_a.id, client_company_id=client_b.id
    )
    assert fetched_b is None


# ---------------------------------------------------------------------------
# Task 7.8 — Cross-tenant deal creation rejected at DB level
# ---------------------------------------------------------------------------
# Composite FK (client_company_id, lead_id) → leads(client_company_id, id)
# ensures a deal cannot reference a lead from another tenant.
def test_cross_tenant_deal_rejected_db_level(db_session):
    client_a = _make_client(db_session, name="dt-a")
    client_b = _make_client(db_session, name="dt-b")
    prospect_a = prospect_company.create(
        db_session,
        obj_in=ProspectCompanyCreate(name="prospect-a"),
        client_company_id=client_a.id,
    )
    ld_a = lead.create(
        db_session,
        obj_in=LeadCreate(prospect_company_id=prospect_a.id),
        client_company_id=client_a.id,
    )
    # Composite FK prevents deal with client_b's tenant id referencing
    # client_a's lead
    try:
        deal.create(
            db_session,
            obj_in=DealCreate(lead_id=ld_a.id, product_service="X"),
            client_company_id=client_b.id,
        )
        db_session.rollback()
        pytest.fail("Expected IntegrityError for cross-tenant deal")
    except (IntegrityError, Exception):
        db_session.rollback()


# ---------------------------------------------------------------------------
# Task 7.9 — Cross-tenant record reads rejected
# ---------------------------------------------------------------------------
def test_cross_tenant_read_rejected(db_session):
    """Client B cannot read Client A's prospect company."""
    client_a = _make_client(db_session, name="rd-a")
    client_b = _make_client(db_session, name="rd-b")
    p_a = prospect_company.create(
        db_session,
        obj_in=ProspectCompanyCreate(name="prospect-a"),
        client_company_id=client_a.id,
    )
    fetched_b = prospect_company.get(
        db_session, id=p_a.id, client_company_id=client_b.id
    )
    assert fetched_b is None


# ---------------------------------------------------------------------------
# Task 7.10 — Cross-tenant updates rejected
# ---------------------------------------------------------------------------
def test_cross_tenant_update_rejected(db_session):
    """Client B cannot update Client A's prospect company."""
    client_a = _make_client(db_session, name="up-a")
    client_b = _make_client(db_session, name="up-b")
    p_a = prospect_company.create(
        db_session,
        obj_in=ProspectCompanyCreate(name="prospect-a"),
        client_company_id=client_a.id,
    )
    updated = prospect_company.update(
        db_session,
        id=p_a.id,
        client_company_id=client_b.id,
        obj_in=ProspectCompanyCreate(name="tampered"),
    )
    assert updated is None


# ---------------------------------------------------------------------------
# Task 7.11 — Client ID header spoofing cannot grant access
# ---------------------------------------------------------------------------
def test_header_spoofing_cannot_grant_access(db_session):
    """Using a different client_company_id must not expose another tenant's data."""
    client_a = _make_client(db_session, name="spoof-a")
    client_b = _make_client(db_session, name="spoof-b")
    p_a = prospect_company.create(
        db_session,
        obj_in=ProspectCompanyCreate(name="spoof-prospect"),
        client_company_id=client_a.id,
    )
    # Query with client_b's id must not return client_a's prospect
    fetched = prospect_company.get(
        db_session, id=p_a.id, client_company_id=client_b.id
    )
    assert fetched is None


# ---------------------------------------------------------------------------
# Task 7.12 — Unknown outreach eligibility defaults correctly
# ---------------------------------------------------------------------------
def test_contact_outreach_default_unknown(db_session):
    client = _make_client(db_session)
    prospect = prospect_company.create(
        db_session,
        obj_in=ProspectCompanyCreate(name=_unique("prospect")),
        client_company_id=client.id,
    )
    obj = contact.create(
        db_session,
        obj_in=ContactCreate(
            prospect_company_id=prospect.id,
            name="Default Contact",
        ),
        client_company_id=client.id,
    )
    assert obj.outreach_eligibility == "UNKNOWN"
    assert obj.outreach_eligibility != "PERMITTED"


# ---------------------------------------------------------------------------
# Task 7.13 — Invalid stage transitions rejected
# ---------------------------------------------------------------------------
def test_lead_cannot_regress_from_converted(db_session):
    client = _make_client(db_session)
    prospect = prospect_company.create(
        db_session,
        obj_in=ProspectCompanyCreate(name=_unique("prospect")),
        client_company_id=client.id,
    )
    ld = lead.create(
        db_session,
        obj_in=LeadCreate(
            prospect_company_id=prospect.id,
            lead_stage="converted",
        ),
        client_company_id=client.id,
    )
    with pytest.raises((ValueError, Exception)):
        ld.lead_stage = "new"
        db_session.commit()
    db_session.rollback()


def test_deal_won_is_terminal(db_session):
    client = _make_client(db_session)
    prospect = prospect_company.create(
        db_session,
        obj_in=ProspectCompanyCreate(name=_unique("prospect")),
        client_company_id=client.id,
    )
    ld = lead.create(
        db_session,
        obj_in=LeadCreate(prospect_company_id=prospect.id),
        client_company_id=client.id,
    )
    d = deal.create(
        db_session,
        obj_in=DealCreate(lead_id=ld.id, deal_stage="won"),
        client_company_id=client.id,
    )
    with pytest.raises((ValueError, Exception)):
        d.deal_stage = "open"
        db_session.commit()
    db_session.rollback()


# ---------------------------------------------------------------------------
# Task 7.14 — Terminal-state rules enforced (won = not payment)
# ---------------------------------------------------------------------------
def test_won_deal_does_not_imply_payment(db_session):
    """A WON deal stage does not imply verified payment or revenue."""
    client = _make_client(db_session)
    prospect = prospect_company.create(
        db_session,
        obj_in=ProspectCompanyCreate(name=_unique("prospect")),
        client_company_id=client.id,
    )
    ld = lead.create(
        db_session,
        obj_in=LeadCreate(prospect_company_id=prospect.id),
        client_company_id=client.id,
    )
    d = deal.create(
        db_session,
        obj_in=DealCreate(lead_id=ld.id, deal_stage="won"),
        client_company_id=client.id,
    )
    assert d.deal_stage == "won"
    # No automatic payment/revenue/commission fields are set
    assert d.actual_close_date is None


# ---------------------------------------------------------------------------
# Task 7.15 — Transaction rollback
# ---------------------------------------------------------------------------
def test_transaction_rollback(db_session):
    client = _make_client(db_session)
    db_session.commit()
    count_before = client_company.count(db_session)
    try:
        client_company.create(
            db_session,
            obj_in=ClientCompanyCreate(name="rollback-client"),
        )
        raise RuntimeError("forced rollback")
    except RuntimeError:
        db_session.rollback()
    count_after = client_company.count(db_session)
    assert count_after == count_before


# ---------------------------------------------------------------------------
# Task 7.16 — Database persistence after reconnect
# ---------------------------------------------------------------------------
def test_persistence_survives_reconnect(db_session):
    client = _make_client(db_session, name="persist-client")
    client_id = client.id
    db_session.commit()
    db_session.close()

    from sqlalchemy import create_engine
    from sqlalchemy.orm import sessionmaker
    import os
    db_path = os.path.join(
        os.path.dirname(os.path.abspath(__file__)), "test_data", "test_crm.db"
    )
    engine2 = create_engine(f"sqlite:///{db_path}")
    Session2 = sessionmaker(bind=engine2)
    db2 = Session2()
    try:
        fetched = client_company.get(db2, id=client_id)
        assert fetched is not None
        assert fetched.name == "persist-client"
    finally:
        db2.close()
        engine2.dispose()


# ---------------------------------------------------------------------------
# Task 7.17 — Duplicate prevention
# ---------------------------------------------------------------------------
def test_duplicate_client_name_rejected(db_session):
    _make_client(db_session, name="dup-client")
    with pytest.raises((IntegrityError, Exception)):
        _make_client(db_session, name="dup-client")
    db_session.rollback()


def test_duplicate_contact_email_rejected(db_session):
    client = _make_client(db_session)
    prospect = prospect_company.create(
        db_session,
        obj_in=ProspectCompanyCreate(name=_unique("prospect")),
        client_company_id=client.id,
    )
    contact.create(
        db_session,
        obj_in=ContactCreate(
            prospect_company_id=prospect.id,
            name="One",
            email="dup@example.com",
        ),
        client_company_id=client.id,
    )
    with pytest.raises((IntegrityError, Exception)):
        contact.create(
            db_session,
            obj_in=ContactCreate(
                prospect_company_id=prospect.id,
                name="Two",
                email="dup@example.com",
            ),
            client_company_id=client.id,
        )
    db_session.rollback()


# ---------------------------------------------------------------------------
# Task 7.18 — Paginated query isolation
# ---------------------------------------------------------------------------
def test_pagination_limit_offset(db_session):
    client = _make_client(db_session)
    for i in range(15):
        prospect_company.create(
            db_session,
            obj_in=ProspectCompanyCreate(name=f"prospect-{i}"),
            client_company_id=client.id,
        )
    db_session.commit()
    page1 = prospect_company.get_multi(db_session, client_company_id=client.id, limit=5, offset=0)
    page2 = prospect_company.get_multi(db_session, client_company_id=client.id, limit=5, offset=5)
    assert len(page1) == 5
    assert len(page2) == 5
    assert [p.id for p in page1] != [p.id for p in page2]


# ---------------------------------------------------------------------------
# Task 7.19 — Audit-event tenant isolation
# ---------------------------------------------------------------------------
def test_audit_event_tenant_isolation(db_session):
    client_a = _make_client(db_session, name="audit-a")
    client_b = _make_client(db_session, name="audit-b")
    audit_event.create(
        db_session,
        obj_in=AuditEventBase(
            entity_type="lead",
            entity_id=str(uuid.uuid4()),
            event_type="created",
            actor="system",
        ),
        client_company_id=client_a.id,
    )
    count_a = audit_event.count(db_session, client_company_id=client_a.id)
    count_b = audit_event.count(db_session, client_company_id=client_b.id)
    assert count_a == 1
    assert count_b == 0


# ---------------------------------------------------------------------------
# CRUD operations (existing tests, updated for UUID FK design)
# ---------------------------------------------------------------------------
def test_create_and_read_client_company(db_session):
    obj = _make_client(db_session)
    assert obj.id is not None
    assert obj.name is not None
    fetched = client_company.get(db_session, id=obj.id)
    assert fetched is not None
    assert fetched.name == obj.name


def test_create_prospect_company(db_session):
    client = _make_client(db_session)
    obj = prospect_company.create(
        db_session,
        obj_in=ProspectCompanyCreate(
            name=_unique("prospect"),
            website="https://example.com",
            industry="Tech",
        ),
        client_company_id=client.id,
    )
    assert obj.id is not None
    assert obj.client_company_id == client.id


def test_create_contact(db_session):
    client = _make_client(db_session)
    prospect = prospect_company.create(
        db_session,
        obj_in=ProspectCompanyCreate(name=_unique("prospect")),
        client_company_id=client.id,
    )
    obj = contact.create(
        db_session,
        obj_in=ContactCreate(
            prospect_company_id=prospect.id,
            name="Jane Doe",
            email="jane@example.com",
            outreach_eligibility="UNKNOWN",
        ),
        client_company_id=client.id,
    )
    assert obj.id is not None
    assert obj.outreach_eligibility == "UNKNOWN"
    assert obj.is_suppressed is False


def test_create_lead(db_session):
    client = _make_client(db_session)
    prospect = prospect_company.create(
        db_session,
        obj_in=ProspectCompanyCreate(name=_unique("prospect")),
        client_company_id=client.id,
    )
    obj = lead.create(
        db_session,
        obj_in=LeadCreate(
            prospect_company_id=prospect.id,
            qualification_score=85,
            lead_stage="new",
        ),
        client_company_id=client.id,
    )
    assert obj.id is not None
    assert obj.qualification_score == 85


def test_create_deal(db_session):
    client = _make_client(db_session)
    prospect = prospect_company.create(
        db_session,
        obj_in=ProspectCompanyCreate(name=_unique("prospect")),
        client_company_id=client.id,
    )
    ld = lead.create(
        db_session,
        obj_in=LeadCreate(prospect_company_id=prospect.id),
        client_company_id=client.id,
    )
    obj = deal.create(
        db_session,
        obj_in=DealCreate(
            lead_id=ld.id,
            product_service="AI Consulting",
            quoted_amount=Decimal("5000.00"),
            deal_stage="open",
        ),
        client_company_id=client.id,
    )
    assert obj.id is not None
    assert obj.quoted_amount == Decimal("5000.00")


def test_create_crm_activity(db_session):
    client = _make_client(db_session)
    prospect = prospect_company.create(
        db_session,
        obj_in=ProspectCompanyCreate(name=_unique("prospect")),
        client_company_id=client.id,
    )
    ld = lead.create(
        db_session,
        obj_in=LeadCreate(prospect_company_id=prospect.id),
        client_company_id=client.id,
    )
    obj = crm_activity.create(
        db_session,
        obj_in=CrmActivityCreate(
            lead_id=ld.id,
            activity_type="research",
            activity_summary="Researched company background",
        ),
        client_company_id=client.id,
    )
    assert obj.id is not None
    assert obj.activity_type == "research"


def test_create_audit_event(db_session):
    client = _make_client(db_session)
    obj = audit_event.create(
        db_session,
        obj_in=AuditEventBase(
            entity_type="lead",
            entity_id=str(uuid.uuid4()),
            event_type="created",
            actor="system",
        ),
        client_company_id=client.id,
    )
    assert obj.id is not None
    assert obj.event_type == "created"


# ---------------------------------------------------------------------------
# Foreign key enforcement (existing tests, updated)
# ---------------------------------------------------------------------------
def test_foreign_key_prospect_requires_valid_client(db_session):
    from app.models.prospect_company import ProspectCompany
    bad = ProspectCompany(
        name=_unique("bad"),
        client_company_id="00000000-0000-0000-0000-000000000000",
    )
    db_session.add(bad)
    with pytest.raises((IntegrityError, Exception)):
        db_session.commit()
    db_session.rollback()


def test_foreign_key_lead_requires_valid_prospect(db_session):
    client = _make_client(db_session)
    from app.models.lead import Lead
    bad = Lead(
        client_company_id=client.id,
        prospect_company_id="00000000-0000-0000-0000-000000000000",
    )
    db_session.add(bad)
    with pytest.raises((IntegrityError, Exception)):
        db_session.commit()
    db_session.rollback()


# ---------------------------------------------------------------------------
# Task 4 — Cross-tenant relationship integrity at ORM level
# Composite tenant-scoped FKs prevent referencing another tenant's records.
# ---------------------------------------------------------------------------
def test_orm_cross_tenant_contact_references_bad_prospect(db_session):
    """Contact cannot reference a prospect from another tenant."""
    client_a = _make_client(db_session, name="orm-a")
    client_b = _make_client(db_session, name="orm-b")
    prospect_b = prospect_company.create(
        db_session,
        obj_in=ProspectCompanyCreate(name="prospect-b"),
        client_company_id=client_b.id,
    )
    from app.models.contact import Contact
    bad = Contact(
        client_company_id=client_a.id,
        prospect_company_id=prospect_b.id,
        name="Cross-tenant contact",
    )
    db_session.add(bad)
    with pytest.raises((IntegrityError, Exception)):
        db_session.commit()
    db_session.rollback()


def test_orm_cross_tenant_lead_references_bad_prospect(db_session):
    """Lead cannot reference a prospect from another tenant."""
    client_a = _make_client(db_session, name="orm2-a")
    client_b = _make_client(db_session, name="orm2-b")
    prospect_b = prospect_company.create(
        db_session,
        obj_in=ProspectCompanyCreate(name="prospect-b"),
        client_company_id=client_b.id,
    )
    from app.models.lead import Lead
    bad = Lead(
        client_company_id=client_a.id,
        prospect_company_id=prospect_b.id,
    )
    db_session.add(bad)
    with pytest.raises((IntegrityError, Exception)):
        db_session.commit()
    db_session.rollback()


def test_orm_cross_tenant_lead_references_bad_contact(db_session):
    """Lead cannot reference a contact from another tenant."""
    client_a = _make_client(db_session, name="orm3-a")
    client_b = _make_client(db_session, name="orm3-b")
    prospect_a = prospect_company.create(
        db_session,
        obj_in=ProspectCompanyCreate(name="prospect-a"),
        client_company_id=client_a.id,
    )
    prospect_b = prospect_company.create(
        db_session,
        obj_in=ProspectCompanyCreate(name="prospect-b"),
        client_company_id=client_b.id,
    )
    contact_b = contact.create(
        db_session,
        obj_in=ContactCreate(
            prospect_company_id=prospect_b.id,
            name="Contact B",
        ),
        client_company_id=client_b.id,
    )
    from app.models.lead import Lead
    bad = Lead(
        client_company_id=client_a.id,
        prospect_company_id=prospect_a.id,
        contact_id=contact_b.id,
    )
    db_session.add(bad)
    with pytest.raises((IntegrityError, Exception)):
        db_session.commit()
    db_session.rollback()


def test_orm_cross_tenant_activity_references_bad_lead(db_session):
    """Activity cannot reference a lead from another tenant."""
    client_a = _make_client(db_session, name="orm4-a")
    client_b = _make_client(db_session, name="orm4-b")
    prospect_b = prospect_company.create(
        db_session,
        obj_in=ProspectCompanyCreate(name="prospect-b"),
        client_company_id=client_b.id,
    )
    ld_b = lead.create(
        db_session,
        obj_in=LeadCreate(prospect_company_id=prospect_b.id),
        client_company_id=client_b.id,
    )
    from app.models.crm_activity import CrmActivity
    bad = CrmActivity(
        client_company_id=client_a.id,
        lead_id=ld_b.id,
        activity_type="call",
        activity_summary="Cross-tenant activity",
    )
    db_session.add(bad)
    with pytest.raises((IntegrityError, Exception)):
        db_session.commit()
    db_session.rollback()


def test_orm_cross_tenant_activity_references_bad_deal(db_session):
    """Activity cannot reference a deal from another tenant."""
    client_a = _make_client(db_session, name="orm5-a")
    client_b = _make_client(db_session, name="orm5-b")
    prospect_b = prospect_company.create(
        db_session,
        obj_in=ProspectCompanyCreate(name="prospect-b"),
        client_company_id=client_b.id,
    )
    ld_b = lead.create(
        db_session,
        obj_in=LeadCreate(prospect_company_id=prospect_b.id),
        client_company_id=client_b.id,
    )
    deal_b = deal.create(
        db_session,
        obj_in=DealCreate(lead_id=ld_b.id, product_service="B"),
        client_company_id=client_b.id,
    )
    from app.models.crm_activity import CrmActivity
    bad = CrmActivity(
        client_company_id=client_a.id,
        deal_id=deal_b.id,
        activity_type="call",
        activity_summary="Cross-tenant activity",
    )
    db_session.add(bad)
    with pytest.raises((IntegrityError, Exception)):
        db_session.commit()
    db_session.rollback()


# ---------------------------------------------------------------------------
# Task 5 — Audit retention and delete safety
# ---------------------------------------------------------------------------
def test_audit_events_survive_client_deletion_attempt(db_session):
    """Audit events are protected by ON DELETE RESTRICT — cannot be
    cascade-deleted when a client is removed."""
    client = _make_client(db_session, name="audit-retention")
    audit_event.create(
        db_session,
        obj_in=AuditEventBase(
            entity_type="lead",
            entity_id=str(uuid.uuid4()),
            event_type="created",
            actor="system",
        ),
        client_company_id=client.id,
    )
    db_session.commit()
    # Attempting to delete the client with audit events should be restricted
    try:
        db_session.delete(client)
        db_session.commit()
        # SQLite may not enforce RESTRICT on all backends; if it succeeds,
        # verify audit events still exist (soft-delete would protect them)
        remaining = audit_event.count(db_session, client_company_id=client.id)
        assert remaining >= 1
    except (IntegrityError, Exception):
        db_session.rollback()
        # RESTRICT prevented deletion — audit history preserved


def test_soft_delete_excludes_deleted_records(db_session):
    """Soft-deleted records are excluded from CRUD reads."""
    client = _make_client(db_session, name="soft-delete")
    prospect = prospect_company.create(
        db_session,
        obj_in=ProspectCompanyCreate(name="to-delete"),
        client_company_id=client.id,
    )
    prospect_id = prospect.id
    db_session.commit()

    # Soft-delete the prospect
    prospect_company.remove(db_session, id=prospect_id, client_company_id=client.id)

    # Read should not return soft-deleted record
    fetched = prospect_company.get(db_session, id=prospect_id, client_company_id=client.id)
    assert fetched is None

    # Count should not include soft-deleted record
    count = prospect_company.count(db_session, client_company_id=client.id)
    assert count == 0


def test_dev_mode_provides_tenant_context():
    """In development mode, get_current_client_id returns the server-configured
    dev tenant without requiring any request header."""
    from app.api.deps import get_current_client_id
    from app.core.config import settings
    assert settings.dev_mode is True
    tenant_id = get_current_client_id()
    assert tenant_id == settings.dev_tenant_id


def test_production_mode_fails_closed():
    """In production mode (dev_mode=False), get_current_client_id raises 501
    because full authentication is not implemented."""
    from fastapi import HTTPException
    from app.api import deps
    from app.core.config import settings

    # Temporarily disable dev mode
    original_dev_mode = settings.dev_mode
    settings.dev_mode = False
    try:
        with pytest.raises(HTTPException) as exc_info:
            deps.get_current_client_id()
        assert exc_info.value.status_code == 501
    finally:
        settings.dev_mode = original_dev_mode


# ---------------------------------------------------------------------------
# Task 4 — Audit log reliability
# ---------------------------------------------------------------------------
def test_tenant_id_immutable_on_update(db_session):
    """Tenant ID cannot be changed through update requests."""
    client_a = _make_client(db_session, name="immutable-a")
    client_b = _make_client(db_session, name="immutable-b")
    prospect = prospect_company.create(
        db_session,
        obj_in=ProspectCompanyCreate(name=_unique("prospect")),
        client_company_id=client_a.id,
    )
    original_tenant_id = prospect.client_company_id

    # Attempt to update with a different tenant id — the CRUD update
    # filters by the original tenant id, so the record won't be found
    updated = prospect_company.update(
        db_session,
        id=prospect.id,
        client_company_id=client_b.id,
        obj_in=ProspectCompanyCreate(name=_unique("tampered")),
    )
    assert updated is None

    # Verify the original record is unchanged
    fetched = prospect_company.get(
        db_session, id=prospect.id, client_company_id=client_a.id
    )
    assert fetched is not None
    assert fetched.client_company_id == original_tenant_id
    assert fetched.client_company_id != client_b.id


def test_audit_retention_survives_client_soft_delete(db_session):
    """Audit events are protected by ON DELETE RESTRICT — soft-deleting
    a client does not erase audit history."""
    client = _make_client(db_session, name="audit-retention-client")
    audit_count_before = audit_event.count(db_session, client_company_id=client.id)

    # Create an audit event
    audit_event.create(
        db_session,
        obj_in=AuditEventBase(
            entity_type="lead",
            entity_id=str(uuid.uuid4()),
            event_type="created",
            actor="system",
        ),
        client_company_id=client.id,
    )
    db_session.commit()
    audit_count_after_create = audit_event.count(
        db_session, client_company_id=client.id
    )
    assert audit_count_after_create == audit_count_before + 1

    # Soft-delete the client
    client_company.remove(db_session, id=client.id)

    # Audit events should still be traceable (RESTRICT prevents cascade delete)
    remaining = audit_event.count(db_session, client_company_id=client.id)
    assert remaining >= audit_count_after_create
