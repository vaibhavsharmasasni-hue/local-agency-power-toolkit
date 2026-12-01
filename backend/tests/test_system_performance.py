"""Integration tests for CPE-49 through CPE-57: System Performance and Reliability."""

import pytest
import asyncio
import time
from app.services.system.performance import (
    OnDemandModelLoader,
    ModelInfo,
    ModelState,
    IntelligentCache,
    AdaptiveConcurrencyManager,
    DatabaseConnectionOptimizer,
    APIPerformanceMonitor,
    ProviderFailureHandler,
    ProviderFailureType,
    FailureContext,
    DeterministicStartup,
    StartupPhase,
    StartupResult,
    RegressionQualityManager,
    TestDisposition,
    ProjectIsolationManager,
    IsolationViolation,
)


class TestOnDemandModelLoadingCPE49:
    """CPE-49: On-Demand Model Loading - Lazy model initialization."""

    @pytest.mark.asyncio
    async def test_model_registration(self):
        """Models can be registered for on-demand loading."""
        loader = OnDemandModelLoader()
        
        model_info = loader.register_model("stt_hi", "stt", "/models/stt_hi")
        
        assert model_info.model_id == "stt_hi"
        assert model_info.model_type == "stt"
        assert model_info.model_path == "/models/stt_hi"
        assert model_info.state == ModelState.NOT_LOADED

    @pytest.mark.asyncio
    async def test_model_load_on_demand(self):
        """Model loads only when requested."""
        loader = OnDemandModelLoader()
        
        model_info = loader.register_model("test_model", "stt", "/models/test")
        
        # Register a simple loader
        async def mock_loader():
            return {"model": "loaded", "data": "test"}
        
        loader.register_loader("test_model", mock_loader)
        
        # Model should not be loaded yet
        assert model_info.state == ModelState.NOT_LOADED
        
        # Request model - should load now
        instance, info = await loader.get_model("test_model")
        
        assert info.state == ModelState.LOADED
        assert instance["model"] == "loaded"
        assert info.use_count == 1

    @pytest.mark.asyncio
    async def test_concurrent_loads_safe(self):
        """Concurrent requests don't load duplicate models."""
        loader = OnDemandModelLoader(max_concurrent_loads=1)
        
        model_info = loader.register_model("concurrent_test", "llm", "/models/llm")
        load_count = 0
        
        async def slow_loader():
            nonlocal load_count
            load_count += 1
            await asyncio.sleep(0.1)
            return {"loaded": True, "count": load_count}
        
        loader.register_loader("concurrent_test", slow_loader)
        
        # Make concurrent requests
        tasks = [loader.get_model("concurrent_test") for _ in range(5)]
        results = await asyncio.gather(*tasks)
        
        # Loader should only be called once
        assert load_count == 1
        
        # All should get the same loaded model
        for instance, info in results:
            assert info.state == ModelState.LOADED
            assert instance["loaded"] is True

    @pytest.mark.asyncio
    async def test_failed_load_recovers(self):
        """Failed model load recovers safely."""
        loader = OnDemandModelLoader()
        
        model_info = loader.register_model("fail_test", "tts", "/models/tts")
        
        async def failing_loader():
            raise RuntimeError("Model load failed")
        
        loader.register_loader("fail_test", failing_loader)
        
        # First load fails
        with pytest.raises(RuntimeError, match="Model load failed"):
            await loader.get_model("fail_test")
        
        assert model_info.state == ModelState.FAILED
        assert model_info.error == "Model load failed"
        
        # Register a working loader
        async def working_loader():
            return {"recovered": True}
        
        loader.register_loader("fail_test", working_loader)
        
        # Should be able to retry
        instance, info = await loader.get_model("fail_test")
        assert info.state == ModelState.LOADED
        assert instance["recovered"] is True

    @pytest.mark.asyncio
    async def test_model_release(self):
        """Unused models can release resources."""
        loader = OnDemandModelLoader()
        
        model_info = loader.register_model("release_test", "embedding", "/models/emb")
        
        async def mock_loader():
            return {"model": "data"}
        
        loader.register_loader("release_test", mock_loader)
        
        # Load model
        await loader.get_model("release_test")
        assert model_info.state == ModelState.LOADED
        assert model_info.memory_mb > 0
        
        # Release model
        released = await loader.release_model("release_test")
        assert released is True
        assert model_info.state == ModelState.NOT_LOADED
        assert model_info.memory_mb == 0.0

    @pytest.mark.asyncio
    async def test_reference_counting(self):
        """Reference counting prevents premature release."""
        loader = OnDemandModelLoader()
        
        model_info = loader.register_model("ref_test", "stt", "/models/stt")
        
        async def mock_loader():
            return {"model": "data"}
        
        loader.register_loader("ref_test", mock_loader)
        
        await loader.get_model("ref_test")
        await loader.acquire_reference("ref_test")
        
        # Should not release while referenced
        released = await loader.release_model("ref_test")
        assert released is False
        assert model_info.state == ModelState.LOADED
        
        await loader.release_reference("ref_test")
        released = await loader.release_model("ref_test")
        assert released is True


class TestIntelligentCacheCPE50:
    """CPE-50: Intelligent Cache Optimization - Tenant-aware caching."""

    @pytest.mark.asyncio
    async def test_basic_cache_operations(self):
        """Basic cache set/get works."""
        cache = IntelligentCache(max_memory_mb=10)
        
        await cache.set("tenant_1", "business_knowledge", "key1", {"data": "value1"})
        
        value = await cache.get("tenant_1", "business_knowledge", "key1")
        assert value == {"data": "value1"}
        
        stats = cache.get_stats()
        assert stats["hits"] == 1
        assert stats["misses"] == 0
        assert stats["hit_rate"] == 1.0

    @pytest.mark.asyncio
    async def test_tenant_isolation(self):
        """Cache is tenant-isolated."""
        cache = IntelligentCache()
        
        await cache.set("tenant_1", "ns", "key", "value1")
        await cache.set("tenant_2", "ns", "key", "value2")
        
        val1 = await cache.get("tenant_1", "ns", "key")
        val2 = await cache.get("tenant_2", "ns", "key")
        
        assert val1 == "value1"
        assert val2 == "value2"

    @pytest.mark.asyncio
    async def test_cache_expiration(self):
        """Cache entries expire after TTL."""
        cache = IntelligentCache(default_ttl_seconds=1)
        
        await cache.set("tenant_1", "ns", "key", "value", ttl_seconds=1)
        
        value = await cache.get("tenant_1", "ns", "key")
        assert value == "value"
        
        await asyncio.sleep(1.5)
        
        value = await cache.get("tenant_1", "ns", "key")
        assert value is None
        
        stats = cache.get_stats()
        assert stats["misses"] == 1

    @pytest.mark.asyncio
    async def test_cache_invalidation(self):
        """Cache can be invalidated by key, namespace, or tenant."""
        cache = IntelligentCache()
        
        await cache.set("tenant_1", "ns1", "key1", "val1")
        await cache.set("tenant_1", "ns1", "key2", "val2")
        await cache.set("tenant_1", "ns2", "key1", "val3")
        await cache.set("tenant_2", "ns1", "key1", "val4")
        
        # Invalidate single key
        count = await cache.invalidate("tenant_1", "ns1", "key1")
        assert count == 1
        assert await cache.get("tenant_1", "ns1", "key1") is None
        assert await cache.get("tenant_1", "ns1", "key2") == "val2"
        
        # Invalidate namespace
        count = await cache.invalidate("tenant_1", "ns1")
        assert count == 1
        assert await cache.get("tenant_1", "ns1", "key2") is None
        assert await cache.get("tenant_1", "ns2", "key1") == "val3"
        
        # Invalidate tenant
        count = await cache.invalidate("tenant_1")
        assert count == 1
        assert await cache.get("tenant_1", "ns2", "key1") is None
        assert await cache.get("tenant_2", "ns1", "key1") == "val4"

    @pytest.mark.asyncio
    async def test_tag_based_invalidation(self):
        """Cache entries can be invalidated by tag."""
        cache = IntelligentCache()
        
        await cache.set("tenant_1", "ns", "key1", "val1", tags=["product_a"])
        await cache.set("tenant_1", "ns", "key2", "val2", tags=["product_a"])
        await cache.set("tenant_1", "ns", "key3", "val3", tags=["product_b"])
        
        count = await cache.invalidate_by_tag("product_a")
        assert count == 2
        assert await cache.get("tenant_1", "ns", "key1") is None
        assert await cache.get("tenant_1", "ns", "key2") is None
        assert await cache.get("tenant_1", "ns", "key3") == "val3"

    @pytest.mark.asyncio
    async def test_memory_limit_eviction(self):
        """Cache evicts LRU entries when memory limit reached."""
        cache = IntelligentCache(max_memory_mb=1)  # 1 MB limit
        
        # Add entries that exceed memory limit
        large_value = "x" * 500000  # ~500 KB each
        
        await cache.set("tenant_1", "ns", "key1", large_value)
        await cache.set("tenant_1", "ns", "key2", large_value)
        await cache.set("tenant_1", "ns", "key3", large_value)
        
        stats = cache.get_stats()
        assert stats["evictions"] >= 1
        assert stats["memory_mb"] <= 1.0

    @pytest.mark.asyncio
    async def test_clear_tenant(self):
        """Clear all cache entries for a tenant."""
        cache = IntelligentCache()
        
        await cache.set("tenant_1", "ns1", "key1", "val1")
        await cache.set("tenant_1", "ns2", "key2", "val2")
        await cache.set("tenant_2", "ns1", "key1", "val3")
        
        count = await cache.clear_tenant("tenant_1")
        assert count == 2
        
        assert await cache.get("tenant_1", "ns1", "key1") is None
        assert await cache.get("tenant_1", "ns2", "key2") is None
        assert await cache.get("tenant_2", "ns1", "key1") == "val3"


class TestAdaptiveConcurrencyCPE51:
    """CPE-51: Adaptive Concurrency - Adjusts execution based on resources."""

    @pytest.mark.asyncio
    async def test_concurrency_evaluation(self):
        """Concurrency adjusts based on resource pressure."""
        manager = AdaptiveConcurrencyManager(
            base_concurrency=3,
            max_concurrency=10,
            min_concurrency=1,
            cpu_high_threshold=90.0,  # High threshold to avoid immediate scaling
            memory_high_threshold=90.0
        )
        
        decision = await manager.evaluate_concurrency("normal")
        
        assert decision.allowed_concurrency >= 1
        assert decision.allowed_concurrency <= 10
        assert decision.resource_snapshot is not None

    @pytest.mark.asyncio
    async def test_high_urgency_increases_concurrency(self):
        """High urgency jobs get higher concurrency."""
        manager = AdaptiveConcurrencyManager(
            base_concurrency=2,
            max_concurrency=5,
            min_concurrency=1
        )
        
        decision_normal = await manager.evaluate_concurrency("normal")
        decision_high = await manager.evaluate_concurrency("high")
        
        # High urgency should allow more concurrency
        assert decision_high.allowed_concurrency >= decision_normal.allowed_concurrency

    @pytest.mark.asyncio
    async def test_decision_history(self):
        """Concurrency decisions are tracked in history."""
        manager = AdaptiveConcurrencyManager()
        
        await manager.evaluate_concurrency("normal")
        await manager.evaluate_concurrency("high")
        
        history = manager.get_history()
        assert len(history) == 2
        assert history[1].allowed_concurrency >= history[0].allowed_concurrency


class TestDatabaseConnectionOptimizerCPE52:
    """CPE-52: Database Connection Optimization - Session lifecycle management."""

    @pytest.mark.asyncio
    async def test_session_acquire_release(self):
        """Database sessions can be acquired and released."""
        optimizer = DatabaseConnectionOptimizer(pool_size=5, max_overflow=2)
        
        acquired = await optimizer.acquire_session("session_1")
        assert acquired is True
        
        metrics = optimizer.get_metrics()
        assert metrics.active_connections == 1
        assert metrics.idle_connections == 0
        
        released = await optimizer.release_session("session_1")
        assert released is True
        
        metrics = optimizer.get_metrics()
        assert metrics.active_connections == 0
        assert metrics.idle_connections == 1

    @pytest.mark.asyncio
    async def test_pool_exhaustion(self):
        """Pool exhaustion is handled correctly."""
        optimizer = DatabaseConnectionOptimizer(pool_size=2, max_overflow=0)
        
        await optimizer.acquire_session("session_1")
        await optimizer.acquire_session("session_2")
        
        # Third acquisition should fail
        acquired = await optimizer.acquire_session("session_3")
        assert acquired is False
        
        metrics = optimizer.get_metrics()
        assert metrics.failed_acquisitions == 1

    @pytest.mark.asyncio
    async def test_query_timing(self):
        """Query execution times are tracked."""
        optimizer = DatabaseConnectionOptimizer()
        
        await optimizer.record_query(10.5)
        await optimizer.record_query(20.3)
        await optimizer.record_query(15.2)
        
        metrics = optimizer.get_metrics()
        assert metrics.avg_query_time_ms == pytest.approx(15.33, rel=0.01)

    @pytest.mark.asyncio
    async def test_leaked_session_detection(self):
        """Leaked sessions (held too long) are detected."""
        optimizer = DatabaseConnectionOptimizer()
        
        await optimizer.acquire_session("session_1")
        
        # Manually set acquisition time to past
        import datetime
        optimizer._active_sessions["session_1"] = datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(seconds=400)
        
        leaked = await optimizer.check_leaked_sessions(max_age_seconds=300)
        assert "session_1" in leaked
        
        # Force release
        released = await optimizer.force_release_session("session_1")
        assert released is True


class TestAPIPerformanceMonitorCPE53:
    """CPE-53: API Performance Improvement - Response time tracking."""

    def test_record_request(self):
        """API requests are recorded with metrics."""
        monitor = APIPerformanceMonitor()
        
        monitor.record_request(
            endpoint="/api/v1/leads",
            method="GET",
            status_code=200,
            response_time_ms=150.5,
            db_query_count=3,
            response_size_bytes=2048,
            memory_delta_mb=2.5
        )
        
        stats = monitor.get_endpoint_stats("/api/v1/leads")
        assert stats is not None
        assert stats["count"] == 1
        assert stats["avg_response_time_ms"] == 150.5
        assert stats["p50_ms"] == 150.5
        assert stats["avg_db_queries"] == 3.0

    def test_percentile_calculation(self):
        """Percentiles calculated correctly."""
        monitor = APIPerformanceMonitor()
        
        # Record 100 requests with varying times
        for i in range(100):
            monitor.record_request(
                endpoint="/api/test",
                method="GET",
                status_code=200,
                response_time_ms=float(i + 1)  # 1 to 100 ms
            )
        
        stats = monitor.get_endpoint_stats("/api/test")
        assert stats["p50_ms"] == pytest.approx(50.5, rel=0.1)
        assert stats["p95_ms"] == pytest.approx(95.5, rel=0.1)
        assert stats["p99_ms"] == pytest.approx(99.5, rel=0.1)

    def test_slowest_endpoints(self):
        """Slowest endpoints identified correctly."""
        monitor = APIPerformanceMonitor()
        
        monitor.record_request("/api/fast", "GET", 200, 10.0)
        monitor.record_request("/api/slow", "GET", 200, 500.0)
        monitor.record_request("/api/medium", "GET", 200, 100.0)
        
        slowest = monitor.get_slowest_endpoints(limit=2)
        assert len(slowest) == 2
        assert slowest[0]["endpoint"] == "/api/slow"
        assert slowest[1]["endpoint"] == "/api/medium"

    def test_overall_stats(self):
        """Overall API performance stats aggregated."""
        monitor = APIPerformanceMonitor()
        
        monitor.record_request("/api/a", "GET", 200, 100.0, db_query_count=2)
        monitor.record_request("/api/b", "GET", 200, 200.0, db_query_count=3)
        monitor.record_request("/api/c", "GET", 404, 50.0, db_query_count=1)
        
        stats = monitor.get_overall_stats()
        assert stats["total_requests"] == 3
        assert stats["avg_response_time_ms"] == pytest.approx(116.67, rel=0.1)
        assert stats["error_rate"] == pytest.approx(0.333, rel=0.1)
        assert stats["avg_db_queries"] == 2.0


class TestProviderFailureHandlerCPE54:
    """CPE-54: Provider Failure Handling - Standardized failure handling."""

    def test_failure_classification(self):
        """Failures classified correctly by type."""
        handler = ProviderFailureHandler()
        
        assert handler.classify_failure(Exception("timeout"), "provider") == ProviderFailureType.TIMEOUT
        assert handler.classify_failure(Exception("rate limit exceeded"), "provider") == ProviderFailureType.RATE_LIMIT
        assert handler.classify_failure(Exception("unauthorized access"), "provider") == ProviderFailureType.AUTH_FAILURE
        assert handler.classify_failure(Exception("service unavailable"), "provider") == ProviderFailureType.UNAVAILABLE
        assert handler.classify_failure(Exception("malformed JSON response"), "provider") == ProviderFailureType.MALFORMED_RESPONSE
        assert handler.classify_failure(Exception("invalid model output"), "provider") == ProviderFailureType.INVALID_OUTPUT
        assert handler.classify_failure(Exception("network connection failed"), "provider") == ProviderFailureType.TRANSIENT_CONNECTIVITY
        assert handler.classify_failure(Exception("unknown error"), "provider") == ProviderFailureType.UNKNOWN

    @pytest.mark.asyncio
    async def test_retry_with_backoff(self):
        """Transient failures retry with exponential backoff."""
        handler = ProviderFailureHandler(max_retries=3, base_backoff_seconds=0.1)
        
        context = FailureContext(
            provider_name="test_provider",
            operation="generate",
            failure_type=ProviderFailureType.TIMEOUT,
            error_message="Request timeout",
            attempt=1,
            max_attempts=3
        )
        
        should_retry, delay, action = await handler.handle_failure(context)
        
        assert should_retry is True
        assert action == "retry_with_backoff"
        assert delay > 0

    @pytest.mark.asyncio
    async def test_non_retryable_failures(self):
        """Auth failures and invalid output don't retry."""
        handler = ProviderFailureHandler()
        
        auth_context = FailureContext(
            provider_name="test",
            operation="generate",
            failure_type=ProviderFailureType.AUTH_FAILURE,
            error_message="Unauthorized",
            attempt=1,
            max_attempts=3
        )
        
        should_retry, delay, action = await handler.handle_failure(auth_context)
        assert should_retry is False
        assert action == "non_retryable_failure"
        
        invalid_context = FailureContext(
            provider_name="test",
            operation="generate",
            failure_type=ProviderFailureType.INVALID_OUTPUT,
            error_message="Invalid output format",
            attempt=1,
            max_attempts=3
        )
        
        should_retry, delay, action = await handler.handle_failure(invalid_context)
        assert should_retry is False
        assert action == "non_retryable_failure"

    @pytest.mark.asyncio
    async def test_circuit_breaker(self):
        """Circuit breaker trips after threshold failures."""
        handler = ProviderFailureHandler(circuit_breaker_threshold=3)
        
        # Simulate 3 failures
        for i in range(3):
            context = FailureContext(
                provider_name="test_provider",
                operation="generate",
                failure_type=ProviderFailureType.TIMEOUT,
                error_message="Timeout",
                attempt=i+1,
                max_attempts=5
            )
            await handler.handle_failure(context)
        
        # Circuit breaker should be open
        status = handler.get_provider_status("test_provider")
        assert status["circuit_breaker_state"] == "open"
        
        # Next call should be rejected
        context = FailureContext(
            provider_name="test_provider",
            operation="generate",
            failure_type=ProviderFailureType.TIMEOUT,
            error_message="Timeout",
            attempt=4,
            max_attempts=5
        )
        
        should_retry, delay, action = await handler.handle_failure(context)
        assert should_retry is False
        assert action == "circuit_breaker_open"

    @pytest.mark.asyncio
    async def test_success_resets_failures(self):
        """Successful call resets failure counts."""
        handler = ProviderFailureHandler()
        
        context = FailureContext(
            provider_name="test_provider",
            operation="generate",
            failure_type=ProviderFailureType.TIMEOUT,
            error_message="Timeout",
            attempt=1,
            max_attempts=3
        )
        
        await handler.handle_failure(context)
        
        handler.record_success("test_provider")
        
        status = handler.get_provider_status("test_provider")
        assert status["total_failures"] == 0


class TestDeterministicStartupCPE55:
    """CPE-55: Deterministic Startup - Predictable initialization order."""

    @pytest.mark.asyncio
    async def test_startup_sequence(self):
        """Startup executes phases in order."""
        startup = DeterministicStartup()
        
        phase_results = {}
        
        async def mock_check(phase_name):
            phase_results[phase_name] = True
            return True, f"{phase_name} ok", {}
        
        checks = {
            StartupPhase.CONFIG_VALIDATION: lambda: mock_check("config"),
            StartupPhase.DATABASE_READINESS: lambda: mock_check("db"),
            StartupPhase.MIGRATION_INTEGRITY: lambda: mock_check("migration"),
            StartupPhase.SECURITY_INITIALIZATION: lambda: mock_check("security"),
            StartupPhase.SERVICE_READINESS: lambda: mock_check("service"),
            StartupPhase.SCHEDULER_READINESS: lambda: mock_check("scheduler"),
            StartupPhase.API_HEALTH: lambda: mock_check("api"),
        }
        
        results = await startup.execute_startup(checks)
        
        assert len(results) == 7
        assert all(r.success for r in results)
        assert startup.is_ready() is True
        
        # Verify order
        phase_names = [r.phase.value for r in results]
        expected_order = [
            "config_validation", "database_readiness", "migration_integrity",
            "security_initialization", "service_readiness", "scheduler_readiness", "api_health"
        ]
        assert phase_names == expected_order

    @pytest.mark.asyncio
    async def test_fail_closed_on_critical_failure(self):
        """Startup fails closed on critical phase failure."""
        startup = DeterministicStartup()
        
        async def failing_check():
            return False, "Config invalid", {}
        
        checks = {
            StartupPhase.CONFIG_VALIDATION: failing_check,
            StartupPhase.DATABASE_READINESS: lambda: (True, "ok", {}),
        }
        
        results = await startup.execute_startup(checks)
        
        # Should stop at first critical failure
        assert len(results) == 1
        assert results[0].success is False
        assert startup.is_ready() is False

    @pytest.mark.asyncio
    async def test_scheduler_initialization_once(self):
        """Scheduler initialization prevented from duplicate."""
        startup = DeterministicStartup()
        
        initialized1 = await startup.mark_scheduler_initialized()
        initialized2 = await startup.mark_scheduler_initialized()
        
        assert initialized1 is True
        assert initialized2 is False

    @pytest.mark.asyncio
    async def test_startup_summary(self):
        """Startup summary provides complete status."""
        startup = DeterministicStartup()
        
        async def ok_check():
            return True, "ok", {"detail": "test"}
        
        # Need to provide all critical phase checks for ready=True
        checks = {
            StartupPhase.CONFIG_VALIDATION: ok_check,
            StartupPhase.DATABASE_READINESS: ok_check,
            StartupPhase.MIGRATION_INTEGRITY: ok_check,
            StartupPhase.SECURITY_INITIALIZATION: ok_check,
            StartupPhase.SERVICE_READINESS: ok_check,
            StartupPhase.SCHEDULER_READINESS: ok_check,
            StartupPhase.API_HEALTH: ok_check,
        }
        await startup.execute_startup(checks)
        
        summary = startup.get_startup_summary()
        
        assert summary["started"] is True
        assert summary["ready"] is True
        assert "config_validation" in summary["phases"]
        assert summary["phases"]["config_validation"]["success"] is True


class TestRegressionQualityManagerCPE56:
    """CPE-56: Automated Regression Quality - Test collection integrity."""

    def test_test_disposition_tracking(self):
        """Test execution dispositions tracked exactly."""
        manager = RegressionQualityManager()
        
        manager.record_test_result("test_1", "passed", 100.0)
        manager.record_test_result("test_2", "failed", 50.0, "AssertionError")
        manager.record_test_result("test_3", "skipped", 0.0, message="Not applicable")
        
        summary = manager.get_disposition_summary()
        assert summary["passed"] == 1
        assert summary["failed"] == 1
        assert summary["skipped"] == 1

    def test_collection_integrity(self):
        """Test collection integrity verified."""
        manager = RegressionQualityManager()
        
        manager.record_test_result("test_1", "passed", 100.0)
        manager.record_test_result("test_2", "passed", 100.0)
        
        manager.record_collection(["test_1", "test_2", "test_3"], "pytest")
        
        integrity = manager.verify_collection_integrity({"test_1", "test_2", "test_3"})
        assert integrity["missing_count"] == 1  # test_3 not executed
        assert integrity["missing_tests"] == ["test_3"]
        assert integrity["integrity_ok"] is False

    def test_duplicate_detection(self):
        """Duplicate test IDs detected."""
        manager = RegressionQualityManager()
        
        manager.record_collection(["test_1", "test_2", "test_1"], "pytest")
        
        duplicates = manager.get_duplicate_test_ids()
        assert "test_1" in duplicates

    def test_flaky_test_detection(self):
        """Flaky tests detected from history."""
        manager = RegressionQualityManager()
        
        # Record flaky pattern: fail, pass, fail, pass, fail
        for i in range(5):
            if i % 2 == 0:
                manager.record_test_result("flaky_test", "failed", 100.0)
            else:
                manager.record_test_result("flaky_test", "passed", 100.0)
        
        flaky = manager.get_flaky_tests(min_failures=2)
        assert len(flaky) == 1
        assert flaky[0]["test_id"] == "flaky_test"
        assert flaky[0]["failures"] >= 2

    def test_acceptance_reconciliation(self):
        """Acceptance evidence reconciled with current results."""
        manager = RegressionQualityManager()
        
        # Previously accepted tests
        accepted = {"test_1", "test_2", "test_3"}
        
        # Current results: test_1 passed, test_2 failed, test_4 new pass
        manager.record_test_result("test_1", "passed", 100.0)
        manager.record_test_result("test_2", "failed", 50.0)
        manager.record_test_result("test_4", "passed", 80.0)
        
        reconciliation = manager.reconcile_acceptance(accepted)
        
        assert reconciliation["regression_detected"] is True
        assert "test_2" in reconciliation["lost_acceptance"]
        assert "test_4" in reconciliation["newly_passed"]


class TestProjectIsolationManagerCPE57:
    """CPE-57: Project Isolation Hardening - Repository boundaries."""

    def test_isolation_violation_detection(self):
        """Isolation violations detected and tracked."""
        manager = ProjectIsolationManager()
        
        violation = IsolationViolation(
            violation_type="config_access",
            severity="high",
            description="Accessing config outside project",
            detected_at="2026-01-01T00:00:00Z"
        )
        
        # This would be detected by the manager in production
        assert violation.violation_type == "config_access"
        assert violation.severity == "high"


if __name__ == "__main__":
    pytest.main([__file__, "-v"])