"""
Durable Call Scheduler Models — T-04

Persistent scheduled jobs for simulated calls with timezone-aware execution,
priority ordering, permission checks, duplicate prevention, and controlled retries.
"""

from datetime import datetime
from enum import Enum
from typing import Optional

from sqlalchemy import (
    Boolean,
    DateTime,
    Enum as SQLEnum,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, UUIDPk, CreatedUtc, UpdatedUtc
from app.models.campaign import Campaign


class JobStatus(str, Enum):
    """Job lifecycle status."""
    SCHEDULED = "SCHEDULED"
    PENDING_PERMISSION = "PENDING_PERMISSION"
    AUTHORIZED = "AUTHORIZED"
    QUEUED = "QUEUED"
    IN_PROGRESS = "IN_PROGRESS"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"
    CANCELLED = "CANCELLED"
    EXPIRED = "EXPIRED"
    RETRY_SCHEDULED = "RETRY_SCHEDULED"


class JobPriority(int, Enum):
    """Job priority levels (higher = more urgent)."""
    LOW = 0
    NORMAL = 50
    HIGH = 100
    URGENT = 200
    EMERGENCY = 500


class ScheduledCallJob(Base):
    """
    Persistent scheduled call job.
    Survives restarts, supports idempotency, controlled retries.
    """

    __tablename__ = "scheduled_call_jobs"

    id: Mapped[UUIDPk]
    tenant_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("client_companies.id", ondelete="CASCADE"), nullable=False, index=True
    )
    campaign_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("campaigns.id", ondelete="CASCADE"), nullable=False, index=True
    )

    # Target
    contact_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("contacts.id", ondelete="CASCADE"), nullable=False, index=True
    )
    opportunity_id: Mapped[Optional[str]] = mapped_column(String(36), nullable=True, index=True)

    # Scheduling
    scheduled_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, index=True)
    timezone: Mapped[str] = mapped_column(String(50), default="UTC", nullable=False)

    # Job type
    job_type: Mapped[str] = mapped_column(String(50), default="OUTBOUND_CALL", nullable=False)

    # Priority and ordering
    priority: Mapped[int] = mapped_column(Integer, default=JobPriority.NORMAL, nullable=False)
    sequence_number: Mapped[int] = mapped_column(Integer, default=0, nullable=False)  # For FIFO within priority

    # Call configuration
    direction: Mapped[str] = mapped_column(String(20), default="outbound", nullable=False)  # "inbound" | "outbound"
    phone_number: Mapped[str] = mapped_column(String(50), nullable=False)
    language: Mapped[str] = mapped_column(String(10), default="en", nullable=False)

    # Retry configuration
    max_attempts: Mapped[int] = mapped_column(Integer, default=3, nullable=False)
    attempt_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    cooldown_duration_hours: Mapped[int] = mapped_column(Integer, default=24, nullable=False)
    last_attempt_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    last_error: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    # Idempotency
    idempotency_key: Mapped[str] = mapped_column(String(100), nullable=False, unique=True, index=True)

    # Status
    status: Mapped[JobStatus] = mapped_column(
        SQLEnum(JobStatus), default=JobStatus.SCHEDULED, nullable=False, index=True
    )

    # Permission tracking
    permission_checked_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    permission_result: Mapped[Optional[str]] = mapped_column(Text, nullable=True)  # JSON
    consent_record_id: Mapped[Optional[str]] = mapped_column(String(36), nullable=True)

    # Execution tracking
    started_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    call_id: Mapped[Optional[str]] = mapped_column(String(36), nullable=True)  # Reference to actual call

    # Cancellation
    cancelled_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    cancellation_reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    cancelled_by: Mapped[Optional[str]] = mapped_column(String(36), nullable=True)

    # Metadata
    created_by: Mapped[str] = mapped_column(String(36), nullable=False)
    updated_by: Mapped[Optional[str]] = mapped_column(String(36), nullable=True)
    job_metadata: Mapped[Optional[str]] = mapped_column(Text, nullable=True)  # JSON

    created_at: Mapped[CreatedUtc]
    updated_at: Mapped[UpdatedUtc]

    # Relationships
    campaign: Mapped["Campaign"] = relationship("Campaign", lazy="selectin")

    # Constraints
    # Python-side defaults for direct instantiation
    def __init__(self, **kwargs):
        if "status" not in kwargs:
            kwargs["status"] = JobStatus.SCHEDULED
        if "priority" not in kwargs:
            kwargs["priority"] = JobPriority.NORMAL
        if "job_type" not in kwargs:
            kwargs["job_type"] = "OUTBOUND_CALL"
        if "attempt_count" not in kwargs:
            kwargs["attempt_count"] = 0
        if "max_attempts" not in kwargs:
            kwargs["max_attempts"] = 3
        if "cooldown_duration_hours" not in kwargs:
            kwargs["cooldown_duration_hours"] = 24
        if "direction" not in kwargs:
            kwargs["direction"] = "outbound"
        if "language" not in kwargs:
            kwargs["language"] = "en"
        if "timezone" not in kwargs:
            kwargs["timezone"] = "UTC"
        if "sequence_number" not in kwargs:
            kwargs["sequence_number"] = 0
        super().__init__(**kwargs)

    # Constraints
    __table_args__ = (
        UniqueConstraint("tenant_id", "idempotency_key", name="uq_tenant_idempotency_key"),
        Index("ix_job_tenant_status_scheduled", "tenant_id", "status", "scheduled_at"),
        Index("ix_job_campaign_status", "campaign_id", "status"),
        Index("ix_job_contact_status", "contact_id", "status"),
        Index("ix_job_priority_scheduled", "priority", "scheduled_at"),
        {"extend_existing": True},
    )

    def can_retry(self) -> bool:
        """Check if job can be retried."""
        return (
            self.attempt_count < self.max_attempts
            and self.status in {JobStatus.FAILED, JobStatus.RETRY_SCHEDULED}
        )

    def is_terminal(self) -> bool:
        """Check if job is in a terminal state."""
        return self.status in {
            JobStatus.COMPLETED,
            JobStatus.CANCELLED,
            JobStatus.EXPIRED,
        }

    def is_ready_for_execution(self, at: Optional[datetime] = None) -> bool:
        """Check if job is ready to be claimed for execution."""
        if at is None:
            at = datetime.utcnow()
        return (
            self.status == JobStatus.SCHEDULED
            and self.scheduled_at <= at
            and not self.is_terminal()
        )

    def __repr__(self) -> str:
        return f"<ScheduledCallJob id={self.id} contact={self.contact_id} scheduled={self.scheduled_at} status={self.status}>"


class SchedulerState(Base):
    """
    Scheduler worker state for restart recovery.
    Tracks which worker claimed which jobs.
    """

    __tablename__ = "scheduler_state"

    id: Mapped[UUIDPk]
    tenant_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("client_companies.id", ondelete="CASCADE"), nullable=False, index=True
    )
    worker_id: Mapped[str] = mapped_column(String(100), nullable=False, index=True)

    # Claimed jobs
    claimed_job_ids: Mapped[Optional[str]] = mapped_column(Text, nullable=True)  # JSON array

    # Heartbeat
    last_heartbeat: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=datetime.utcnow)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    # Stats
    jobs_processed: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    jobs_failed: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    created_at: Mapped[CreatedUtc]
    updated_at: Mapped[UpdatedUtc]

    # Constraints
    __table_args__ = (
        UniqueConstraint("tenant_id", "worker_id", name="uq_tenant_worker"),
        Index("ix_scheduler_tenant_active", "tenant_id", "is_active"),
        {"extend_existing": True},
    )

    def __init__(self, **kwargs):
        if "is_active" not in kwargs:
            kwargs["is_active"] = True
        if "jobs_processed" not in kwargs:
            kwargs["jobs_processed"] = 0
        if "jobs_failed" not in kwargs:
            kwargs["jobs_failed"] = 0
        super().__init__(**kwargs)

    def __repr__(self) -> str:
        return f"<SchedulerState worker={self.worker_id} active={self.is_active}>"


class CampaignPauseRecord(Base):
    """
    Campaign pause/emergency stop record for job cancellation.
    """

    __tablename__ = "campaign_pause_records"

    id: Mapped[UUIDPk]
    tenant_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("client_companies.id", ondelete="CASCADE"), nullable=False, index=True
    )
    campaign_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("campaigns.id", ondelete="CASCADE"), nullable=False, index=True
    )

    # Pause details
    pause_type: Mapped[str] = mapped_column(String(50), nullable=False)  # "PAUSE" | "EMERGENCY_STOP"
    reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    # Affected jobs
    affected_job_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    cancelled_job_ids: Mapped[Optional[str]] = mapped_column(Text, nullable=True)  # JSON array

    # Initiator
    initiated_by: Mapped[str] = mapped_column(String(36), nullable=False)

    # Resolution
    resolved: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    resolved_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    resolved_by: Mapped[Optional[str]] = mapped_column(String(36), nullable=True)

    created_at: Mapped[CreatedUtc]
    updated_at: Mapped[UpdatedUtc]

    __table_args__ = (
        Index("ix_pause_campaign_resolved", "campaign_id", "resolved"),
        {"extend_existing": True},
    )

    def __init__(self, **kwargs):
        if "resolved" not in kwargs:
            kwargs["resolved"] = False
        if "affected_job_count" not in kwargs:
            kwargs["affected_job_count"] = 0
        super().__init__(**kwargs)

    def __repr__(self) -> str:
        return f"<CampaignPauseRecord campaign={self.campaign_id} type={self.pause_type} resolved={self.resolved}>"