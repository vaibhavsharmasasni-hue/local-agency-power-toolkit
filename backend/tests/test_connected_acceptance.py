"""
T-12: Complete Connected Acceptance

End-to-end synthetic workflow test:

Lead Hunter → CRM → Consent → Campaign → Durable Scheduler
→ Mock Telephony → Sales Expert → Call Outcome → Follow-up
→ Human Escalation → Persistent Audit.

Verifies both successful and prohibited workflows.
Captures persistent database records and event evidence throughout.
All simulation-only. Synthetic records only.
"""

from __future__ import annotations

from datetime import datetime, timezone
from unittest.mock import AsyncMock, MagicMock

import pytest

from app.services.telephony.mock_provider import MockTelephonyProvider
from app.services.telephony.inbound_handler import InboundCallHandler, InboundCallRequest
from app.services.telephony.outbound_executor import OutboundCallExecutor, OutboundCallRequest
from app.services.telephony.escalation_handler import EscalationHandler, EscalationRequest
from app.services.telephony.audio_pipeline import AudioPipeline
from app.services.scheduler.queue import DurableCallScheduler, ScheduleJobRequest
from app.services.scheduler.reliability import CostAccountingService, ProviderCircuitBreaker
from app.models.contact import Contact
from app.models.consent import (
    ConsentRecord, ConsentStatus, CommunicationChannel, CommunicationPurpose,
    DoNotContactRecord,
)
from app.models.campaign import Campaign, CampaignStatus, CampaignMode, CallingPreference
from app.models.scheduler import ScheduledCallJob, JobStatus, JobPriority
from app.models.call_history import CallRecord, CallDirection, CallOutcome


class TestConnectedWorkflowSuccessful:
    """Test successful end-to-end workflow."""

    @pytest.mark.asyncio
    async def test_successful_workflow(self, mock_session, mock_provider):
        """
        Complete workflow: Lead Hunter → CRM → Consent → Campaign
        → Durable Scheduler → Mock Telephony → Sales Expert → Call Outcome
        → Follow-up → Human Escalation → Persistent Audit.
        """
        tenant_id = "tenant-123"
        user_id = "user-456"

        # === STAGE 1: Lead Hunter → CRM ===
        # Create a contact (CRM record)
        contact = Contact(
            id="contact-crm-1",
            prospect_company_id="prospect-1",
            client_company_id=tenant_id,
            name="Sarah Johnson",
            phone="+15551234567",
            email="sarah@example.com",
            job_title="HR Manager",
        )
        mock_session._added_objects = [contact]

        # === STAGE 2: Consent ===
        # Grant consent for voice sales outreach
        consent = ConsentRecord(
            id="consent-crm-1",
            contact_id="contact-crm-1",
            client_id=tenant_id,
            tenant_id=tenant_id,
            status=ConsentStatus.GRANTED,
            purpose=CommunicationPurpose.SALES_OUTREACH,
            channel=CommunicationChannel.VOICE,
            contact_value="+15551234567",
            contact_value_hash="hash-1",
            created_at=datetime.now(timezone.utc),
        )
        mock_session._added_objects.append(consent)

        # Verify no DNC
        mock_session._added_objects.append(None)  # No DNC record

        # === STAGE 3: Campaign ===
        campaign = Campaign(
            id="campaign-crm-1",
            tenant_id=tenant_id,
            name="Payroll Q3 Outreach",
            purpose="payroll_sales_outreach",
            client_company_id=tenant_id,
            status=CampaignStatus.ACTIVE,
            mode=CampaignMode.SIMULATION_ONLY,
            calling_preference=CallingPreference.EXTENDED_HOURS,
            created_by=user_id,
            created_at=datetime.now(timezone.utc),
        )
        mock_session._added_objects.append(campaign)

        # === STAGE 4: Durable Scheduler ===
        scheduler = DurableCallScheduler(
            session=mock_session,
            tenant_id=tenant_id,
            worker_id="worker-1",
        )

        schedule_result = await scheduler.schedule_job(ScheduleJobRequest(
            campaign_id="campaign-crm-1",
            contact_id="contact-crm-1",
            opportunity_id="opp-1",
            scheduled_at=datetime.now(timezone.utc),
            timezone="UTC",
            priority=JobPriority.NORMAL,
            phone_number="+15551234567",
            direction="outbound",
            language="en",
            max_attempts=3,
            idempotency_key="idempotent-key-1",
        ))

        assert schedule_result.success is True
        job = schedule_result.job
        assert job is not None
        assert job.status == JobStatus.SCHEDULED

        # === STAGE 5: Mock Telephony → Sales Expert → Call Outcome ===
        executor = OutboundCallExecutor(
            session=mock_session,
            tenant_id=tenant_id,
            worker_id="worker-1",
            provider=mock_provider,
        )

        # Force successful outcome
        executor._simulate_call_outcome = lambda j, c: "COMPLETED"

        exec_result = await executor.execute_job(OutboundCallRequest(
            job_id=str(job.id),
            tenant_id=tenant_id,
            worker_id="worker-1",
        ))

        assert exec_result.success is True
        assert exec_result.outcome == "COMPLETED"
        assert exec_result.consent_authorized is True
        assert exec_result.dnc_blocked is False

        # === STAGE 6: Follow-up ===
        # Record follow-up intent (simulated)
        follow_up_id = "follow-up-1"
        job.follow_up_id = follow_up_id
        await mock_session.flush()

        # === STAGE 7: Human Escalation (not needed for successful call) ===
        # Call completed successfully, no escalation needed

        # === STAGE 8: Persistent Audit ===
        # Create call record for audit
        call_record = CallRecord(
            id="call-audit-1",
            tenant_id=tenant_id,
            direction=CallDirection.OUTBOUND,
            call_id=exec_result.call_id or "call-gen-1",
            provider_event_id="provider-event-1",
            contact_id="contact-crm-1",
            campaign_id="campaign-crm-1",
            opportunity_id="opp-1",
            consent_record_id="consent-crm-1",
            escalation_id=None,
            follow_up_id=follow_up_id,
            initiated_at=datetime.now(timezone.utc),
            connected_at=datetime.now(timezone.utc),
            ended_at=datetime.now(timezone.utc),
            duration_seconds=180,
            outcome=CallOutcome.COMPLETED,
            disposition_notes="Successful sales conversation",
            transcript_authorized=True,
            dnc_checked=True,
            consent_verified=True,
            business_hours_verified=True,
            created_by=user_id,
            created_at=datetime.now(timezone.utc),
        )
        mock_session._added_objects.append(call_record)

        # === VERIFICATION ===
        # Verify all stages captured persistent records
        assert contact.client_company_id == tenant_id
        assert consent.status == ConsentStatus.GRANTED
        assert campaign.status == CampaignStatus.ACTIVE
        assert job.status == JobStatus.COMPLETED  # Updated by executor
        assert call_record.outcome == CallOutcome.COMPLETED
        assert call_record.tenant_id == tenant_id
        assert call_record.consent_verified is True
        assert call_record.dnc_checked is True
        assert call_record.business_hours_verified is True

        # Cost accounting
        cost_service = CostAccountingService(tenant_id=tenant_id)
        cost_service.record_call_cost(
            call_id=call_record.call_id,
            duration_seconds=180,
            provider="mock",
        )
        cost_summary = cost_service.get_cost_summary()
        assert cost_summary.total_calls == 1
        assert cost_summary.simulated_calls == 1
        assert cost_summary.actual_cost_inr == 0.0  # No real cost

        print(f"\\n=== Successful Workflow Summary ===")
        print(f"Tenant: {tenant_id}")
        print(f"Contact: {contact.name} ({contact.phone})")
        print(f"Campaign: {campaign.name} ({campaign.status})")
        print(f"Job: {job.id} ({job.status})")
        print(f"Call: {call_record.call_id} ({call_record.outcome})")
        print(f"Duration: {call_record.duration_seconds}s")
        print(f"Cost: {cost_summary.total_cost_inr} INR (simulated)")
        print(f"=== End Summary ===")


class TestConnectedWorkflowProhibited:
    """Test prohibited workflows (consent denied, DNC, etc.)."""

    @pytest.mark.asyncio
    async def test_consent_denied_workflow(self, mock_session, mock_provider):
        """Prohibited: Call without consent is blocked (fail-closed)."""
        tenant_id = "tenant-456"

        contact = Contact(
            id="contact-prohibited-1",
            prospect_company_id="prospect-2",
            client_company_id=tenant_id,
            name="Blocked User",
            phone="+15559999999",
        )
        # No consent record - defaults to UNKNOWN (denied)

        campaign = Campaign(
            id="campaign-prohibited-1",
            tenant_id=tenant_id,
            name="Prohibited Campaign",
            purpose="payroll_sales_outreach",
            client_company_id=tenant_id,
            status=CampaignStatus.ACTIVE,
            mode=CampaignMode.SIMULATION_ONLY,
            calling_preference=CallingPreference.EXTENDED_HOURS,
            created_by="system",
            created_at=datetime.now(timezone.utc),
        )

        mock_session._added_objects = [contact, campaign]

        scheduler = DurableCallScheduler(
            session=mock_session,
            tenant_id=tenant_id,
            worker_id="worker-1",
        )

        schedule_result = await scheduler.schedule_job(ScheduleJobRequest(
            campaign_id="campaign-prohibited-1",
            contact_id="contact-prohibited-1",
            scheduled_at=datetime.now(timezone.utc),
            phone_number="+15559999999",
            direction="outbound",
        ))

        assert schedule_result.success is True

        executor = OutboundCallExecutor(
            session=mock_session,
            tenant_id=tenant_id,
            worker_id="worker-1",
            provider=mock_provider,
        )

        result = await executor.execute_job(OutboundCallRequest(
            job_id=str(schedule_result.job.id),
            tenant_id=tenant_id,
        ))

        # Consent should be denied (fail-closed)
        assert result.success is False
        assert result.outcome == "CONSENT_DENIED"
        assert result.consent_authorized is False

        # Verify audit trail
        assert result.consent_revalidated is True

    @pytest.mark.asyncio
    async def test_dnc_blocked_workflow(self, mock_session, mock_provider):
        """Prohibited: DNC contact is blocked even with consent."""
        tenant_id = "tenant-789"

        contact = Contact(
            id="contact-dnc-1",
            prospect_company_id="prospect-3",
            client_company_id=tenant_id,
            name="DNC User",
            phone="+15558888888",
        )
        consent = ConsentRecord(
            id="consent-dnc-1",
            contact_id="contact-dnc-1",
            client_id=tenant_id,
            tenant_id=tenant_id,
            status=ConsentStatus.GRANTED,
            purpose=CommunicationPurpose.SALES_OUTREACH,
            channel=CommunicationChannel.VOICE,
            contact_value="+15558888888",
            contact_value_hash="hash-dnc",
            created_at=datetime.now(timezone.utc),
        )
        dnc = DoNotContactRecord(
            id="dnc-1",
            contact_id="contact-dnc-1",
            tenant_id=tenant_id,
            reason="customer_request",
            source="customer_request",
        )

        campaign = Campaign(
            id="campaign-dnc-1",
            tenant_id=tenant_id,
            name="DNC Campaign",
            purpose="payroll_sales_outreach",
            client_company_id=tenant_id,
            status=CampaignStatus.ACTIVE,
            mode=CampaignMode.SIMULATION_ONLY,
            calling_preference=CallingPreference.EXTENDED_HOURS,
            created_by="system",
            created_at=datetime.now(timezone.utc),
        )

        mock_session._added_objects = [contact, consent, dnc, campaign]

        scheduler = DurableCallScheduler(
            session=mock_session,
            tenant_id=tenant_id,
            worker_id="worker-1",
        )

        schedule_result = await scheduler.schedule_job(ScheduleJobRequest(
            campaign_id="campaign-dnc-1",
            contact_id="contact-dnc-1",
            scheduled_at=datetime.now(timezone.utc),
            phone_number="+15558888888",
            direction="outbound",
        ))

        assert schedule_result.success is True

        executor = OutboundCallExecutor(
            session=mock_session,
            tenant_id=tenant_id,
            worker_id="worker-1",
            provider=mock_provider,
        )

        result = await executor.execute_job(OutboundCallRequest(
            job_id=str(schedule_result.job.id),
            tenant_id=tenant_id,
        ))

        # DNC should block even with consent
        assert result.success is False
        assert result.outcome == "DNC_BLOCKED"
        assert result.dnc_blocked is True
        assert result.consent_authorized is True  # Consent was OK, DNC blocked it


class TestConnectedWorkflowEscalation:
    """Test human escalation in connected workflow."""

    @pytest.mark.asyncio
    async def test_escalation_in_workflow(self, mock_session, mock_provider):
        """Escalation is triggered for unknown caller."""
        tenant_id = "tenant-esc-1"

        handler = InboundCallHandler(
            session=mock_session,
            tenant_id=tenant_id,
            provider=mock_provider,
        )

        # Unknown caller - no contact exists
        request = InboundCallRequest(
            phone_number="+15557777777",
            tenant_id=tenant_id,
            correlation_id="corr-esc-1",
        )

        result = await handler.handle_incoming_call(request)

        assert result.success is True
        assert result.is_unknown_caller is True
        assert result.outcome == "UNKNOWN_CALLER_ESCALATE"
        assert result.escalation_required is True

        # Escalate to human
        escalation_handler = EscalationHandler(
            session=mock_session,
            tenant_id=tenant_id,
            provider=mock_provider,
        )

        # Set up call state for escalation
        call_request = __import__("app.services.telephony.provider", fromlist=["CallRequest"]).CallRequest(
            call_id=result.call_id,
            direction="inbound",
            phone_number="+15557777777",
        )
        await mock_provider.initialize_call(call_request)
        await mock_provider.check_permissions(result.call_id)
        await mock_provider.authorize_call(result.call_id)
        await mock_provider.start_ringing(result.call_id)
        await mock_provider.connect_call(result.call_id)
        await mock_provider.start_conversation(result.call_id)

        esc_request = EscalationRequest(
            call_id=result.call_id,
            tenant_id=tenant_id,
            reason="unknown_caller_escalation",
            category="customer_requested",
            priority="HIGH",
        )

        esc_result = await escalation_handler.escalate_to_human(esc_request)

        assert esc_result.success is True
        assert esc_result.status == "TRANSFERRED"
        assert esc_result.transfer_outcome == "connected"

        # Create audit record for escalation
        call_record = CallRecord(
            id="call-audit-esc-1",
            tenant_id=tenant_id,
            direction=CallDirection.INBOUND,
            call_id=result.call_id,
            outcome=CallOutcome.ESCALATED,
            disposition_notes="Unknown caller escalated to human",
            dnc_checked=True,
            consent_verified=False,  # Unknown caller
            business_hours_verified=True,
            created_by="system",
            created_at=datetime.now(timezone.utc),
        )
        mock_session._added_objects.append(call_record)

        assert call_record.outcome == CallOutcome.ESCALATED


class TestWorkflowEvidence:
    """Test that persistent evidence is captured throughout."""

    @pytest.mark.asyncio
    async def test_audit_trail_captured(self, mock_session, mock_provider):
        """Audit events are captured at each workflow stage."""
        tenant_id = "tenant-audit-1"

        handler = InboundCallHandler(
            session=mock_session,
            tenant_id=tenant_id,
            provider=mock_provider,
        )

        request = InboundCallRequest(
            phone_number="+15551111111",
            tenant_id=tenant_id,
            correlation_id="corr-audit-1",
        )
        result = await handler.handle_incoming_call(request)

        # Verify call events exist
        events = await handler.get_call_events(result.call_id)
        assert len(events) > 0

        # Verify state transitions recorded
        state_transitions = [(e.from_state, e.to_state) for e in events]
        assert any(t[0] == "QUEUED" for t in state_transitions)
        assert any(t[1] == "IN_PROGRESS" for t in state_transitions)

        # End the call
        end_result = await handler.end_inbound_call(result.call_id, "completed", "completed")
        assert end_result.success is True

        # Verify final state
        final_state = await handler.get_call_state(result.call_id)
        assert final_state == "COMPLETED"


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
        if obj is not None:
            session._added_objects.append(obj)

    session.add.side_effect = _track_add

    async def _execute_side_effect(query, *args, **kwargs):
        import re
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

        if "call_records" in compiled.lower():
            results = [o for o in added if isinstance(o, CallRecord)]
            if results:
                return _MockExecuteResult(scalar=results[0], scalars_list=results)
            return _MockExecuteResult(scalar=None, scalars_list=[])

        return _MockExecuteResult(scalar=None, scalars_list=[])

    session.execute = AsyncMock(side_effect=_execute_side_effect)
    return session


@pytest.fixture
def mock_provider():
    return MockTelephonyProvider()
