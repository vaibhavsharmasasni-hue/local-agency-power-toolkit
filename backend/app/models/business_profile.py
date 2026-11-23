"""Client Business DNA profile (Lead Hunter V2 Stage 01).

Persisted, editable business profile for each agency-client tenant.
Captures structured business facts WITHOUT inventing data — unknown fields
stay null/UNKNOWN. Uses JSON columns for flexible multi-value fields.
"""

from typing import Optional

from sqlalchemy import ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.types import JSON

from app.models.base import Base, UUIDPk, CreatedUtc, UpdatedUtc


class BusinessProfile(Base):
    __tablename__ = "business_profiles"

    id: Mapped[UUIDPk]
    client_company_id: Mapped[str] = mapped_column(
        ForeignKey("client_companies.id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
        index=True,
    )
    business_name: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    product_categories: Mapped[list] = mapped_column(JSON, nullable=False, default=list)
    offerings: Mapped[list] = mapped_column(JSON, nullable=False, default=list)
    problems_solved: Mapped[list] = mapped_column(JSON, nullable=False, default=list)
    target_markets: Mapped[list] = mapped_column(JSON, nullable=False, default=list)
    target_geography: Mapped[list] = mapped_column(JSON, nullable=False, default=list)
    positioning: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    value_propositions: Mapped[list] = mapped_column(JSON, nullable=False, default=list)
    exclusions: Mapped[list] = mapped_column(JSON, nullable=False, default=list)
    delivery_constraints: Mapped[list] = mapped_column(JSON, nullable=False, default=list)
    differentiators: Mapped[list] = mapped_column(JSON, nullable=False, default=list)
    required_qualifications: Mapped[list] = mapped_column(JSON, nullable=False, default=list)
    missing_fields: Mapped[list] = mapped_column(JSON, nullable=False, default=list)
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)

    created_at: Mapped[CreatedUtc]
    updated_at: Mapped[UpdatedUtc]

    def __repr__(self) -> str:  # pragma: no cover
        return f"<BusinessProfile id={self.id} tenant={self.client_company_id}>"