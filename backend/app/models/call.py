"""Call recording models for simulated calls."""

from datetime import datetime
from typing import Optional

from sqlalchemy import (
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, UUIDPk, CreatedUtc, UpdatedUtc


class CallRecording(Base):
    """
    Call recording metadata for simulated calls.
    Files are encrypted at rest.
    """

    __tablename__ = "call_recordings"
    __table_args__ = (
        Index("ix_recording_call", "call_id"),
        Index("ix_recording_created", "created_at"),
        {"extend_existing": True},
    )

    id: Mapped[UUIDPk]
    call_id: Mapped[str] = mapped_column(String(36), nullable=False, index=True)

    # File details
    format: Mapped[str] = mapped_column(String(10), default="wav", nullable=False)
    duration_seconds: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    size_bytes: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    storage_path: Mapped[str] = mapped_column(String(500), nullable=False)

    # Encryption
    encryption_key_id: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    is_encrypted: Mapped[bool] = mapped_column(default=True, nullable=False)

    # Metadata
    created_at: Mapped[CreatedUtc]

    def __init__(self, **kwargs):
        if "format" not in kwargs:
            kwargs["format"] = "wav"
        if "duration_seconds" not in kwargs:
            kwargs["duration_seconds"] = 0
        if "size_bytes" not in kwargs:
            kwargs["size_bytes"] = 0
        if "is_encrypted" not in kwargs:
            kwargs["is_encrypted"] = True
        super().__init__(**kwargs)

    def __repr__(self) -> str:
        return f"<CallRecording id={self.id} call={self.call_id} format={self.format} duration={self.duration_seconds}s>"