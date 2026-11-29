"""
Structured Logging - Kilo Area 1
Configures JSON logging with correlation IDs, log levels, and structured fields.
"""

import logging
import sys
import json
import uuid
from datetime import datetime
from typing import Any, Dict, Optional
from contextvars import ContextVar
from pythonjsonlogger import jsonlogger


# Context variables for correlation tracking
correlation_id_var: ContextVar[Optional[str]] = ContextVar("correlation_id", default=None)
request_id_var: ContextVar[Optional[str]] = ContextVar("request_id", default=None)
user_id_var: ContextVar[Optional[str]] = ContextVar("user_id", default=None)
tenant_id_var: ContextVar[Optional[str]] = ContextVar("tenant_id", default=None)


class CorrelationFilter(logging.Filter):
    """Adds correlation context to log records."""

    def filter(self, record: logging.LogRecord) -> bool:
        record.correlation_id = correlation_id_var.get()
        record.request_id = request_id_var.get()
        record.user_id = user_id_var.get()
        record.tenant_id = tenant_id_var.get()
        return True


class StructuredFormatter(jsonlogger.JsonFormatter):
    """JSON formatter with standard fields."""

    def add_fields(self, log_record: Dict[str, Any], record: logging.LogRecord, message_dict: Dict[str, Any]) -> None:
        super().add_fields(log_record, record, message_dict)

        # Standard fields
        log_record["timestamp"] = datetime.utcnow().isoformat() + "Z"
        log_record["level"] = record.levelname
        log_record["logger"] = record.name
        log_record["message"] = record.getMessage()

        # Correlation fields
        log_record["correlation_id"] = getattr(record, "correlation_id", None)
        log_record["request_id"] = getattr(record, "request_id", None)
        log_record["user_id"] = getattr(record, "user_id", None)
        log_record["tenant_id"] = getattr(record, "tenant_id", None)

        # Exception info
        if record.exc_info:
            log_record["exception"] = self.formatException(record.exc_info)

        # Extra fields from record
        for key, value in record.__dict__.items():
            if key not in [
                "name", "msg", "args", "levelname", "levelno", "pathname",
                "filename", "module", "lineno", "funcName", "created",
                "msecs", "relativeCreated", "thread", "threadName",
                "processName", "process", "message", "exc_info", "exc_text",
                "stack_info", "correlation_id", "request_id", "user_id", "tenant_id"
            ]:
                log_record[key] = value


def setup_logging(
    level: str = "INFO",
    json_format: bool = True,
    include_correlation: bool = True,
) -> None:
    """
    Configure application-wide structured logging.

    Args:
        level: Log level (DEBUG, INFO, WARNING, ERROR, CRITICAL)
        json_format: Whether to use JSON formatting
        include_correlation: Whether to include correlation IDs
    """
    root_logger = logging.getLogger()
    root_logger.setLevel(getattr(logging, level.upper()))

    # Clear existing handlers
    root_logger.handlers.clear()

    # Console handler
    handler = logging.StreamHandler(sys.stdout)

    if json_format:
        formatter = StructuredFormatter(
            "%(timestamp)s %(level)s %(logger)s %(message)s"
        )
    else:
        formatter = logging.Formatter(
            "%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
            datefmt="%Y-%m-%d %H:%M:%S"
        )

    handler.setFormatter(formatter)

    if include_correlation:
        handler.addFilter(CorrelationFilter())

    root_logger.addHandler(handler)

    # Reduce noise from third-party loggers
    logging.getLogger("uvicorn.access").setLevel(logging.WARNING)
    logging.getLogger("sqlalchemy.engine").setLevel(logging.WARNING)
    logging.getLogger("httpx").setLevel(logging.WARNING)


def get_logger(name: str) -> logging.Logger:
    """Get a logger with the given name."""
    return logging.getLogger(name)


def set_correlation_id(correlation_id: Optional[str] = None) -> str:
    """Set correlation ID for current context. Returns the ID."""
    if correlation_id is None:
        correlation_id = str(uuid.uuid4())
    correlation_id_var.set(correlation_id)
    return correlation_id


def set_request_id(request_id: Optional[str] = None) -> str:
    """Set request ID for current context. Returns the ID."""
    if request_id is None:
        request_id = str(uuid.uuid4())
    request_id_var.set(request_id)
    return request_id


def set_user_context(user_id: str, tenant_id: str) -> None:
    """Set user and tenant context for logging."""
    user_id_var.set(user_id)
    tenant_id_var.set(tenant_id)


def clear_context() -> None:
    """Clear all correlation context."""
    correlation_id_var.set(None)
    request_id_var.set(None)
    user_id_var.set(None)
    tenant_id_var.set(None)


class LogContext:
    """Context manager for structured logging context."""

    def __init__(
        self,
        correlation_id: Optional[str] = None,
        request_id: Optional[str] = None,
        user_id: Optional[str] = None,
        tenant_id: Optional[str] = None,
        **extra_fields: Any
    ):
        self.correlation_id = correlation_id
        self.request_id = request_id
        self.user_id = user_id
        self.tenant_id = tenant_id
        self.extra_fields = extra_fields
        self.previous = {}

    def __enter__(self) -> "LogContext":
        self.previous = {
            "correlation_id": correlation_id_var.get(),
            "request_id": request_id_var.get(),
            "user_id": user_id_var.get(),
            "tenant_id": tenant_id_var.get(),
        }

        if self.correlation_id:
            correlation_id_var.set(self.correlation_id)
        if self.request_id:
            request_id_var.set(self.request_id)
        if self.user_id:
            user_id_var.set(self.user_id)
        if self.tenant_id:
            tenant_id_var.set(self.tenant_id)

        return self

    def __exit__(self, exc_type, exc_val, exc_tb) -> None:
        correlation_id_var.set(self.previous["correlation_id"])
        request_id_var.set(self.previous["request_id"])
        user_id_var.set(self.previous["user_id"])
        tenant_id_var.set(self.previous["tenant_id"])

    def log(self, logger: logging.Logger, level: int, message: str, **kwargs: Any) -> None:
        """Log with context and extra fields."""
        extra = {**self.extra_fields, **kwargs}
        logger.log(level, message, extra=extra)