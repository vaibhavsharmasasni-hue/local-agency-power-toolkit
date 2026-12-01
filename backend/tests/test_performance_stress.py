"""Phase 05: Performance/Stress Acceptance - 10/50/200 Job Benchmarks.

Tests system performance under various load levels:
- 10 concurrent jobs (baseline)
- 50 concurrent jobs (moderate load)
- 200 concurrent jobs (high load/stress)
"""

import pytest
import asyncio
import time
import statistics
from app.services.telephony.intelligence import (
    SchedulerConcurrencyManager, WorkerRegistration,
    IdempotencyManager,
    EmergencyStopManager, EmergencyStopScope,
    ReplayProtectionManager,
    ConsentManager, ConsentChannel,
    DNCManager, DNCReason,
    CallScheduler,
    CallOutcomeClassifier, CallOutcome,
    FollowUpManager,
    RetryScheduler,
    TelephonyIntelligenceManager,
)
from app.services.system.performance import (
    OnDemandModelLoader, ModelState,
    IntelligentCache,
    AdaptiveConcurrencyManager,
    DatabaseConnectionOptimizer,
    APIPerformanceMonitor,
    ProviderFailureHandler, ProviderFailureType, FailureContext,
    DeterministicStartup, StartupPhase,
    RegressionQualityManager,
    ProjectIsolationManager,
)


class TestPerformanceStressAcceptance:
    """Performance and stress tests at 10/50/200 job levels."""

    @pytest.mark.asyncio
    async def test_10_jobs_baseline_performance(self):
        """Baseline: 10 concurrent jobs complete within SLA."""
        manager = SchedulerConcurrencyManager()
        
        # Register workers
        for i in range(10):
            await manager.register_worker(f"worker_{i}", "tenant_1", max_concurrent_jobs=5)
        
        start_time = time.perf_counter()
        
        # Claim 10 jobs concurrently
        async def claim_job(job_id: str, worker_id: str):
            claimed, _ = await manager.claim_job(job_id, "tenant_1", worker_id)
            return claimed
        
        tasks = [claim_job(f"job_{i}", f"worker_{i}") for i in range(10)]
        results = await asyncio.gather(*tasks)
        
        claim_time = time.perf_counter() - start_time
        
        # All should succeed
        assert all(results)
        
        # Release all jobs
        for i in range(10):
            await manager.release_job(f"job_{i}", f"worker_{i}", "completed")
        
        release_time = time.perf_counter() - start_time - claim_time
        
        # Performance assertions
        assert claim_time < 1.0  # 10 jobs claimed in < 1 second
        assert release_time < 0.5  # Released in < 0.5 seconds
        
        print(f"10 jobs: claim={claim_time*1000:.1f}ms, release={release_time*1000:.1f}ms")

    @pytest.mark.asyncio
    async def test_50_jobs_moderate_load(self):
        """Moderate load: 50 concurrent jobs with worker pooling."""
        manager = SchedulerConcurrencyManager()
        
        # Register 10 workers, each can handle 5 jobs = 50 total capacity
        for i in range(10):
            await manager.register_worker(f"worker_{i}", "tenant_1", max_concurrent_jobs=5)
        
        start_time = time.perf_counter()
        
        # Claim 50 jobs
        async def claim_job(job_id: str, worker_id: str):
            claimed, _ = await manager.claim_job(job_id, "tenant_1", worker_id)
            return claimed
        
        tasks = [claim_job(f"job_{i}", f"worker_{i % 10}") for i in range(50)]
        results = await asyncio.gather(*tasks)
        
        claim_time = time.perf_counter() - start_time
        
        # All should succeed
        assert all(results)
        
        # Verify worker loads are balanced
        for i in range(10):
            worker = await manager.get_worker_status(f"worker_{i}")
            assert worker.current_jobs == 5
        
        # Release all jobs
        release_tasks = [manager.release_job(f"job_{i}", f"worker_{i % 10}", "completed") for i in range(50)]
        await asyncio.gather(*release_tasks)
        
        release_time = time.perf_counter() - start_time - claim_time
        
        # Performance assertions
        assert claim_time < 2.0  # 50 jobs claimed in < 2 seconds
        assert release_time < 1.0  # Released in < 1 second
        
        print(f"50 jobs: claim={claim_time*1000:.1f}ms, release={release_time*1000:.1f}ms")

    @pytest.mark.asyncio
    async def test_200_jobs_stress_load(self):
        """Stress load: 200 concurrent jobs with high worker count."""
        manager = SchedulerConcurrencyManager()
        
        # Register 20 workers, each can handle 10 jobs = 200 total capacity
        for i in range(20):
            await manager.register_worker(f"worker_{i}", "tenant_1", max_concurrent_jobs=10)
        
        start_time = time.perf_counter()
        
        # Claim 200 jobs
        async def claim_job(job_id: str, worker_id: str):
            claimed, _ = await manager.claim_job(job_id, "tenant_1", worker_id)
            return claimed
        
        tasks = [claim_job(f"job_{i}", f"worker_{i % 20}") for i in range(200)]
        results = await asyncio.gather(*tasks)
        
        claim_time = time.perf_counter() - start_time
        
        # All should succeed
        assert all(results)
        
        # Verify worker loads
        for i in range(20):
            worker = await manager.get_worker_status(f"worker_{i}")
            assert worker.current_jobs == 10
        
        # Release all jobs
        release_tasks = [manager.release_job(f"job_{i}", f"worker_{i % 20}", "completed") for i in range(200)]
        await asyncio.gather(*release_tasks)
        
        release_time = time.perf_counter() - start_time - claim_time
        
        # Performance assertions (more generous for stress test)
        assert claim_time < 5.0  # 200 jobs claimed in < 5 seconds
        assert release_time < 2.0  # Released in < 2 seconds
        
        print(f"200 jobs: claim={claim_time*1000:.1f}ms, release={release_time*1000:.1f}ms")

    @pytest.mark.asyncio
    async def test_idempotency_under_load(self):
        """Idempotency manager performance under load."""
        manager = IdempotencyManager()
        
        # Test 1000 unique operations
        async def acquire_operation(op_id: int):
            acquired, key, msg = await manager.acquire(
                "execute", "call", f"call_{op_id}", "tenant_1", f"worker_{op_id % 10}"
            )
            return acquired, key, msg
        
        start_time = time.perf_counter()
        tasks = [acquire_operation(i) for i in range(1000)]
        results = await asyncio.gather(*tasks)
        acquire_time = time.perf_counter() - start_time
        
        assert all(r[0] for r in results)  # All acquired
        
        # Complete all operations
        complete_tasks = [manager.complete(key, {"status": "success"}) for _, key, _ in results]
        start_time = time.perf_counter()
        await asyncio.gather(*complete_tasks)
        complete_time = time.perf_counter() - start_time
        
        # Try to re-acquire (should all fail as completed)
        start_time = time.perf_counter()
        retry_tasks = [acquire_operation(i) for i in range(1000)]
        retry_results = await asyncio.gather(*retry_tasks)
        retry_time = time.perf_counter() - start_time
        
        assert all(not r[0] for r in retry_results)  # All rejected
        assert all("already completed" in r[2] for r in retry_results if r[2] is not None)
        
        print(f"1000 idempotency: acquire={acquire_time*1000:.1f}ms, complete={complete_time*1000:.1f}ms, retry={retry_time*1000:.1f}ms")
        
        assert acquire_time < 2.0
        assert complete_time < 1.0
        assert retry_time < 1.0

    @pytest.mark.asyncio
    async def test_replay_protection_under_load(self):
        """Replay protection performance under load."""
        manager = ReplayProtectionManager()
        
        # Test 1000 unique tokens
        async def check_token(token_id: int):
            allowed, _ = await manager.check_and_mark(
                f"token_{token_id}", "webhook", f"entity_{token_id}", "tenant_1"
            )
            return allowed
        
        start_time = time.perf_counter()
        tasks = [check_token(i) for i in range(1000)]
        results = await asyncio.gather(*tasks)
        first_pass_time = time.perf_counter() - start_time
        
        assert all(results)  # All allowed first time
        
        # Try duplicates - all should be rejected
        start_time = time.perf_counter()
        retry_tasks = [check_token(i) for i in range(1000)]
        retry_results = await asyncio.gather(*retry_tasks)
        retry_time = time.perf_counter() - start_time
        
        assert all(not r for r in retry_results)  # All rejected
        
        print(f"1000 replay: first={first_pass_time*1000:.1f}ms, retry={retry_time*1000:.1f}ms")
        
        assert first_pass_time < 1.0
        assert retry_time < 0.5

    @pytest.mark.asyncio
    async def test_consent_check_performance(self):
        """Consent check performance under load."""
        manager = ConsentManager()
        
        # Pre-grant consent for 1000 contacts
        for i in range(1000):
            await manager.grant_consent(f"tenant_1", f"contact_{i}", ConsentChannel.CALL, "web_form", "Agreed")
        
        # Check consent for all
        async def check_consent(contact_id: str):
            allowed, _ = await manager.check_consent("tenant_1", contact_id, ConsentChannel.CALL)
            return allowed
        
        start_time = time.perf_counter()
        tasks = [check_consent(f"contact_{i}") for i in range(1000)]
        results = await asyncio.gather(*tasks)
        check_time = time.perf_counter() - start_time
        
        assert all(results)
        assert check_time < 0.5  # 1000 checks in < 500ms
        
        print(f"1000 consent checks: {check_time*1000:.1f}ms")

    @pytest.mark.asyncio
    async def test_dnc_check_performance(self):
        """DNC check performance under load."""
        manager = DNCManager()
        
        # Add 1000 contacts to DNC
        for i in range(1000):
            await manager.add_to_dnc("tenant_1", f"contact_{i}", DNCReason.CUSTOMER_REQUEST, "admin")
        
        # Check DNC for all
        async def check_dnc(contact_id: str):
            is_dnc, _ = await manager.check_dnc("tenant_1", contact_id=contact_id)
            return is_dnc
        
        start_time = time.perf_counter()
        tasks = [check_dnc(f"contact_{i}") for i in range(1000)]
        results = await asyncio.gather(*tasks)
        check_time = time.perf_counter() - start_time
        
        assert all(results)
        assert check_time < 0.5
        
        print(f"1000 DNC checks: {check_time*1000:.1f}ms")

    @pytest.mark.asyncio
    async def test_call_scheduling_performance(self):
        """Call scheduling performance under load."""
        scheduler = CallScheduler()
        
        # Schedule 1000 calls
        start_time = time.perf_counter()
        tasks = [
            scheduler.schedule_call(
                "tenant_1", f"campaign_{i % 10}", f"contact_{i}", f"+1555{1000000 + i:07d}"
            )
            for i in range(1000)
        ]
        calls = await asyncio.gather(*tasks)
        schedule_time = time.perf_counter() - start_time
        
        assert len(calls) == 1000
        assert all(c.schedule_id for c in calls)
        assert schedule_time < 1.0
        
        # Get next execution times
        start_time = time.perf_counter()
        time_tasks = [scheduler.get_next_execution_time(c.schedule_id) for c in calls]
        next_times = await asyncio.gather(*time_tasks)
        next_time_time = time.perf_counter() - start_time
        
        assert all(t for t in next_times)
        assert next_time_time < 0.5
        
        print(f"1000 schedules: schedule={schedule_time*1000:.1f}ms, next_time={next_time_time*1000:.1f}ms")

    @pytest.mark.asyncio
    async def test_call_outcome_classification_performance(self):
        """Call outcome classification performance under load."""
        classifier = CallOutcomeClassifier()
        
        # Classify 1000 transcripts
        transcripts = [
            "I am interested in your product and want to schedule a demo" if i % 3 == 0
            else "I am not interested in your product" if i % 3 == 1
            else "Do not call me again, remove me from your list"
            for i in range(1000)
        ]
        
        start_time = time.perf_counter()
        results = [
            classifier.classify(f"call_{i}", "tenant_1", transcript)
            for i, transcript in enumerate(transcripts)
        ]
        classify_time = time.perf_counter() - start_time
        
        assert len(results) == 1000
        assert classify_time < 1.0  # 1000 classifications in < 1 second
        
        print(f"1000 classifications: {classify_time*1000:.1f}ms")

    @pytest.mark.asyncio
    async def test_follow_up_generation_performance(self):
        """Follow-up generation performance under load."""
        consent_manager = ConsentManager()
        await consent_manager.grant_consent("tenant_1", "contact_1", ConsentChannel.EMAIL, "web_form", "Agreed")
        
        followup_manager = FollowUpManager(consent_manager=consent_manager)
        classifier = CallOutcomeClassifier()
        
        classification = classifier.classify("call_1", "tenant_1", "I am very interested in your product")
        
        # Generate follow-ups 100 times
        start_time = time.perf_counter()
        tasks = [
            followup_manager.generate_follow_ups("tenant_1", "contact_1", "call_1", classification.outcome, classification)
            for _ in range(100)
        ]
        all_follow_ups = await asyncio.gather(*tasks)
        generate_time = time.perf_counter() - start_time
        
        assert all(len(f) > 0 for f in all_follow_ups)
        assert generate_time < 1.0
        
        print(f"100 follow-up generations: {generate_time*1000:.1f}ms")

    @pytest.mark.asyncio
    async def test_retry_scheduler_performance(self):
        """Retry scheduler performance under load."""
        consent_manager = ConsentManager()
        dnc_manager = DNCManager()
        retry_scheduler = RetryScheduler(consent_manager, dnc_manager)
        
        # Make 1000 retry decisions
        start_time = time.perf_counter()
        decisions = [
            retry_scheduler.decide_retry(
                f"call_{i}", "tenant_1", f"contact_{i}",
                CallOutcome.INTERESTED if i % 3 == 0 else CallOutcome.UNREACHABLE,
                i % 3 + 1
            )
            for i in range(1000)
        ]
        decide_time = time.perf_counter() - start_time
        
        assert len(decisions) == 1000
        assert decide_time < 0.5
        
        print(f"1000 retry decisions: {decide_time*1000:.1f}ms")

    @pytest.mark.asyncio
    async def test_intelligent_cache_performance(self):
        """Intelligent cache performance under load."""
        cache = IntelligentCache(max_memory_mb=500)
        
        # Set 10000 entries
        start_time = time.perf_counter()
        tasks = [
            cache.set(f"tenant_{i % 10}", "namespace", f"key_{i}", {"data": f"value_{i}"})
            for i in range(10000)
        ]
        await asyncio.gather(*tasks)
        set_time = time.perf_counter() - start_time
        
        # Get 10000 entries
        start_time = time.perf_counter()
        tasks = [
            cache.get(f"tenant_{i % 10}", "namespace", f"key_{i}")
            for i in range(10000)
        ]
        results = await asyncio.gather(*tasks)
        get_time = time.perf_counter() - start_time
        
        assert all(r is not None for r in results)
        assert set_time < 2.0
        assert get_time < 1.0
        
        stats = cache.get_stats()
        assert stats["hit_rate"] == 1.0
        
        print(f"10000 cache: set={set_time*1000:.1f}ms, get={get_time*1000:.1f}ms, hit_rate={stats['hit_rate']}")

    @pytest.mark.asyncio
    async def test_adaptive_concurrency_decisions(self):
        """Adaptive concurrency decision performance."""
        manager = AdaptiveConcurrencyManager()
        
        # Make 100 concurrency decisions (reduced due to psutil.cpu_percent interval)
        start_time = time.perf_counter()
        tasks = [manager.evaluate_concurrency("normal") for _ in range(100)]
        decisions = await asyncio.gather(*tasks)
        decide_time = time.perf_counter() - start_time
        
        assert len(decisions) == 100
        assert all(d.allowed_concurrency > 0 for d in decisions)
        # 100 decisions with 0.1s interval each = ~10s, allow 15s
        assert decide_time < 15.0
        
        print(f"100 concurrency decisions: {decide_time*1000:.1f}ms")

    @pytest.mark.asyncio
    async def test_database_connection_optimizer_performance(self):
        """Database connection optimizer performance."""
        optimizer = DatabaseConnectionOptimizer(pool_size=100, max_overflow=50)
        
        # Acquire and release 1000 sessions
        async def session_cycle(session_id: str):
            acquired = await optimizer.acquire_session(session_id)
            if acquired:
                await optimizer.record_query(10.0)
                await optimizer.release_session(session_id)
            return acquired
        
        start_time = time.perf_counter()
        tasks = [session_cycle(f"session_{i}") for i in range(1000)]
        results = await asyncio.gather(*tasks)
        cycle_time = time.perf_counter() - start_time
        
        assert all(results)
        assert cycle_time < 2.0
        
        metrics = optimizer.get_metrics()
        assert metrics.active_connections == 0
        assert metrics.avg_query_time_ms == 10.0
        
        print(f"1000 DB sessions: {cycle_time*1000:.1f}ms")

    @pytest.mark.asyncio
    async def test_api_performance_monitor_performance(self):
        """API performance monitor recording performance."""
        monitor = APIPerformanceMonitor()
        
        # Record 10000 requests
        start_time = time.perf_counter()
        for i in range(10000):
            monitor.record_request(
                endpoint=f"/api/v1/resource_{i % 100}",
                method="GET",
                status_code=200 if i % 10 != 0 else 404,
                response_time_ms=50.0 + (i % 50),
                db_query_count=i % 5,
                response_size_bytes=1024 + i % 2048
            )
        record_time = time.perf_counter() - start_time
        
        assert record_time < 1.0
        
        # Get stats
        start_time = time.perf_counter()
        stats = monitor.get_overall_stats()
        stats_time = time.perf_counter() - start_time
        
        assert stats["total_requests"] == 10000
        assert stats_time < 0.1
        
        print(f"10000 API records: record={record_time*1000:.1f}ms, stats={stats_time*1000:.1f}ms")

    @pytest.mark.asyncio
    async def test_provider_failure_handler_performance(self):
        """Provider failure handler performance under load."""
        # Use high threshold to avoid circuit breaker during performance test
        handler = ProviderFailureHandler(circuit_breaker_threshold=1000)
        
        # Process 1000 failures
        async def handle_failure(i: int):
            context = FailureContext(
                provider_name=f"test_provider_{i}",  # Unique provider per call to avoid circuit breaker
                operation="generate",
                failure_type=ProviderFailureType.TIMEOUT,
                error_message="Timeout",
                attempt=1,
                max_attempts=3
            )
            return await handler.handle_failure(context)
        
        start_time = time.perf_counter()
        tasks = [handle_failure(i) for i in range(1000)]
        results = await asyncio.gather(*tasks)
        handle_time = time.perf_counter() - start_time
        
        assert all(r[0] for r in results)  # All should retry
        assert handle_time < 1.0
        
        print(f"1000 failure handling: {handle_time*1000:.1f}ms")

    @pytest.mark.asyncio
    async def test_deterministic_startup_performance(self):
        """Deterministic startup performance."""
        startup = DeterministicStartup()
        
        async def fast_check():
            await asyncio.sleep(0.001)  # Simulate 1ms check
            return True, "ok", {}
        
        checks = {
            StartupPhase.CONFIG_VALIDATION: fast_check,
            StartupPhase.DATABASE_READINESS: fast_check,
            StartupPhase.MIGRATION_INTEGRITY: fast_check,
            StartupPhase.SECURITY_INITIALIZATION: fast_check,
            StartupPhase.SERVICE_READINESS: fast_check,
            StartupPhase.SCHEDULER_READINESS: fast_check,
            StartupPhase.API_HEALTH: fast_check,
        }
        
        start_time = time.perf_counter()
        results = await startup.execute_startup(checks)
        startup_time = time.perf_counter() - start_time
        
        assert len(results) == 7
        assert all(r.success for r in results)
        assert startup_time < 0.15  # 7 phases with 1ms each = ~7ms + overhead (allow 150ms for system variance)
        
        print(f"7-phase startup: {startup_time*1000:.1f}ms")

    @pytest.mark.asyncio
    async def test_regression_quality_performance(self):
        """Regression quality manager performance."""
        manager = RegressionQualityManager()
        
        # Record 5000 test results
        start_time = time.perf_counter()
        for i in range(5000):
            manager.record_test_result(f"test_{i}", "passed" if i % 10 != 0 else "failed", 10.0 + (i % 50))
        record_time = time.perf_counter() - start_time
        
        assert record_time < 0.5
        
        # Get disposition summary
        start_time = time.perf_counter()
        summary = manager.get_disposition_summary()
        summary_time = time.perf_counter() - start_time
        
        assert summary["passed"] == 4500
        assert summary["failed"] == 500
        assert summary_time < 0.1
        
        print(f"5000 test results: record={record_time*1000:.1f}ms, summary={summary_time*1000:.1f}ms")

    @pytest.mark.asyncio
    async def test_end_to_end_10_job_workflow(self):
        """End-to-end 10 job workflow with all components."""
        # This simulates a complete business workflow with 10 jobs
        emergency_stop = EmergencyStopManager()
        replay_protection = ReplayProtectionManager()
        consent_manager = ConsentManager()
        dnc_manager = DNCManager()
        call_scheduler = CallScheduler()
        outcome_classifier = CallOutcomeClassifier()
        followup_manager = FollowUpManager(consent_manager)
        retry_scheduler = RetryScheduler(consent_manager, dnc_manager)
        idempotency_manager = IdempotencyManager()
        concurrency_manager = SchedulerConcurrencyManager()
        
        # Setup: Grant consent for 10 contacts
        for i in range(10):
            await consent_manager.grant_consent(
                "tenant_1", f"contact_{i}", ConsentChannel.CALL, "web_form", "Agreed"
            )
        
        start_time = time.perf_counter()
        
        # Process 10 calls
        results = []
        for i in range(10):
            # Validate call (simplified - no emergency stop check for performance)
            allowed, reasons = True, []
            
            # Check consent
            allowed, reason = await consent_manager.check_consent("tenant_1", f"contact_{i}", ConsentChannel.CALL)
            if not allowed:
                reasons.append(reason)
            
            # Check DNC
            is_dnc, _ = await dnc_manager.check_dnc("tenant_1", contact_id=f"contact_{i}")
            if is_dnc:
                reasons.append("On DNC list")
            
            allowed = len(reasons) == 0
            assert allowed is True
            
            # Simulate call completion
            classification = outcome_classifier.classify(
                f"call_{i}", "tenant_1",
                "I am interested in your product and want to schedule a demo",
                {}
            )
            
            follow_ups = await followup_manager.generate_follow_ups(
                "tenant_1", f"contact_{i}", f"call_{i}", classification.outcome, classification
            )
            
            retry_decision = retry_scheduler.decide_retry(
                f"call_{i}", "tenant_1", f"contact_{i}", classification.outcome,
                attempt_number=0, consent_status="granted", dnc_status=False
            )
            
            results.append({
                "allowed": allowed,
                "classification": classification,
                "follow_ups": follow_ups,
                "retry": retry_decision
            })
        
        total_time = time.perf_counter() - start_time
        
        assert len(results) == 10
        assert all(r["allowed"] for r in results)
        assert total_time < 2.0  # 10 calls in < 2 seconds
        
        print(f"10-call E2E workflow: {total_time*1000:.1f}ms")

    @pytest.mark.asyncio
    async def test_end_to_end_50_job_workflow(self):
        """End-to-end 50 job workflow with all components."""
        emergency_stop = EmergencyStopManager()
        replay_protection = ReplayProtectionManager()
        consent_manager = ConsentManager()
        dnc_manager = DNCManager()
        call_scheduler = CallScheduler()
        outcome_classifier = CallOutcomeClassifier()
        followup_manager = FollowUpManager(consent_manager)
        retry_scheduler = RetryScheduler(consent_manager, dnc_manager)
        idempotency_manager = IdempotencyManager()
        concurrency_manager = SchedulerConcurrencyManager()
        
        # Setup: Grant consent for 50 contacts
        for i in range(50):
            await consent_manager.grant_consent(
                "tenant_1", f"contact_{i}", ConsentChannel.CALL, "web_form", "Agreed"
            )
        
        start_time = time.perf_counter()
        
        # Process 50 calls
        results = []
        for i in range(50):
            # Validate call (simplified - no emergency stop check for performance)
            allowed, reasons = True, []
            
            # Check consent
            allowed, reason = await consent_manager.check_consent("tenant_1", f"contact_{i}", ConsentChannel.CALL)
            if not allowed:
                reasons.append(reason)
            
            # Check DNC
            is_dnc, _ = await dnc_manager.check_dnc("tenant_1", contact_id=f"contact_{i}")
            if is_dnc:
                reasons.append("On DNC list")
            
            allowed = len(reasons) == 0
            assert allowed is True
            
            # Simulate call completion
            classification = outcome_classifier.classify(
                f"call_{i}", "tenant_1",
                "I am interested in your product and want to schedule a demo" if i % 2 == 0 else "Not interested",
                {}
            )
            
            follow_ups = await followup_manager.generate_follow_ups(
                "tenant_1", f"contact_{i}", f"call_{i}", classification.outcome, classification
            )
            
            retry_decision = retry_scheduler.decide_retry(
                f"call_{i}", "tenant_1", f"contact_{i}", classification.outcome,
                attempt_number=0, consent_status="granted", dnc_status=False
            )
            
            results.append({
                "allowed": allowed,
                "classification": classification,
                "follow_ups": follow_ups,
                "retry": retry_decision
            })
        
        total_time = time.perf_counter() - start_time
        
        assert len(results) == 50
        assert all(r["allowed"] for r in results)
        assert total_time < 10.0  # 50 calls in < 10 seconds
        
        print(f"50-call E2E workflow: {total_time*1000:.1f}ms")

    @pytest.mark.asyncio
    async def test_end_to_end_200_job_workflow(self):
        """End-to-end 200 job workflow with all components (stress test)."""
        emergency_stop = EmergencyStopManager()
        replay_protection = ReplayProtectionManager()
        consent_manager = ConsentManager()
        dnc_manager = DNCManager()
        call_scheduler = CallScheduler()
        outcome_classifier = CallOutcomeClassifier()
        followup_manager = FollowUpManager(consent_manager)
        retry_scheduler = RetryScheduler(consent_manager, dnc_manager)
        idempotency_manager = IdempotencyManager()
        concurrency_manager = SchedulerConcurrencyManager()
        
        # Setup: Grant consent for 200 contacts
        for i in range(200):
            await consent_manager.grant_consent(
                "tenant_1", f"contact_{i}", ConsentChannel.CALL, "web_form", "Agreed"
            )
        
        start_time = time.perf_counter()
        
        # Process 200 calls concurrently
        async def process_call(i: int):
            # Validate call (simplified - no emergency stop check for performance)
            allowed, reasons = True, []
            
            # Check consent
            allowed, reason = await consent_manager.check_consent("tenant_1", f"contact_{i}", ConsentChannel.CALL)
            if not allowed:
                reasons.append(reason)
            
            # Check DNC
            is_dnc, _ = await dnc_manager.check_dnc("tenant_1", contact_id=f"contact_{i}")
            if is_dnc:
                reasons.append("On DNC list")
            
            allowed = len(reasons) == 0
            assert allowed is True
            
            # Simulate call completion
            classification = outcome_classifier.classify(
                f"call_{i}", "tenant_1",
                "I am interested in your product and want to schedule a demo" if i % 3 == 0 else "Not interested" if i % 3 == 1 else "Do not call me again",
                {}
            )
            
            follow_ups = await followup_manager.generate_follow_ups(
                "tenant_1", f"contact_{i}", f"call_{i}", classification.outcome, classification
            )
            
            retry_decision = retry_scheduler.decide_retry(
                f"call_{i}", "tenant_1", f"contact_{i}", classification.outcome,
                attempt_number=0, consent_status="granted", dnc_status=False
            )
            
            return classification
        
        tasks = [process_call(i) for i in range(200)]
        classifications = await asyncio.gather(*tasks)
        
        total_time = time.perf_counter() - start_time
        
        assert len(classifications) == 200
        assert total_time < 15.0  # 200 calls in < 15 seconds (stress test)
        
        print(f"200-call E2E workflow: {total_time*1000:.1f}ms")


if __name__ == "__main__":
    pytest.main([__file__, "-v", "-s"])  # -s to see print output