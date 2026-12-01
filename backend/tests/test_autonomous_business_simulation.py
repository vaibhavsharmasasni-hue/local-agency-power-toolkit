"""Phase 04: Complete Autonomous Business Simulation - 15 Scenarios.

Tests end-to-end autonomous business workflows covering:
- Positive scenarios (successful workflows)
- Negative scenarios (blocked/rejected workflows)
- Edge cases and error conditions
"""

import pytest
import asyncio
from app.services.telephony.intelligence import (
    EmergencyStopManager, EmergencyStopScope,
    ReplayProtectionManager,
    ConsentManager, ConsentChannel, ConsentStatus,
    DNCManager, DNCReason,
    CallScheduler,
    CallOutcomeClassifier, CallOutcome,
    FollowUpManager, FollowUpType,
    RetryScheduler,
    IdempotencyManager,
    SchedulerConcurrencyManager,
    TelephonyIntelligenceManager,
)
from app.services.system.performance import (
    OnDemandModelLoader, ModelState,
    IntelligentCache,
    AdaptiveConcurrencyManager,
    DatabaseConnectionOptimizer,
    APIPerformanceMonitor,
    ProviderFailureHandler, ProviderFailureType, FailureContext,
    DeterministicStartup, StartupPhase, StartupResult,
    RegressionQualityManager, TestDisposition,
    ProjectIsolationManager, IsolationViolation,
)


class TestAutonomousBusinessSimulationPositive:
    """Positive scenarios - successful autonomous workflows."""

    @pytest.mark.asyncio
    async def test_scenario_01_successful_outbound_call_with_consent(self):
        """Scenario 1: Successful outbound call with valid consent."""
        manager = TelephonyIntelligenceManager()
        
        # Setup: Grant consent
        await manager.consent_manager.grant_consent(
            "tenant_1", "contact_1", ConsentChannel.CALL, "web_form", "User opted in"
        )
        
        # Execute: Validate call execution
        allowed, reasons = await manager.validate_call_execution(
            "tenant_1", "campaign_1", "contact_1", "+15551234567", "call_1"
        )
        
        assert allowed is True
        assert len(reasons) == 0

    @pytest.mark.asyncio
    async def test_scenario_02_call_completion_with_follow_up(self):
        """Scenario 2: Call completion generates appropriate follow-ups."""
        manager = TelephonyIntelligenceManager()
        
        # Setup: Grant consent for email follow-up
        await manager.consent_manager.grant_consent(
            "tenant_1", "contact_1", ConsentChannel.EMAIL, "web_form", "Agreed to emails"
        )
        
        # Execute: Process call completion
        classification, follow_ups, retry_decision = await manager.process_call_completion(
            "tenant_1", "call_1", "contact_1",
            "I am very interested in your product and want to schedule a demo",
            {"last_intent": "purchase_interest"}
        )
        
        # Classifier returns APPOINTMENT_REQUESTED for demo requests
        assert classification.outcome == CallOutcome.APPOINTMENT_REQUESTED
        assert len(follow_ups) > 0
        # APPOINTMENT_REQUESTED generates MEETING_CONFIRMED and INFORMATION_SENT
        assert any(f.follow_up_type == FollowUpType.MEETING_CONFIRMED for f in follow_ups)
        assert any(f.follow_up_type == FollowUpType.INFORMATION_SENT for f in follow_ups)

    @pytest.mark.asyncio
    async def test_scenario_03_intelligent_retry_after_unreachable(self):
        """Scenario 3: Intelligent retry after unreachable outcome."""
        manager = TelephonyIntelligenceManager()
        
        # Execute: Process call completion with unreachable
        classification, follow_ups, retry_decision = await manager.process_call_completion(
            "tenant_1", "call_1", "contact_1",
            "No answer, went to voicemail",
            {}
        )
        
        assert classification.outcome == CallOutcome.UNREACHABLE
        assert retry_decision.should_retry is True
        assert retry_decision.delay_seconds > 0

    @pytest.mark.asyncio
    async def test_scenario_04_emergency_stop_blocks_all(self):
        """Scenario 4: Emergency stop blocks all operations."""
        manager = TelephonyIntelligenceManager()
        
        # Setup: Activate emergency stop
        await manager.emergency_stop.activate_stop(
            EmergencyStopScope.TENANT, "tenant_1", "Security incident", "admin"
        )
        
        # Execute: Validate call execution
        allowed, reasons = await manager.validate_call_execution(
            "tenant_1", "campaign_1", "contact_1", "+15551234567"
        )
        
        assert allowed is False
        assert any("Emergency stop" in r for r in reasons)

    @pytest.mark.asyncio
    async def test_scenario_05_dnc_blocks_outreach(self):
        """Scenario 5: DNC listing blocks outreach."""
        manager = TelephonyIntelligenceManager()
        
        # Setup: Add to DNC
        await manager.dnc_manager.add_to_dnc(
            "tenant_1", "contact_1", DNCReason.CUSTOMER_REQUEST, "admin"
        )
        
        # Execute: Validate call execution
        allowed, reasons = await manager.validate_call_execution(
            "tenant_1", "campaign_1", "contact_1", "+15551234567"
        )
        
        assert allowed is False
        assert any("DNC" in r for r in reasons)

    @pytest.mark.asyncio
    async def test_scenario_06_replay_protection_prevents_duplicate_webhook(self):
        """Scenario 6: Replay protection prevents duplicate webhook processing."""
        manager = TelephonyIntelligenceManager()
        
        # First webhook - allowed
        allowed1, _ = await manager.replay_protection.check_and_mark(
            "webhook_token_123", "webhook", "call_1", "tenant_1"
        )
        assert allowed1 is True
        
        # Duplicate webhook - rejected
        allowed2, reason2 = await manager.replay_protection.check_and_mark(
            "webhook_token_123", "webhook", "call_1", "tenant_1"
        )
        assert allowed2 is False
        assert "already used" in reason2

    @pytest.mark.asyncio
    async def test_scenario_07_idempotent_campaign_execution(self):
        """Scenario 7: Idempotent campaign execution prevents duplicates."""
        manager = TelephonyIntelligenceManager()
        
        # First execution - acquires lock
        acquired1, key1, _ = await manager.idempotency_manager.acquire(
            "execute", "campaign", "campaign_1", "tenant_1", "worker_1"
        )
        assert acquired1 is True
        
        # Duplicate execution - rejected
        acquired2, key2, reason2 = await manager.idempotency_manager.acquire(
            "execute", "campaign", "campaign_1", "tenant_1", "worker_2"
        )
        assert acquired2 is False
        assert "already processing" in reason2
        
        # Complete first execution
        await manager.idempotency_manager.complete(key1, {"status": "success"})
        
        # Retry after completion - rejected (already completed)
        acquired3, _, reason3 = await manager.idempotency_manager.acquire(
            "execute", "campaign", "campaign_1", "tenant_1", "worker_2"
        )
        assert acquired3 is False
        assert "already completed" in reason3

    @pytest.mark.asyncio
    async def test_scenario_08_scheduler_concurrency_limit_respected(self):
        """Scenario 8: Scheduler concurrency limits respected."""
        manager = TelephonyIntelligenceManager()
        
        # Register worker with max 2 concurrent jobs
        await manager.concurrency_manager.register_worker("worker_1", "tenant_1", max_concurrent_jobs=2)
        
        # Claim 2 jobs - should succeed
        claimed1, _ = await manager.concurrency_manager.claim_job("job_1", "tenant_1", "worker_1")
        claimed2, _ = await manager.concurrency_manager.claim_job("job_2", "tenant_1", "worker_1")
        assert claimed1 is True
        assert claimed2 is True
        
        # Third job - should fail (at limit)
        claimed3, reason3 = await manager.concurrency_manager.claim_job("job_3", "tenant_1", "worker_1")
        assert claimed3 is False
        assert "max capacity" in reason3
        
        # Release one job
        await manager.concurrency_manager.release_job("job_1", "worker_1", "completed")
        
        # Now third job should succeed
        claimed4, _ = await manager.concurrency_manager.claim_job("job_3", "tenant_1", "worker_1")
        assert claimed4 is True

    @pytest.mark.asyncio
    async def test_scenario_09_call_scheduling_respects_business_hours(self):
        """Scenario 9: Call scheduling respects business hours."""
        scheduler = CallScheduler()
        
        import datetime
        # Schedule for 6 AM (outside business hours)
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
    async def test_scenario_10_on_demand_model_loading(self):
        """Scenario 10: Models load on-demand with concurrent safety."""
        loader = OnDemandModelLoader(max_concurrent_loads=2)
        
        model_info = loader.register_model("stt_hi", "stt", "/models/stt_hi")
        
        async def mock_loader():
            await asyncio.sleep(0.05)  # Simulate load time
            return {"model": "stt_hi", "loaded": True}
        
        loader.register_loader("stt_hi", mock_loader)
        
        # Concurrent requests
        tasks = [loader.get_model("stt_hi") for _ in range(5)]
        results = await asyncio.gather(*tasks)
        
        # All should succeed with same model
        for instance, info in results:
            assert info.state == ModelState.LOADED
            assert instance["loaded"] is True

    @pytest.mark.asyncio
    async def test_scenario_11_intelligent_caching_with_tenant_isolation(self):
        """Scenario 11: Intelligent caching with tenant isolation."""
        cache = IntelligentCache(max_memory_mb=100)
        
        # Cache data for different tenants
        await cache.set("tenant_1", "business_knowledge", "product_info", {"name": "Product A", "price": 1000})
        await cache.set("tenant_2", "business_knowledge", "product_info", {"name": "Product B", "price": 2000})
        
        # Each tenant gets their own data
        val1 = await cache.get("tenant_1", "business_knowledge", "product_info")
        val2 = await cache.get("tenant_2", "business_knowledge", "product_info")
        
        assert val1["name"] == "Product A"
        assert val2["name"] == "Product B"
        
        # Invalidate tenant_1 only
        await cache.invalidate("tenant_1")
        
        assert await cache.get("tenant_1", "business_knowledge", "product_info") is None
        assert await cache.get("tenant_2", "business_knowledge", "product_info") is not None

    @pytest.mark.asyncio
    async def test_scenario_12_adaptive_concurrency_under_load(self):
        """Scenario 12: Adaptive concurrency adjusts under load."""
        manager = AdaptiveConcurrencyManager(
            base_concurrency=3,
            max_concurrency=10,
            min_concurrency=1
        )
        
        # Normal load
        decision1 = await manager.evaluate_concurrency("normal")
        
        # High urgency
        decision2 = await manager.evaluate_concurrency("high")
        
        # High urgency should allow equal or more concurrency
        assert decision2.allowed_concurrency >= decision1.allowed_concurrency

    @pytest.mark.asyncio
    async def test_scenario_13_provider_failure_handling_with_circuit_breaker(self):
        """Scenario 13: Provider failure handling with circuit breaker."""
        handler = ProviderFailureHandler(circuit_breaker_threshold=3)
        
        # Simulate failures
        for i in range(3):
            context = FailureContext(
                provider_name="tts_provider",
                operation="synthesize",
                failure_type=ProviderFailureType.TIMEOUT,
                error_message="Timeout",
                attempt=i+1,
                max_attempts=5
            )
            await handler.handle_failure(context)
        
        # Circuit breaker should be open
        status = handler.get_provider_status("tts_provider")
        assert status["circuit_breaker_state"] == "open"
        
        # Next call rejected
        context = FailureContext(
            provider_name="tts_provider",
            operation="synthesize",
            failure_type=ProviderFailureType.TIMEOUT,
            error_message="Timeout",
            attempt=4,
            max_attempts=5
        )
        should_retry, _, action = await handler.handle_failure(context)
        assert should_retry is False
        assert action == "circuit_breaker_open"
        
        # After timeout, circuit breaker goes to half-open
        # Simulate by directly manipulating the breaker (in production, time passes)
        handler._circuit_breakers["tts_provider"]["state"] = "half-open"
        
        # Successful call in half-open should close it
        handler.record_success("tts_provider")
        
        status = handler.get_provider_status("tts_provider")
        assert status["circuit_breaker_state"] == "closed"

    @pytest.mark.asyncio
    async def test_scenario_14_deterministic_startup_sequence(self):
        """Scenario 14: Deterministic startup executes in order."""
        startup = DeterministicStartup()
        
        executed_phases = []
        
        async def tracking_check(phase_name):
            executed_phases.append(phase_name)
            return True, f"{phase_name} ok", {}
        
        checks = {
            StartupPhase.CONFIG_VALIDATION: lambda: tracking_check("config"),
            StartupPhase.DATABASE_READINESS: lambda: tracking_check("db"),
            StartupPhase.MIGRATION_INTEGRITY: lambda: tracking_check("migration"),
            StartupPhase.SECURITY_INITIALIZATION: lambda: tracking_check("security"),
            StartupPhase.SERVICE_READINESS: lambda: tracking_check("service"),
            StartupPhase.SCHEDULER_READINESS: lambda: tracking_check("scheduler"),
            StartupPhase.API_HEALTH: lambda: tracking_check("api"),
        }
        
        await startup.execute_startup(checks)
        
        expected_order = ["config", "db", "migration", "security", "service", "scheduler", "api"]
        assert executed_phases == expected_order
        assert startup.is_ready() is True

    @pytest.mark.asyncio
    async def test_scenario_15_regression_quality_tracking(self):
        """Scenario 15: Regression quality tracking with acceptance reconciliation."""
        manager = RegressionQualityManager()
        
        # Previously accepted tests
        accepted = {"test_lead_hunter", "test_sales_expert", "test_crm", "test_voice"}
        
        # Current run: all pass except test_crm fails, new test_performance passes
        manager.record_test_result("test_lead_hunter", "passed", 100.0)
        manager.record_test_result("test_sales_expert", "passed", 100.0)
        manager.record_test_result("test_crm", "failed", 50.0, "Database error")
        manager.record_test_result("test_voice", "passed", 100.0)
        manager.record_test_result("test_performance", "passed", 100.0)
        
        reconciliation = manager.reconcile_acceptance(accepted)
        
        assert reconciliation["regression_detected"] is True
        assert "test_crm" in reconciliation["lost_acceptance"]
        assert "test_performance" in reconciliation["newly_passed"]


class TestAutonomousBusinessSimulationNegative:
    """Negative scenarios - blocked/rejected workflows."""

    @pytest.mark.asyncio
    async def test_negative_01_call_without_consent_blocked(self):
        """Negative 1: Call without consent is blocked."""
        manager = TelephonyIntelligenceManager()
        
        # No consent granted
        allowed, reasons = await manager.validate_call_execution(
            "tenant_1", "campaign_1", "contact_1", "+15551234567"
        )
        
        assert allowed is False
        assert any("Consent" in r for r in reasons)

    @pytest.mark.asyncio
    async def test_negative_02_call_with_revoked_consent_blocked(self):
        """Negative 2: Call with revoked consent is blocked."""
        manager = TelephonyIntelligenceManager()
        
        # Grant then revoke consent
        await manager.consent_manager.grant_consent("tenant_1", "contact_1", ConsentChannel.CALL, "web_form", "Agreed")
        await manager.consent_manager.revoke_consent("tenant_1", "contact_1", ConsentChannel.CALL, "User revoked")
        
        allowed, reasons = await manager.validate_call_execution(
            "tenant_1", "campaign_1", "contact_1", "+15551234567"
        )
        
        assert allowed is False
        assert any("revoked" in r.lower() for r in reasons)

    @pytest.mark.asyncio
    async def test_negative_03_call_to_dnc_contact_blocked(self):
        """Negative 3: Call to DNC contact is blocked."""
        manager = TelephonyIntelligenceManager()
        
        await manager.dnc_manager.add_to_dnc("tenant_1", "contact_1", DNCReason.EXPLICIT_REFUSAL, "admin")
        
        allowed, reasons = await manager.validate_call_execution(
            "tenant_1", "campaign_1", "contact_1", "+15551234567"
        )
        
        assert allowed is False
        assert any("DNC" in r for r in reasons)

    @pytest.mark.asyncio
    async def test_negative_04_cross_tenant_access_blocked(self):
        """Negative 4: Cross-tenant access is blocked."""
        manager = TelephonyIntelligenceManager()
        
        # Grant consent for tenant_1
        await manager.consent_manager.grant_consent("tenant_1", "contact_1", ConsentChannel.CALL, "web_form", "Agreed")
        
        # Try to call from tenant_2
        allowed, reasons = await manager.validate_call_execution(
            "tenant_2", "campaign_1", "contact_1", "+15551234567"
        )
        
        assert allowed is False
        assert any("Consent" in r for r in reasons)

    @pytest.mark.asyncio
    async def test_negative_05_explicit_refusal_no_retry(self):
        """Negative 5: Explicit refusal never triggers retry."""
        manager = TelephonyIntelligenceManager()
        
        classification, follow_ups, retry_decision = await manager.process_call_completion(
            "tenant_1", "call_1", "contact_1",
            "Do not call me again, remove me from your list",
            {}
        )
        
        assert classification.outcome == CallOutcome.EXPLICIT_REFUSAL
        assert retry_decision.should_retry is False
        assert len(follow_ups) == 0

    @pytest.mark.asyncio
    async def test_negative_06_not_interested_no_retry(self):
        """Negative 6: Not interested never triggers retry."""
        manager = TelephonyIntelligenceManager()
        
        classification, follow_ups, retry_decision = await manager.process_call_completion(
            "tenant_1", "call_1", "contact_1",
            "We don't need this product, not interested at all",
            {}
        )
        
        assert classification.outcome == CallOutcome.NOT_INTERESTED
        assert retry_decision.should_retry is False

    @pytest.mark.asyncio
    async def test_negative_07_human_escalation_no_retry(self):
        """Negative 7: Human escalation never triggers retry."""
        manager = TelephonyIntelligenceManager()
        
        classification, follow_ups, retry_decision = await manager.process_call_completion(
            "tenant_1", "call_1", "contact_1",
            "I want to speak to a human",
            {}
        )
        
        assert classification.outcome == CallOutcome.HUMAN_ESCALATION
        assert retry_decision.should_retry is False

    @pytest.mark.asyncio
    async def test_negative_08_revoked_consent_no_retry(self):
        """Negative 8: Revoked consent prevents retry."""
        manager = TelephonyIntelligenceManager()
        
        retry_decision = manager.retry_scheduler.decide_retry(
            "call_1", "tenant_1", "contact_1",
            CallOutcome.INTERESTED, 1,
            consent_status="revoked"
        )
        
        assert retry_decision.should_retry is False
        assert "revoked" in retry_decision.reason.lower()

    @pytest.mark.asyncio
    async def test_negative_09_dnc_contact_no_retry(self):
        """Negative 9: DNC contact prevents retry."""
        manager = TelephonyIntelligenceManager()
        
        retry_decision = manager.retry_scheduler.decide_retry(
            "call_1", "tenant_1", "contact_1",
            CallOutcome.INTERESTED, 1,
            dnc_status=True
        )
        
        assert retry_decision.should_retry is False
        assert "DNC" in retry_decision.reason

    @pytest.mark.asyncio
    async def test_negative_10_max_retries_exceeded_no_retry(self):
        """Negative 10: Max retries exceeded prevents retry."""
        manager = TelephonyIntelligenceManager()
        
        retry_decision = manager.retry_scheduler.decide_retry(
            "call_1", "tenant_1", "contact_1",
            CallOutcome.INTERESTED, 3  # Max is 3 for INTERESTED
        )
        
        assert retry_decision.should_retry is False
        assert "Max retries" in retry_decision.reason


if __name__ == "__main__":
    pytest.main([__file__, "-v"])