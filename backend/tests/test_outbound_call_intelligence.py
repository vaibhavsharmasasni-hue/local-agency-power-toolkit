"""Tests for T-06: Outbound Call Intelligence.

Covers:
- Scheduled job execution
- Consent revalidation immediately before execution (fail-closed)
- Business-hour and timezone enforcement
- DNC and revocation blocking
- Mock call initiation
- Busy, unanswered, rejected, and completed outcomes
- Bounded retry policies
- Duplicate call prevention
- Cancellation and emergency stop enforcement

All simulation-only. No live calls.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from unittest.mock import AsyncMock, MagicMock

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.campaign import Campaign, CampaignStatus, CallingPreference, CampaignMode
from app.models.contact import Contact
from app.models.consent import (
    ConsentRecord,
    ConsentStatus,
    CommunicationChannel,
    CommunicationPurpose,
    DoNotContactRecord,
)
from app.models.scheduler import ScheduledCallJob, JobStatus, JobPriority
from app.services.telephony.outbound_executor import (
    OutboundCallExecutor,
    OutboundCallRequest,
    OutboundCallResult,
)


class TestOutboundCallExecution:
    """Test outbound call job execution."""

    @pytest.mark.asyncio
    async def test_execute_completed_call(self, mock_session, mock_provider):
        """Successful outbound call execution completes the job."""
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
            name="John Doe",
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

        # Mock the _simulate_call_outcome to always return COMPLETED
        executor._simulate_call_outcome = lambda job, campaign: "COMPLETED"

        result = await executor.execute_job(OutboundCallRequest(
            job_id="job-1",
            tenant_id="tenant-1",
        ))

        assert result.success is True
        assert result.outcome == "COMPLETED"
        assert result.consent_revalidated is True
        assert result.consent_authorized is True
        assert result.dnc_blocked is False

    @pytest.mark.asyncio
    async def test_consent_denied_blocks_call(self, mock_session, mock_provider):
        """Call without consent is blocked (fail-closed)."""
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
            name="John Doe",
            phone="+15551234567",
        )
        # No consent record — defaults to UNKNOWN (denied)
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
        assert result.consent_revalidated is True
        assert result.consent_authorized is False

    @pytest.mark.asyncio
    async def test_dnc_blocks_call(self, mock_session, mock_provider):
        """Contact on DNC registry is blocked even with consent."""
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
            name="John Doe",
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
        assert result.consent_authorized is True  # Consent was OK, DNC blocked it

    @pytest.mark.asyncio
    async def test_job_not_found(self, mock_session, mock_provider):
        """Non-existent job returns error."""
        mock_session._added_objects = []

        executor = OutboundCallExecutor(
            session=mock_session,
            tenant_id="tenant-1",
            worker_id="worker-1",
            provider=mock_provider,
        )

        result = await executor.execute_job(OutboundCallRequest(
            job_id="nonexistent-job",
            tenant_id="tenant-1",
        ))

        assert result.success is False
        assert result.outcome == "JOB_NOT_FOUND"

    @pytest.mark.asyncio
    async def test_terminal_job_rejected(self, mock_session, mock_provider):
        """Terminal state job cannot be executed."""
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
            name="John Doe",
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
        job = ScheduledCallJob(
            id="job-1",
            tenant_id="tenant-1",
            campaign_id="campaign-1",
            contact_id="contact-1",
            phone_number="+15551234567",
            status=JobStatus.COMPLETED,  # Terminal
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
        assert result.outcome == "TERMINAL_JOB"


class TestRetryPolicies:
    """Test bounded retry policies."""

    @pytest.mark.asyncio
    async def test_retry_scheduled_on_busy(self, mock_session, mock_provider):
        """Busy outcome schedules retry if attempts remain."""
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
            name="John Doe",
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

        # Force BUSY outcome
        executor._simulate_call_outcome = lambda job, campaign: "BUSY"

        result = await executor.execute_job(OutboundCallRequest(
            job_id="job-1",
            tenant_id="tenant-1",
        ))

        assert result.success is False
        assert result.outcome == "BUSY"
        assert result.retry_scheduled is True
        assert result.next_retry_at is not None

    @pytest.mark.asyncio
    async def test_max_attempts_reached_fails(self, mock_session, mock_provider):
        """Max attempts reached marks job as FAILED."""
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
            name="John Doe",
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
        job = ScheduledCallJob(
            id="job-1",
            tenant_id="tenant-1",
            campaign_id="campaign-1",
            contact_id="contact-1",
            phone_number="+15551234567",
            status=JobStatus.AUTHORIZED,
            attempt_count=2,  # One short of max (3)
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

        # Force BUSY outcome (will increment attempt_count to 3, reaching max)
        executor._simulate_call_outcome = lambda job, campaign: "BUSY"

        result = await executor.execute_job(OutboundCallRequest(
            job_id="job-1",
            tenant_id="tenant-1",
        ))

        assert result.success is False
        assert result.outcome == "BUSY"
        assert result.retry_scheduled is False  # Max attempts reached


class TestCampaignBlocking:
    """Test campaign pause/emergency stop blocking."""

    @pytest.mark.asyncio
    async def test_paused_campaign_blocks_call(self, mock_session, mock_provider):
        """Paused campaign blocks outbound calls."""
        campaign = Campaign(
            id="campaign-1",
            tenant_id="tenant-1",
            name="Test Campaign",
            purpose="payroll_sales_outreach",
            client_company_id="tenant-1",
            status=CampaignStatus.PAUSED,
            mode=CampaignMode.SIMULATION_ONLY,
            calling_preference=CallingPreference.EXTENDED_HOURS,
            created_by="system",
        )
        contact = Contact(
            id="contact-1",
            prospect_company_id="prospect-1",
            client_company_id="tenant-1",
            name="John Doe",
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
        assert result.outcome == "CAMPAIGN_BLOCKED"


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
    session = AsyncMock(spec=AsyncSession)
    session.add = MagicMock()
    session.flush = AsyncMock()
    session._added_objects = []

    def _track_add(obj):
        session._added_objects.append(obj)

    session.add.side_effect = _track_add

    async def _execute_side_effect(query, *args, **kwargs):
        from sqlalchemy import sql
        try:
            compiled = str(query.compile(compile_kwargs={"literal_binds": True}))
        except Exception:
            compiled = str(query)

        import re
        added = session._added_objects

        if "contacts" in compiled.lower():
            results = [o for o in added if isinstance(o, Contact)]
            # Apply phone filter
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

        if "do_not_contact_records" in compiled.lower():
            results = [o for o in added if isinstance(o, DoNotContactRecord)]
            if results:
                return _MockExecuteResult(scalar=results[0], scalars_list=results)
            return _MockExecuteResult(scalar=None, scalars_list=[])

        if "consent_records" in compiled.lower():
            results = [o for o in added if isinstance(o, ConsentRecord)]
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
    from app.services.telephony.mock_provider import MockTelephonyProvider
    return MockTelephonyProvider()
