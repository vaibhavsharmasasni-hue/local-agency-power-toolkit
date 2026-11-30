"""
Metrics Collection - Kilo Area 1
Provides Prometheus-compatible metrics with counters, histograms, and gauges.
"""

import asyncio
import threading
import time
from collections import defaultdict
from collections.abc import Callable
from contextlib import asynccontextmanager
from dataclasses import dataclass
from functools import wraps
from typing import Any

try:
    from prometheus_client import (
        CollectorRegistry,
        Counter,
        Gauge,
        Histogram,
        generate_latest,
    )
    PROMETHEUS_AVAILABLE = True
except ImportError:
    PROMETHEUS_AVAILABLE = False
    Counter = Histogram = Gauge = CollectorRegistry = generate_latest = None


@dataclass
class MetricLabels:
    """Standard labels for metrics."""
    service: str = "telephony-api"
    environment: str = "development"
    version: str = "1.0.0"


class InMemoryMetrics:
    """Fallback in-memory metrics when Prometheus is not available."""

    def __init__(self):
        self._counters: dict[str, float] = defaultdict(float)
        self._histograms: dict[str, list] = defaultdict(list)
        self._gauges: dict[str, float] = {}
        self._lock = threading.Lock()

    def increment(self, name: str, labels: dict[str, str], value: float = 1.0) -> None:
        key = self._make_key(name, labels)
        with self._lock:
            self._counters[key] += value

    def observe(self, name: str, labels: dict[str, str], value: float) -> None:
        key = self._make_key(name, labels)
        with self._lock:
            self._histograms[key].append(value)

    def set_gauge(self, name: str, labels: dict[str, str], value: float) -> None:
        key = self._make_key(name, labels)
        with self._lock:
            self._gauges[key] = value

    def get_metrics(self) -> dict[str, Any]:
        with self._lock:
            return {
                "counters": dict(self._counters),
                "histograms": {k: {"count": len(v), "sum": sum(v), "avg": sum(v)/len(v) if v else 0}
                               for k, v in self._histograms.items()},
                "gauges": dict(self._gauges),
            }

    def _make_key(self, name: str, labels: dict[str, str]) -> str:
        label_str = ",".join(f"{k}={v}" for k, v in sorted(labels.items()))
        return f"{name}{{{label_str}}}"


class MetricsCollector:
    """
    Unified metrics collector supporting both Prometheus and in-memory backends.
    """

    def __init__(
        self,
        labels: MetricLabels | None = None,
        use_prometheus: bool = True,
        registry: Any | None = None,
    ):
        self.labels = labels or MetricLabels()
        self.use_prometheus = use_prometheus and PROMETHEUS_AVAILABLE
        self.registry = registry or (CollectorRegistry() if self.use_prometheus else None)

        # Prometheus metrics
        self._prom_counters: dict[str, Counter] = {}
        self._prom_histograms: dict[str, Histogram] = {}
        self._prom_gauges: dict[str, Gauge] = {}

        # In-memory fallback
        self._memory = InMemoryMetrics()

        # Standard metrics
        self._init_standard_metrics()

    def _init_standard_metrics(self) -> None:
        """Initialize standard application metrics."""
        # HTTP metrics
        self.counter("http_requests_total", "Total HTTP requests", ["method", "endpoint", "status"])
        self.histogram("http_request_duration_seconds", "HTTP request duration", ["method", "endpoint"])

        # Business metrics
        self.counter("calls_total", "Total calls", ["direction", "status"])
        self.histogram("call_duration_seconds", "Call duration", ["direction"])
        self.counter("campaigns_total", "Total campaigns", ["status"])
        self.counter("consent_checks_total", "Total consent checks", ["result"])
        self.counter("scheduler_jobs_total", "Total scheduler jobs", ["type", "status"])
        self.histogram("scheduler_job_duration_seconds", "Scheduler job duration", ["type"])
        self.counter("followup_tasks_total", "Total follow-up tasks", ["status"])
        self.counter("webhook_deliveries_total", "Total webhook deliveries", ["status"])

        # System metrics
        self.gauge("active_workers", "Active scheduler workers")
        self.gauge("pending_jobs", "Pending jobs in queue")
        self.gauge("db_connections", "Active database connections")
        self.gauge("cache_hit_ratio", "Cache hit ratio")

    def _get_labels(self, labels: dict[str, str]) -> dict[str, str]:
        """Merge standard labels with provided labels."""
        return {
            "service": self.labels.service,
            "environment": self.labels.environment,
            "version": self.labels.version,
            **labels,
        }

    def counter(self, name: str, description: str, label_names: list) -> Any:
        """Create or get a counter metric."""
        if self.use_prometheus:
            if name not in self._prom_counters:
                self._prom_counters[name] = Counter(
                    name, description, label_names, registry=self.registry
                )
            return self._prom_counters[name]
        return self._memory

    def histogram(self, name: str, description: str, label_names: list, buckets: list = None) -> Any:
        """Create or get a histogram metric."""
        if self.use_prometheus:
            if name not in self._prom_histograms:
                self._prom_histograms[name] = Histogram(
                    name, description, label_names, buckets=buckets, registry=self.registry
                )
            return self._prom_histograms[name]
        return self._memory

    def gauge(self, name: str, description: str, label_names: list = None) -> Any:
        """Create or get a gauge metric."""
        if self.use_prometheus:
            if name not in self._prom_gauges:
                self._prom_gauges[name] = Gauge(
                    name, description, label_names or [], registry=self.registry
                )
            return self._prom_gauges[name]
        return self._memory

    def increment(self, name: str, labels: dict[str, str], value: float = 1.0) -> None:
        """Increment a counter."""
        merged_labels = self._get_labels(labels)
        if self.use_prometheus:
            metric = self._prom_counters.get(name)
            if metric:
                metric.labels(**merged_labels).inc(value)
        else:
            self._memory.increment(name, merged_labels, value)

    def observe(self, name: str, labels: dict[str, str], value: float) -> None:
        """Observe a histogram value."""
        merged_labels = self._get_labels(labels)
        if self.use_prometheus:
            metric = self._prom_histograms.get(name)
            if metric:
                metric.labels(**merged_labels).observe(value)
        else:
            self._memory.observe(name, merged_labels, value)

    def set_gauge(self, name: str, labels: dict[str, str], value: float) -> None:
        """Set a gauge value."""
        merged_labels = self._get_labels(labels)
        if self.use_prometheus:
            metric = self._prom_gauges.get(name)
            if metric:
                if merged_labels:
                    metric.labels(**merged_labels).set(value)
                else:
                    metric.set(value)
        else:
            self._memory.set_gauge(name, merged_labels, value)

    @asynccontextmanager
    async def timer(self, name: str, labels: dict[str, str]):
        """Context manager to time an operation."""
        start = time.perf_counter()
        try:
            yield
        finally:
            duration = time.perf_counter() - start
            self.observe(name, labels, duration)

    def time_function(self, name: str, labels: dict[str, str] = None):
        """Decorator to time a function."""
        def decorator(func: Callable) -> Callable:
            @wraps(func)
            async def async_wrapper(*args, **kwargs):
                merged = self._get_labels(labels or {})
                start = time.perf_counter()
                try:
                    return await func(*args, **kwargs)
                finally:
                    duration = time.perf_counter() - start
                    self.observe(name, merged, duration)

            @wraps(func)
            def sync_wrapper(*args, **kwargs):
                merged = self._get_labels(labels or {})
                start = time.perf_counter()
                try:
                    return func(*args, **kwargs)
                finally:
                    duration = time.perf_counter() - start
                    self.observe(name, merged, duration)

            if asyncio.iscoroutinefunction(func):
                return async_wrapper
            return sync_wrapper
        return decorator

    def get_prometheus_metrics(self) -> bytes:
        """Get Prometheus-formatted metrics."""
        if self.use_prometheus:
            return generate_latest(self.registry)
        return b"# Prometheus not available\n"

    def get_memory_metrics(self) -> dict[str, Any]:
        """Get in-memory metrics."""
        return self._memory.get_metrics()


# Global metrics collector
_metrics_collector: MetricsCollector | None = None


def get_metrics_collector() -> MetricsCollector:
    """Get the global metrics collector."""
    global _metrics_collector
    if _metrics_collector is None:
        _metrics_collector = MetricsCollector()
    return _metrics_collector


def set_metrics_collector(collector: MetricsCollector) -> None:
    """Set the global metrics collector."""
    global _metrics_collector
    _metrics_collector = collector


# Convenience functions
def increment_counter(name: str, labels: dict[str, str], value: float = 1.0) -> None:
    """Increment a counter using global collector."""
    get_metrics_collector().increment(name, labels, value)


def observe_histogram(name: str, labels: dict[str, str], value: float) -> None:
    """Observe a histogram using global collector."""
    get_metrics_collector().observe(name, labels, value)


def set_gauge_value(name: str, labels: dict[str, str], value: float) -> None:
    """Set a gauge using global collector."""
    get_metrics_collector().set_gauge(name, labels, value)