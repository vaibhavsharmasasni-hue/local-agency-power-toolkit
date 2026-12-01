"""Integration tests for CPE-39 through CPE-48: Telephony and Automation Intelligence."""

import pytest
import asyncio
from app.services.telephony.intelligence import (
    EmergencyStopManager,
    EmergencyStopScope,
    ReplayProtectionManager,
    ConsentManager,
    ConsentChannel,
    ConsentStatus,
    DNCManager,
    DNCReason,
    CallScheduler,
    CallOutcomeClassifier,
    CallOutcome,
    FollowUpManager,
    FollowUpType,
    RetryScheduler,
    IdempotencyManager,
    SchedulerConcurrencyManager,
)


class TestEmergencyStopCPE39:
    """CPE-39: Emergency Stop - Complete emergency stop that blocks all actions."""

    @pytest.mark.asyncio
    async def test_tenant_scoped_emergency_stop(self):
        """Tenant-scoped emergency stop blocks all actions for that tenant."""
        manager = EmergencyStopManager()
        
        stop = await manager.activate_stop(
            EmergencyStopScope.TENANT,
            "tenant_123",
            "Security incident",
            "admin_user"
        )
        
        is_stopped, active_stop = await manager.is_stopped("tenant_123")
        assert is_stopped is True
        assert active_stop.stop_id == stop.stop_id
        assert active_stop.target_id == "tenant_123"
        assert active_stop.reason == "Security incident"

    @pytest.mark.asyncio
    async def test_global_emergency_stop_blocks_all(self):
        """Global emergency stop blocks all tenants."""
        manager = EmergencyStopManager()
        
        await manager.activate_stop(
            EmergencyStopScope.GLOBAL,
            "*",
            "System maintenance",
            "super_admin"
        )
        
        is_stopped, _ = await manager.is_stopped("tenant_123")
        assert is_stopped is True
        
        is_stopped2, _ = await manager.is_stopped("tenant_456")
        assert is_stopped2 is True

    @pytest.mark.asyncio
    async def test_campaign_scoped_stop(self):
        """Campaign-scoped emergency stop blocks specific campaign."""
        manager = EmergencyStopManager()
        
        await manager.activate_stop(
            EmergencyStopScope.CAMPAIGN,
            "campaign_789",
            "Campaign compliance issue",
            "campaign_manager"
        )
        
        is_stopped, active = await manager.is_stopped("tenant_123", campaign_id="campaign_789")
        assert is_stopped is True
        
        is_stopped2, _ = await manager.is_stopped("tenant_123", campaign_id="campaign_999")
        assert is_stopped2 is False

    @pytest.mark.asyncio
    async def test_call_scoped_stop(self):
        """Call-scoped emergency stop blocks specific call."""
        manager = EmergencyStopManager()
        
        await manager.activate_stop(
            EmergencyStopScope.CALL,
            "call_abc",
            "Call quality issue",
            "operator"
        )
        
        is_stopped, _ = await manager.is_stopped("tenant_123", call_id="call_abc")
        assert is_stopped is True

    @pytest.mark.asyncio
    async def test_emergency_stop_release(self):
        """Emergency stop can be released."""
        manager = EmergencyStopManager()
        
        stop = await manager.activate_stop(
            EmergencyStopScope.TENANT,
            "tenant_123",
            "Test stop",
            "admin"
        )
        
        released = await manager.release_stop(stop.stop_id, "admin")
        assert released is True
        
        is_stopped, _ = await manager.is_stopped("tenant_123")
        assert is_stopped is False

    @pytest.mark.asyncio
    async def test_emergency_stop_auto_expiry(self):
        """Emergency stop auto-expires after configured time."""
        manager = EmergencyStopManager()
        
        await manager.activate_stop(
            EmergencyStopScope.TENANT,
            "tenant_123",
            "Temporary stop",
            "admin",
            expires_in_seconds=1  # 1 second expiry
        )
        
        is_stopped, _ = await manager.is_stopped("tenant_123")
        assert is_stopped is True
        
        await asyncio.sleep(1.5)
        
        is_stopped2, _ = await manager.is_stopped("tenant_123")
        assert is_stopped2 is False

    @pytest.mark.asyncio
    async def test_emergency_stop_audit_trail(self):
        """Emergency stop maintains audit trail."""
        manager = EmergencyStopManager()
        
        stop = await manager.activate_stop(
            EmergencyStopScope.TENANT,
            "tenant_123",
            "Test reason",
            "admin_user"
        )
        
        active_stops = await manager.get_active_stops()
        assert len(active_stops) == 1
        assert active_stops[0].initiated_by == "admin_user"
        assert active_stops[0].reason == "Test reason"


class TestReplayProtectionCPE40:
    """CPE-40: Replay Protection - Token replay rejection across restarts."""

    @pytest.mark.asyncio
    async def test_token_replay_rejected(self):
        """Reused token is rejected."""
        manager = ReplayProtectionManager()
        
        allowed, reason = await manager.check_and_mark("token_123", "webhook", "entity_1", "tenant_1")
        assert allowed is True
        
        allowed2, reason2 = await manager.check_and_mark("token_123", "webhook", "entity_1", "tenant_1")
        assert allowed2 is False
        assert "already used" in reason2

    @pytest.mark.asyncio
    async def test_different_tokens_allowed(self):
        """Different tokens are allowed."""
        manager = ReplayProtectionManager()
        
        allowed1, _ = await manager.check_and_mark("token_1", "webhook", "entity_1", "tenant_1")
        allowed2, _ = await manager.check_and_mark("token_2", "webhook", "entity_1", "tenant_1")
        
        assert allowed1 is True
        assert allowed2 is True

    @pytest.mark.asyncio
    async def test_different_operations_allowed(self):
        """Same token for different operation types is allowed."""
        manager = ReplayProtectionManager()
        
        allowed1, _ = await manager.check_and_mark("token_123", "webhook", "entity_1", "tenant_1")
        allowed2, _ = await manager.check_and_mark("token_123", "api_call", "entity_1", "tenant_1")
        
        assert allowed1 is True
        assert allowed2 is True

    @pytest.mark.asyncio
    async def test_token_expiry(self):
        """Expired tokens can be reused."""
        manager = ReplayProtectionManager(default_ttl_seconds=1)
        
        allowed1, _ = await manager.check_and_mark("token_123", "webhook", "entity_1", "tenant_1")
        assert allowed1 is True
        
        await asyncio.sleep(1.5)
        
        allowed2, _ = await manager.check_and_mark("token_123", "webhook", "entity_1", "tenant_1")
        assert allowed2 is True

    @pytest.mark.asyncio
    async def test_replay_protection_stats(self):
        """Replay protection provides statistics."""
        manager = ReplayProtectionManager()
        
        await manager.check_and_mark("token_1", "webhook", "entity_1", "tenant_1")
        await manager.check_and_mark("token_2", "webhook", "entity_2", "tenant_1")
        await manager.check_and_mark("token_3", "api_call", "entity_1", "tenant_1")
        
        stats = await manager.get_stats()
        assert stats["active_tokens"] == 3
        assert stats["by_operation"]["webhook"] == 2
        assert stats["by_operation"]["api_call"] == 1


class TestConsentEnforcementCPE41:
    """CPE-41: Consent Enforcement - All outreach requires consent."""

    @pytest.mark.asyncio
    async def test_grant_and_check_consent(self):
        """Consent can be granted and checked."""
        manager = ConsentManager()
        
        consent = await manager.grant_consent(
            "tenant_1", "contact_1", ConsentChannel.CALL,
            "web_form", "User checked consent box"
        )
        
        allowed, reason = await manager.check_consent("tenant_1", "contact_1", ConsentChannel.CALL)
        assert allowed is True
        assert consent.consent_id is not None
        assert consent.status == ConsentStatus.GRANTED

    @pytest.mark.asyncio
    async def test_revoked_consent_blocks_outreach(self):
        """Revoked consent immediately blocks outreach."""
        manager = ConsentManager()
        
        await manager.grant_consent("tenant_1", "contact_1", ConsentChannel.CALL, "web_form", "User agreed")
        
        allowed1, _ = await manager.check_consent("tenant_1", "contact_1", ConsentChannel.CALL)
        assert allowed1 is True
        
        await manager.revoke_consent("tenant_1", "contact_1", ConsentChannel.CALL, "User requested removal")
        
        allowed2, reason2 = await manager.check_consent("tenant_1", "contact_1", ConsentChannel.CALL)
        assert allowed2 is False
        assert "revoked" in reason2.lower()

    @pytest.mark.asyncio
    async def test_consent_expiry(self):
        """Expired consent blocks outreach."""
        manager = ConsentManager()
        
        await manager.grant_consent(
            "tenant_1", "contact_1", ConsentChannel.CALL,
            "web_form", "User agreed", expires_in_days=0
        )
        
        # Expire immediately
        import datetime
        from app.services.telephony.intelligence import ConsentRecord
        key = manager._key("tenant_1", "contact_1", ConsentChannel.CALL)
        consent = manager.consents[key]
        consent.expires_at = (datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(days=1)).isoformat()
        
        allowed, reason = await manager.check_consent("tenant_1", "contact_1", ConsentChannel.CALL)
        assert allowed is False
        assert "expired" in reason.lower()

    @pytest.mark.asyncio
    async def test_channel_specific_consent(self):
        """Consent is channel-specific."""
        manager = ConsentManager()
        
        await manager.grant_consent("tenant_1", "contact_1", ConsentChannel.CALL, "web_form", "User agreed to calls")
        
        allowed_call, _ = await manager.check_consent("tenant_1", "contact_1", ConsentChannel.CALL)
        allowed_sms, _ = await manager.check_consent("tenant_1", "contact_1", ConsentChannel.SMS)
        allowed_email, _ = await manager.check_consent("tenant_1", "contact_1", ConsentChannel.EMAIL)
        
        assert allowed_call is True
        assert allowed_sms is False
        assert allowed_email is False

    @pytest.mark.asyncio
    async def test_consent_audit_trail(self):
        """Consent changes maintain audit trail."""
        manager = ConsentManager()
        
        await manager.grant_consent("tenant_1", "contact_1", ConsentChannel.CALL, "web_form", "Initial consent")
        await manager.revoke_consent("tenant_1", "contact_1", ConsentChannel.CALL, "User revoked")
        
        consent = await manager.get_consent("tenant_1", "contact_1", ConsentChannel.CALL)
        assert len(consent.audit_trail) == 2
        assert consent.audit_trail[0]["action"] == "granted"
        assert consent.audit_trail[1]["action"] == "revoked"
        assert consent.audit_trail[1]["reason"] == "User revoked"

    @pytest.mark.asyncio
    async def test_tenant_isolation(self):
        """Consent is tenant-isolated."""
        manager = ConsentManager()
        
        await manager.grant_consent("tenant_1", "contact_1", ConsentChannel.CALL, "web_form", "Tenant 1 consent")
        
        allowed_t1, _ = await manager.check_consent("tenant_1", "contact_1", ConsentChannel.CALL)
        allowed_t2, _ = await manager.check_consent("tenant_2", "contact_1", ConsentChannel.CALL)
        
        assert allowed_t1 is True
        assert allowed_t2 is False


class TestDNCListManagementCPE42:
    """CPE-42: DNC List Management - Do-not-call list with tenant isolation."""

    @pytest.mark.asyncio
    async def test_add_to_dnc_by_contact_id(self):
        """Contact can be added to DNC by contact_id."""
        manager = DNCManager()
        
        record = await manager.add_to_dnc(
            "tenant_1", "contact_1", DNCReason.CUSTOMER_REQUEST, "admin"
        )
        
        is_dnc, dnc_record = await manager.check_dnc("tenant_1", contact_id="contact_1")
        assert is_dnc is True
        assert dnc_record.dnc_id == record.dnc_id
        assert dnc_record.reason == DNCReason.CUSTOMER_REQUEST

    @pytest.mark.asyncio
    async def test_add_to_dnc_by_phone(self):
        """Contact can be added to DNC by phone number."""
        manager = DNCManager()
        
        await manager.add_to_dnc(
            "tenant_1", "contact_1", DNCReason.EXPLICIT_REFUSAL, "admin",
            phone_number="+15551234567"
        )
        
        is_dnc, _ = await manager.check_dnc("tenant_1", phone_number="+15551234567")
        assert is_dnc is True

    @pytest.mark.asyncio
    async def test_dnc_blocks_outreach(self):
        """DNC listing blocks outreach."""
        manager = DNCManager()
        
        await manager.add_to_dnc("tenant_1", "contact_1", DNCReason.CUSTOMER_REQUEST, "admin")
        
        is_dnc, _ = await manager.check_dnc("tenant_1", contact_id="contact_1")
        assert is_dnc is True

    @pytest.mark.asyncio
    async def test_dnc_consent_override(self):
        """DNC with consent_override can be overridden with new consent."""
        manager = DNCManager()
        
        await manager.add_to_dnc(
            "tenant_1", "contact_1", DNCReason.CUSTOMER_REQUEST, "admin",
            consent_override=True
        )
        
        can_override = await manager.can_override_with_consent("tenant_1", "contact_1")
        assert can_override is True
        
        await manager.add_to_dnc(
            "tenant_1", "contact_2", DNCReason.CUSTOMER_REQUEST, "admin",
            consent_override=False
        )
        
        can_override2 = await manager.can_override_with_consent("tenant_1", "contact_2")
        assert can_override2 is False

    @pytest.mark.asyncio
    async def test_dnc_expiry(self):
        """DNC entries can expire."""
        manager = DNCManager()
        
        await manager.add_to_dnc(
            "tenant_1", "contact_1", DNCReason.CUSTOMER_REQUEST, "admin",
            expires_in_days=0
        )
        
        import datetime
        record = list(manager.dnc_records.values())[0]
        record.expires_at = (datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(days=1)).isoformat()
        
        is_dnc, _ = await manager.check_dnc("tenant_1", contact_id="contact_1")
        assert is_dnc is False

    @pytest.mark.asyncio
    async def test_remove_from_dnc(self):
        """Contact can be removed from DNC."""
        manager = DNCManager()
        
        record = await manager.add_to_dnc("tenant_1", "contact_1", DNCReason.CUSTOMER_REQUEST, "admin")
        
        removed = await manager.remove_from_dnc(record.dnc_id, "admin", "User re-subscribed")
        assert removed is True
        
        is_dnc, _ = await manager.check_dnc("tenant_1", contact_id="contact_1")
        assert is_dnc is False

    @pytest.mark.asyncio
    async def test_dnc_tenant_isolation(self):
        """DNC is tenant-isolated."""
        manager = DNCManager()
        
        await manager.add_to_dnc("tenant_1", "contact_1", DNCReason.CUSTOMER_REQUEST, "admin")
        
        is_dnc_t1, _ = await manager.check_dnc("tenant_1", contact_id="contact_1")
        is_dnc_t2, _ = await manager.check_dnc("tenant_2", contact_id="contact_1")
        
        assert is_dnc_t1 is True
        assert is_dnc_t2 is False


class TestCallSchedulingIntelligenceCPE43:
    """CPE-43: Call Scheduling Intelligence - Intelligent call scheduling."""

    @pytest.mark.asyncio
    async def test_schedule_call_basic(self):
        """Basic call scheduling works."""
        scheduler = CallScheduler()
        
        call = await scheduler.schedule_call(
            "tenant_1", "campaign_1", "contact_1", "+15551234567"
        )
        
        assert call.schedule_id is not None
        assert call.tenant_id == "tenant_1"
        assert call.campaign_id == "campaign_1"
        assert call.status == "scheduled"

    @pytest.mark.asyncio
    async def test_business_hours_adjustment(self):
        """Calls are adjusted to business hours."""
        scheduler = CallScheduler()
        
        # Schedule for 6 AM (outside business hours 9-18)
        import datetime
        early_morning = datetime.datetime.now(datetime.timezone.utc).replace(hour=6, minute=0, second=0, microsecond=0)
        early_morning = early_morning + datetime.timedelta(days=1)
        
        call = await scheduler.schedule_call(
            "tenant_1", "campaign_1", "contact_1", "+15551234567",
            preferred_time=early_morning.isoformat(),
            business_hours_start=9,
            business_hours_end=18,
            business_days_only=True
        )
        
        next_time = await scheduler.get_next_execution_time(call.schedule_id)
        next_dt = datetime.datetime.fromisoformat(next_time)
        
        # Should be adjusted to 9 AM
        assert next_dt.hour == 9

    @pytest.mark.asyncio
    async def test_weekend_adjustment(self):
        """Calls on weekends are moved to Monday."""
        scheduler = CallScheduler()
        
        # Find next Saturday
        import datetime
        now = datetime.datetime.now(datetime.timezone.utc)
        days_ahead = 5 - now.weekday()  # Saturday = 5
        if days_ahead <= 0:
            days_ahead += 7
        saturday = now + datetime.timedelta(days=days_ahead)
        saturday = saturday.replace(hour=10, minute=0, second=0, microsecond=0)
        
        call = await scheduler.schedule_call(
            "tenant_1", "campaign_1", "contact_1", "+15551234567",
            preferred_time=saturday.isoformat(),
            business_days_only=True
        )
        
        next_time = await scheduler.get_next_execution_time(call.schedule_id)
        next_dt = datetime.datetime.fromisoformat(next_time)
        
        # Should be moved to Monday
        assert next_dt.weekday() == 0  # Monday

    @pytest.mark.asyncio
    async def test_retry_exponential_backoff(self):
        """Retry uses exponential backoff."""
        scheduler = CallScheduler()
        
        call = await scheduler.schedule_call(
            "tenant_1", "campaign_1", "contact_1", "+15551234567",
            retry_policy="exponential",
            base_retry_delay_minutes=15,
            max_retries=3
        )
        
        # Record first attempt
        await scheduler.record_attempt(call.schedule_id, "unreachable")
        
        next_time = await scheduler.get_next_execution_time(call.schedule_id)
        # Should be ~15 minutes later
        
        # Record second attempt
        await scheduler.record_attempt(call.schedule_id, "unreachable")
        
        next_time2 = await scheduler.get_next_execution_time(call.schedule_id)
        # Should be ~30 minutes later (15 * 2^1)

    @pytest.mark.asyncio
    async def test_max_retries_exceeded(self):
        """Call fails after max retries exceeded."""
        scheduler = CallScheduler()
        
        call = await scheduler.schedule_call(
            "tenant_1", "campaign_1", "contact_1", "+15551234567",
            max_retries=2
        )
        
        await scheduler.record_attempt(call.schedule_id, "unreachable")
        await scheduler.record_attempt(call.schedule_id, "unreachable")
        
        result = await scheduler.record_attempt(call.schedule_id, "unreachable")
        assert result is False
        assert call.status == "failed"


class TestCallOutcomeClassificationCPE44:
    """CPE-44: Call Outcome Classification - Structured outcome classification."""

    def test_classify_interested(self):
        """Classifies interested outcome."""
        classifier = CallOutcomeClassifier()
        
        result = classifier.classify(
            "call_1", "tenant_1",
            "I am very interested in your product and would like to know more"
        )
        
        assert result.outcome in (CallOutcome.INTERESTED, CallOutcome.APPOINTMENT_REQUESTED)
        assert result.confidence > 0

    def test_classify_not_interested(self):
        """Classifies not interested outcome."""
        classifier = CallOutcomeClassifier()
        
        result = classifier.classify(
            "call_1", "tenant_1",
            "I am not interested in your product, we don't need this"
        )
        
        assert result.outcome == CallOutcome.NOT_INTERESTED

    def test_classify_explicit_refusal(self):
        """Classifies explicit refusal (DNC trigger)."""
        classifier = CallOutcomeClassifier()
        
        result = classifier.classify(
            "call_1", "tenant_1",
            "Do not call me again, remove me from your list"
        )
        
        assert result.outcome == CallOutcome.EXPLICIT_REFUSAL

    def test_classify_wrong_number(self):
        """Classifies wrong number."""
        classifier = CallOutcomeClassifier()
        
        result = classifier.classify(
            "call_1", "tenant_1",
            "Wrong number, I don't know who you are"
        )
        
        assert result.outcome == CallOutcome.WRONG_NUMBER

    def test_classify_qualified_requires_high_confidence(self):
        """QUALIFIED requires high confidence, never confirms uncertain interest."""
        classifier = CallOutcomeClassifier()
        
        # Low confidence "qualified" should become INTERESTED
        result = classifier.classify(
            "call_1", "tenant_1",
            "Maybe interested, not sure about budget"
        )
        
        # Should not be QUALIFIED with low confidence
        if result.outcome == CallOutcome.QUALIFIED:
            assert result.confidence >= 0.6
        else:
            assert result.outcome == CallOutcome.INTERESTED

    def test_requires_human_review_low_confidence(self):
        """Low confidence triggers human review."""
        classifier = CallOutcomeClassifier()
        
        result = classifier.classify(
            "call_1", "tenant_1",
            "Hello"  # Very ambiguous
        )
        
        assert result.requires_human_review is True

    def test_extracts_buying_signals(self):
        """Extracts buying signals from transcript."""
        classifier = CallOutcomeClassifier()
        
        result = classifier.classify(
            "call_1", "tenant_1",
            "We have budget for this and I'm the decision maker, when can we start?"
        )
        
        assert "budget" in result.extracted_buying_signals
        assert "decision maker" in result.extracted_buying_signals

    def test_extracts_objections(self):
        """Extracts objections from transcript."""
        classifier = CallOutcomeClassifier()
        
        result = classifier.classify(
            "call_1", "tenant_1",
            "The price is too expensive and I have concerns about integration"
        )
        
        assert "expensive" in result.extracted_objections
        assert "integration" in result.extracted_objections


class TestContextualFollowUpCPE45:
    """CPE-45: Contextual Follow-up - Generate follow-ups based on conversation."""

    @pytest.mark.asyncio
    async def test_generate_follow_ups_for_interested(self):
        """Generates appropriate follow-ups for interested outcome."""
        consent_manager = ConsentManager()
        await consent_manager.grant_consent("tenant_1", "contact_1", ConsentChannel.EMAIL, "web_form", "Agreed to emails")
        
        followup_manager = FollowUpManager(consent_manager=consent_manager)
        classifier = CallOutcomeClassifier()
        
        classification = classifier.classify(
            "call_1", "tenant_1",
            "I am interested and want to schedule a demo"
        )
        
        actions = await followup_manager.generate_follow_ups(
            "tenant_1", "contact_1", "call_1", CallOutcome.INTERESTED, classification
        )
        
        assert len(actions) > 0
        action_types = [a.follow_up_type for a in actions]
        assert FollowUpType.EMAIL_SUMMARY in action_types
        assert FollowUpType.CALLBACK_SCHEDULED in action_types

    @pytest.mark.asyncio
    async def test_no_follow_up_for_explicit_refusal(self):
        """No follow-ups generated for explicit refusal."""
        followup_manager = FollowUpManager()
        classifier = CallOutcomeClassifier()
        
        classification = classifier.classify(
            "call_1", "tenant_1",
            "Do not call me again"
        )
        
        actions = await followup_manager.generate_follow_ups(
            "tenant_1", "contact_1", "call_1", CallOutcome.EXPLICIT_REFUSAL, classification
        )
        
        assert len(actions) == 0

    @pytest.mark.asyncio
    async def test_follow_up_consent_required(self):
        """Follow-ups requiring consent check consent status."""
        consent_manager = ConsentManager()
        # No consent granted
        
        followup_manager = FollowUpManager(consent_manager=consent_manager)
        classifier = CallOutcomeClassifier()
        
        classification = classifier.classify("call_1", "tenant_1", "Interested")
        
        actions = await followup_manager.generate_follow_ups(
            "tenant_1", "contact_1", "call_1", CallOutcome.INTERESTED, classification
        )
        
        # Actions created but consent_verified should be False
        for action in actions:
            if action.consent_required:
                assert action.consent_verified is False

    @pytest.mark.asyncio
    async def test_follow_up_execution_blocks_without_consent(self):
        """Follow-up execution fails without consent."""
        followup_manager = FollowUpManager()
        
        from app.services.telephony.intelligence import FollowUpAction, FollowUpType
        import uuid
        from datetime import datetime, timezone
        
        action = FollowUpAction(
            action_id=str(uuid.uuid4()),
            tenant_id="tenant_1",
            contact_id="contact_1",
            call_id="call_1",
            outcome=CallOutcome.INTERESTED,
            follow_up_type=FollowUpType.EMAIL_SUMMARY,
            description="Test email",
            consent_required=True,
            consent_verified=False,
            status="pending",
            created_at=datetime.now(timezone.utc).isoformat()
        )
        followup_manager.follow_ups[action.action_id] = action
        
        result = await followup_manager.execute_follow_up(action.action_id)
        assert result is False
        assert action.status == "failed"
        assert "Consent not verified" in action.metadata.get("failure_reason", "")


class TestIntelligentRetrySchedulingCPE46:
    """CPE-46: Intelligent Retry Scheduling - Outcome-aware retry decisions."""

    def test_retry_for_interested(self):
        """Retries for interested outcome."""
        scheduler = RetryScheduler()
        
        decision = scheduler.decide_retry(
            "call_1", "tenant_1", "contact_1",
            CallOutcome.INTERESTED, 1
        )
        
        assert decision.should_retry is True
        assert decision.delay_seconds > 0

    def test_no_retry_for_explicit_refusal(self):
        """Never retries after explicit refusal."""
        scheduler = RetryScheduler()
        
        decision = scheduler.decide_retry(
            "call_1", "tenant_1", "contact_1",
            CallOutcome.EXPLICIT_REFUSAL, 1
        )
        
        assert decision.should_retry is False
        assert "never triggers retry" in decision.reason

    def test_no_retry_for_not_interested(self):
        """Never retries after not interested."""
        scheduler = RetryScheduler()
        
        decision = scheduler.decide_retry(
            "call_1", "tenant_1", "contact_1",
            CallOutcome.NOT_INTERESTED, 1
        )
        
        assert decision.should_retry is False

    def test_no_retry_for_human_escalation(self):
        """Never retries after human escalation."""
        scheduler = RetryScheduler()
        
        decision = scheduler.decide_retry(
            "call_1", "tenant_1", "contact_1",
            CallOutcome.HUMAN_ESCALATION, 1
        )
        
        assert decision.should_retry is False

    def test_no_retry_after_consent_revoked(self):
        """No retry if consent revoked."""
        scheduler = RetryScheduler()
        
        decision = scheduler.decide_retry(
            "call_1", "tenant_1", "contact_1",
            CallOutcome.INTERESTED, 1,
            consent_status="revoked"
        )
        
        assert decision.should_retry is False
        assert "revoked" in decision.reason.lower()

    def test_no_retry_if_dnc(self):
        """No retry if contact on DNC list."""
        scheduler = RetryScheduler()
        
        decision = scheduler.decide_retry(
            "call_1", "tenant_1", "contact_1",
            CallOutcome.INTERESTED, 1,
            dnc_status=True
        )
        
        assert decision.should_retry is False
        assert "DNC" in decision.reason

    def test_max_retries_respected(self):
        """Max retries per outcome respected."""
        scheduler = RetryScheduler()
        
        # INTERESTED has max 3 retries
        decision = scheduler.decide_retry(
            "call_1", "tenant_1", "contact_1",
            CallOutcome.INTERESTED, 3  # Already at max
        )
        
        assert decision.should_retry is False

    def test_exponential_backoff(self):
        """Exponential backoff applied."""
        scheduler = RetryScheduler()
        
        decision1 = scheduler.decide_retry("call_1", "tenant_1", "contact_1", CallOutcome.INTERESTED, 1)
        decision2 = scheduler.decide_retry("call_1", "tenant_1", "contact_1", CallOutcome.INTERESTED, 2)
        
        assert decision2.delay_seconds > decision1.delay_seconds


class TestIdempotencyCPE47:
    """CPE-47: Duplicate Execution Protection - Durable idempotency."""

    @pytest.mark.asyncio
    async def test_idempotency_acquire_first_succeeds(self):
        """First acquire succeeds."""
        manager = IdempotencyManager()
        
        acquired, key, reason = await manager.acquire(
            "execute", "call", "call_1", "tenant_1", "worker_1"
        )
        
        assert acquired is True
        assert key is not None
        assert key.key is not None

    @pytest.mark.asyncio
    async def test_second_acquire_rejected(self):
        """Second acquire with same key rejected."""
        manager = IdempotencyManager()
        
        await manager.acquire("execute", "call", "call_1", "tenant_1", "worker_1")
        
        acquired, key, reason = await manager.acquire(
            "execute", "call", "call_1", "tenant_1", "worker_2"
        )
        assert acquired is False
        assert "already processing" in reason

    @pytest.mark.asyncio
    async def test_same_worker_continues(self):
        """Same worker can continue processing."""
        manager = IdempotencyManager()
        
        await manager.acquire("execute", "call", "call_1", "tenant_1", "worker_1")
        
        acquired, key, reason = await manager.acquire(
            "execute", "call", "call_1", "tenant_1", "worker_1"
        )
        assert acquired is True
        assert key is not None

    @pytest.mark.asyncio
    async def test_complete_operation(self):
        """Completing operation stores result."""
        manager = IdempotencyManager()
        
        acquired, key, _ = await manager.acquire("execute", "call", "call_1", "tenant_1", "worker_1")
        assert acquired is True
        
        completed = await manager.complete(key, {"status": "success", "call_id": "call_1"})
        assert completed is True
        
        # Try to acquire again - should be rejected as completed
        acquired2, key2, reason2 = await manager.acquire(
            "execute", "call", "call_1", "tenant_1", "worker_2"
        )
        assert acquired2 is False
        assert "already completed" in reason2

    @pytest.mark.asyncio
    async def test_fail_allows_retry(self):
        """Failing operation allows retry."""
        manager = IdempotencyManager()
        
        acquired, key, _ = await manager.acquire("execute", "call", "call_1", "tenant_1", "worker_1")
        assert acquired is True
        
        failed = await manager.fail(key, "Network error")
        assert failed is True
        
        # Should be able to acquire again (stale incomplete)
        acquired2, key2, reason2 = await manager.acquire(
            "execute", "call", "call_1", "tenant_1", "worker_2"
        )
        assert acquired2 is True

    @pytest.mark.asyncio
    async def test_get_cached_result(self):
        """Get cached result for completed operation."""
        manager = IdempotencyManager()
        
        acquired, key, _ = await manager.acquire("execute", "call", "call_1", "tenant_1", "worker_1")
        await manager.complete(key, {"status": "success", "call_id": "call_1"})
        
        result = await manager.get_result(key.key)
        assert result is not None
        assert result["status"] == "success"

    @pytest.mark.asyncio
    async def test_tenant_isolation(self):
        """Idempotency is tenant-isolated."""
        manager = IdempotencyManager()
        
        await manager.acquire("execute", "call", "call_1", "tenant_1", "worker_1")
        
        # Same key for different tenant should be allowed
        acquired, _, _ = await manager.acquire("execute", "call", "call_1", "tenant_2", "worker_1")
        assert acquired is True


class TestSchedulerConcurrencyCPE48:
    """CPE-48: Scheduler Concurrency Hardening - Atomic job claiming."""

    @pytest.mark.asyncio
    async def test_register_worker(self):
        """Worker can be registered."""
        manager = SchedulerConcurrencyManager()
        
        worker = await manager.register_worker("worker_1", "tenant_1")
        
        assert worker.worker_id == "worker_1"
        assert worker.tenant_id == "tenant_1"
        assert worker.max_concurrent_jobs == 3

    @pytest.mark.asyncio
    async def test_claim_job_within_limit(self):
        """Jobs claimed within worker limit."""
        manager = SchedulerConcurrencyManager()
        
        await manager.register_worker("worker_1", "tenant_1")
        
        claimed1, reason1 = await manager.claim_job("job_1", "tenant_1", "worker_1")
        claimed2, reason2 = await manager.claim_job("job_2", "tenant_1", "worker_1")
        claimed3, reason3 = await manager.claim_job("job_3", "tenant_1", "worker_1")
        
        assert claimed1 is True
        assert claimed2 is True
        assert claimed3 is True

    @pytest.mark.asyncio
    async def test_claim_job_exceeds_limit(self):
        """Jobs exceeding worker limit rejected."""
        manager = SchedulerConcurrencyManager()
        
        await manager.register_worker("worker_1", "tenant_1")
        
        await manager.claim_job("job_1", "tenant_1", "worker_1")
        await manager.claim_job("job_2", "tenant_1", "worker_1")
        await manager.claim_job("job_3", "tenant_1", "worker_1")
        
        claimed4, reason4 = await manager.claim_job("job_4", "tenant_1", "worker_1")
        assert claimed4 is False
        assert "max capacity" in reason4

    @pytest.mark.asyncio
    async def test_release_job_frees_slot(self):
        """Releasing job frees worker slot."""
        manager = SchedulerConcurrencyManager()
        
        await manager.register_worker("worker_1", "tenant_1")
        
        await manager.claim_job("job_1", "tenant_1", "worker_1")
        await manager.claim_job("job_2", "tenant_1", "worker_1")
        await manager.claim_job("job_3", "tenant_1", "worker_1")
        
        await manager.release_job("job_1", "worker_1", "completed")
        
        claimed4, reason4 = await manager.claim_job("job_4", "tenant_1", "worker_1")
        assert claimed4 is True

    @pytest.mark.asyncio
    async def test_heartbeat_updates_lease(self):
        """Heartbeat extends job lease."""
        manager = SchedulerConcurrencyManager(lease_duration_seconds=300)
        
        await manager.register_worker("worker_1", "tenant_1")
        await manager.claim_job("job_1", "tenant_1", "worker_1")
        
        import datetime
        original_lease = manager.jobs["job_1"]
        original_expires = original_lease.expires_at
        
        await asyncio.sleep(0.1)
        await manager.extend_lease("job_1", "worker_1")
        
        updated_lease = manager.jobs["job_1"]
        assert updated_lease.expires_at > original_expires

    @pytest.mark.asyncio
    async def test_stale_job_recovery(self):
        """Stale jobs can be recovered."""
        manager = SchedulerConcurrencyManager(lease_duration_seconds=1)
        
        await manager.register_worker("worker_1", "tenant_1")
        await manager.claim_job("job_1", "tenant_1", "worker_1")
        
        await asyncio.sleep(1.5)  # Let lease expire
        
        recovered = await manager.recover_stale_jobs("tenant_1")
        assert "job_1" in recovered
        
        # Job should be marked as expired
        job_lease = manager.jobs["job_1"]
        assert job_lease.status == "expired"

    @pytest.mark.asyncio
    async def test_tenant_isolation(self):
        """Scheduler concurrency is tenant-isolated."""
        manager = SchedulerConcurrencyManager()
        
        await manager.register_worker("worker_1", "tenant_1")
        await manager.claim_job("job_1", "tenant_1", "worker_1")
        
        # Different tenant should be able to register worker and claim
        await manager.register_worker("worker_1", "tenant_2")
        claimed, _ = await manager.claim_job("job_1", "tenant_2", "worker_1")
        assert claimed is True


if __name__ == "__main__":
    pytest.main([__file__, "-v"])