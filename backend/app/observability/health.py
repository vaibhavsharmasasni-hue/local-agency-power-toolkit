"""
Health Checks - Kilo Area 1
Provides comprehensive health checking for all system components.
"""

import asyncio
import time
from typing import Dict, Any, List, Optional, Callable, Awaitable
from dataclasses import dataclass, field
from enum import Enum
from datetime import datetime, timezone
import logging

logger = logging.getLogger(__name__)


class HealthStatus(str, Enum):
    """Health check status levels."""
    HEALTHY = "healthy"
    DEGRADED = "degraded"
    UNHEALTHY = "unhealthy"
    UNKNOWN = "unknown"


@dataclass
class HealthCheckResult:
    """Result of a single health check."""
    name: str
    status: HealthStatus
    message: str = ""
    details: Dict[str, Any] = field(default_factory=dict)
    duration_ms: float = 0.0
    timestamp: datetime = field(default_factory=lambda: datetime.now(timezone.utc))

    def to_dict(self) -> Dict[str, Any]:
        return {
            "name": self.name,
            "status": self.status.value,
            "message": self.message,
            "details": self.details,
            "duration_ms": self.duration_ms,
            "timestamp": self.timestamp.isoformat(),
        }


@dataclass
class SystemHealth:
    """Overall system health status."""
    status: HealthStatus
    checks: List[HealthCheckResult]
    version: str = "1.0.0"
    uptime_seconds: float = 0.0

    @property
    def is_healthy(self) -> bool:
        return self.status == HealthStatus.HEALTHY

    def to_dict(self) -> Dict[str, Any]:
        return {
            "status": self.status.value,
            "version": self.version,
            "uptime_seconds": self.uptime_seconds,
            "checks": [c.to_dict() for c in self.checks],
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }


class HealthCheck:
    """Base class for health checks."""

    def __init__(self, name: str, timeout: float = 5.0, critical: bool = True):
        self.name = name
        self.timeout = timeout
        self.critical = critical

    async def run(self) -> HealthCheckResult:
        """Run the health check."""
        start = time.perf_counter()
        try:
            result = await asyncio.wait_for(self._check(), timeout=self.timeout)
            duration = (time.perf_counter() - start) * 1000
            result.duration_ms = duration
            return result
        except asyncio.TimeoutError:
            duration = (time.perf_counter() - start) * 1000
            return HealthCheckResult(
                name=self.name,
                status=HealthStatus.UNHEALTHY,
                message=f"Health check timed out after {self.timeout}s",
                duration_ms=duration,
            )
        except Exception as e:
            duration = (time.perf_counter() - start) * 1000
            return HealthCheckResult(
                name=self.name,
                status=HealthStatus.UNHEALTHY,
                message=f"Health check failed: {str(e)}",
                duration_ms=duration,
            )

    async def _check(self) -> HealthCheckResult:
        """Override this method to implement the actual check."""
        raise NotImplementedError


class DatabaseHealthCheck(HealthCheck):
    """Health check for database connectivity."""

    def __init__(self, get_session_func: Callable, timeout: float = 5.0):
        super().__init__("database", timeout, critical=True)
        self.get_session_func = get_session_func

    async def _check(self) -> HealthCheckResult:
        try:
            async for session in self.get_session_func():
                # Simple query to verify connection
                from sqlalchemy import text
                await session.execute(text("SELECT 1"))
                await session.commit()
                return HealthCheckResult(
                    name=self.name,
                    status=HealthStatus.HEALTHY,
                    message="Database connection successful",
                )
        except Exception as e:
            return HealthCheckResult(
                name=self.name,
                status=HealthStatus.UNHEALTHY,
                message=f"Database connection failed: {str(e)}",
            )

        return HealthCheckResult(
            name=self.name,
            status=HealthStatus.UNHEALTHY,
            message="No database session available",
        )


class RedisHealthCheck(HealthCheck):
    """Health check for Redis connectivity."""

    def __init__(self, redis_client, timeout: float = 3.0):
        super().__init__("redis", timeout, critical=False)
        self.redis_client = redis_client

    async def _check(self) -> HealthCheckResult:
        try:
            if self.redis_client is None:
                return HealthCheckResult(
                    name=self.name,
                    status=HealthStatus.UNKNOWN,
                    message="Redis client not configured",
                )

            await self.redis_client.ping()
            info = await self.redis_client.info()
            return HealthCheckResult(
                name=self.name,
                status=HealthStatus.HEALTHY,
                message="Redis connection successful",
                details={
                    "version": info.get("redis_version"),
                    "connected_clients": info.get("connected_clients"),
                    "used_memory_human": info.get("used_memory_human"),
                },
            )
        except Exception as e:
            return HealthCheckResult(
                name=self.name,
                status=HealthStatus.UNHEALTHY,
                message=f"Redis connection failed: {str(e)}",
            )


class HTTPHealthCheck(HealthCheck):
    """Health check for external HTTP services."""

    def __init__(
        self,
        name: str,
        url: str,
        expected_status: int = 200,
        timeout: float = 5.0,
        critical: bool = False,
    ):
        super().__init__(name, timeout, critical)
        self.url = url
        self.expected_status = expected_status

    async def _check(self) -> HealthCheckResult:
        try:
            import httpx
            async with httpx.AsyncClient(timeout=self.timeout) as client:
                response = await client.get(self.url)
                if response.status_code == self.expected_status:
                    return HealthCheckResult(
                        name=self.name,
                        status=HealthStatus.HEALTHY,
                        message=f"HTTP check passed: {response.status_code}",
                        details={"status_code": response.status_code},
                    )
                else:
                    return HealthCheckResult(
                        name=self.name,
                        status=HealthStatus.DEGRADED,
                        message=f"HTTP check returned unexpected status: {response.status_code}",
                        details={"status_code": response.status_code, "expected": self.expected_status},
                    )
        except Exception as e:
            return HealthCheckResult(
                name=self.name,
                status=HealthStatus.UNHEALTHY,
                message=f"HTTP check failed: {str(e)}",
            )


class DiskSpaceHealthCheck(HealthCheck):
    """Health check for disk space."""

    def __init__(
        self,
        path: str = "/",
        warning_threshold: float = 0.8,
        critical_threshold: float = 0.95,
        timeout: float = 2.0,
    ):
        super().__init__("disk_space", timeout, critical=True)
        self.path = path
        self.warning_threshold = warning_threshold
        self.critical_threshold = critical_threshold

    async def _check(self) -> HealthCheckResult:
        try:
            import shutil
            total, used, free = shutil.disk_usage(self.path)
            usage_ratio = used / total

            if usage_ratio >= self.critical_threshold:
                status = HealthStatus.UNHEALTHY
                message = f"Critical disk usage: {usage_ratio:.1%}"
            elif usage_ratio >= self.warning_threshold:
                status = HealthStatus.DEGRADED
                message = f"High disk usage: {usage_ratio:.1%}"
            else:
                status = HealthStatus.HEALTHY
                message = f"Disk usage normal: {usage_ratio:.1%}"

            return HealthCheckResult(
                name=self.name,
                status=status,
                message=message,
                details={
                    "total_bytes": total,
                    "used_bytes": used,
                    "free_bytes": free,
                    "usage_ratio": usage_ratio,
                    "path": self.path,
                },
            )
        except Exception as e:
            return HealthCheckResult(
                name=self.name,
                status=HealthStatus.UNHEALTHY,
                message=f"Disk check failed: {str(e)}",
            )


class MemoryHealthCheck(HealthCheck):
    """Health check for memory usage."""

    def __init__(
        self,
        warning_threshold: float = 0.8,
        critical_threshold: float = 0.95,
        timeout: float = 2.0,
    ):
        super().__init__("memory", timeout, critical=False)
        self.warning_threshold = warning_threshold
        self.critical_threshold = critical_threshold

    async def _check(self) -> HealthCheckResult:
        try:
            import psutil
            mem = psutil.virtual_memory()
            usage_ratio = mem.percent / 100.0

            if usage_ratio >= self.critical_threshold:
                status = HealthStatus.UNHEALTHY
                message = f"Critical memory usage: {usage_ratio:.1%}"
            elif usage_ratio >= self.warning_threshold:
                status = HealthStatus.DEGRADED
                message = f"High memory usage: {usage_ratio:.1%}"
            else:
                status = HealthStatus.HEALTHY
                message = f"Memory usage normal: {usage_ratio:.1%}"

            return HealthCheckResult(
                name=self.name,
                status=status,
                message=message,
                details={
                    "total_bytes": mem.total,
                    "available_bytes": mem.available,
                    "used_bytes": mem.used,
                    "usage_ratio": usage_ratio,
                },
            )
        except ImportError:
            return HealthCheckResult(
                name=self.name,
                status=HealthStatus.UNKNOWN,
                message="psutil not available",
            )
        except Exception as e:
            return HealthCheckResult(
                name=self.name,
                status=HealthStatus.UNHEALTHY,
                message=f"Memory check failed: {str(e)}",
            )


class SchedulerHealthCheck(HealthCheck):
    """Health check for scheduler queue."""

    def __init__(self, get_session_func: Callable, timeout: float = 3.0):
        super().__init__("scheduler", timeout, critical=True)
        self.get_session_func = get_session_func

    async def _check(self) -> HealthCheckResult:
        try:
            async for session in self.get_session_func():
                from sqlalchemy import select, func
                from backend.app.models.scheduler import ScheduledJob, JobStatus

                # Check for stuck jobs
                stuck_result = await session.execute(
                    select(func.count(ScheduledJob.id)).where(
                        ScheduledJob.status == JobStatus.RUNNING,
                        ScheduledJob.started_at < datetime.now(timezone.utc) - timedelta(minutes=10)
                    )
                )
                stuck_count = stuck_result.scalar() or 0

                # Check pending queue depth
                pending_result = await session.execute(
                    select(func.count(ScheduledJob.id)).where(
                        ScheduledJob.status == JobStatus.PENDING
                    )
                )
                pending_count = pending_result.scalar() or 0

                # Check failed jobs in last hour
                failed_result = await session.execute(
                    select(func.count(ScheduledJob.id)).where(
                        ScheduledJob.status == JobStatus.FAILED,
                        ScheduledJob.updated_at > datetime.now(timezone.utc) - timedelta(hours=1)
                    )
                )
                failed_count = failed_result.scalar() or 0

                details = {
                    "stuck_jobs": stuck_count,
                    "pending_jobs": pending_count,
                    "recent_failed_jobs": failed_count,
                }

                if stuck_count > 0:
                    return HealthCheckResult(
                        name=self.name,
                        status=HealthStatus.DEGRADED,
                        message=f"Scheduler has {stuck_count} stuck jobs",
                        details=details,
                    )

                if failed_count > 100:
                    return HealthCheckResult(
                        name=self.name,
                        status=HealthStatus.DEGRADED,
                        message=f"High failure rate: {failed_count} failed jobs in last hour",
                        details=details,
                    )

                return HealthCheckResult(
                    name=self.name,
                    status=HealthStatus.HEALTHY,
                    message="Scheduler operating normally",
                    details=details,
                )
        except Exception as e:
            return HealthCheckResult(
                name=self.name,
                status=HealthStatus.UNHEALTHY,
                message=f"Scheduler check failed: {str(e)}",
            )


class HealthChecker:
    """
    Main health checker that runs all registered checks.
    """

    def __init__(self, version: str = "1.0.0"):
        self.version = version
        self._checks: List[HealthCheck] = []
        self._start_time = time.time()
        self._last_result: Optional[SystemHealth] = None

    def add_check(self, check: HealthCheck) -> None:
        """Add a health check."""
        self._checks.append(check)

    def remove_check(self, name: str) -> bool:
        """Remove a health check by name."""
        for i, check in enumerate(self._checks):
            if check.name == name:
                self._checks.pop(i)
                return True
        return False

    async def run_checks(self, include_non_critical: bool = True) -> SystemHealth:
        """Run all health checks."""
        checks_to_run = [
            c for c in self._checks
            if include_non_critical or c.critical
        ]

        results = await asyncio.gather(
            *[check.run() for check in checks_to_run],
            return_exceptions=True
        )

        processed_results = []
        for result in results:
            if isinstance(result, HealthCheckResult):
                processed_results.append(result)
            elif isinstance(result, Exception):
                logger.error(f"Health check error: {result}")

        # Determine overall status
        overall_status = HealthStatus.HEALTHY
        for result in processed_results:
            if result.status == HealthStatus.UNHEALTHY and any(c.critical for c in checks_to_run if c.name == result.name):
                overall_status = HealthStatus.UNHEALTHY
                break
            elif result.status == HealthStatus.DEGRADED and overall_status == HealthStatus.HEALTHY:
                overall_status = HealthStatus.DEGRADED

        health = SystemHealth(
            status=overall_status,
            checks=processed_results,
            version=self.version,
            uptime_seconds=time.time() - self._start_time,
        )

        self._last_result = health
        return health

    async def get_liveness(self) -> SystemHealth:
        """Liveness probe - only critical checks."""
        return await self.run_checks(include_non_critical=False)

    async def get_readiness(self) -> SystemHealth:
        """Readiness probe - all checks."""
        return await self.run_checks(include_non_critical=True)

    def get_cached_result(self) -> Optional[SystemHealth]:
        """Get the last health check result."""
        return self._last_result


# Global health checker
_health_checker: Optional[HealthChecker] = None


def get_health_checker() -> HealthChecker:
    """Get the global health checker."""
    global _health_checker
    if _health_checker is None:
        _health_checker = HealthChecker()
    return _health_checker


def set_health_checker(checker: HealthChecker) -> None:
    """Set the global health checker."""
    global _health_checker
    _health_checker = checker


async def setup_health_checks(
    get_db_session_func: Callable,
    redis_client=None,
    version: str = "1.0.0",
) -> HealthChecker:
    """Setup standard health checks."""
    checker = HealthChecker(version)

    # Database
    checker.add_check(DatabaseHealthCheck(get_db_session_func))

    # Redis (if available)
    if redis_client:
        checker.add_check(RedisHealthCheck(redis_client))

    # Disk space
    checker.add_check(DiskSpaceHealthCheck())

    # Memory
    checker.add_check(MemoryHealthCheck())

    # Scheduler
    checker.add_check(SchedulerHealthCheck(get_db_session_func))

    # External services (examples)
    # checker.add_check(HTTPHealthCheck("twilio", "https://api.twilio.com/health", critical=False))

    set_health_checker(checker)
    return checker


# For timedelta
from datetime import timedelta