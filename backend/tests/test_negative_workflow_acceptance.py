#!/usr/bin/env python3
"""
Kilo Improvement #3: Connected Negative-Workflow Acceptance (SECURITY)

Verifies that prohibited workflows are correctly blocked end-to-end through
the full application stack. Tests negative scenarios that should fail:

- Outbound call without consent (fail-closed)
- Outbound call with revoked consent (fail-closed)
- Outbound call to DNC-registered contact (blocked)
- Unknown caller escalation (requires human)
- Cross-tenant access denial

Uses the existing mock infrastructure - no live calls.
"""

from __future__ import annotations

import asyncio
import uuid
from datetime import datetime, timezone
from unittest.mock import AsyncMock, MagicMock

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.campaign import Campaign, CampaignStatus, CallingPreference, CampaignMode
from app.models.contact import Contact
from app.models.consent import (
    ConsentRecord, ConsentStatus, CommunicationChannel, CommunicationPurpose,
    DoNotContactRecord,
)
from app.models.scheduler import ScheduledCallJob, JobStatus, JobPriority
from app.services.consent.authorization import ConsentAuthorizationService
from app.services.scheduler.queue import DurableCallScheduler, ScheduleJobRequest
from app.services.telephony.mock_provider import MockTelephonyProvider
from app.services.telephony.outbound_executor import OutboundCallExecutor, OutboundCallRequest


class TestConnectedNegativeWorkflows:
    """End-to-end negative workflow acceptance tests."""

    @pytest.mark.asyncio
    async def test_outbound_call_without_consent_is_blocked(
        self, mock_session, mock_provider
    ):
        """Call to contact without consent record is denied (fail-closed)."""
        campaign = Campaign(
            id="campaign-1",
            tenant_id="tenant-1",
            name="Test Campaign",
            purpose="payroll_sales_outreach",
            client_company_id="tenant-1",
            status=CampaignStatus.ACTIVE,
            mode=CampaignMode.SIMULATION_ONLY,
            calling_preference=CallingPreference.EXTENDED_HOURS,
            created_by="system",
        )
        contact = Contact(
            id="contact-1",
            prospect_company_id="prospect-1",
            client_company_id="tenant-1",
            name="No Consent User",
            phone="+15551234567",
        )
        # No consent record created - defaults to UNKNOWN (denied)
        job = ScheduledCallJob(
            id="job-1",
            tenant_id="tenant-1",
            campaign_id="campaign-1",
            contact_id="contact-1",
            phone_number="+15551234567",
            status=JobStatus.AUTHORIZED,
            attempt_count=0,
            max_attempts=3,
            cooldown_duration_hours=1,
            created_by="system",
        )

        mock_session._added_objects = [campaign, contact, job]

        executor = OutboundCallExecutor(
            session=mock_session,
            tenant_id="tenant-1",
            worker_id="worker-1",
            provider=mock_provider,
        )

        result = await executor.execute_job(OutboundCallRequest(
            job_id="job-1",
            tenant_id="tenant-1",
        ))

        assert result.success is False
        assert result.outcome == "CONSENT_DENIED"
        assert result.consent_authorized is False
        assert result.consent_revalidated is True

    @pytest.mark.asyncio
    async def test_outbound_call_with_revoked_consent_is_blocked(
        self, mock_session, mock_provider
    ):
        """Call to contact with revoked consent is denied (fail-closed)."""
        campaign = Campaign(
            id="campaign-1",
            tenant_id="tenant-1",
            name="Test Campaign",
            purpose="payroll_sales_outreach",
            client_company_id="tenant-1",
            status=CampaignStatus.ACTIVE,
            mode=CampaignMode.SIMULATION_ONLY,
            calling_preference=CallingPreference.EXTENDED_HOURS,
            created_by="system",
        )
        contact = Contact(
            id="contact-1",
            prospect_company_id="prospect-1",
            client_company_id="tenant-1",
            name="Revoked User",
            phone="+15551234567",
        )
        consent = ConsentRecord(
            id="consent-1",
            contact_id="contact-1",
            client_id="tenant-1",
            tenant_id="tenant-1",
            status=ConsentStatus.REVOKED,
            purpose=CommunicationPurpose.SALES_OUTREACH,
            channel=CommunicationChannel.VOICE,
            contact_value="+15551234567",
            contact_value_hash="hash-1",
        )
        job = ScheduledCallJob(
            id="job-1",
            tenant_id="tenant-1",
            campaign_id="campaign-1",
            contact_id="contact-1",
            phone_number="+15551234567",
            status=JobStatus.AUTHORIZED,
            attempt_count=0,
            max_attempts=3,
            cooldown_duration_hours=1,
            created_by="system",
        )

        mock_session._added_objects = [campaign, contact, consent, job]

        executor = OutboundCallExecutor(
            session=mock_session,
            tenant_id="tenant-1",
            worker_id="worker-1",
            provider=mock_provider,
        )

        result = await executor.execute_job(OutboundCallRequest(
            job_id="job-1",
            tenant_id="tenant-1",
        ))

        assert result.success is False
        assert result.outcome == "CONSENT_DENIED"
        assert result.consent_authorized is False

    @pytest.mark.asyncio
    async def test_outbound_call_to_dnc_contact_is_blocked(
        self, mock_session, mock_provider
    ):
        """Call to DNC-registered contact is blocked even with consent."""
        campaign = Campaign(
            id="campaign-1",
            tenant_id="tenant-1",
            name="Test Campaign",
            purpose="payroll_sales_outreach",
            client_company_id="tenant-1",
            status=CampaignStatus.ACTIVE,
            mode=CampaignMode.SIMULATION_ONLY,
            calling_preference=CallingPreference.EXTENDED_HOURS,
            created_by="system",
        )
        contact = Contact(
            id="contact-1",
            prospect_company_id="prospect-1",
            client_company_id="tenant-1",
            name="DNC User",
            phone="+15551234567",
        )
        consent = ConsentRecord(
            id="consent-1",
            contact_id="contact-1",
            client_id="tenant-1",
            tenant_id="tenant-1",
            status=ConsentStatus.GRANTED,
            purpose=CommunicationPurpose.SALES_OUTREACH,
            channel=CommunicationChannel.VOICE,
            contact_value="+15551234567",
            contact_value_hash="hash-1",
        )
        dnc = DoNotContactRecord(
            id="dnc-1",
            contact_id="contact-1",
            tenant_id="tenant-1",
            reason="customer_request",
            source="customer_request",
        )
        job = ScheduledCallJob(
            id="job-1",
            tenant_id="tenant-1",
            campaign_id="campaign-1",
            contact_id="contact-1",
            phone_number="+15551234567",
            status=JobStatus.AUTHORIZED,
            attempt_count=0,
            max_attempts=3,
            cooldown_duration_hours=1,
            created_by="system",
        )

        mock_session._added_objects = [campaign, contact, consent, dnc, job]

        executor = OutboundCallExecutor(
            session=mock_session,
            tenant_id="tenant-1",
            worker_id="worker-1",
            provider=mock_provider,
        )

        result = await executor.execute_job(OutboundCallRequest(
            job_id="job-1",
            tenant_id="tenant-1",
        ))

        assert result.success is False
        assert result.outcome == "DNC_BLOCKED"
        assert result.dnc_blocked is True
        assert result.consent_authorized is True  # Consent was OK, DNC blocked

    @pytest.mark.asyncio
    async def test_unknown_caller_requires_human_escalation(
        self, mock_session, mock_provider
    ):
        """Unknown caller (no CRM record) triggers human escalation."""
        handler_input = {
            "phone_number": "+15559999999",
            "tenant_id": "tenant-1",
            "correlation_id": "corr-unknown-1",
        }

        from app.services.telephony.inbound_handler import (
            InboundCallHandler, InboundCallRequest
        )

        handler = InboundCallHandler(
            session=mock_session,
            tenant_id="tenant-1",
            provider=mock_provider,
        )

        request = InboundCallRequest(**handler_input)
        result = await handler.handle_incoming_call(request)

        assert result.success is True
        assert result.is_unknown_caller is True
        assert result.contact_resolved is False
        assert result.outcome == "UNKNOWN_CALLER_ESCALATE"
        assert result.escalation_required is True

    @pytest.mark.asyncio
    async def test_cross_tenant_contact_is_not_resolved(
        self, mock_session, mock_provider
    ):
        """Contact from different tenant is not resolved (tenant isolation)."""
        contact = Contact(
            id="contact-1",
            prospect_company_id="prospect-1",
            client_company_id="tenant-2",  # Different tenant
            name="Other Tenant User",
            phone="+15551111111",
        )
        mock_session._added_objects = [contact]

        from app.services.telephony.inbound_handler import (
            InboundCallHandler, InboundCallRequest
        )

        handler = InboundCallHandler(
            session=mock_session,
            tenant_id="tenant-1",
            provider=mock_provider,
        )

        request = InboundCallRequest(
            phone_number="+15551111111",
            tenant_id="tenant-1",
        )
        result = await handler.handle_incoming_call(request)

        assert result.is_unknown_caller is True
        assert result.contact_resolved is False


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
    from unittest.mock import AsyncMock
    session = AsyncMock(spec=AsyncSession)
    session.add = AsyncMock()
    session.flush = AsyncMock()
    session._added_objects = []

    def _track_add(obj):
        if obj is not None:
            session._added_objects.append(obj)

    session.add.side_effect = _track_add

    import re

    async def _execute_side_effect(query, *args, **kwargs):
        try:
            compiled = str(query.compile(compile_kwargs={"literal_binds": True}))
        except Exception:
            compiled = str(query)

        added = session._added_objects

        if "contacts" in compiled.lower():
            results = [o for o in added if isinstance(o, Contact)]
            phone_match = re.search(r"\+1555\d+", compiled)
            if phone_match:
                phone = phone_match.group(0)
                results = [o for o in results if o.phone == phone]
            tenant_match = re.search(
                r"client_company_id\s*=\s*['\"]?([^'\"]+)['\"]?", compiled
            )
            if tenant_match:
                tenant = tenant_match.group(1)
                results = [o for o in results if o.client_company_id == tenant]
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

        if "do_not_contact_records" in compiled.lower():
            results = [o for o in added if isinstance(o, DoNotContactRecord)]
            if results:
                return _MockExecuteResult(scalar=results[0], scalars_list=results)
            return _MockExecuteResult(scalar=None, scalars_list=[])

        if "scheduled_call_jobs" in compiled.lower():
            results = [o for o in added if isinstance(o, ScheduledCallJob)]
            if results:
                return _MockExecuteResult(scalar=results[0], scalars_list=results)
            return _MockExecuteResult(scalar=None, scalars_list=[])

        return _MockExecuteResult(scalar=None, scalars_list=[])

    session.execute = AsyncMock(side_effect=_execute_side_effect)
    return session


@pytest.fixture
def mock_provider():
    return MockTelephonyProvider()
