"""P-07: AI Sales Expert Coaching Engine models."""

import uuid
from datetime import datetime, timezone
from typing import Annotated, Optional, List
from sqlalchemy import DateTime, ForeignKey, Index, String, Text, JSON
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship

from app.models.base import Base, UUIDPk, CreatedUtc


class CallAnalysis(Base):
    """AI-generated call analysis with scoring and insights."""
    __tablename__ = "call_analyses"
    
    id: Mapped[UUIDPk]
    
    call_record_id: Mapped[str] = mapped_column(
        ForeignKey("call_records.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
        comment="Associated call record"
    )
    
    tenant_id: Mapped[str] = mapped_column(
        ForeignKey("client_companies.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
        comment="Tenant that owns this analysis"
    )
    
    overall_score: Mapped[float] = mapped_column(
        nullable=False,
        comment="Overall call quality score (0-100)"
    )
    
    categories: Mapped[dict] = mapped_column(
        JSON,
        default={},
        nullable=False,
        comment="Category scores: {'discovery': 85, 'objection_handling': 70, 'closing': 65, ...}"
    )
    
    strengths: Mapped[List[str]] = mapped_column(
        JSON,
        default=[],
        nullable=False,
        comment="Identified strengths from the call"
    )
    
    improvements: Mapped[List[str]] = mapped_column(
        JSON,
        default=[],
        nullable=False,
        comment="Areas for improvement"
    )
    
    key_moments: Mapped[List[dict]] = mapped_column(
        JSON,
        default=[],
        nullable=False,
        comment="Timestamped highlights: [{'timestamp': 45, 'type': 'objection', 'summary': 'Price objection handled well'}, ...]"
    )
    
    transcript_analysis: Mapped[dict] = mapped_column(
        JSON,
        default={},
        nullable=False,
        comment="Detailed transcript analysis: sentiment, talk_ratio, keyword_matches, etc."
    )
    
    generated_at: Mapped[CreatedUtc]
    
    # Relationships
    recommendations: Mapped[List["CoachingRecommendation"]] = relationship(
        "CoachingRecommendation",
        back_populates="call_analysis",
        lazy="selectin"
    )
    
    __table_args__ = (
        Index("ix_call_analysis_tenant_generated", "tenant_id", "generated_at"),
        Index("ix_call_analysis_call_record", "call_record_id"),
    )


class CoachingRecommendation(Base):
    """Specific, actionable coaching recommendation from call analysis."""
    __tablename__ = "coaching_recommendations"
    
    id: Mapped[UUIDPk]
    
    tenant_id: Mapped[str] = mapped_column(
        ForeignKey("client_companies.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    
    call_analysis_id: Mapped[str] = mapped_column(
        ForeignKey("call_analyses.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    
    category: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
        index=True,
        comment="OBJECTION_HANDLING, DISCOVERY, CLOSING, RAPPORT, QUESTIONING, etc."
    )
    
    priority: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default="MEDIUM",
        comment="HIGH, MEDIUM, LOW"
    )
    
    title: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
        comment="Brief recommendation title"
    )
    
    description: Mapped[str] = mapped_column(
        Text,
        nullable=False,
        comment="Detailed recommendation description"
    )
    
    example_good: Mapped[Optional[str]] = mapped_column(
        Text,
        nullable=True,
        comment="Example of good execution"
    )
    
    example_bad: Mapped[Optional[str]] = mapped_column(
        Text,
        nullable=True,
        comment="Example of poor execution to avoid"
    )
    
    status: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default="PENDING",
        comment="PENDING, ACKNOWLEDGED, COMPLETED, DISMISSED"
    )
    
    created_at: Mapped[CreatedUtc]
    
    # Relationships
    call_analysis: Mapped["CallAnalysis"] = relationship(
        "CallAnalysis",
        back_populates="recommendations",
        lazy="selectin"
    )
    
    __table_args__ = (
        Index("ix_coaching_rec_tenant_category", "tenant_id", "category"),
        Index("ix_coaching_rec_analysis", "call_analysis_id"),
        Index("ix_coaching_rec_status", "status"),
    )


class CoachingSession(Base):
    """Coaching session tracking progress on recommendations."""
    __tablename__ = "coaching_sessions"
    
    id: Mapped[UUIDPk]
    
    tenant_id: Mapped[str] = mapped_column(
        ForeignKey("client_companies.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    
    reviewer_id: Mapped[str] = mapped_column(
        ForeignKey("reviewer_accounts.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    
    recommendations: Mapped[List[str]] = mapped_column(
        JSON,
        default=[],
        nullable=False,
        comment="List of CoachingRecommendation IDs in this session"
    )
    
    notes: Mapped[Optional[str]] = mapped_column(
        Text,
        nullable=True,
        comment="Session notes from reviewer/coach"
    )
    
    completed_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        comment="When the coaching session was completed"
    )
    
    created_at: Mapped[CreatedUtc]
    
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
        nullable=False,
        comment="Last update timestamp"
    )
    
    __table_args__ = (
        Index("ix_coaching_session_tenant_created", "tenant_id", "created_at"),
        Index("ix_coaching_session_reviewer", "reviewer_id"),
    )