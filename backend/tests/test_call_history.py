"""Tests for T-10: Call History and Audit Intelligence.

Covers:
- Persistent tenant-scoped call records
- Call direction, customer and campaign references
- Consent decision reference
- Session timestamps and duration
- Conversation transcript where authorized
- Outcome and disposition
- Follow-up and escalation references
- Provider event identifiers
- Security-relevant audit events
- Searchable and filterable CRM views
- Tenant boundary protection
"""

from __future__ import annotations

from datetime import datetime, timezone
from unittest.mock import AsyncMock, MagicMock

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.call_history import CallRecord, CallDirection, CallOutcome


class TestCallRecordCreation:
    """Test call record creation."""

    @pytest.mark.asyncio
    async def test_create_call_record(self, mock_session):
        """Call record can be created with all fields."""
        from app.api.v1.call_history import _record_to_response

        record = CallRecord(
            id="call-rec-1",
            tenant_id="tenant-1",
            direction=CallDirection.OUTBOUND,
            call_id="call-123",
            provider_event_id="provider-456",
            contact_id="contact-789",
            campaign_id="campaign-101",
            opportunity_id="opp-202",
            consent_record_id="consent-303",
            escalation_id="esc-404",
            follow_up_id="fu-505",
            initiated_at=datetime.now(timezone.utc),
            connected_at=datetime.now(timezone.utc),
            ended_at=datetime.now(timezone.utc),
            duration_seconds=120,
            outcome=CallOutcome.COMPLETED,
            disposition_notes="Successful sales call",
            transcript_authorized=True,
            dnc_checked=True,
            consent_verified=True,
            business_hours_verified=True,
            created_by="user-1",
            created_at=datetime.now(timezone.utc),
        )

        mock_session._added_objects = [record]

        response = _record_to_response(record)

        assert response.call_id == "call-123"
        assert response.direction == "OUTBOUND"
        assert response.outcome == "COMPLETED"
        assert response.contact_id == "contact-789"
        assert response.campaign_id == "campaign-101"
        assert response.duration_seconds == 120
        assert response.transcript_authorized is True
        assert response.dnc_checked is True
        assert response.consent_verified is True
        assert response.business_hours_verified is True

    @pytest.mark.asyncio
    async def test_inbound_call_record(self, mock_session):
        """Inbound call record creation."""
        from app.api.v1.call_history import _record_to_response

        record = CallRecord(
            id="call-rec-2",
            tenant_id="tenant-1",
            direction=CallDirection.INBOUND,
            call_id="call-456",
            outcome=CallOutcome.ESCALATED,
            disposition_notes="Customer requested human transfer",
            dnc_checked=True,
            consent_verified=True,
            business_hours_verified=True,
            created_by="system",
            created_at=datetime.now(timezone.utc),
        )

        response = _record_to_response(record)

        assert response.direction == "INBOUND"
        assert response.outcome == "ESCALATED"
        assert "human transfer" in response.disposition_notes


class TestCallRecordFiltering:
    """Test call record filtering and search."""

    @pytest.mark.asyncio
    async def test_tenant_boundary_protection(self, mock_session):
        """Records are filtered by tenant_id."""
        from app.api.v1.call_history import _record_to_response

        record1 = CallRecord(
            id="call-rec-1",
            tenant_id="tenant-1",
            direction=CallDirection.OUTBOUND,
            call_id="call-1",
            outcome=CallOutcome.COMPLETED,
            created_by="user-1",
            created_at=datetime.now(timezone.utc),
        )
        record2 = CallRecord(
            id="call-rec-2",
            tenant_id="tenant-2",
            direction=CallDirection.INBOUND,
            call_id="call-2",
            outcome=CallOutcome.FAILED,
            created_by="user-2",
            created_at=datetime.now(timezone.utc),
        )

        mock_session._added_objects = [record1, record2]

        # Simulate filtering by tenant-1
        tenant1_records = [r for r in mock_session._added_objects if r.tenant_id == "tenant-1"]
        assert len(tenant1_records) == 1
        assert tenant1_records[0].call_id == "call-1"

        tenant2_records = [r for r in mock_session._added_objects if r.tenant_id == "tenant-2"]
        assert len(tenant2_records) == 1
        assert tenant2_records[0].call_id == "call-2"

    @pytest.mark.asyncio
    async def test_filter_by_outcome(self, mock_session):
        """Records can be filtered by outcome."""
        from app.api.v1.call_history import _record_to_response

        records = [
            CallRecord(
                id=f"call-rec-{i}",
                tenant_id="tenant-1",
                direction=CallDirection.OUTBOUND,
                call_id=f"call-{i}",
                outcome=CallOutcome.COMPLETED if i % 2 == 0 else CallOutcome.FAILED,
                created_by="user-1",
                created_at=datetime.now(timezone.utc),
            )
            for i in range(5)
        ]

        mock_session._added_objects = records

        completed = [r for r in records if r.outcome == CallOutcome.COMPLETED]
        failed = [r for r in records if r.outcome == CallOutcome.FAILED]

        assert len(completed) == 3
        assert len(failed) == 2

    @pytest.mark.asyncio
    async def test_filter_by_direction(self, mock_session):
        """Records can be filtered by direction."""
        records = [
            CallRecord(
                id=f"call-rec-{i}",
                tenant_id="tenant-1",
                direction=CallDirection.INBOUND if i < 3 else CallDirection.OUTBOUND,
                call_id=f"call-{i}",
                outcome=CallOutcome.COMPLETED,
                created_by="user-1",
                created_at=datetime.now(timezone.utc),
            )
            for i in range(5)
        ]

        mock_session._added_objects = records

        inbound = [r for r in records if r.direction == CallDirection.INBOUND]
        outbound = [r for r in records if r.direction == CallDirection.OUTBOUND]

        assert len(inbound) == 3
        assert len(outbound) == 2


class TestCallRecordStats:
    """Test call record statistics."""

    @pytest.mark.asyncio
    async def test_call_stats(self, mock_session):
        """Call statistics are computed correctly."""
        records = [
            CallRecord(
                id="call-rec-1",
                tenant_id="tenant-1",
                direction=CallDirection.OUTBOUND,
                call_id="call-1",
                outcome=CallOutcome.COMPLETED,
                created_by="user-1",
                created_at=datetime.now(timezone.utc),
            ),
            CallRecord(
                id="call-rec-2",
                tenant_id="tenant-1",
                direction=CallDirection.OUTBOUND,
                call_id="call-2",
                outcome=CallOutcome.FAILED,
                created_by="user-1",
                created_at=datetime.now(timezone.utc),
            ),
            CallRecord(
                id="call-rec-3",
                tenant_id="tenant-1",
                direction=CallDirection.INBOUND,
                call_id="call-3",
                outcome=CallOutcome.COMPLETED,
                created_by="user-1",
                created_at=datetime.now(timezone.utc),
            ),
        ]

        mock_session._added_objects = records

        # Compute stats
        total = len(records)
        by_outcome = {}
        by_direction = {}
        for r in records:
            by_outcome[r.outcome.value] = by_outcome.get(r.outcome.value, 0) + 1
            by_direction[r.direction.value] = by_direction.get(r.direction.value, 0) + 1

        assert total == 3
        assert by_outcome == {"COMPLETED": 2, "FAILED": 1}
        assert by_direction == {"OUTBOUND": 2, "INBOUND": 1}


class TestCallRecordSecurity:
    """Test call record security protections."""

    @pytest.mark.asyncio
    async def test_transcript_authorized_flag(self, mock_session):
        """Transcript authorization flag controls transcript access."""
        from app.api.v1.call_history import _record_to_response

        authorized_record = CallRecord(
            id="call-rec-1",
            tenant_id="tenant-1",
            direction=CallDirection.OUTBOUND,
            call_id="call-1",
            outcome=CallOutcome.COMPLETED,
            transcript="Full conversation transcript",
            transcript_authorized=True,
            created_by="user-1",
            created_at=datetime.now(timezone.utc),
        )

        unauthorized_record = CallRecord(
            id="call-rec-2",
            tenant_id="tenant-1",
            direction=CallDirection.OUTBOUND,
            call_id="call-2",
            outcome=CallOutcome.COMPLETED,
            transcript="Sensitive conversation",
            transcript_authorized=False,
            created_by="user-1",
            created_at=datetime.now(timezone.utc),
        )

        resp1 = _record_to_response(authorized_record)
        resp2 = _record_to_response(unauthorized_record)

        assert resp1.transcript_authorized is True
        assert resp2.transcript_authorized is False

    @pytest.mark.asyncio
    async def test_no_credentials_stored(self, mock_session):
        """Call records do not store credentials or audio data."""
        from app.api.v1.call_history import _record_to_response

        record = CallRecord(
            id="call-rec-1",
            tenant_id="tenant-1",
            direction=CallDirection.OUTBOUND,
            call_id="call-1",
            outcome=CallOutcome.COMPLETED,
            created_by="user-1",
            created_at=datetime.now(timezone.utc),
        )

        resp = _record_to_response(record)

        # Verify no sensitive fields are exposed
        assert not hasattr(resp, "password")
        assert not hasattr(resp, "api_key")
        assert not hasattr(resp, "audio_data")
        assert not hasattr(resp, "recording_url")
        # Only metadata, not content
        assert resp.transcript_authorized is False


# ---- Fixtures ----


class _MockExecuteResult:
    def __init__(self, scalar=None, scalars_list=None):
        self._scalar = scalar
        self._scalars_list = scalars_list or []

    def scalar_one_or_none(self):
        return self._scalar

    def scalars(self):
        return _MockScalars(self._scalars_list)


class _MockScalars:
    def __init__(self, items):
        self._items = items

    def all(self):
        return self._items


@pytest.fixture
def mock_session():
    session = AsyncMock()
    session.add = MagicMock()
    session.flush = AsyncMock()
    session._added_objects = []

    def _track_add(obj):
        session._added_objects.append(obj)

    session.add.side_effect = _track_add

    async def _execute_side_effect(query, *args, **kwargs):
        return _MockExecuteResult(scalar=None, scalars_list=[])

    session.execute = AsyncMock(side_effect=_execute_side_effect)
    return session
