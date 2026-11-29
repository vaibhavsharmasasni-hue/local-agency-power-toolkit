"""
Campaign Configuration Model — T-03

Persistent tenant-scoped campaign configuration for simulated calls only.
All campaigns default to SIMULATION_ONLY. No live activation permitted.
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


class CampaignStatus(str, Enum):
    """Campaign lifecycle status."""
    DRAFT = "DRAFT"
    PENDING_APPROVAL = "PENDING_APPROVAL"
    ACTIVE = "ACTIVE"
    PAUSED = "PAUSED"
    COMPLETED = "COMPLETED"
    TERMINATED = "TERMINATED"
    EMERGENCY_STOPPED = "EMERGENCY_STOPPED"


class CampaignMode(str, Enum):
    """Campaign operation mode. SIMULATION_ONLY is the only allowed mode."""
    SIMULATION_ONLY = "SIMULATION_ONLY"
    # LIVE = "LIVE"  # Explicitly NOT implemented - no live calls


class CallingPreference(str, Enum):
    """Calling time preferences."""
    BUSINESS_HOURS = "BUSINESS_HOURS"
    EXTENDED_HOURS = "EXTENDED_HOURS"
    CUSTOM_WINDOWS = "CUSTOM_WINDOWS"


class PriorityRule(str, Enum):
    """Call priority ordering rules."""
    FIFO = "FIFO"
    SCORE_DESC = "SCORE_DESC"
    SCORE_ASC = "SCORE_ASC"
    RECENT_ACTIVITY = "RECENT_ACTIVITY"
    CUSTOM = "CUSTOM"


class EscalationPolicy(str, Enum):
    """Escalation handling policy."""
    IMMEDIATE_HUMAN = "IMMEDIATE_HUMAN"
    RETRY_THEN_ESCALATE = "RETRY_THEN_ESCALATE"
    QUEUE_FOR_REVIEW = "QUEUE_FOR_REVIEW"
    AUTOMATED_RESPONSE = "AUTOMATED_RESPONSE"


class Campaign(Base):
    """
    Campaign configuration for simulated outbound calls.
    All campaigns default to SIMULATION_ONLY mode.
    """

    __tablename__ = "campaigns"
    __table_args__ = (
        UniqueConstraint("tenant_id", "name", name="uq_tenant_campaign_name"),
        Index("ix_campaign_tenant_status", "tenant_id", "status"),
        Index("ix_campaign_client_status", "client_company_id", "status"),
        {"extend_existing": True},
    )

    id: Mapped[UUIDPk]
    tenant_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("client_companies.id", ondelete="CASCADE"), nullable=False, index=True
    )

    # Basic configuration
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    purpose: Mapped[str] = mapped_column(String(100), nullable=False)  # e.g., "payroll_sales_outreach"

    # Client and opportunity targeting
    client_company_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("client_companies.id", ondelete="CASCADE"), nullable=False, index=True
    )
    approved_opportunity_cohort: Mapped[Optional[str]] = mapped_column(
        Text, nullable=True
    )  # JSON array of opportunity IDs or filter criteria

    # Mode - SIMULATION_ONLY only
    mode: Mapped[CampaignMode] = mapped_column(
        SQLEnum(CampaignMode), default=CampaignMode.SIMULATION_ONLY, nullable=False
    )
    status: Mapped[CampaignStatus] = mapped_column(
        SQLEnum(CampaignStatus), default=CampaignStatus.DRAFT, nullable=False, index=True
    )

    # Python-side defaults for direct instantiation
    def __init__(self, **kwargs):
        if "mode" not in kwargs:
            kwargs["mode"] = CampaignMode.SIMULATION_ONLY
        if "status" not in kwargs:
            kwargs["status"] = CampaignStatus.DRAFT
        if "max_attempts_per_contact" not in kwargs:
            kwargs["max_attempts_per_contact"] = 3
        if "cooldown_duration_hours" not in kwargs:
            kwargs["cooldown_duration_hours"] = 24
        if "calling_preference" not in kwargs:
            kwargs["calling_preference"] = CallingPreference.BUSINESS_HOURS
        if "priority_rule" not in kwargs:
            kwargs["priority_rule"] = PriorityRule.SCORE_DESC
        if "escalation_policy" not in kwargs:
            kwargs["escalation_policy"] = EscalationPolicy.QUEUE_FOR_REVIEW
        if "budget_spent" not in kwargs:
            kwargs["budget_spent"] = 0.0
        if "budget_currency" not in kwargs:
            kwargs["budget_currency"] = "INR"
        if "primary_language" not in kwargs:
            kwargs["primary_language"] = "en"
        if "timezone" not in kwargs:
            kwargs["timezone"] = "UTC"
        if "requires_approval" not in kwargs:
            kwargs["requires_approval"] = True
        super().__init__(**kwargs)

    # Calling preferences
    calling_preference: Mapped[CallingPreference] = mapped_column(
        SQLEnum(CallingPreference), default=CallingPreference.BUSINESS_HOURS, nullable=False
    )
    custom_window_start: Mapped[Optional[str]] = mapped_column(String(5), nullable=True)  # HH:MM
    custom_window_end: Mapped[Optional[str]] = mapped_column(String(5), nullable=True)   # HH:MM
    timezone: Mapped[str] = mapped_column(String(50), default="UTC", nullable=False)

    # Language preferences
    primary_language: Mapped[str] = mapped_column(String(10), default="en", nullable=False)
    supported_languages: Mapped[Optional[str]] = mapped_column(Text, nullable=True)  # JSON array

    # Priority and scheduling
    priority_rule: Mapped[PriorityRule] = mapped_column(
        SQLEnum(PriorityRule), default=PriorityRule.SCORE_DESC, nullable=False
    )
    max_attempts_per_contact: Mapped[int] = mapped_column(Integer, default=3, nullable=False)
    cooldown_duration_hours: Mapped[int] = mapped_column(Integer, default=24, nullable=False)

    # Escalation
    escalation_policy: Mapped[EscalationPolicy] = mapped_column(
        SQLEnum(EscalationPolicy), default=EscalationPolicy.QUEUE_FOR_REVIEW, nullable=False
    )
    escalation_contact_ids: Mapped[Optional[str]] = mapped_column(Text, nullable=True)  # JSON array

    # Budget limits (simulation only)
    budget_limit: Mapped[Optional[float]] = mapped_column(nullable=True)
    budget_spent: Mapped[float] = mapped_column(default=0.0, nullable=False)
    budget_currency: Mapped[str] = mapped_column(String(3), default="INR", nullable=False)

    # Control
    pause_reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    termination_reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    emergency_stop_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)

    # Approval workflow
    requires_approval: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    approved_by: Mapped[Optional[str]] = mapped_column(String(36), nullable=True)
    approved_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)

    # Metadata
    created_by: Mapped[str] = mapped_column(String(36), nullable=False)
    updated_by: Mapped[Optional[str]] = mapped_column(String(36), nullable=True)

    created_at: Mapped[CreatedUtc]
    updated_at: Mapped[UpdatedUtc]

    # Relationships
    # calls: Mapped[list["SimulatedCall"]] = relationship("SimulatedCall", back_populates="campaign", lazy="dynamic")

    def is_simulation_only(self) -> bool:
        """Verify campaign is in simulation-only mode."""
        return self.mode == CampaignMode.SIMULATION_ONLY

    def can_activate(self) -> bool:
        """Check if campaign can be activated."""
        return (
            self.status in {CampaignStatus.DRAFT, CampaignStatus.PENDING_APPROVAL}
            and self.is_simulation_only()
            and self.requires_approval is False
        )

    def __repr__(self) -> str:
        return f"<Campaign id={self.id} name={self.name!r} status={self.status} mode={self.mode}>"


class CampaignSchedule(Base):
    """
    Recurring schedule for a campaign.
    Timezone-aware execution windows.
    """

    __tablename__ = "campaign_schedules"
    __table_args__ = (
        UniqueConstraint("campaign_id", "name", name="uq_campaign_schedule_name"),
        Index("ix_schedule_tenant_active_next", "tenant_id", "is_active", "next_run_at"),
        {"extend_existing": True},
    )

    id: Mapped[UUIDPk]
    campaign_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("campaigns.id", ondelete="CASCADE"), nullable=False, index=True
    )
    tenant_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("client_companies.id", ondelete="CASCADE"), nullable=False, index=True
    )

    # Schedule definition
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    cron_expression: Mapped[str] = mapped_column(String(100), nullable=False)  # Quartz cron
    timezone: Mapped[str] = mapped_column(String(50), default="UTC", nullable=False)

    # Active window
    start_date: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    end_date: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)

    # Execution config
    max_calls_per_window: Mapped[int] = mapped_column(Integer, default=50, nullable=False)
    priority_boost: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    # Status
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    last_run_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    next_run_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True, index=True)

    created_at: Mapped[CreatedUtc]
    updated_at: Mapped[UpdatedUtc]

    def __init__(self, **kwargs):
        if "is_active" not in kwargs:
            kwargs["is_active"] = True
        if "max_calls_per_window" not in kwargs:
            kwargs["max_calls_per_window"] = 50
        if "priority_boost" not in kwargs:
            kwargs["priority_boost"] = 0
        if "timezone" not in kwargs:
            kwargs["timezone"] = "UTC"
        super().__init__(**kwargs)

    def __repr__(self) -> str:
        return f"<CampaignSchedule campaign={self.campaign_id} cron={self.cron_expression}>"