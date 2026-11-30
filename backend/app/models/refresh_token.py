"""Refresh token persistence model for replay protection.

Tracks single-use refresh tokens with expiration and tenant isolation.
Replaces in-memory _used_refresh_tokens set with durable database storage.
"""

from datetime import datetime, timezone
from typing import Annotated

from sqlalchemy import Boolean, DateTime, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, UUIDPk


class RefreshToken(Base):
    """Refresh token record for single-use replay protection.

    Each refresh token is stored once when issued and marked as used
    when consumed. Expired tokens are never accepted.
    """

    __tablename__ = "refresh_tokens"

    token: Mapped[str] = mapped_column(
        String(512),
        primary_key=True,
        comment="Refresh token value (HMAC-signed JWT)",
    )
    user_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
        comment="User who owns this refresh token",
    )
    client_company_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("client_companies.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
        comment="Tenant for isolation (client_company_id)",
    )
    expires_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        index=True,
        comment="Token expiration timestamp in UTC",
    )
    is_used: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=False,
        index=True,
        comment="Whether this token has been consumed",
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
        comment="Row creation timestamp in UTC",
    )

    def __repr__(self) -> str:  # pragma: no cover - debugging aid
        return f"<RefreshToken user_id={self.user_id} used={self.is_used}>"
