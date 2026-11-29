"""
Tests for T-01: Telephony Provider Architecture
"""

import pytest
import pytest_asyncio
import asyncio

from app.services.telephony import (
    MockTelephonyProvider,
    TelephonyProviderFactory,
    get_default_provider,
    CallState,
    CallRequest,
    CallStateError,
    VALID_TRANSITIONS,
    validate_transition,
)


class TestMockTelephonyProvider:
    """Tests for the deterministic MockTelephonyProvider."""

    @pytest.fixture
    def provider(self):
        return MockTelephonyProvider(deterministic=True, default_latency_ms=1)

    @pytest.fixture
    def call_request(self):
        return CallRequest(
            campaign_id="camp-001",
            contact_id="contact-001",
            direction="outbound",
            phone_number="+15551234567",
            language="en",
            priority=1,
        )

    @pytest.mark.asyncio
    async def test_initialize_call(self, provider, call_request):
        result = await provider.initialize_call(call_request)

        assert result.success is True
        assert result.state == CallState.QUEUED
        assert result.call_id is not None
        assert len(result.events) == 1
        assert result.events[0].from_state == CallState.QUEUED
        assert result.events[0].to_state == CallState.QUEUED

    @pytest.mark.asyncio
    async def test_full_call_lifecycle(self, provider, call_request):
        # Initialize
        init_result = await provider.initialize_call(call_request)
        call_id = init_result.call_id
        assert init_result.state == CallState.QUEUED

        # Permission check
        perm_result = await provider.check_permissions(call_id)
        assert perm_result.state == CallState.PERMISSION_CHECK

        # Authorize
        auth_result = await provider.authorize_call(call_id)
        assert auth_result.state == CallState.AUTHORIZED

        # Ringing
        ring_result = await provider.start_ringing(call_id)
        assert ring_result.state == CallState.SIMULATED_RINGING

        # Connect
        conn_result = await provider.connect_call(call_id)
        assert conn_result.state == CallState.SIMULATED_CONNECTED

        # Conversation
        conv_result = await provider.start_conversation(call_id)
        assert conv_result.state == CallState.IN_PROGRESS
        assert conv_result.audio_config is not None

        # Complete
        end_result = await provider.end_call(call_id, "completed")
        assert end_result.state == CallState.COMPLETED
        assert end_result.success is True

    @pytest.mark.asyncio
    async def test_call_cancellation(self, provider, call_request):
        init_result = await provider.initialize_call(call_request)
        call_id = init_result.call_id

        await provider.check_permissions(call_id)
        await provider.authorize_call(call_id)

        cancel_result = await provider.cancel_call(call_id, "user cancelled")
        assert cancel_result.state == CallState.CANCELLED
        assert cancel_result.success is True

    @pytest.mark.asyncio
    async def test_escalation_to_human(self, provider, call_request):
        init_result = await provider.initialize_call(call_request)
        call_id = init_result.call_id

        await provider.check_permissions(call_id)
        await provider.authorize_call(call_id)
        await provider.start_ringing(call_id)
        await provider.connect_call(call_id)
        await provider.start_conversation(call_id)

        esc_result = await provider.escalate_to_human(call_id, "customer requested human")
        assert esc_result.state == CallState.ESCALATED
        assert esc_result.success is True

        # Can complete after escalation
        end_result = await provider.end_call(call_id, "completed")
        assert end_result.state == CallState.COMPLETED

    @pytest.mark.asyncio
    async def test_invalid_transition_rejected(self, provider, call_request):
        init_result = await provider.initialize_call(call_request)
        call_id = init_result.call_id

        # Try to go directly from QUEUED to IN_PROGRESS (invalid)
        with pytest.raises(CallStateError):
            await provider.start_conversation(call_id)

    @pytest.mark.asyncio
    async def test_cannot_cancel_completed_call(self, provider, call_request):
        init_result = await provider.initialize_call(call_request)
        call_id = init_result.call_id

        await provider.check_permissions(call_id)
        await provider.authorize_call(call_id)
        await provider.start_ringing(call_id)
        await provider.connect_call(call_id)
        await provider.start_conversation(call_id)
        await provider.end_call(call_id, "completed")

        # Try to cancel already completed call
        cancel_result = await provider.cancel_call(call_id, "too late")
        assert cancel_result.success is False
        assert cancel_result.state == CallState.COMPLETED

    @pytest.mark.asyncio
    async def test_get_call_state(self, provider, call_request):
        init_result = await provider.initialize_call(call_request)
        call_id = init_result.call_id

        state = await provider.get_call_state(call_id)
        assert state == CallState.QUEUED

        await provider.check_permissions(call_id)
        state = await provider.get_call_state(call_id)
        assert state == CallState.PERMISSION_CHECK

    @pytest.mark.asyncio
    async def test_get_call_events(self, provider, call_request):
        init_result = await provider.initialize_call(call_request)
        call_id = init_result.call_id

        await provider.check_permissions(call_id)
        await provider.authorize_call(call_id)

        events = await provider.get_call_events(call_id)
        assert len(events) == 3  # init, permission_check, authorize
        assert events[0].from_state == CallState.QUEUED
        assert events[0].to_state == CallState.QUEUED
        assert events[1].to_state == CallState.PERMISSION_CHECK
        assert events[2].to_state == CallState.AUTHORIZED

    @pytest.mark.asyncio
    async def test_health_check(self, provider):
        health = await provider.health_check()

        assert health["provider"] == "mock"
        assert health["status"] == "healthy"
        assert "active_calls" in health
        assert "total_calls" in health

    @pytest.mark.asyncio
    async def test_timeout_handling(self, provider, call_request):
        init_result = await provider.initialize_call(call_request)
        call_id = init_result.call_id

        await provider.check_permissions(call_id)
        await provider.authorize_call(call_id)

        # Set short timeout
        timeout_result = await provider.set_timeout(call_id, 0)  # 0 seconds
        assert timeout_result.success is True

        # Wait for timeout to fire (account for _simulate_latency in end_call)
        await asyncio.sleep(0.05)

        state = await provider.get_call_state(call_id)
        assert state == CallState.FAILED  # timeout -> FAILED


class TestValidTransitions:
    """Tests for the state transition validation."""

    def test_all_states_have_transitions_defined(self):
        """Every CallState should have an entry in VALID_TRANSITIONS."""
        for state in CallState:
            assert state in VALID_TRANSITIONS

    def test_terminal_states_have_no_outgoing(self):
        """Terminal states should have no allowed transitions."""
        terminal_states = {
            CallState.COMPLETED,
            CallState.FAILED,
            CallState.CANCELLED,
            CallState.BLOCKED,
        }
        for state in terminal_states:
            assert VALID_TRANSITIONS[state] == set()

    def test_escalated_can_complete(self):
        """ESCALATED should be able to transition to COMPLETED or CANCELLED."""
        assert CallState.COMPLETED in VALID_TRANSITIONS[CallState.ESCALATED]
        assert CallState.CANCELLED in VALID_TRANSITIONS[CallState.ESCALATED]

    def test_validate_transition_raises_on_invalid(self):
        """validate_transition should raise CallStateError for invalid transitions."""
        with pytest.raises(CallStateError) as exc_info:
            validate_transition(CallState.QUEUED, CallState.IN_PROGRESS)
        assert exc_info.value.current == CallState.QUEUED
        assert exc_info.value.attempted == CallState.IN_PROGRESS


class TestTelephonyProviderFactory:
    """Tests for the provider factory."""

    def test_create_mock_provider(self):
        provider = TelephonyProviderFactory.create_provider("mock")
        assert isinstance(provider, MockTelephonyProvider)
        assert provider.provider_name == "mock"

    def test_get_default_provider(self):
        provider = get_default_provider()
        assert isinstance(provider, MockTelephonyProvider)

    def test_unknown_provider_raises(self):
        with pytest.raises(ValueError):
            TelephonyProviderFactory.create_provider("unknown")

    def test_available_providers(self):
        providers = TelephonyProviderFactory.get_available_providers()
        assert "mock" in providers


class TestCallRequest:
    """Tests for CallRequest dataclass."""

    def test_default_call_id_generated(self):
        req = CallRequest()
        assert req.call_id is not None
        assert len(req.call_id) > 0

    def test_custom_call_id_preserved(self):
        req = CallRequest(call_id="custom-id-123")
        assert req.call_id == "custom-id-123"


if __name__ == "__main__":
    pytest.main([__file__, "-v"])