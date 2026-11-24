"""Ideal Customer Profile (Lead Hunter V2 Stage 02).

Editable ICP linked to a Client Business DNA profile. Multiple ICP segments
per business are supported. Structured fit/exclusion criteria stored as
JSON. No personal-contact enrichment.
"""

from typing import Optional

from sqlalchemy import ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.types import JSON

from app.models.base import Base, UUIDPk, CreatedUtc, UpdatedUtc


class IdealCustomerProfile(Base):
    __tablename__ = "ideal_customer_profiles"

    id: Mapped[UUIDPk]
    client_company_id: Mapped[str] = mapped_column(
        ForeignKey("client_companies.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    business_profile_id: Mapped[str] = mapped_column(
        ForeignKey("business_profiles.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    target_industries: Mapped[list] = mapped_column(JSON, nullable=False, default=list)
    target_geography: Mapped[list] = mapped_column(JSON, nullable=False, default=list)
    size_bands: Mapped[list] = mapped_column(JSON, nullable=False, default=list)
    business_activities: Mapped[list] = mapped_column(JSON, nullable=False, default=list)
    legal_status: Mapped[list] = mapped_column(JSON, nullable=False, default=list)
    company_types: Mapped[list] = mapped_column(JSON, nullable=False, default=list)
    buyer_roles: Mapped[list] = mapped_column(JSON, nullable=False, default=list)
    positive_fit: Mapped[list] = mapped_column(JSON, nullable=False, default=list)
    negative_fit: Mapped[list] = mapped_column(JSON, nullable=False, default=list)
    required_criteria: Mapped[list] = mapped_column(JSON, nullable=False, default=list)
    min_evidence: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)

    created_at: Mapped[CreatedUtc]
    updated_at: Mapped[UpdatedUtc]

    def __repr__(self) -> str:  # pragma: no cover
        return f"<IdealCustomerProfile id={self.id} name={self.name!r}>"