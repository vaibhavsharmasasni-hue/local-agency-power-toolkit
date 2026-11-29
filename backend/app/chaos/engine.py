"""
Chaos Engine - Kilo Area 2
Core engine for running chaos experiments and fault injection.
"""

import asyncio
import random
import time
import uuid
from typing import Dict, Any, List, Optional, Callable, Awaitable
from dataclasses import dataclass, field
from enum import Enum
from datetime import datetime, timezone
from contextlib import asynccontextmanager
from functools import wraps
import logging

logger = logging.getLogger(__name__)


class ChaosType(str, Enum):
    """Types of chaos experiments."""
    LATENCY = "latency"
    ERROR = "error"
    NETWORK_PARTITION = "network_partition"
    RESOURCE_EXHAUSTION = "resource_exhaustion"
    DEPENDENCY_FAILURE = "dependency_failure"
    CLOCK_SKEW = "clock_skew"
    PROCESS_KILL = "process_kill"


class ExperimentStatus(str, Enum):
    """Status of a chaos experiment."""
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    ABORTED = "aborted"


@dataclass
class ChaosExperimentConfig:
    """Configuration for a chaos experiment."""
    name: str
    chaos_type: ChaosType
    target: str  # Service/component target
    intensity: float = 0.1  # 0.0 to 1.0
    duration_seconds: int = 60
    labels: Dict[str, str] = field(default_factory=dict)
    rollback_on_failure: bool = True


@dataclass
class ChaosExperimentResult:
    """Result of a chaos experiment."""
    experiment_id: str
    config: ChaosExperimentConfig
    status: ExperimentStatus
    start_time: datetime
    end_time: Optional[datetime] = None
    metrics_before: Dict[str, Any] = field(default_factory=dict)
    metrics_after: Dict[str, Any] = field(default_factory=dict)
    error: Optional[str] = None
    observations: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "experiment_id": self.experiment_id,
            "name": self.config.name,
            "chaos_type": self.config.chaos_type.value,
            "target": self.config.target,
            "intensity": self.config.intensity,
            "duration_seconds": self.config.duration_seconds,
            "status": self.status.value,
            "start_time": self.start_time.isoformat(),
            "end_time": self.end_time.isoformat() if self.end_time else None,
            "metrics_before": self.metrics_before,
            "metrics_after": self.metrics_after,
            "error": self.error,
            "observations": self.observations,
        }


class ChaosInjection:
    """Base class for chaos injections."""

    def __init__(self, config: ChaosExperimentConfig):
        self.config = config
        self.active = False
        self._original_functions: Dict[str, Callable] = {}

    async def inject(self) -> None:
        """Activate the chaos injection."""
        self.active = True
        await self._activate()

    async def rollback(self) -> None:
        """Rollback the chaos injection."""
        self.active = False
        await self._deactivate()

    async def _activate(self) -> None:
        """Override to implement activation logic."""
        raise NotImplementedError

    async def _deactivate(self) -> None:
        """Override to implement deactivation logic."""
        raise NotImplementedError


class LatencyInjection(ChaosInjection):
    """Injects latency into target functions."""

    def __init__(self, config: ChaosExperimentConfig, min_ms: int = 100, max_ms: int = 5000):
        super().__init__(config)
        self.min_ms = min_ms
        self.max_ms = max_ms
        self._patched_functions: Dict[str, Callable] = {}

    def patch_function(self, func: Callable, name: str = None) -> Callable:
        """Patch a function to add latency."""
        name = name or func.__name__
        original = func

        @wraps(func)
        async def async_wrapper(*args, **kwargs):
            if self.active and random.random() < self.config.intensity:
                delay = random.uniform(self.min_ms, self.max_ms) / 1000.0
                await asyncio.sleep(delay)
            return await original(*args, **kwargs)

        @wraps(func)
        def sync_wrapper(*args, **kwargs):
            if self.active and random.random() < self.config.intensity:
                delay = random.uniform(self.min_ms, self.max_ms) / 1000.0
                time.sleep(delay)
            return original(*args, **kwargs)

        if asyncio.iscoroutinefunction(func):
            self._patched_functions[name] = async_wrapper
            return async_wrapper
        else:
            self._patched_functions[name] = sync_wrapper
            return sync_wrapper

    async def _activate(self) -> None:
        logger.info(f"Latency injection activated: {self.config.name} (intensity={self.config.intensity})")

    async def _deactivate(self) -> None:
        logger.info(f"Latency injection deactivated: {self.config.name}")


class ErrorInjection(ChaosInjection):
    """Injects errors into target functions."""

    def __init__(
        self,
        config: ChaosExperimentConfig,
        error_types: List[type] = None,
        error_messages: List[str] = None,
    ):
        super().__init__(config)
        self.error_types = error_types or [Exception, ConnectionError, TimeoutError]
        self.error_messages = error_messages or [
            "Chaos injection: simulated failure",
            "Chaos injection: connection timeout",
            "Chaos injection: service unavailable",
        ]
        self._patched_functions: Dict[str, Callable] = {}

    def patch_function(self, func: Callable, name: str = None) -> Callable:
        """Patch a function to randomly raise errors."""
        name = name or func.__name__
        original = func

        @wraps(func)
        async def async_wrapper(*args, **kwargs):
            if self.active and random.random() < self.config.intensity:
                error_type = random.choice(self.error_types)
                message = random.choice(self.error_messages)
                raise error_type(message)
            return await original(*args, **kwargs)

        @wraps(func)
        def sync_wrapper(*args, **kwargs):
            if self.active and random.random() < self.config.intensity:
                error_type = random.choice(self.error_types)
                message = random.choice(self.error_messages)
                raise error_type(message)
            return original(*args, **kwargs)

        if asyncio.iscoroutinefunction(func):
            self._patched_functions[name] = async_wrapper
            return async_wrapper
        else:
            self._patched_functions[name] = sync_wrapper
            return sync_wrapper

    async def _activate(self) -> None:
        logger.info(f"Error injection activated: {self.config.name} (intensity={self.config.intensity})")

    async def _deactivate(self) -> None:
        logger.info(f"Error injection deactivated: {self.config.name}")


class NetworkPartitionInjection(ChaosInjection):
    """Simulates network partitions by blocking specific hosts."""

    def __init__(self, config: ChaosExperimentConfig, blocked_hosts: List[str] = None):
        super().__init__(config)
        self.blocked_hosts = blocked_hosts or []
        self._original_connect = None

    async def _activate(self) -> None:
        import socket
        self._original_connect = socket.socket.connect

        def blocked_connect(self, address):
            host = address[0] if isinstance(address, tuple) else address
            if self.active and random.random() < self.config.intensity:
                if any(blocked in host for blocked in self.blocked_hosts):
                    raise ConnectionRefusedError(f"Chaos injection: network partition to {host}")
            return self._original_connect(self, address)

        socket.socket.connect = blocked_connect
        logger.info(f"Network partition activated: {self.config.name} (blocked: {self.blocked_hosts})")

    async def _deactivate(self) -> None:
        import socket
        if self._original_connect:
            socket.socket.connect = self._original_connect
        logger.info(f"Network partition deactivated: {self.config.name}")


class ResourceExhaustionInjection(ChaosInjection):
    """Simulates resource exhaustion (CPU, memory, disk, file descriptors)."""

    def __init__(
        self,
        config: ChaosExperimentConfig,
        resource_type: str = "memory",
        target_usage: float = 0.9,
    ):
        super().__init__(config)
        self.resource_type = resource_type
        self.target_usage = target_usage
        self._allocated_resources = []

    async def _activate(self) -> None:
        if self.resource_type == "memory":
            # Allocate memory to simulate pressure
            import sys
            target_bytes = int(self.target_usage * 1024 * 1024 * 1024)  # GB
            chunk_size = 10 * 1024 * 1024  # 10MB chunks
            while len(self._allocated_resources) * chunk_size < target_bytes:
                self._allocated_resources.append(bytearray(chunk_size))
                await asyncio.sleep(0.01)

        elif self.resource_type == "cpu":
            # Spawn CPU-intensive tasks
            for _ in range(int(self.config.intensity * 4)):
                asyncio.create_task(self._cpu_burn())

        logger.info(f"Resource exhaustion activated: {self.config.name} ({self.resource_type})")

    async def _cpu_burn(self) -> None:
        """Burn CPU cycles."""
        while self.active:
            _ = sum(i * i for i in range(10000))
            await asyncio.sleep(0.001)

    async def _deactivate(self) -> None:
        self._allocated_resources.clear()
        logger.info(f"Resource exhaustion deactivated: {self.config.name}")


class DependencyFailureInjection(ChaosInjection):
    """Simulates downstream dependency failures."""

    def __init__(
        self,
        config: ChaosExperimentConfig,
        dependency_name: str,
        failure_mode: str = "error",  # error, timeout, slow
    ):
        super().__init__(config)
        self.dependency_name = dependency_name
        self.failure_mode = failure_mode
        self._patched_clients: Dict[str, Any] = {}

    def patch_client(self, client: Any, method_name: str) -> Any:
        """Patch a client method to simulate failures."""
        original_method = getattr(client, method_name)

        @wraps(original_method)
        async def async_wrapper(*args, **kwargs):
            if self.active and random.random() < self.config.intensity:
                if self.failure_mode == "error":
                    raise ConnectionError(f"Chaos injection: {self.dependency_name} unavailable")
                elif self.failure_mode == "timeout":
                    await asyncio.sleep(30)  # Simulate timeout
                    raise TimeoutError(f"Chaos injection: {self.dependency_name} timeout")
                elif self.failure_mode == "slow":
                    await asyncio.sleep(random.uniform(5, 15))
            return await original_method(*args, **kwargs)

        @wraps(original_method)
        def sync_wrapper(*args, **kwargs):
            if self.active and random.random() < self.config.intensity:
                if self.failure_mode == "error":
                    raise ConnectionError(f"Chaos injection: {self.dependency_name} unavailable")
                elif self.failure_mode == "timeout":
                    time.sleep(30)
                    raise TimeoutError(f"Chaos injection: {self.dependency_name} timeout")
                elif self.failure_mode == "slow":
                    time.sleep(random.uniform(5, 15))
            return original_method(*args, **kwargs)

        if asyncio.iscoroutinefunction(original_method):
            setattr(client, method_name, async_wrapper)
        else:
            setattr(client, method_name, sync_wrapper)

        self._patched_clients[method_name] = original_method
        return client

    async def _activate(self) -> None:
        logger.info(f"Dependency failure activated: {self.config.name} ({self.dependency_name})")

    async def _deactivate(self) -> None:
        # Restore original methods would need client references
        logger.info(f"Dependency failure deactivated: {self.config.name}")


class ChaosEngine:
    """
    Main chaos engineering engine for running experiments.
    """

    def __init__(self, metrics_collector=None):
        self.metrics_collector = metrics_collector
        self._experiments: Dict[str, ChaosExperimentResult] = {}
        self._active_injections: Dict[str, ChaosInjection] = {}
        self._history: List[ChaosExperimentResult] = []

    async def run_experiment(
        self,
        config: ChaosExperimentConfig,
        custom_injection: Optional[ChaosInjection] = None,
    ) -> ChaosExperimentResult:
        """Run a chaos experiment."""
        experiment_id = str(uuid.uuid4())
        start_time = datetime.now(timezone.utc)

        # Collect baseline metrics
        metrics_before = {}
        if self.metrics_collector:
            metrics_before = self.metrics_collector.get_memory_metrics()

        # Create injection
        if custom_injection:
            injection = custom_injection
        else:
            injection = self._create_injection(config)

        result = ChaosExperimentResult(
            experiment_id=experiment_id,
            config=config,
            status=ExperimentStatus.RUNNING,
            start_time=start_time,
            metrics_before=metrics_before,
        )

        self._experiments[experiment_id] = result
        self._active_injections[experiment_id] = injection

        try:
            # Activate injection
            await injection.inject()

            # Run for duration
            await asyncio.sleep(config.duration_seconds)

            # Collect post-experiment metrics
            metrics_after = {}
            if self.metrics_collector:
                metrics_after = self.metrics_collector.get_memory_metrics()

            # Rollback
            await injection.rollback()

            result.status = ExperimentStatus.COMPLETED
            result.end_time = datetime.now(timezone.utc)
            result.metrics_after = metrics_after
            result.observations.append(f"Experiment completed successfully after {config.duration_seconds}s")

        except Exception as e:
            result.status = ExperimentStatus.FAILED
            result.end_time = datetime.now(timezone.utc)
            result.error = str(e)
            logger.error(f"Chaos experiment failed: {e}")

            # Attempt rollback
            if config.rollback_on_failure:
                try:
                    await injection.rollback()
                except Exception as rollback_error:
                    result.observations.append(f"Rollback failed: {rollback_error}")

        finally:
            # Cleanup
            self._active_injections.pop(experiment_id, None)
            self._history.append(result)

        return result

    def _create_injection(self, config: ChaosExperimentConfig) -> ChaosInjection:
        """Create appropriate injection based on chaos type."""
        if config.chaos_type == ChaosType.LATENCY:
            return LatencyInjection(config)
        elif config.chaos_type == ChaosType.ERROR:
            return ErrorInjection(config)
        elif config.chaos_type == ChaosType.NETWORK_PARTITION:
            return NetworkPartitionInjection(config)
        elif config.chaos_type == ChaosType.RESOURCE_EXHAUSTION:
            return ResourceExhaustionInjection(config)
        elif config.chaos_type == ChaosType.DEPENDENCY_FAILURE:
            return DependencyFailureInjection(config, config.target)
        else:
            raise ValueError(f"Unknown chaos type: {config.chaos_type}")

    async def abort_experiment(self, experiment_id: str) -> bool:
        """Abort a running experiment."""
        if experiment_id not in self._active_injections:
            return False

        injection = self._active_injections[experiment_id]
        result = self._experiments.get(experiment_id)

        try:
            await injection.rollback()
            if result:
                result.status = ExperimentStatus.ABORTED
                result.end_time = datetime.now(timezone.utc)
                result.observations.append("Experiment aborted by user")
            return True
        except Exception as e:
            logger.error(f"Failed to abort experiment: {e}")
            return False

    def get_experiment(self, experiment_id: str) -> Optional[ChaosExperimentResult]:
        """Get experiment result by ID."""
        return self._experiments.get(experiment_id)

    def get_active_experiments(self) -> List[ChaosExperimentResult]:
        """Get all currently running experiments."""
        return [
            r for r in self._experiments.values()
            if r.status == ExperimentStatus.RUNNING
        ]

    def get_history(self, limit: int = 100) -> List[ChaosExperimentResult]:
        """Get experiment history."""
        return self._history[-limit:]

    @asynccontextmanager
    async def experiment_context(self, config: ChaosExperimentConfig):
        """Context manager for running experiments."""
        result = await self.run_experiment(config)
        try:
            yield result
        finally:
            if result.status == ExperimentStatus.RUNNING:
                await self.abort_experiment(result.experiment_id)


# Global chaos engine
_chaos_engine: Optional[ChaosEngine] = None


def get_chaos_engine() -> ChaosEngine:
    """Get the global chaos engine."""
    global _chaos_engine
    if _chaos_engine is None:
        _chaos_engine = ChaosEngine()
    return _chaos_engine


def set_chaos_engine(engine: ChaosEngine) -> None:
    """Set the global chaos engine."""
    global _chaos_engine
    _chaos_engine = engine