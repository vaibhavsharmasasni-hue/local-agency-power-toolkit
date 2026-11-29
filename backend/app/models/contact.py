"""Contact model.

Contacts are people associated with prospect companies. Each contact
has an explicit outreach eligibility state that defaults to UNKNOWN.
"""

from typing import Optional, TYPE_CHECKING
from datetime import datetime, timezone
from sqlalchemy import String, Text, ForeignKey, Boolean, UniqueConstraint, ForeignKeyConstraint, DateTime
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, UUIDPk, CreatedUtc, UpdatedUtc

if TYPE_CHECKING:
    from app.models.consent import ConsentRecord


class Contact(Base):
    __tablename__ = "contacts"
    __table_args__ = (
        UniqueConstraint("email", "client_company_id", name="uq_contact_email_ccid"),
        UniqueConstraint("client_company_id", "id", name="uq_contact_tenant_id"),
        ForeignKeyConstraint(
            ["client_company_id", "prospect_company_id"],
            ["prospect_companies.client_company_id", "prospect_companies.id"],
            name="fk_contact_tenant_prospect",
            ondelete="CASCADE",
        ),
    )

    id: Mapped[UUIDPk]
    prospect_company_id: Mapped[str] = mapped_column(
        ForeignKey("prospect_companies.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    client_company_id: Mapped[str] = mapped_column(
        ForeignKey("client_companies.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    job_title: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    email: Mapped[Optional[str]] = mapped_column(String(255), nullable=True, index=True)
    phone: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    source: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    verification_status: Mapped[str] = mapped_column(
        String(50), nullable=False, default="unverified"
    )
    outreach_eligibility: Mapped[str] = mapped_column(
        String(50), nullable=False, default="UNKNOWN"
    )
    is_suppressed: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    is_deleted: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    deleted_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    created_at: Mapped[CreatedUtc]
    updated_at: Mapped[UpdatedUtc]

    # Relationships
    consent_records: Mapped[list["ConsentRecord"]] = relationship(
        "ConsentRecord", back_populates="contact", lazy="dynamic"
    )

    def __repr__(self) -> str:  # pragma: no cover - debugging aid
        return f"<Contact id={self.id} name={self.name!r}>"
