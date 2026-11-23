"""Reviewer account model (Command 018-R8).

Local-development reviewer authentication. Passwords are stored ONLY as
bcrypt hashes — never plaintext. Accounts are created via a trusted CLI
enrollment procedure; no default users are seeded.
"""

from typing import Optional
from datetime import datetime

from sqlalchemy import String, ForeignKey, UniqueConstraint, Boolean, Integer
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, UUIDPk, CreatedUtc, UpdatedUtc


class ReviewerAccount(Base):
    __tablename__ = "reviewer_accounts"
    __table_args__ = (
        UniqueConstraint(
            "client_company_id", "username", name="uq_reviewer_tenant_username"
        ),
    )

    id: Mapped[UUIDPk]
    client_company_id: Mapped[str] = mapped_column(
        ForeignKey("client_companies.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    username: Mapped[str] = mapped_column(String(150), nullable=False)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    role: Mapped[str] = mapped_column(String(50), nullable=False, default="reviewer")
    is_active: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True
    )
    created_at: Mapped[CreatedUtc]
    updated_at: Mapped[Optional[datetime]] = mapped_column(
        nullable=True, default=None
    )

    def __repr__(self) -> str:  # pragma: no cover - debugging aid
        return f"<ReviewerAccount id={self.id} username={self.username!r}>"