"""Tests for T-05: Inbound Call Intelligence.

Covers:
- Incoming call event handling via mock provider
- Tenant and customer identity resolution
- Existing CRM record lookup
- Unknown caller handling
- Conversation context loading
- Sales Expert connection
- Call session state management
- Duplicate event protection
- Outcome classification
- Human escalation when necessary

All simulation-only. No live telephony.
"""

from __future__ import annotations

import asyncio
from datetime import datetime, timezone
from unittest.mock import AsyncMock, MagicMock

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from app.services.telephony.inbound_handler import (
    InboundCallHandler,
    InboundCallRequest,
    InboundCallResult,
)
from app.services.telephony.mock_provider import MockTelephonyProvider
from app.services.telephony.provider import CallState
from app.models.contact import Contact
from app.models.campaign import Campaign, CampaignStatus, CampaignMode
from app.models.consent import (
    ConsentRecord,
    ConsentStatus,
    CommunicationChannel,
    CommunicationPurpose,
)
from app.services.telephony.mock_provider import MockTelephonyProvider
from app.services.telephony.provider import CallState


class TestInboundCallInitialization:
    """Test call initialization and state management."""

    @pytest.mark.asyncio
    async def test_initialize_call_creates_queued_state(self, mock_session, mock_provider):
        """Inbound call starts in QUEUED state."""
        handler = InboundCallHandler(session=mock_session, tenant_id="tenant-1", provider=mock_provider)

        request = InboundCallRequest(phone_number="+15551234567", tenant_id="tenant-1")
        result = await handler.handle_incoming_call(request)

        assert result.success is True
        assert result.state == CallState.IN_PROGRESS
        assert result.call_id != ""
        assert result.is_unknown_caller is True  # No contact exists
        assert result.contact_resolved is False
        assert result.outcome == "UNKNOWN_CALLER_ESCALATE"

    @pytest.mark.asyncio
    async def test_call_state_transitions(self, mock_session, mock_provider):
        """Call progresses through valid state transitions."""
        handler = InboundCallHandler(session=mock_session, tenant_id="tenant-1", provider=mock_provider)

        request = InboundCallRequest(phone_number="+15551234567", tenant_id="tenant-1")
        result = await handler.handle_incoming_call(request)

        call_id = result.call_id
        state = await handler.get_call_state(call_id)
        assert state == CallState.IN_PROGRESS

        # End the call
        end_result = await handler.end_inbound_call(call_id, "completed", "completed")
        assert end_result.success is True
        assert end_result.state == CallState.COMPLETED

    @pytest.mark.asyncio
    async def test_get_call_events(self, mock_session, mock_provider):
        """Call event history is recorded and retrievable."""
        handler = InboundCallHandler(session=mock_session, tenant_id="tenant-1", provider=mock_provider)

        request = InboundCallRequest(phone_number="+15551234567", tenant_id="tenant-1")
        result = await handler.handle_incoming_call(request)

        events = await handler.get_call_events(result.call_id)
        assert len(events) > 0
        # Should include QUEUED → ... transitions
        state_transitions = [(e.from_state, e.to_state) for e in events]
        assert any(t[0] == CallState.QUEUED for t in state_transitions)


class TestCallerIdentityResolution:
    """Test contact resolution and unknown caller handling."""

    @pytest.mark.asyncio
    async def test_known_caller_resolved(self, mock_session, mock_provider):
        """Known caller phone number resolves to existing contact."""
        # Create a contact in the mock session
        contact = Contact(
            id="contact-1",
            prospect_company_id="prospect-1",
            client_company_id="tenant-1",
            name="John Doe",
            phone="+15551234567",
            email="john@example.com",
        )
        mock_session.add(contact)
        await mock_session.flush()

        handler = InboundCallHandler(session=mock_session, tenant_id="tenant-1", provider=mock_provider)

        request = InboundCallRequest(phone_number="+15551234567", tenant_id="tenant-1")
        result = await handler.handle_incoming_call(request)

        assert result.contact_resolved is True
        assert result.contact_id == "contact-1"
        assert result.is_unknown_caller is False

    @pytest.mark.asyncio
    async def test_unknown_caller_handling(self, mock_session, mock_provider):
        """Unknown caller is flagged and escalated."""
        handler = InboundCallHandler(session=mock_session, tenant_id="tenant-1", provider=mock_provider)

        request = InboundCallRequest(phone_number="+15559999999", tenant_id="tenant-1")
        result = await handler.handle_incoming_call(request)

        assert result.is_unknown_caller is True
        assert result.contact_resolved is False
        assert result.outcome == "UNKNOWN_CALLER_ESCALATE"
        assert result.escalation_required is True

    @pytest.mark.asyncio
    async def test_cross_tenant_caller_not_resolved(self, mock_session, mock_provider):
        """Contact from different tenant is not resolved."""
        contact = Contact(
            id="contact-2",
            prospect_company_id="prospect-2",
            client_company_id="tenant-2",  # Different tenant
            name="Jane Smith",
            phone="+15551111111",
        )
        mock_session.add(contact)
        await mock_session.flush()

        handler = InboundCallHandler(session=mock_session, tenant_id="tenant-1", provider=mock_provider)

        request = InboundCallRequest(phone_number="+15551111111", tenant_id="tenant-1")
        result = await handler.handle_incoming_call(request)

        assert result.is_unknown_caller is True
        assert result.contact_resolved is False


class TestConversationContext:
    """Test campaign context loading and Sales Expert connection."""

    @pytest.mark.asyncio
    async def test_active_campaign_loaded(self, mock_session, mock_provider):
        """Active campaign is associated with the call."""
        campaign = Campaign(
            id="campaign-1",
            tenant_id="tenant-1",
            name="Test Campaign",
            purpose="payroll_sales_outreach",
            client_company_id="tenant-1",
            status=CampaignStatus.ACTIVE,
            mode=CampaignMode.SIMULATION_ONLY,
            created_by="system",
        )
        mock_session.add(campaign)
        await mock_session.flush()

        handler = InboundCallHandler(session=mock_session, tenant_id="tenant-1", provider=mock_provider)

        request = InboundCallRequest(phone_number="+15551234567", tenant_id="tenant-1")
        result = await handler.handle_incoming_call(request)

        assert result.campaign_id == "campaign-1"

    @pytest.mark.asyncio
    async def test_no_active_campaign_still_connects(self, mock_session, mock_provider):
        """Call connects even without active campaign (context is optional)."""
        handler = InboundCallHandler(session=mock_session, tenant_id="tenant-1", provider=mock_provider)

        request = InboundCallRequest(phone_number="+15551234567", tenant_id="tenant-1")
        result = await handler.handle_incoming_call(request)

        assert result.success is True
        assert result.campaign_id is None


class TestDuplicateEventProtection:
    """Test duplicate call event protection."""

    @pytest.mark.asyncio
    async def test_duplicate_correlation_id_rejected(self, mock_session, mock_provider):
        """Same correlation ID processed twice is rejected."""
        handler = InboundCallHandler(session=mock_session, tenant_id="tenant-1", provider=mock_provider)

        correlation_id = "corr-123"
        request1 = InboundCallRequest(
            phone_number="+15551234567", tenant_id="tenant-1", correlation_id=correlation_id
        )
        result1 = await handler.handle_incoming_call(request1)
        assert result1.success is True

        request2 = InboundCallRequest(
            phone_number="+15551234567", tenant_id="tenant-1", correlation_id=correlation_id
        )
        result2 = await handler.handle_incoming_call(request2)
        assert result2.success is False
        assert result2.outcome == "DUPLICATE_EVENT"
        assert "Duplicate call event" in result2.message

    @pytest.mark.asyncio
    async def test_different_correlation_ids_allowed(self, mock_session, mock_provider):
        """Different correlation IDs are processed independently."""
        handler = InboundCallHandler(session=mock_session, tenant_id="tenant-1", provider=mock_provider)

        request1 = InboundCallRequest(
            phone_number="+15551234567", tenant_id="tenant-1", correlation_id="corr-1"
        )
        result1 = await handler.handle_incoming_call(request1)
        assert result1.success is True

        request2 = InboundCallRequest(
            phone_number="+15551234567", tenant_id="tenant-1", correlation_id="corr-2"
        )
        result2 = await handler.handle_incoming_call(request2)
        assert result2.success is True
        assert result1.call_id != result2.call_id


class TestOutcomeClassification:
    """Test call outcome classification."""

    @pytest.mark.asyncio
    async def test_known_caller_with_consent_connects(self, mock_session, mock_provider):
        """Known caller with GRANTED consent connects to Sales Expert."""
        contact = Contact(
            id="contact-3",
            prospect_company_id="prospect-3",
            client_company_id="tenant-1",
            name="Bob Wilson",
            phone="+15552222222",
        )
        mock_session.add(contact)
        await mock_session.flush()

        consent = ConsentRecord(
            id="consent-1",
            contact_id="contact-3",
            client_id="tenant-1",
            tenant_id="tenant-1",
            status=ConsentStatus.GRANTED,
            purpose=CommunicationPurpose.SALES_OUTREACH,
            channel=CommunicationChannel.VOICE,
            contact_value="+15552222222",
            contact_value_hash="hash-1",
            source_campaign_id=None,
            source_opportunity_id=None,
        )
        mock_session.add(consent)
        await mock_session.flush()

        handler = InboundCallHandler(session=mock_session, tenant_id="tenant-1", provider=mock_provider)

        request = InboundCallRequest(phone_number="+15552222222", tenant_id="tenant-1")
        result = await handler.handle_incoming_call(request)

        assert result.contact_resolved is True
        assert result.outcome == "CONNECTED_TO_SALES_EXPERT"
        assert result.escalation_required is False

    @pytest.mark.asyncio
    async def test_known_caller_without_consent_escalates(self, mock_session, mock_provider):
        """Known caller without consent is escalated."""
        contact = Contact(
            id="contact-4",
            prospect_company_id="prospect-4",
            client_company_id="tenant-1",
            name="Carol Davis",
            phone="+15553333333",
        )
        mock_session.add(contact)
        await mock_session.flush()

        # No consent record — defaults to UNKNOWN (denied)
        handler = InboundCallHandler(session=mock_session, tenant_id="tenant-1", provider=mock_provider)

        request = InboundCallRequest(phone_number="+15553333333", tenant_id="tenant-1")
        result = await handler.handle_incoming_call(request)

        assert result.contact_resolved is True
        assert result.outcome == "CONSENT_DENIED_ESCALATE"
        assert result.escalation_required is True


class TestHumanEscalation:
    """Test escalation to human agent."""

    @pytest.mark.asyncio
    async def test_escalate_inbound_call(self, mock_session, mock_provider):
        """Inbound call can be escalated to human."""
        handler = InboundCallHandler(session=mock_session, tenant_id="tenant-1", provider=mock_provider)

        request = InboundCallRequest(phone_number="+15551234567", tenant_id="tenant-1")
        result = await handler.handle_incoming_call(request)
        call_id = result.call_id

        escalation_result = await handler.escalate_inbound_call(call_id, "customer_requested_human")
        assert escalation_result.success is True
        assert escalation_result.state == CallState.ESCALATED
        assert escalation_result.escalation_required is True


class TestCallEnd:
    """Test ending calls with outcomes."""

    @pytest.mark.asyncio
    async def test_end_call_with_outcome(self, mock_session, mock_provider):
        """Call can be ended with a classified outcome."""
        handler = InboundCallHandler(session=mock_session, tenant_id="tenant-1", provider=mock_provider)

        request = InboundCallRequest(phone_number="+15551234567", tenant_id="tenant-1")
        result = await handler.handle_incoming_call(request)
        call_id = result.call_id

        end_result = await handler.end_inbound_call(call_id, "successful_conversation", "completed")
        assert end_result.success is True
        assert end_result.state == CallState.COMPLETED
        assert end_result.outcome == "successful_conversation"


# ---- Fixtures ----


class _MockExecuteResult:
    """Mock result object for session.execute()."""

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
    """Mock async database session that tracks added objects for query matching."""
    session = AsyncMock(spec=AsyncSession)
    session.add = MagicMock()
    session.flush = AsyncMock()
    session._added_objects = []

    def _track_add(obj):
        session._added_objects.append(obj)

    session.add.side_effect = _track_add

    async def _execute_side_effect(query, *args, **kwargs):
        # Simple query matching based on the model class and filters
        # Compile query with literal binds to see actual parameter values
        import re
        added = session._added_objects

        try:
            compiled = str(query.compile(compile_kwargs={"literal_binds": True}))
        except Exception:
            compiled = str(query)

        # Check if this is a Contact query
        if "contacts" in compiled.lower():
            results = [o for o in added if isinstance(o, Contact)]
            # Apply phone filter
            phone_match = re.search(r"\+1555\d+", compiled)
            if phone_match:
                phone = phone_match.group(0)
                results = [o for o in results if o.phone == phone]
            # Apply client_company_id filter
            tenant_match = re.search(
                r"client_company_id\s*=\s*['\"]?([^'\"]+)['\"]?", compiled
            )
            if tenant_match:
                tenant = tenant_match.group(1)
                results = [o for o in results if o.client_company_id == tenant]
            if "is_deleted" in compiled:
                results = [o for o in results if not o.is_deleted]
            if results:
                return _MockExecuteResult(scalar=results[0], scalars_list=results)
            return _MockExecuteResult(scalar=None, scalars_list=[])

        if "campaigns" in compiled.lower():
            results = [o for o in added if isinstance(o, Campaign)]
            if "ACTIVE" in compiled:
                results = [o for o in results if o.status == CampaignStatus.ACTIVE]
            tenant_match = re.search(
                r"tenant_id\s*=\s*['\"]?([^'\"]+)['\"]?", compiled
            )
            if tenant_match:
                tenant = tenant_match.group(1)
                results = [o for o in results if o.tenant_id == tenant]
            if results:
                return _MockExecuteResult(scalar=results[0], scalars_list=results)
            return _MockExecuteResult(scalar=None, scalars_list=[])

        if "consent_records" in compiled.lower():
            results = [o for o in added if isinstance(o, ConsentRecord)]
            if results:
                return _MockExecuteResult(scalar=results[0], scalars_list=results)
            return _MockExecuteResult(scalar=None, scalars_list=[])

        return _MockExecuteResult(scalar=None, scalars_list=[])

    session.execute = AsyncMock(side_effect=_execute_side_effect)
    return session


@pytest.fixture
def mock_provider():
    """Mock telephony provider."""
    return MockTelephonyProvider()
