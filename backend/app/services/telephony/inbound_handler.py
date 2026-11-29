"""
Inbound Call Intelligence — T-05

Simulated inbound call lifecycle handling:
- Mock provider incoming-call event
- Tenant and customer identity resolution
- Existing CRM record lookup
- Unknown caller handling
- Conversation context loading
- Sales Expert connection
- Call session state management
- Duplicate event protection
- Outcome classification
- Human escalation when necessary

All operations are simulation-only. No live telephony endpoints exposed publicly.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Optional

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.services.telephony.mock_provider import MockTelephonyProvider
from app.services.telephony.provider import CallEvent, CallRequest, CallResult, CallState
from app.models.contact import Contact
from app.models.consent import ConsentRecord, ConsentStatus, CommunicationChannel, CommunicationPurpose
from app.models.campaign import Campaign, CampaignStatus
from app.models.audit_event import AuditEvent


@dataclass
class InboundCallRequest:
    """Request representing an incoming call event."""
    phone_number: str
    caller_name: Optional[str] = None
    tenant_id: str = ""
    language: str = "en"
    correlation_id: Optional[str] = None
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass
class InboundCallResult:
    """Result of inbound call processing."""
    success: bool
    call_id: str
    state: CallState
    contact_id: Optional[str] = None
    contact_resolved: bool = False
    is_unknown_caller: bool = False
    campaign_id: Optional[str] = None
    outcome: Optional[str] = None
    message: str = ""
    events: list[CallEvent] = field(default_factory=list)
    escalation_required: bool = False


class InboundCallHandler:
    """
    Handles the complete simulated inbound call lifecycle.
    Tenant-scoped, consent-aware, with duplicate event protection.
    """

    def __init__(
        self,
        session: AsyncSession,
        tenant_id: str,
        provider: Optional[MockTelephonyProvider] = None,
    ):
        self.session = session
        self.tenant_id = tenant_id
        self.provider = provider or MockTelephonyProvider()
        self._processed_correlation_ids: set[str] = set()

    async def handle_incoming_call(self, request: InboundCallRequest) -> InboundCallResult:
        """
        Process an incoming call event end-to-end.

        Steps:
        1. Duplicate event protection (correlation ID)
        2. Initialize call in provider (QUEUED)
        3. Resolve caller identity (contact lookup)
        4. Load conversation context (campaign, consent)
        5. Authorize communication (consent check)
        6. Connect to Sales Expert
        7. Classify outcome
        """
        # 1. Duplicate event protection
        if request.correlation_id and request.correlation_id in self._processed_correlation_ids:
            return InboundCallResult(
                success=False,
                call_id="",
                state=CallState.FAILED,
                message=f"Duplicate call event: correlation_id {request.correlation_id} already processed",
                outcome="DUPLICATE_EVENT",
            )

        # 2. Initialize call in mock provider
        call_request = CallRequest(
            call_id=str(uuid.uuid4()),
            direction="inbound",
            phone_number=request.phone_number,
            language=request.language,
            metadata=request.metadata,
        )
        init_result = await self.provider.initialize_call(call_request)
        call_id = init_result.call_id

        # 3. Resolve caller identity
        contact = await self._resolve_caller(request.phone_number)
        contact_resolved = contact is not None
        is_unknown_caller = not contact_resolved

        contact_id = str(contact.id) if contact else None

        # 4. Load conversation context (find active campaign for tenant)
        campaign = await self._find_active_campaign()
        campaign_id = str(campaign.id) if campaign else None

        # 5. Authorize communication (consent check for outbound direction;
        #    inbound calls from known contacts are allowed but consent is recorded)
        if contact:
            consent_result = await self._check_inbound_consent(contact.id, request.phone_number)
        else:
            consent_result = None

        # 6. Connect call (ringing → connected → in progress) via proper state machine
        await self.provider.check_permissions(call_id)
        await self.provider.authorize_call(call_id)
        await self.provider.start_ringing(call_id)
        await self.provider.connect_call(call_id)
        await self.provider.start_conversation(call_id)

        # 7. Record correlation ID for duplicate protection
        if request.correlation_id:
            self._processed_correlation_ids.add(request.correlation_id)

        # 8. Classify outcome
        outcome = self._classify_outcome(contact_resolved, is_unknown_caller, consent_result)
        escalation_required = outcome in {"UNKNOWN_CALLER_ESCALATE", "CONSENT_DENIED_ESCALATE"}

        # 9. Create audit event
        await self._create_audit_event(
            entity_type="inbound_call",
            entity_id=call_id,
            event_type="call_received",
            correlation_id=request.correlation_id,
            payload={
                "phone_number": request.phone_number,
                "contact_resolved": contact_resolved,
                "is_unknown_caller": is_unknown_caller,
                "campaign_id": campaign_id,
                "outcome": outcome,
                "consent_authorized": consent_result.authorized if consent_result else None,
            },
        )

        return InboundCallResult(
            success=True,
            call_id=call_id,
            state=CallState.IN_PROGRESS,
            contact_id=contact_id,
            contact_resolved=contact_resolved,
            is_unknown_caller=is_unknown_caller,
            campaign_id=campaign_id,
            outcome=outcome,
            message=f"Inbound call connected: {outcome}",
            events=await self.provider.get_call_events(call_id),
            escalation_required=escalation_required,
        )

    async def end_inbound_call(
        self,
        call_id: str,
        outcome: str,
        reason: str = "completed",
    ) -> InboundCallResult:
        """End an inbound call with a classified outcome."""
        if call_id not in self.provider._calls:
            return InboundCallResult(
                success=False,
                call_id=call_id,
                state=CallState.FAILED,
                message="Call not found",
                outcome=outcome,
            )

        await self.provider.end_call(call_id, reason)

        await self._create_audit_event(
            entity_type="inbound_call",
            entity_id=call_id,
            event_type="call_ended",
            payload={"outcome": outcome, "reason": reason},
        )

        return InboundCallResult(
            success=True,
            call_id=call_id,
            state=CallState.COMPLETED,
            outcome=outcome,
            message=f"Call ended: {outcome}",
        )

    async def escalate_inbound_call(
        self,
        call_id: str,
        reason: str = "escalated",
    ) -> InboundCallResult:
        """Escalate an inbound call to human agent."""
        result = await self.provider.escalate_to_human(call_id, reason)

        await self._create_audit_event(
            entity_type="inbound_call",
            entity_id=call_id,
            event_type="call_escalated",
            payload={"reason": reason, "escalation_reason": result.message},
        )

        return InboundCallResult(
            success=result.success,
            call_id=call_id,
            state=result.state,
            outcome="ESCALATED",
            message=result.message,
            escalation_required=True,
        )

    async def get_call_state(self, call_id: str) -> Optional[CallState]:
        """Get current call state from provider."""
        try:
            return await self.provider.get_call_state(call_id)
        except KeyError:
            return None

    async def get_call_events(self, call_id: str) -> list[CallEvent]:
        """Get full event history for a call."""
        return await self.provider.get_call_events(call_id)

    # ---- Private helpers ----

    async def _resolve_caller(self, phone_number: str) -> Optional[Contact]:
        """Look up existing CRM contact by phone number."""
        result = await self.session.execute(
            select(Contact).where(
                Contact.phone == phone_number,
                Contact.client_company_id == self.tenant_id,
                Contact.is_deleted == False,  # noqa: E712
            )
        )
        return result.scalar_one_or_none()

    async def _find_active_campaign(self) -> Optional[Campaign]:
        """Find an active campaign for the tenant."""
        result = await self.session.execute(
            select(Campaign).where(
                Campaign.tenant_id == self.tenant_id,
                Campaign.status == CampaignStatus.ACTIVE,
                Campaign.mode == "SIMULATION_ONLY",
            )
        )
        return result.scalar_one_or_none()

    async def _check_inbound_consent(
        self,
        contact_id: str,
        phone_number: str,
    ):
        """Check consent for inbound call from a known contact."""
        result = await self.session.execute(
            select(ConsentRecord).where(
                ConsentRecord.contact_id == contact_id,
                ConsentRecord.channel == CommunicationChannel.VOICE,
                ConsentRecord.purpose == CommunicationPurpose.SALES_OUTREACH,
            )
        )
        consent_record = result.scalar_one_or_none()

        if not consent_record:
            # No consent record exists — create UNKNOWN (deny-by-default)
            consent_record = ConsentRecord(
                id=str(uuid.uuid4()),
                contact_id=contact_id,
                client_id=self.tenant_id,
                tenant_id=self.tenant_id,
                status=ConsentStatus.UNKNOWN,
                purpose=CommunicationPurpose.SALES_OUTREACH,
                channel=CommunicationChannel.VOICE,
                contact_value=phone_number,
                contact_value_hash=str(hash(phone_number)),
                source_campaign_id=None,
                source_opportunity_id=None,
            )
            self.session.add(consent_record)
            await self.session.flush()

        from app.services.consent.authorization import ConsentAuthorizationService
        consent_service = ConsentAuthorizationService(self.session, self.tenant_id)
        return await consent_service.authorize_communication(
            contact_id=contact_id,
            purpose=CommunicationPurpose.SALES_OUTREACH,
            channel=CommunicationChannel.VOICE,
        )

    def _classify_outcome(
        self,
        contact_resolved: bool,
        is_unknown_caller: bool,
        consent_result: Any,
    ) -> str:
        """Classify the call outcome based on resolution and consent."""
        if is_unknown_caller:
            return "UNKNOWN_CALLER_ESCALATE"
        if consent_result and not consent_result.authorized:
            return "CONSENT_DENIED_ESCALATE"
        return "CONNECTED_TO_SALES_EXPERT"

    async def _create_audit_event(
        self,
        entity_type: str,
        entity_id: str,
        event_type: str,
        correlation_id: Optional[str] = None,
        payload: Optional[dict[str, Any]] = None,
    ) -> None:
        """Create an audit event for the call."""
        import json
        event = AuditEvent(
            id=str(uuid.uuid4()),
            client_company_id=self.tenant_id,
            entity_type=entity_type,
            entity_id=entity_id,
            event_type=event_type,
            actor="inbound_handler",
            correlation_id=correlation_id,
            event_payload=json.dumps(payload) if payload else None,
        )
        self.session.add(event)
        await self.session.flush()
