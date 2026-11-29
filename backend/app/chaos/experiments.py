"""
Pre-built Chaos Experiments - Kilo Area 2
Common chaos experiment templates for telephony infrastructure.
"""

import asyncio
from typing import Dict, Any, List, Optional
from dataclasses import dataclass
from datetime import datetime, timezone

from .engine import (
    ChaosEngine,
    ChaosExperimentConfig,
    ChaosExperimentResult,
    ChaosType,
    LatencyInjection,
    ErrorInjection,
    NetworkPartitionInjection,
    ResourceExhaustionInjection,
    DependencyFailureInjection,
)


@dataclass
class ExperimentTemplate:
    """Template for creating common experiments."""
    name: str
    description: str
    chaos_type: ChaosType
    default_intensity: float
    default_duration: int
    target_suggestions: List[str]


# Pre-defined experiment templates
EXPERIMENT_TEMPLATES = {
    "database_latency": ExperimentTemplate(
        name="Database Latency Injection",
        description="Inject latency into database queries to test timeout handling",
        chaos_type=ChaosType.LATENCY,
        default_intensity=0.2,
        default_duration=60,
        target_suggestions=["database", "sqlalchemy", "asyncpg"],
    ),
    "api_errors": ExperimentTemplate(
        name="API Error Injection",
        description="Inject random errors into external API calls",
        chaos_type=ChaosType.ERROR,
        default_intensity=0.1,
        default_duration=120,
        target_suggestions=["twilio", "vonage", "plivo", "webhook"],
    ),
    "network_partition": ExperimentTemplate(
        name="Network Partition",
        description="Simulate network partition to external services",
        chaos_type=ChaosType.NETWORK_PARTITION,
        default_intensity=0.05,
        default_duration=60,
        target_suggestions=["api.twilio.com", "api.vonage.com", "webhook.target"],
    ),
    "memory_pressure": ExperimentTemplate(
        name="Memory Pressure",
        description="Simulate memory exhaustion to test OOM handling",
        chaos_type=ChaosType.RESOURCE_EXHAUSTION,
        default_intensity=0.3,
        default_duration=30,
        target_suggestions=["worker", "scheduler", "api"],
    ),
    "cpu_saturation": ExperimentTemplate(
        name="CPU Saturation",
        description="Saturate CPU to test scheduling under load",
        chaos_type=ChaosType.RESOURCE_EXHAUSTION,
        default_intensity=0.5,
        default_duration=60,
        target_suggestions=["scheduler", "worker"],
    ),
    "dependency_timeout": ExperimentTemplate(
        name="Dependency Timeout",
        description="Simulate downstream dependency timeouts",
        chaos_type=ChaosType.DEPENDENCY_FAILURE,
        default_intensity=0.15,
        default_duration=60,
        target_suggestions=["redis", "database", "external_api"],
    ),
}


class ExperimentRunner:
    """
    High-level runner for common chaos experiments.
    """

    def __init__(self, engine: ChaosEngine):
        self.engine = engine

    async def run_database_latency(
        self,
        intensity: float = 0.2,
        duration: int = 60,
        min_ms: int = 500,
        max_ms: int = 5000,
    ) -> ChaosExperimentResult:
        """Run database latency experiment."""
        config = ChaosExperimentConfig(
            name="Database Latency",
            chaos_type=ChaosType.LATENCY,
            target="database",
            intensity=intensity,
            duration_seconds=duration,
            labels={"component": "database", "experiment": "latency"},
        )

        injection = LatencyInjection(config, min_ms=min_ms, max_ms=max_ms)
        return await self.engine.run_experiment(config, injection)

    async def run_api_errors(
        self,
        intensity: float = 0.1,
        duration: int = 120,
        error_types: List[type] = None,
    ) -> ChaosExperimentResult:
        """Run API error injection experiment."""
        config = ChaosExperimentConfig(
            name="API Errors",
            chaos_type=ChaosType.ERROR,
            target="external_api",
            intensity=intensity,
            duration_seconds=duration,
            labels={"component": "external_api", "experiment": "errors"},
        )

        injection = ErrorInjection(config, error_types=error_types)
        return await self.engine.run_experiment(config, injection)

    async def run_network_partition(
        self,
        blocked_hosts: List[str],
        intensity: float = 0.05,
        duration: int = 60,
    ) -> ChaosExperimentResult:
        """Run network partition experiment."""
        config = ChaosExperimentConfig(
            name="Network Partition",
            chaos_type=ChaosType.NETWORK_PARTITION,
            target="network",
            intensity=intensity,
            duration_seconds=duration,
            labels={"component": "network", "experiment": "partition"},
        )

        injection = NetworkPartitionInjection(config, blocked_hosts=blocked_hosts)
        return await self.engine.run_experiment(config, injection)

    async def run_memory_pressure(
        self,
        intensity: float = 0.3,
        duration: int = 30,
        target_gb: float = 1.0,
    ) -> ChaosExperimentResult:
        """Run memory pressure experiment."""
        config = ChaosExperimentConfig(
            name="Memory Pressure",
            chaos_type=ChaosType.RESOURCE_EXHAUSTION,
            target="memory",
            intensity=intensity,
            duration_seconds=duration,
            labels={"component": "memory", "experiment": "exhaustion"},
        )

        injection = ResourceExhaustionInjection(config, resource_type="memory", target_usage=target_gb)
        return await self.engine.run_experiment(config, injection)

    async def run_cpu_saturation(
        self,
        intensity: float = 0.5,
        duration: int = 60,
    ) -> ChaosExperimentResult:
        """Run CPU saturation experiment."""
        config = ChaosExperimentConfig(
            name="CPU Saturation",
            chaos_type=ChaosType.RESOURCE_EXHAUSTION,
            target="cpu",
            intensity=intensity,
            duration_seconds=duration,
            labels={"component": "cpu", "experiment": "exhaustion"},
        )

        injection = ResourceExhaustionInjection(config, resource_type="cpu")
        return await self.engine.run_experiment(config, injection)

    async def run_dependency_failure(
        self,
        dependency_name: str,
        failure_mode: str = "error",
        intensity: float = 0.15,
        duration: int = 60,
    ) -> ChaosExperimentResult:
        """Run dependency failure experiment."""
        config = ChaosExperimentConfig(
            name=f"Dependency Failure: {dependency_name}",
            chaos_type=ChaosType.DEPENDENCY_FAILURE,
            target=dependency_name,
            intensity=intensity,
            duration_seconds=duration,
            labels={"component": dependency_name, "experiment": "failure"},
        )

        injection = DependencyFailureInjection(config, dependency_name, failure_mode)
        return await self.engine.run_experiment(config, injection)


class TelephonyChaosSuite:
    """
    Pre-built chaos experiment suite for telephony infrastructure.
    """

    def __init__(self, engine: ChaosEngine):
        self.engine = engine
        self.runner = ExperimentRunner(engine)

    async def run_full_suite(self) -> List[ChaosExperimentResult]:
        """Run the complete telephony chaos suite."""
        results = []

        # 1. Database latency (simulate slow queries)
        results.append(await self.runner.run_database_latency(
            intensity=0.2, duration=60, min_ms=500, max_ms=3000
        ))

        # 2. Twilio API errors
        results.append(await self.runner.run_api_errors(
            intensity=0.1, duration=60
        ))

        # 3. Network partition to Twilio
        results.append(await self.runner.run_network_partition(
            blocked_hosts=["api.twilio.com", "api.vonage.com"],
            intensity=0.05, duration=60
        ))

        # 4. Redis failure (affects scheduler queue)
        results.append(await self.runner.run_dependency_failure(
            dependency_name="redis",
            failure_mode="error",
            intensity=0.1, duration=60
        ))

        # 5. Webhook delivery failures
        results.append(await self.runner.run_dependency_failure(
            dependency_name="webhook",
            failure_mode="timeout",
            intensity=0.15, duration=60
        ))

        # 6. Scheduler worker CPU saturation
        results.append(await self.runner.run_cpu_saturation(
            intensity=0.3, duration=60
        ))

        return results

    async def run_scheduler_resilience(self) -> List[ChaosExperimentResult]:
        """Run scheduler-specific resilience tests."""
        results = []

        # Database latency affects job claiming
        results.append(await self.runner.run_database_latency(
            intensity=0.3, duration=120, min_ms=1000, max_ms=5000
        ))

        # Redis partition affects distributed locking
        results.append(await self.runner.run_network_partition(
            blocked_hosts=["localhost:6379", "redis"],
            intensity=0.1, duration=60
        ))

        # Worker CPU saturation
        results.append(await self.runner.run_cpu_saturation(
            intensity=0.4, duration=60
        ))

        # Memory pressure on workers
        results.append(await self.runner.run_memory_pressure(
            intensity=0.2, duration=60, target_gb=2.0
        ))

        return results

    async def run_consent_engine_resilience(self) -> List[ChaosExperimentResult]:
        """Run consent engine resilience tests."""
        results = []

        # Database latency for consent checks
        results.append(await self.runner.run_database_latency(
            intensity=0.15, duration=60, min_ms=200, max_ms=2000
        ))

        # Redis failure (caching layer)
        results.append(await self.runner.run_dependency_failure(
            dependency_name="redis",
            failure_mode="error",
            intensity=0.1, duration=60
        ))

        # Network partition to DNC service
        results.append(await self.runner.run_network_partition(
            blocked_hosts=["dnc.service", "api.donotcall.gov"],
            intensity=0.05, duration=60
        ))

        return results

    async def run_followup_resilience(self) -> List[ChaosExperimentResult]:
        """Run follow-up system resilience tests."""
        results = []

        # Database latency for task creation
        results.append(await self.runner.run_database_latency(
            intensity=0.2, duration=60, min_ms=500, max_ms=3000
        ))

        # Webhook delivery failures (callbacks)
        results.append(await self.runner.run_dependency_failure(
            dependency_name="webhook",
            failure_mode="error",
            intensity=0.2, duration=60
        ))

        # API errors (email/SMS providers)
        results.append(await self.runner.run_api_errors(
            intensity=0.15, duration=60
        ))

        return results

    def generate_report(self, results: List[ChaosExperimentResult]) -> Dict[str, Any]:
        """Generate a summary report from experiment results."""
        total = len(results)
        completed = sum(1 for r in results if r.status.value == "completed")
        failed = sum(1 for r in results if r.status.value == "failed")
        aborted = sum(1 for r in results if r.status.value == "aborted")

        by_type = {}
        for r in results:
            ct = r.config.chaos_type.value
            if ct not in by_type:
                by_type[ct] = {"total": 0, "completed": 0, "failed": 0}
            by_type[ct]["total"] += 1
            if r.status.value == "completed":
                by_type[ct]["completed"] += 1
            elif r.status.value == "failed":
                by_type[ct]["failed"] += 1

        return {
            "summary": {
                "total_experiments": total,
                "completed": completed,
                "failed": failed,
                "aborted": aborted,
                "success_rate": completed / total if total > 0 else 0,
            },
            "by_type": by_type,
            "experiments": [r.to_dict() for r in results],
            "generated_at": datetime.now(timezone.utc).isoformat(),
        }


# Convenience function
async def run_telephony_chaos_suite(engine: ChaosEngine = None) -> Dict[str, Any]:
    """Run the full telephony chaos suite and return report."""
    if engine is None:
        engine = ChaosEngine()

    suite = TelephonyChaosSuite(engine)
    results = await suite.run_full_suite()
    return suite.generate_report(results)