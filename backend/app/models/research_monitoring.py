"""Research monitoring snapshot model (Stage 16, Command 018-R30).

Computed-on-demand cache of monitoring metrics over actual stored
research events. Not authoritative — metrics are recomputed from source
tables on each request. Tenant-scoped.
"""

from datetime import datetime

from sqlalchemy import REAL, DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, CreatedUtc, UUIDPk


class ResearchMonitoringSnapshot(Base):
    __tablename__ = "research_monitoring_snapshot"
    __table_args__ = (
        # Indexes are created in migration 012.
    )

    id: Mapped[UUIDPk]
    client_company_id: Mapped[str] = mapped_column(
        ForeignKey("client_companies.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    metric_name: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    metric_value: Mapped[float] = mapped_column(REAL, nullable=False)
    numerator: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    denominator: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    sample_size: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    period_start: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    period_end: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    computed_at: Mapped[CreatedUtc]
    limitations: Mapped[str | None] = mapped_column(
        Text, nullable=True, default=None
    )  # JSON or free-text limitations

    def __repr__(self) -> str:  # pragma: no cover - debugging aid
        return f"<ResearchMonitoringSnapshot metric={self.metric_name!r} value={self.metric_value}>"
