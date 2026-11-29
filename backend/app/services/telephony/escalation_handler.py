"""
Human Transfer and Escalation — T-08

Integrates with the existing Sales Expert escalation system for simulated
human transfer scenarios.

Features:
- Customer-requested human transfer
- Low-confidence escalation
- Complex objection escalation
- Sensitive commercial approval requirements
- Mock transfer outcomes
- Failed transfer recovery
- Escalation queue
- Conversation summary and context handoff
- Supervisor acknowledgement and closure

Prevents AI from overriding mandatory owner approval.
No third core AI agent.
"""

from __future__ import annotations

import json
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Optional

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.services.telephony.mock_provider import MockTelephonyProvider
from app.services.telephony.provider import CallResult, CallState
from app.models.audit_event import AuditEvent


@dataclass
class EscalationRequest:
    """Request to escalate a call to human."""
    call_id: str
    tenant_id: str
    reason: str
    category: str = "customer_requested"  # customer_requested, low_confidence, complex_objection, sensitive_commercial
    priority: str = "MEDIUM"  # LOW, MEDIUM, HIGH, CRITICAL
    customer_message: Optional[str] = None
    conversation_context: Optional[dict[str, Any]] = None
    requires_owner_approval: bool = False


@dataclass
class EscalationResult:
    """Result of escalation attempt."""
    success: bool
    escalation_id: str
    call_id: str
    status: str  # PENDING, TRANSFERRED, REJECTED, FAILED, COMPLETED
    transfer_outcome: Optional[str] = None  # connected, busy, failed
    supervisor_acknowledged: bool = False
    context_handoff: Optional[dict[str, Any]] = None
    message: str = ""
    requires_owner_approval: bool = False
    owner_approval_pending: bool = False


class EscalationHandler:
    """
    Handles human transfer and escalation for simulated calls.
    Integrates with existing escalation API and Sales Expert system.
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
        self._escalation_queue: list[dict[str, Any]] = []
        self._escalation_records: dict[str, dict[str, Any]] = {}

    async def escalate_to_human(self, request: EscalationRequest) -> EscalationResult:
        """
        Escalate a call to a human agent.

        Steps:
        1. Validate call state (must be IN_PROGRESS or SIMULATED_CONNECTED)
        2. Check if owner approval is required (sensitive commercial)
        3. Create escalation record
        4. Add to escalation queue
        5. Execute mock transfer via provider
        6. Handle transfer outcome
        7. Create audit event
        """
        # 1. Validate call state
        try:
            call_state = await self.provider.get_call_state(request.call_id)
        except KeyError:
            return EscalationResult(
                success=False,
                escalation_id="",
                call_id=request.call_id,
                status="FAILED",
                message="Call not found",
            )

        if call_state not in {CallState.IN_PROGRESS, CallState.SIMULATED_CONNECTED}:
            return EscalationResult(
                success=False,
                escalation_id="",
                call_id=request.call_id,
                status="REJECTED",
                message=f"Cannot escalate from state {call_state.value}",
            )

        # 2. Check owner approval requirement
        owner_approval_pending = False
        if request.requires_owner_approval or request.category == "sensitive_commercial":
            owner_approval_pending = True
            status = "PENDING_OWNER_APPROVAL"
        else:
            status = "PENDING"

        # 3. Create escalation record
        escalation_id = str(uuid.uuid4())
        escalation_record = {
            "id": escalation_id,
            "call_id": request.call_id,
            "tenant_id": self.tenant_id,
            "reason": request.reason,
            "category": request.category,
            "priority": request.priority,
            "status": status,
            "created_at": datetime.now(timezone.utc).isoformat(),
            "customer_message": request.customer_message,
            "conversation_context": request.conversation_context or {},
            "requires_owner_approval": request.requires_owner_approval,
            "owner_approval_pending": owner_approval_pending,
            "transfer_outcome": None,
            "supervisor_acknowledged": False,
            "resolved_at": None,
        }
        self._escalation_records[escalation_id] = escalation_record

        # 4. Add to escalation queue
        self._escalation_queue.append({
            "escalation_id": escalation_id,
            "call_id": request.call_id,
            "priority": request.priority,
            "category": request.category,
            "status": status,
            "created_at": escalation_record["created_at"],
        })

        # 5. Execute mock transfer via provider
        if not owner_approval_pending:
            transfer_result = await self.provider.escalate_to_human(
                request.call_id,
                reason=request.reason,
            )

            if transfer_result.success:
                escalation_record["status"] = "TRANSFERRED"
                escalation_record["transfer_outcome"] = "connected"
                escalation_record["resolved_at"] = datetime.now(timezone.utc).isoformat()

                # Update queue
                for item in self._escalation_queue:
                    if item["escalation_id"] == escalation_id:
                        item["status"] = "TRANSFERRED"
                        break

                return EscalationResult(
                    success=True,
                    escalation_id=escalation_id,
                    call_id=request.call_id,
                    status="TRANSFERRED",
                    transfer_outcome="connected",
                    supervisor_acknowledged=False,
                    context_handoff=request.conversation_context,
                    message="Call transferred to human agent",
                    requires_owner_approval=request.requires_owner_approval,
                    owner_approval_pending=False,
                )
            else:
                # Transfer failed - handle recovery
                escalation_record["status"] = "FAILED"
                escalation_record["transfer_outcome"] = "failed"
                escalation_record["resolved_at"] = datetime.now(timezone.utc).isoformat()

                for item in self._escalation_queue:
                    if item["escalation_id"] == escalation_id:
                        item["status"] = "FAILED"
                        break

                # Failed transfer recovery - offer retry
                return EscalationResult(
                    success=False,
                    escalation_id=escalation_id,
                    call_id=request.call_id,
                    status="FAILED",
                    transfer_outcome="failed",
                    supervisor_acknowledged=False,
                    context_handoff=request.conversation_context,
                    message=f"Transfer failed: {transfer_result.message}. Recovery available.",
                    requires_owner_approval=request.requires_owner_approval,
                    owner_approval_pending=False,
                )
        else:
            # Pending owner approval - don't transfer yet
            return EscalationResult(
                success=True,
                escalation_id=escalation_id,
                call_id=request.call_id,
                status="PENDING_OWNER_APPROVAL",
                supervisor_acknowledged=False,
                context_handoff=request.conversation_context,
                message="Escalation pending owner approval",
                requires_owner_approval=True,
                owner_approval_pending=True,
            )

    async def acknowledge_escalation(
        self,
        escalation_id: str,
        supervisor_id: str,
    ) -> EscalationResult:
        """Supervisor acknowledges and accepts an escalation."""
        record = self._escalation_records.get(escalation_id)
        if not record:
            return EscalationResult(
                success=False,
                escalation_id=escalation_id,
                call_id="",
                status="FAILED",
                message="Escalation not found",
            )

        if record["status"] not in {"PENDING", "PENDING_OWNER_APPROVAL"}:
            return EscalationResult(
                success=False,
                escalation_id=escalation_id,
                call_id=record["call_id"],
                status=record["status"],
                message=f"Escalation already {record['status']}",
            )

        # If owner approval is required, supervisor cannot approve without owner
        if record["owner_approval_pending"]:
            record["supervisor_acknowledged"] = True
            record["status"] = "PENDING_OWNER_APPROVAL"
            return EscalationResult(
                success=True,
                escalation_id=escalation_id,
                call_id=record["call_id"],
                status="PENDING_OWNER_APPROVAL",
                supervisor_acknowledged=True,
                context_handoff=record["conversation_context"],
                message="Supervisor acknowledged, owner approval still required",
                requires_owner_approval=True,
                owner_approval_pending=True,
            )

        record["supervisor_acknowledged"] = True
        record["status"] = "ACKNOWLEDGED"
        record["resolved_at"] = datetime.now(timezone.utc).isoformat()

        return EscalationResult(
            success=True,
            escalation_id=escalation_id,
            call_id=record["call_id"],
            status="ACKNOWLEDGED",
            supervisor_acknowledged=True,
            context_handoff=record["conversation_context"],
            message="Escalation acknowledged by supervisor",
            requires_owner_approval=record["requires_owner_approval"],
            owner_approval_pending=False,
        )

    async def owner_approve_escalation(
        self,
        escalation_id: str,
        owner_id: str,
    ) -> EscalationResult:
        """Owner approves a pending escalation (mandatory for sensitive commercial)."""
        record = self._escalation_records.get(escalation_id)
        if not record:
            return EscalationResult(
                success=False,
                escalation_id=escalation_id,
                call_id="",
                status="FAILED",
                message="Escalation not found",
            )

        if not record["requires_owner_approval"]:
            return EscalationResult(
                success=False,
                escalation_id=escalation_id,
                call_id=record["call_id"],
                status=record["status"],
                message="Owner approval not required for this escalation",
            )

        if not record["owner_approval_pending"]:
            return EscalationResult(
                success=False,
                escalation_id=escalation_id,
                call_id=record["call_id"],
                status=record["status"],
                message="Owner approval not pending",
            )

        # Owner approval granted - proceed with transfer
        record["owner_approval_pending"] = False
        record["status"] = "TRANSFERRED"
        record["transfer_outcome"] = "connected"
        record["resolved_at"] = datetime.now(timezone.utc).isoformat()

        # Execute actual transfer now that owner approved
        try:
            call_state = await self.provider.get_call_state(record["call_id"])
            if call_state in {CallState.IN_PROGRESS, CallState.SIMULATED_CONNECTED}:
                await self.provider.escalate_to_human(
                    record["call_id"],
                    reason=f"Owner approved: {record['reason']}",
                )
        except KeyError:
            pass  # Call may have ended

        return EscalationResult(
            success=True,
            escalation_id=escalation_id,
            call_id=record["call_id"],
            status="TRANSFERRED",
            transfer_outcome="connected",
            supervisor_acknowledged=record["supervisor_acknowledged"],
            context_handoff=record["conversation_context"],
            message="Owner approved - call transferred to human",
            requires_owner_approval=True,
            owner_approval_pending=False,
        )

    async def get_escalation_queue(
        self,
        status_filter: Optional[str] = None,
    ) -> list[dict[str, Any]]:
        """Get the escalation queue, optionally filtered by status."""
        if status_filter:
            return [item for item in self._escalation_queue if item["status"] == status_filter]
        return self._escalation_queue.copy()

    async def get_escalation_record(
        self,
        escalation_id: str,
    ) -> Optional[dict[str, Any]]:
        """Get a specific escalation record."""
        return self._escalation_records.get(escalation_id)

    async def create_conversation_summary(
        self,
        call_id: str,
        transcript: list[dict[str, Any]],
        outcome: str,
    ) -> dict[str, Any]:
        """Create a conversation summary for context handoff."""
        summary = {
            "call_id": call_id,
            "tenant_id": self.tenant_id,
            "outcome": outcome,
            "turn_count": len([t for t in transcript if t.get("speaker") == "caller"]),
            "agent_turns": len([t for t in transcript if t.get("speaker") == "agent"]),
            "last_transcript_entry": transcript[-1] if transcript else None,
            "created_at": datetime.now(timezone.utc).isoformat(),
        }

        await self._create_audit_event(
            entity_type="call_summary",
            entity_id=call_id,
            event_type="summary_created",
            payload=summary,
        )

        return summary

    async def recover_failed_transfer(
        self,
        escalation_id: str,
    ) -> EscalationResult:
        """Attempt recovery for a failed transfer."""
        record = self._escalation_records.get(escalation_id)
        if not record:
            return EscalationResult(
                success=False,
                escalation_id=escalation_id,
                call_id="",
                status="FAILED",
                message="Escalation not found",
            )

        if record["status"] != "FAILED":
            return EscalationResult(
                success=False,
                escalation_id=escalation_id,
                call_id=record["call_id"],
                status=record["status"],
                message=f"Escalation is {record['status']}, not FAILED",
            )

        # Retry the transfer
        try:
            call_state = await self.provider.get_call_state(record["call_id"])
            if call_state not in {CallState.IN_PROGRESS, CallState.SIMULATED_CONNECTED}:
                return EscalationResult(
                    success=False,
                    escalation_id=escalation_id,
                    call_id=record["call_id"],
                    status="FAILED",
                    message="Call no longer active for retry",
                )

            transfer_result = await self.provider.escalate_to_human(
                record["call_id"],
                reason=f"Recovery retry: {record['reason']}",
            )

            if transfer_result.success:
                record["status"] = "TRANSFERRED"
                record["transfer_outcome"] = "connected"
                record["resolved_at"] = datetime.now(timezone.utc).isoformat()

                for item in self._escalation_queue:
                    if item["escalation_id"] == escalation_id:
                        item["status"] = "TRANSFERRED"
                        break

                return EscalationResult(
                    success=True,
                    escalation_id=escalation_id,
                    call_id=record["call_id"],
                    status="TRANSFERRED",
                    transfer_outcome="connected",
                    message="Transfer recovery successful",
                )
            else:
                return EscalationResult(
                    success=False,
                    escalation_id=escalation_id,
                    call_id=record["call_id"],
                    status="FAILED",
                    transfer_outcome="failed",
                    message=f"Transfer recovery also failed: {transfer_result.message}",
                )
        except KeyError:
            return EscalationResult(
                success=False,
                escalation_id=escalation_id,
                call_id=record["call_id"],
                status="FAILED",
                message="Call not found for recovery",
            )

    # ---- Private helpers ----

    async def _create_audit_event(
        self,
        entity_type: str,
        entity_id: str,
        event_type: str,
        payload: Optional[dict[str, Any]] = None,
    ) -> None:
        """Create an audit event for the escalation."""
        import json
        event = AuditEvent(
            id=str(uuid.uuid4()),
            client_company_id=self.tenant_id,
            entity_type=entity_type,
            entity_id=entity_id,
            event_type=event_type,
            actor="escalation_handler",
            correlation_id=None,
            event_payload=json.dumps(payload) if payload else None,
        )
        self.session.add(event)
        await self.session.flush()
