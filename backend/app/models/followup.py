"""
Follow-up Intelligence Models — T-09

Draft-only follow-up templates, sequences, and tasks for sales workflow automation.
All operations are DRAFT mode - no live execution.
"""

from datetime import datetime
from enum import Enum
from typing import Optional, List

from sqlalchemy import (
    DateTime,
    Enum as SQLEnum,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    Boolean,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, UUIDPk, CreatedUtc, UpdatedUtc
from app.models.campaign import Campaign


class FollowUpChannel(str, Enum):
    """Communication channel for follow-up."""
    EMAIL = "EMAIL"
    VOICE = "VOICE"
    SMS = "SMS"
    LINKEDIN = "LINKEDIN"
    WHATSAPP = "WHATSAPP"
    MANUAL = "MANUAL"  # Human task


class FollowUpTemplateType(str, Enum):
    """Type of follow-up template."""
    INITIAL = "INITIAL"           # First touch
    NURTURE = "NURTURE"           # Value-add content
    OBJECTION = "OBJECTION"       # Handle specific objection
    PROPOSAL = "PROPOSAL"         # Post-proposal follow-up
    CLOSING = "CLOSING"           # Deal closing
    REENGAGEMENT = "REENGAGEMENT" # Lost/stale leads
    CUSTOM = "CUSTOM"


class FollowUpStatus(str, Enum):
    """Follow-up sequence/task status."""
    DRAFT = "DRAFT"               # Design phase only - no execution
    PENDING_APPROVAL = "PENDING_APPROVAL"
    ACTIVE = "ACTIVE"
    PAUSED = "PAUSED"
    COMPLETED = "COMPLETED"
    CANCELLED = "CANCELLED"


class FollowUpTaskStatus(str, Enum):
    """Individual task status."""
    PENDING = "PENDING"
    READY = "READY"               # Time reached, awaiting execution
    IN_PROGRESS = "IN_PROGRESS"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"
    SKIPPED = "SKIPPED"
    CANCELLED = "CANCELLED"


class FollowUpTemplate(Base):
    """
    Reusable follow-up template with channel-specific content.
    Always DRAFT - no live execution.
    """

    __tablename__ = "followup_templates"

    id: Mapped[UUIDPk]
    tenant_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("client_companies.id", ondelete="CASCADE"), nullable=False, index=True
    )
    campaign_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("campaigns.id", ondelete="SET NULL"), nullable=True, index=True
    )

    # Template identity
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    template_type: Mapped[FollowUpTemplateType] = mapped_column(
        SQLEnum(FollowUpTemplateType), default=FollowUpTemplateType.CUSTOM, nullable=False
    )
    channel: Mapped[FollowUpChannel] = mapped_column(
        SQLEnum(FollowUpChannel), default=FollowUpChannel.EMAIL, nullable=False
    )

    # Content
    subject_template: Mapped[Optional[str]] = mapped_column(Text, nullable=True)  # For email
    body_template: Mapped[str] = mapped_column(Text, nullable=False)
    variables: Mapped[Optional[str]] = mapped_column(Text, nullable=True)  # JSON schema of available variables

    # Configuration
    delay_hours: Mapped[int] = mapped_column(Integer, default=24, nullable=False)  # Delay from trigger
    priority: Mapped[int] = mapped_column(Integer, default=50, nullable=False)  # Within sequence
    conditions: Mapped[Optional[str]] = mapped_column(Text, nullable=True)  # JSON conditions for use

    # Status - ALWAYS DRAFT for safety
    status: Mapped[FollowUpStatus] = mapped_column(
        SQLEnum(FollowUpStatus), default=FollowUpStatus.DRAFT, nullable=False, index=True
    )

    # Metadata
    version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    created_by: Mapped[str] = mapped_column(String(36), nullable=False)
    updated_by: Mapped[Optional[str]] = mapped_column(String(36), nullable=True)

    created_at: Mapped[CreatedUtc]
    updated_at: Mapped[UpdatedUtc]

    # Relationships
    campaign: Mapped[Optional["Campaign"]] = relationship("Campaign", lazy="selectin")

    __table_args__ = (
        UniqueConstraint("tenant_id", "name", name="uq_tenant_template_name"),
        Index("ix_template_tenant_type", "tenant_id", "template_type"),
        Index("ix_template_tenant_status", "tenant_id", "status"),
        {"extend_existing": True},
    )

    def __init__(self, **kwargs):
        if "status" not in kwargs:
            kwargs["status"] = FollowUpStatus.DRAFT
        if "version" not in kwargs:
            kwargs["version"] = 1
        if "template_type" not in kwargs:
            kwargs["template_type"] = FollowUpTemplateType.CUSTOM
        if "channel" not in kwargs:
            kwargs["channel"] = FollowUpChannel.EMAIL
        if "delay_hours" not in kwargs:
            kwargs["delay_hours"] = 24
        if "priority" not in kwargs:
            kwargs["priority"] = 50
        super().__init__(**kwargs)

    def __repr__(self) -> str:
        return f"<FollowUpTemplate id={self.id} name={self.name} type={self.template_type} channel={self.channel}>"


class FollowUpSequence(Base):
    """
    Ordered sequence of follow-up templates for a campaign.
    DRAFT mode - sequences don't execute until explicitly activated.
    """

    __tablename__ = "followup_sequences"

    id: Mapped[UUIDPk]
    tenant_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("client_companies.id", ondelete="CASCADE"), nullable=False, index=True
    )
    campaign_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("campaigns.id", ondelete="CASCADE"), nullable=False, index=True
    )

    # Sequence identity
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    # Trigger configuration
    trigger_type: Mapped[str] = mapped_column(String(50), nullable=False)  # "CALL_COMPLETED", "NO_ANSWER", "OBJECTION", "MANUAL"
    trigger_conditions: Mapped[Optional[str]] = mapped_column(Text, nullable=True)  # JSON

    # Sequence settings
    max_steps: Mapped[int] = mapped_column(Integer, default=5, nullable=False)
    stop_on_reply: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    stop_on_meeting_booked: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    # Status - DRAFT by default
    status: Mapped[FollowUpStatus] = mapped_column(
        SQLEnum(FollowUpStatus), default=FollowUpStatus.DRAFT, nullable=False, index=True
    )

    # Metadata
    created_by: Mapped[str] = mapped_column(String(36), nullable=False)
    updated_by: Mapped[Optional[str]] = mapped_column(String(36), nullable=True)

    created_at: Mapped[CreatedUtc]
    updated_at: Mapped[UpdatedUtc]

    # Relationships
    campaign: Mapped["Campaign"] = relationship("Campaign", lazy="selectin")
    steps: Mapped[List["FollowUpSequenceStep"]] = relationship(
        "FollowUpSequenceStep", back_populates="sequence", lazy="selectin", cascade="all, delete-orphan"
    )

    __table_args__ = (
        UniqueConstraint("tenant_id", "campaign_id", "name", name="uq_tenant_campaign_sequence_name"),
        Index("ix_sequence_tenant_campaign", "tenant_id", "campaign_id"),
        Index("ix_sequence_tenant_status", "tenant_id", "status"),
        {"extend_existing": True},
    )

    def __init__(self, **kwargs):
        if "status" not in kwargs:
            kwargs["status"] = FollowUpStatus.DRAFT
        if "max_steps" not in kwargs:
            kwargs["max_steps"] = 5
        if "stop_on_reply" not in kwargs:
            kwargs["stop_on_reply"] = True
        if "stop_on_meeting_booked" not in kwargs:
            kwargs["stop_on_meeting_booked"] = True
        super().__init__(**kwargs)

    def __repr__(self) -> str:
        return f"<FollowUpSequence id={self.id} name={self.name} campaign={self.campaign_id} status={self.status}>"


class FollowUpSequenceStep(Base):
    """
    Individual step in a follow-up sequence linking template to position.
    """

    __tablename__ = "followup_sequence_steps"

    id: Mapped[UUIDPk]
    tenant_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("client_companies.id", ondelete="CASCADE"), nullable=False, index=True
    )
    sequence_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("followup_sequences.id", ondelete="CASCADE"), nullable=False, index=True
    )
    template_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("followup_templates.id", ondelete="CASCADE"), nullable=False, index=True
    )

    # Step ordering
    step_number: Mapped[int] = mapped_column(Integer, nullable=False)  # 1-based
    delay_hours_override: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)  # Override template delay

    # Conditional execution
    conditions: Mapped[Optional[str]] = mapped_column(Text, nullable=True)  # JSON conditions

    # Relationships
    sequence: Mapped["FollowUpSequence"] = relationship("FollowUpSequence", back_populates="steps", lazy="selectin")
    template: Mapped["FollowUpTemplate"] = relationship("FollowUpTemplate", lazy="selectin")

    __table_args__ = (
        UniqueConstraint("sequence_id", "step_number", name="uq_sequence_step_number"),
        Index("ix_step_sequence_order", "sequence_id", "step_number"),
        {"extend_existing": True},
    )

    def __repr__(self) -> str:
        return f"<FollowUpSequenceStep seq={self.sequence_id} step={self.step_number} template={self.template_id}>"


class FollowUpTask(Base):
    """
    Instantiated follow-up task for a specific contact/opportunity.
    Created when sequence is triggered - remains DRAFT until execution.
    """

    __tablename__ = "followup_tasks"

    id: Mapped[UUIDPk]
    tenant_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("client_companies.id", ondelete="CASCADE"), nullable=False, index=True
    )
    campaign_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("campaigns.id", ondelete="SET NULL"), nullable=True, index=True
    )
    sequence_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("followup_sequences.id", ondelete="SET NULL"), nullable=True, index=True
    )
    template_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("followup_templates.id", ondelete="SET NULL"), nullable=True, index=True
    )

    # Target
    contact_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("contacts.id", ondelete="CASCADE"), nullable=False, index=True
    )
    opportunity_id: Mapped[Optional[str]] = mapped_column(String(36), nullable=True, index=True)

    # Task details
    channel: Mapped[FollowUpChannel] = mapped_column(SQLEnum(FollowUpChannel), nullable=False)
    subject: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    body: Mapped[str] = mapped_column(Text, nullable=False)  # Rendered content
    variables_used: Mapped[Optional[str]] = mapped_column(Text, nullable=True)  # JSON of resolved variables

    # Scheduling
    scheduled_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, index=True)
    timezone: Mapped[str] = mapped_column(String(50), default="UTC", nullable=False)

    # Status
    status: Mapped[FollowUpTaskStatus] = mapped_column(
        SQLEnum(FollowUpTaskStatus), default=FollowUpTaskStatus.PENDING, nullable=False, index=True
    )

    # Execution tracking
    executed_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    execution_result: Mapped[Optional[str]] = mapped_column(Text, nullable=True)  # JSON
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    retry_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    max_retries: Mapped[int] = mapped_column(Integer, default=3, nullable=False)

    # Metadata
    created_by: Mapped[str] = mapped_column(String(36), nullable=False)
    updated_by: Mapped[Optional[str]] = mapped_column(String(36), nullable=True)

    created_at: Mapped[CreatedUtc]
    updated_at: Mapped[UpdatedUtc]

    __table_args__ = (
        Index("ix_task_tenant_contact", "tenant_id", "contact_id"),
        Index("ix_task_tenant_status_scheduled", "tenant_id", "status", "scheduled_at"),
        Index("ix_task_sequence", "sequence_id"),
        Index("ix_task_campaign", "campaign_id"),
        {"extend_existing": True},
    )

    def __init__(self, **kwargs):
        if "status" not in kwargs:
            kwargs["status"] = FollowUpTaskStatus.PENDING
        if "retry_count" not in kwargs:
            kwargs["retry_count"] = 0
        if "max_retries" not in kwargs:
            kwargs["max_retries"] = 3
        if "timezone" not in kwargs:
            kwargs["timezone"] = "UTC"
        super().__init__(**kwargs)

    def __repr__(self) -> str:
        return f"<FollowUpTask id={self.id} contact={self.contact_id} channel={self.channel} status={self.status}>"