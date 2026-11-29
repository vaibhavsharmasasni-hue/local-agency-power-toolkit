"""
Mock Telephony Provider — T-01

Deterministic simulation-only telephony provider for testing and development.
No live provider configuration or activation.
"""

import asyncio
from datetime import datetime
from typing import Any
import uuid

from .provider import (
    AudioStreamConfig,
    CallEvent,
    CallRequest,
    CallResult,
    CallState,
    TelephonyProvider,
    validate_transition,
)


class MockTelephonyProvider(TelephonyProvider):
    """
    Deterministic mock telephony provider.
    All operations are simulated with controlled timing and outcomes.
    """

    def __init__(self, deterministic: bool = True, default_latency_ms: int = 10):
        self._calls: dict[str, dict] = {}
        self._events: dict[str, list[CallEvent]] = {}
        self._deterministic = deterministic
        self._default_latency_ms = default_latency_ms
        self._health_status = "healthy"
        self._timeout_tasks: dict[str, asyncio.Task] = {}

    @property
    def provider_name(self) -> str:
        return "mock"

    @property
    def supports_inbound(self) -> bool:
        return True

    @property
    def supports_outbound(self) -> bool:
        return True

    async def _simulate_latency(self) -> None:
        """Simulate network latency."""
        if self._deterministic:
            await asyncio.sleep(self._default_latency_ms / 1000.0)
        else:
            await asyncio.sleep(0.001)

    def _record_event(
        self,
        call_id: str,
        from_state: CallState,
        to_state: CallState,
        reason: str = "",
        metadata: dict[str, Any] | None = None,
    ) -> CallEvent:
        """Record a state transition event."""
        event = CallEvent(
            call_id=call_id,
            timestamp=datetime.utcnow(),
            from_state=from_state,
            to_state=to_state,
            reason=reason,
            metadata=metadata or {},
        )
        if call_id not in self._events:
            self._events[call_id] = []
        self._events[call_id].append(event)
        return event

    def _transition_state(self, call_id: str, new_state: CallState, reason: str = "") -> CallState:
        """Perform validated state transition."""
        current = self._calls[call_id]["state"]
        validate_transition(current, new_state)
        self._record_event(call_id, current, new_state, reason)
        self._calls[call_id]["state"] = new_state
        return new_state

    async def initialize_call(self, request: CallRequest) -> CallResult:
        """Initialize a new call in QUEUED state."""
        await self._simulate_latency()

        call_id = request.call_id or str(uuid.uuid4())
        self._calls[call_id] = {
            "request": request,
            "state": CallState.QUEUED,
            "created_at": datetime.utcnow(),
            "audio_config": AudioStreamConfig(),
        }
        self._events[call_id] = []

        self._record_event(call_id, CallState.QUEUED, CallState.QUEUED, "initialized")

        return CallResult(
            call_id=call_id,
            success=True,
            state=CallState.QUEUED,
            message="Call initialized and queued",
            events=self._events[call_id].copy(),
            audio_config=self._calls[call_id]["audio_config"],
        )

    async def check_permissions(self, call_id: str) -> CallResult:
        """Transition to PERMISSION_CHECK state."""
        await self._simulate_latency()

        if call_id not in self._calls:
            return CallResult(
                call_id=call_id,
                success=False,
                state=CallState.FAILED,
                message="Call not found",
            )

        self._transition_state(call_id, CallState.PERMISSION_CHECK, "permission check started")

        return CallResult(
            call_id=call_id,
            success=True,
            state=CallState.PERMISSION_CHECK,
            message="Permission check initiated",
            events=self._events[call_id].copy(),
        )

    async def authorize_call(self, call_id: str) -> CallResult:
        """Transition to AUTHORIZED state after permission grant."""
        await self._simulate_latency()

        if call_id not in self._calls:
            return CallResult(
                call_id=call_id,
                success=False,
                state=CallState.FAILED,
                message="Call not found",
            )

        self._transition_state(call_id, CallState.AUTHORIZED, "permissions granted")

        return CallResult(
            call_id=call_id,
            success=True,
            state=CallState.AUTHORIZED,
            message="Call authorized",
            events=self._events[call_id].copy(),
        )

    async def start_ringing(self, call_id: str) -> CallResult:
        """Transition to SIMULATED_RINGING state."""
        await self._simulate_latency()

        if call_id not in self._calls:
            return CallResult(
                call_id=call_id,
                success=False,
                state=CallState.FAILED,
                message="Call not found",
            )

        self._transition_state(call_id, CallState.SIMULATED_RINGING, "ringing started")

        return CallResult(
            call_id=call_id,
            success=True,
            state=CallState.SIMULATED_RINGING,
            message="Simulated ringing started",
            events=self._events[call_id].copy(),
        )

    async def connect_call(self, call_id: str) -> CallResult:
        """Transition to SIMULATED_CONNECTED state."""
        await self._simulate_latency()

        if call_id not in self._calls:
            return CallResult(
                call_id=call_id,
                success=False,
                state=CallState.FAILED,
                message="Call not found",
            )

        self._transition_state(call_id, CallState.SIMULATED_CONNECTED, "call connected")

        return CallResult(
            call_id=call_id,
            success=True,
            state=CallState.SIMULATED_CONNECTED,
            message="Call connected",
            events=self._events[call_id].copy(),
        )

    async def start_conversation(self, call_id: str) -> CallResult:
        """Transition to IN_PROGRESS state, return audio stream config."""
        await self._simulate_latency()

        if call_id not in self._calls:
            return CallResult(
                call_id=call_id,
                success=False,
                state=CallState.FAILED,
                message="Call not found",
            )

        self._transition_state(call_id, CallState.IN_PROGRESS, "conversation started")

        audio_config = self._calls[call_id].get("audio_config", AudioStreamConfig())

        return CallResult(
            call_id=call_id,
            success=True,
            state=CallState.IN_PROGRESS,
            message="Conversation in progress",
            events=self._events[call_id].copy(),
            audio_config=audio_config,
        )

    async def end_call(self, call_id: str, reason: str = "completed") -> CallResult:
        """Transition to COMPLETED or FAILED state."""
        await self._simulate_latency()

        if call_id not in self._calls:
            return CallResult(
                call_id=call_id,
                success=False,
                state=CallState.FAILED,
                message="Call not found",
            )

        # Cancel any timeout task
        if call_id in self._timeout_tasks:
            self._timeout_tasks[call_id].cancel()
            del self._timeout_tasks[call_id]

        final_state = CallState.COMPLETED if reason == "completed" else CallState.FAILED
        self._transition_state(call_id, final_state, f"call ended: {reason}")

        return CallResult(
            call_id=call_id,
            success=(final_state == CallState.COMPLETED),
            state=final_state,
            message=f"Call {final_state.value.lower()}: {reason}",
            events=self._events[call_id].copy(),
        )

    async def cancel_call(self, call_id: str, reason: str = "cancelled") -> CallResult:
        """Transition to CANCELLED state."""
        await self._simulate_latency()

        if call_id not in self._calls:
            return CallResult(
                call_id=call_id,
                success=False,
                state=CallState.FAILED,
                message="Call not found",
            )

        # Cancel any timeout task
        if call_id in self._timeout_tasks:
            self._timeout_tasks[call_id].cancel()
            del self._timeout_tasks[call_id]

        current = self._calls[call_id]["state"]
        # Allow cancellation from any non-terminal state
        if current in {CallState.COMPLETED, CallState.FAILED, CallState.CANCELLED, CallState.BLOCKED}:
            return CallResult(
                call_id=call_id,
                success=False,
                state=current,
                message=f"Cannot cancel from terminal state {current.value}",
                events=self._events[call_id].copy(),
            )

        self._transition_state(call_id, CallState.CANCELLED, f"call cancelled: {reason}")

        return CallResult(
            call_id=call_id,
            success=True,
            state=CallState.CANCELLED,
            message=f"Call cancelled: {reason}",
            events=self._events[call_id].copy(),
        )

    async def escalate_to_human(self, call_id: str, reason: str = "escalated") -> CallResult:
        """Transition to ESCALATED state for human transfer."""
        await self._simulate_latency()

        if call_id not in self._calls:
            return CallResult(
                call_id=call_id,
                success=False,
                state=CallState.FAILED,
                message="Call not found",
            )

        current = self._calls[call_id]["state"]
        if current not in {CallState.IN_PROGRESS, CallState.SIMULATED_CONNECTED}:
            return CallResult(
                call_id=call_id,
                success=False,
                state=current,
                message=f"Cannot escalate from state {current.value}",
                events=self._events[call_id].copy(),
            )

        self._transition_state(call_id, CallState.ESCALATED, f"escalated to human: {reason}")

        return CallResult(
            call_id=call_id,
            success=True,
            state=CallState.ESCALATED,
            message=f"Call escalated: {reason}",
            events=self._events[call_id].copy(),
        )

    async def get_call_state(self, call_id: str) -> CallState:
        """Get current call state."""
        if call_id not in self._calls:
            raise KeyError(f"Call {call_id} not found")
        return self._calls[call_id]["state"]

    async def get_call_events(self, call_id: str) -> list[CallEvent]:
        """Get full event history for a call."""
        return self._events.get(call_id, []).copy()

    async def health_check(self) -> dict[str, Any]:
        """Provider health status."""
        return {
            "provider": self.provider_name,
            "status": self._health_status,
            "active_calls": len([c for c in self._calls.values() if c["state"] not in {
                CallState.COMPLETED, CallState.FAILED, CallState.CANCELLED, CallState.BLOCKED
            }]),
            "total_calls": len(self._calls),
            "timestamp": datetime.utcnow().isoformat(),
        }

    async def set_timeout(self, call_id: str, timeout_seconds: int) -> CallResult:
        """Set call timeout handling."""
        await self._simulate_latency()

        if call_id not in self._calls:
            return CallResult(
                call_id=call_id,
                success=False,
                state=CallState.FAILED,
                message="Call not found",
            )

        # Cancel existing timeout
        if call_id in self._timeout_tasks:
            self._timeout_tasks[call_id].cancel()

        async def timeout_handler():
            await asyncio.sleep(timeout_seconds)
            if call_id in self._calls:
                current = self._calls[call_id]["state"]
                if current not in {CallState.COMPLETED, CallState.FAILED, CallState.CANCELLED, CallState.BLOCKED}:
                    await self.end_call(call_id, "timeout")

        self._timeout_tasks[call_id] = asyncio.create_task(timeout_handler())

        return CallResult(
            call_id=call_id,
            success=True,
            state=self._calls[call_id]["state"],
            message=f"Timeout set to {timeout_seconds} seconds",
            events=self._events[call_id].copy(),
        )

    def set_health_status(self, status: str) -> None:
        """Set provider health status (for testing)."""
        self._health_status = status

    def get_call_details(self, call_id: str) -> dict | None:
        """Get full call details (for testing)."""
        return self._calls.get(call_id)

    def reset(self) -> None:
        """Reset provider state (for testing)."""
        for task in self._timeout_tasks.values():
            task.cancel()
        self._calls.clear()
        self._events.clear()
        self._timeout_tasks.clear()
        self._health_status = "healthy"