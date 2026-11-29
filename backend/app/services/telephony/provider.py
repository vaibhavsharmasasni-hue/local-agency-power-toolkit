"""
Telephony Provider Architecture — T-01

Provider-independent interface for simulated telephony operations.
All implementations MUST be simulation-only. No live provider activation.
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Any, Optional
import uuid


class CallState(str, Enum):
    """Validated call lifecycle states. Invalid transitions raise CallStateError."""
    QUEUED = "QUEUED"
    PERMISSION_CHECK = "PERMISSION_CHECK"
    AUTHORIZED = "AUTHORIZED"
    SIMULATED_RINGING = "SIMULATED_RINGING"
    SIMULATED_CONNECTED = "SIMULATED_CONNECTED"
    IN_PROGRESS = "IN_PROGRESS"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"
    CANCELLED = "CANCELLED"
    BLOCKED = "BLOCKED"
    ESCALATED = "ESCALATED"


# Valid state transitions (from -> allowed next states)
VALID_TRANSITIONS: dict[CallState, set[CallState]] = {
    CallState.QUEUED: {CallState.PERMISSION_CHECK, CallState.CANCELLED, CallState.BLOCKED},
    CallState.PERMISSION_CHECK: {CallState.AUTHORIZED, CallState.BLOCKED, CallState.CANCELLED},
    CallState.AUTHORIZED: {CallState.SIMULATED_RINGING, CallState.CANCELLED, CallState.BLOCKED, CallState.FAILED},
    CallState.SIMULATED_RINGING: {CallState.SIMULATED_CONNECTED, CallState.FAILED, CallState.CANCELLED},
    CallState.SIMULATED_CONNECTED: {CallState.IN_PROGRESS, CallState.CANCELLED, CallState.FAILED},
    CallState.IN_PROGRESS: {CallState.COMPLETED, CallState.FAILED, CallState.CANCELLED, CallState.ESCALATED},
    CallState.COMPLETED: set(),  # Terminal
    CallState.FAILED: set(),  # Terminal
    CallState.CANCELLED: set(),  # Terminal
    CallState.BLOCKED: set(),  # Terminal
    CallState.ESCALATED: {CallState.COMPLETED, CallState.CANCELLED, CallState.FAILED},  # Can complete/fail after human transfer
}


class CallStateError(Exception):
    """Raised when an invalid state transition is attempted."""
    def __init__(self, current: CallState, attempted: CallState):
        self.current = current
        self.attempted = attempted
        super().__init__(f"Invalid call state transition: {current.value} -> {attempted.value}")


@dataclass
class CallEvent:
    """Immutable call lifecycle event for audit trail."""
    call_id: str
    timestamp: datetime
    from_state: CallState
    to_state: CallState
    reason: str = ""
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass
class AudioStreamConfig:
    """Configuration for simulated audio streams."""
    sample_rate: int = 22050
    channels: int = 1
    format: str = "pcm16"
    chunk_size_ms: int = 20


@dataclass
class CallRequest:
    """Request to initiate a simulated call."""
    call_id: str = field(default_factory=lambda: str(uuid.uuid4()))
    campaign_id: str = ""
    contact_id: str = ""
    direction: str = "outbound"  # "inbound" | "outbound"
    phone_number: str = ""
    language: str = "en"
    priority: int = 0
    scheduled_at: Optional[datetime] = None
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass
class CallResult:
    """Result of a call operation."""
    call_id: str
    success: bool
    state: CallState
    message: str = ""
    events: list[CallEvent] = field(default_factory=list)
    audio_config: Optional[AudioStreamConfig] = None


class TelephonyProvider(ABC):
    """
    Abstract base class for telephony providers.
    All implementations must be simulation-only.
    """

    @property
    @abstractmethod
    def provider_name(self) -> str:
        """Unique provider identifier."""
        pass

    @property
    @abstractmethod
    def supports_inbound(self) -> bool:
        """Whether provider supports inbound calls."""
        pass

    @property
    @abstractmethod
    def supports_outbound(self) -> bool:
        """Whether provider supports outbound calls."""
        pass

    @abstractmethod
    async def initialize_call(self, request: CallRequest) -> CallResult:
        """Initialize a new call (enters QUEUED state)."""
        pass

    @abstractmethod
    async def check_permissions(self, call_id: str) -> CallResult:
        """Transition to PERMISSION_CHECK state."""
        pass

    @abstractmethod
    async def authorize_call(self, call_id: str) -> CallResult:
        """Transition to AUTHORIZED state after permission grant."""
        pass

    @abstractmethod
    async def start_ringing(self, call_id: str) -> CallResult:
        """Transition to SIMULATED_RINGING state."""
        pass

    @abstractmethod
    async def connect_call(self, call_id: str) -> CallResult:
        """Transition to SIMULATED_CONNECTED state."""
        pass

    @abstractmethod
    async def start_conversation(self, call_id: str) -> CallResult:
        """Transition to IN_PROGRESS state, return audio stream config."""
        pass

    @abstractmethod
    async def end_call(self, call_id: str, reason: str = "completed") -> CallResult:
        """Transition to COMPLETED or FAILED state."""
        pass

    @abstractmethod
    async def cancel_call(self, call_id: str, reason: str = "cancelled") -> CallResult:
        """Transition to CANCELLED state."""
        pass

    @abstractmethod
    async def escalate_to_human(self, call_id: str, reason: str = "escalated") -> CallResult:
        """Transition to ESCALATED state for human transfer."""
        pass

    @abstractmethod
    async def get_call_state(self, call_id: str) -> CallState:
        """Get current call state."""
        pass

    @abstractmethod
    async def get_call_events(self, call_id: str) -> list[CallEvent]:
        """Get full event history for a call."""
        pass

    @abstractmethod
    async def health_check(self) -> dict[str, Any]:
        """Provider health status."""
        pass

    @abstractmethod
    async def set_timeout(self, call_id: str, timeout_seconds: int) -> CallResult:
        """Set call timeout handling."""
        pass


def validate_transition(current: CallState, next_state: CallState) -> None:
    """Validate that a state transition is allowed."""
    allowed = VALID_TRANSITIONS.get(current, set())
    if next_state not in allowed:
        raise CallStateError(current, next_state)