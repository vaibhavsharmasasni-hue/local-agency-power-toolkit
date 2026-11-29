"""
Distributed Tracing - Kilo Area 1
Provides OpenTelemetry-compatible tracing with context propagation.
"""

import uuid
import time
from typing import Optional, Dict, Any, List
from dataclasses import dataclass, field
from contextvars import ContextVar
from contextlib import contextmanager
from threading import Lock
import json


# Context variables for trace propagation
trace_id_var: ContextVar[Optional[str]] = ContextVar("trace_id", default=None)
span_id_var: ContextVar[Optional[str]] = ContextVar("span_id", default=None)
parent_span_id_var: ContextVar[Optional[str]] = ContextVar("parent_span_id", default=None)
trace_flags_var: ContextVar[int] = ContextVar("trace_flags", default=0)


@dataclass
class Span:
    """Represents a single span in a trace."""
    trace_id: str
    span_id: str
    parent_span_id: Optional[str]
    name: str
    start_time: float
    end_time: Optional[float] = None
    attributes: Dict[str, Any] = field(default_factory=dict)
    events: List[Dict[str, Any]] = field(default_factory=list)
    status: str = "OK"
    status_message: str = ""

    def end(self, status: str = "OK", message: str = "") -> None:
        """End the span."""
        self.end_time = time.time()
        self.status = status
        self.status_message = message

    def set_attribute(self, key: str, value: Any) -> None:
        """Set a span attribute."""
        self.attributes[key] = value

    def add_event(self, name: str, attributes: Dict[str, Any] = None) -> None:
        """Add an event to the span."""
        self.events.append({
            "name": name,
            "timestamp": time.time(),
            "attributes": attributes or {},
        })

    def duration_ms(self) -> float:
        """Get span duration in milliseconds."""
        end = self.end_time or time.time()
        return (end - self.start_time) * 1000

    def to_dict(self) -> Dict[str, Any]:
        """Convert span to dictionary."""
        return {
            "trace_id": self.trace_id,
            "span_id": self.span_id,
            "parent_span_id": self.parent_span_id,
            "name": self.name,
            "start_time": self.start_time,
            "end_time": self.end_time,
            "duration_ms": self.duration_ms(),
            "attributes": self.attributes,
            "events": self.events,
            "status": self.status,
            "status_message": self.status_message,
        }


@dataclass
class Trace:
    """Represents a complete trace with multiple spans."""
    trace_id: str
    spans: List[Span] = field(default_factory=list)

    def add_span(self, span: Span) -> None:
        self.spans.append(span)

    def get_root_span(self) -> Optional[Span]:
        """Get the root span (no parent)."""
        for span in self.spans:
            if span.parent_span_id is None:
                return span
        return None

    def to_dict(self) -> Dict[str, Any]:
        return {
            "trace_id": self.trace_id,
            "span_count": len(self.spans),
            "spans": [s.to_dict() for s in self.spans],
        }


class InMemoryTracer:
    """In-memory tracer for development and testing."""

    def __init__(self, service_name: str = "telephony-api"):
        self.service_name = service_name
        self._traces: Dict[str, Trace] = {}
        self._lock = Lock()
        self._sampling_rate = 1.0  # Sample 100% by default

    def start_span(
        self,
        name: str,
        trace_id: Optional[str] = None,
        parent_span_id: Optional[str] = None,
        attributes: Dict[str, Any] = None,
    ) -> Span:
        """Start a new span."""
        trace_id = trace_id or str(uuid.uuid4())
        span_id = str(uuid.uuid4())[:16]

        span = Span(
            trace_id=trace_id,
            span_id=span_id,
            parent_span_id=parent_span_id,
            name=name,
            start_time=time.time(),
            attributes=attributes or {},
        )

        with self._lock:
            if trace_id not in self._traces:
                self._traces[trace_id] = Trace(trace_id=trace_id)
            self._traces[trace_id].add_span(span)

        return span

    def get_trace(self, trace_id: str) -> Optional[Trace]:
        """Get a trace by ID."""
        with self._lock:
            return self._traces.get(trace_id)

    def get_all_traces(self) -> List[Trace]:
        """Get all traces."""
        with self._lock:
            return list(self._traces.values())

    def clear(self) -> None:
        """Clear all traces."""
        with self._lock:
            self._traces.clear()

    def set_sampling_rate(self, rate: float) -> None:
        """Set sampling rate (0.0 to 1.0)."""
        self._sampling_rate = max(0.0, min(1.0, rate))

    def should_sample(self) -> bool:
        """Check if a trace should be sampled."""
        import random
        return random.random() < self._sampling_rate


class Tracer:
    """
    Main tracer interface supporting both in-memory and OpenTelemetry backends.
    """

    def __init__(
        self,
        service_name: str = "telephony-api",
        use_otel: bool = False,
        otel_endpoint: str = None,
    ):
        self.service_name = service_name
        self.use_otel = use_otel
        self._memory_tracer = InMemoryTracer(service_name)
        self._otel_tracer = None

        if use_otel:
            self._init_otel(otel_endpoint)

    def _init_otel(self, endpoint: str) -> None:
        """Initialize OpenTelemetry tracer."""
        try:
            from opentelemetry import trace
            from opentelemetry.sdk.trace import TracerProvider
            from opentelemetry.sdk.trace.export import BatchSpanProcessor
            from opentelemetry.exporter.otlp.proto.grpc.trace_exporter import OTLPSpanExporter
            from opentelemetry.sdk.resources import Resource, SERVICE_NAME

            provider = TracerProvider(
                resource=Resource.create({SERVICE_NAME: self.service_name})
            )

            if endpoint:
                exporter = OTLPSpanExporter(endpoint=endpoint)
                provider.add_span_processor(BatchSpanProcessor(exporter))

            trace.set_tracer_provider(provider)
            self._otel_tracer = trace.get_tracer(self.service_name)
        except ImportError:
            # OpenTelemetry not available, fall back to in-memory
            self.use_otel = False

    def start_span(
        self,
        name: str,
        trace_id: Optional[str] = None,
        parent_span_id: Optional[str] = None,
        attributes: Dict[str, Any] = None,
        kind: str = "INTERNAL",
    ) -> Span:
        """Start a new span."""
        if self.use_otel and self._otel_tracer:
            # Use OpenTelemetry
            from opentelemetry.trace import SpanContext, TraceFlags, NonRecordingSpan
            from opentelemetry.trace.propagation import set_span_in_context

            # Create or use existing trace context
            if trace_id:
                span_context = SpanContext(
                    trace_id=int(trace_id, 16),
                    span_id=int(parent_span_id or "0", 16),
                    is_remote=False,
                    trace_flags=TraceFlags(0x01),
                )
                ctx = set_span_in_context(NonRecordingSpan(span_context))
            else:
                ctx = None

            otel_span = self._otel_tracer.start_span(name, context=ctx, kind=kind)
            if attributes:
                for k, v in attributes.items():
                    otel_span.set_attribute(k, str(v))

            # Wrap in our Span interface
            return _OtelSpanWrapper(otel_span)

        return self._memory_tracer.start_span(name, trace_id, parent_span_id, attributes)

    @contextmanager
    def span(
        self,
        name: str,
        trace_id: Optional[str] = None,
        parent_span_id: Optional[str] = None,
        attributes: Dict[str, Any] = None,
    ):
        """Context manager for automatic span management."""
        span = self.start_span(name, trace_id, parent_span_id, attributes)
        try:
            yield span
        except Exception as e:
            span.end("ERROR", str(e))
            raise
        else:
            span.end()

    def get_trace(self, trace_id: str) -> Optional[Trace]:
        """Get a trace by ID."""
        return self._memory_tracer.get_trace(trace_id)

    def get_all_traces(self) -> List[Trace]:
        """Get all traces."""
        return self._memory_tracer.get_all_traces()

    def clear(self) -> None:
        """Clear all traces."""
        self._memory_tracer.clear()

    def set_sampling_rate(self, rate: float) -> None:
        """Set sampling rate."""
        self._memory_tracer.set_sampling_rate(rate)


class _OtelSpanWrapper(Span):
    """Wrapper to make OpenTelemetry span compatible with our interface."""

    def __init__(self, otel_span):
        from opentelemetry.trace import SpanContext
        ctx = otel_span.get_span_context()
        super().__init__(
            trace_id=format(ctx.trace_id, "032x"),
            span_id=format(ctx.span_id, "016x"),
            parent_span_id=None,
            name=otel_span.name,
            start_time=time.time(),
        )
        self._otel_span = otel_span

    def end(self, status: str = "OK", message: str = "") -> None:
        if status == "ERROR":
            self._otel_span.set_status(
                status.__class__.Status(
                    status.__class__.StatusCode.ERROR,
                    message
                )
            )
        self._otel_span.end()
        super().end(status, message)

    def set_attribute(self, key: str, value: Any) -> None:
        self._otel_span.set_attribute(key, str(value))
        super().set_attribute(key, value)

    def add_event(self, name: str, attributes: Dict[str, Any] = None) -> None:
        self._otel_span.add_event(name, attributes or {})
        super().add_event(name, attributes)


def get_current_trace_id() -> Optional[str]:
    """Get the current trace ID from context."""
    return trace_id_var.get()


def get_current_span_id() -> Optional[str]:
    """Get the current span ID from context."""
    return span_id_var.get()


def set_trace_context(
    trace_id: Optional[str] = None,
    span_id: Optional[str] = None,
    parent_span_id: Optional[str] = None,
) -> Dict[str, str]:
    """Set trace context variables. Returns the context dict."""
    ctx = {}
    if trace_id:
        trace_id_var.set(trace_id)
        ctx["trace_id"] = trace_id
    if span_id:
        span_id_var.set(span_id)
        ctx["span_id"] = span_id
    if parent_span_id:
        parent_span_id_var.set(parent_span_id)
        ctx["parent_span_id"] = parent_span_id
    return ctx


def extract_trace_context(headers: Dict[str, str]) -> Dict[str, str]:
    """Extract trace context from HTTP headers (W3C trace-context format)."""
    ctx = {}

    # W3C traceparent header
    traceparent = headers.get("traceparent") or headers.get("Traceparent")
    if traceparent:
        parts = traceparent.split("-")
        if len(parts) >= 3:
            ctx["trace_id"] = parts[1]
            ctx["span_id"] = parts[2]

    # tracestate header
    tracestate = headers.get("tracestate") or headers.get("Tracestate")
    if tracestate:
        ctx["tracestate"] = tracestate

    return ctx


def inject_trace_context(headers: Dict[str, str]) -> Dict[str, str]:
    """Inject current trace context into HTTP headers."""
    trace_id = get_current_trace_id()
    span_id = get_current_span_id()

    if trace_id and span_id:
        headers["traceparent"] = f"00-{trace_id}-{span_id}-01"

    return headers


# Global tracer
_tracer: Optional[Tracer] = None


def get_tracer() -> Tracer:
    """Get the global tracer."""
    global _tracer
    if _tracer is None:
        _tracer = Tracer()
    return _tracer


def set_tracer(tracer: Tracer) -> None:
    """Set the global tracer."""
    global _tracer
    _tracer = tracer


def setup_tracing(
    service_name: str = "telephony-api",
    use_otel: bool = False,
    otel_endpoint: str = None,
) -> Tracer:
    """Setup and return the global tracer."""
    tracer = Tracer(service_name, use_otel, otel_endpoint)
    set_tracer(tracer)
    return tracer