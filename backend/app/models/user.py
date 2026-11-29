"""User model for authentication and authorization."""

from typing import Optional
from datetime import datetime
import enum

from sqlalchemy import String, ForeignKey, UniqueConstraint, Boolean, Enum as SQLEnum
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, UUIDPk, CreatedUtc, UpdatedUtc


class UserRole(str, enum.Enum):
    """User roles."""
    ADMIN = "ADMIN"
    MANAGER = "MANAGER"
    USER = "USER"
    AGENT = "AGENT"


class User(Base):
    """User model for authentication and authorization."""
    __tablename__ = "users"
    __table_args__ = (
        UniqueConstraint("client_company_id", "email", name="uq_user_tenant_email"),
        {"extend_existing": True},  # Allow redefinition from migrations
    )

    id: Mapped[UUIDPk]
    client_company_id: Mapped[str] = mapped_column(
        ForeignKey("client_companies.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    email: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    hashed_password: Mapped[str] = mapped_column(String(255), nullable=False)
    full_name: Mapped[str] = mapped_column(String(255), nullable=False)
    role: Mapped[UserRole] = mapped_column(
        SQLEnum(UserRole, name="user_role"),
        nullable=False,
        default=UserRole.USER,
    )
    is_active: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True
    )
    created_at: Mapped[CreatedUtc]
    updated_at: Mapped[Optional[datetime]] = mapped_column(
        nullable=True, default=None
    )

    @property
    def tenant_id(self) -> str:
        """Alias for client_company_id for backward compatibility."""
        return self.client_company_id

    @tenant_id.setter
    def tenant_id(self, value: str) -> None:
        self.client_company_id = value

    def __repr__(self) -> str:
        return f"<User id={self.id} email={self.email!r} role={self.role!r}>"