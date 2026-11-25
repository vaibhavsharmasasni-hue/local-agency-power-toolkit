"""Research monitoring snapshot CRUD (Stage 16, Command 018-R30).

Tenant-scoped. Monitors are computed on-demand; this CRUD persists
computed snapshots for cache/inspection purposes only.
"""

from typing import Optional, List
from datetime import datetime, timezone

from sqlalchemy.orm import Session

from app.crud.base import CRUDBase
from app.models.research_monitoring import ResearchMonitoringSnapshot


class ResearchMonitoringCRUD(CRUDBase[ResearchMonitoringSnapshot, dict, dict]):
    def upsert_snapshot(
        self,
        db: Session,
        *,
        client_company_id: str,
        metric_name: str,
        metric_value: float,
        numerator: int = 0,
        denominator: int = 0,
        sample_size: int = 0,
        period_start: datetime,
        period_end: datetime,
        limitations: Optional[str] = None,
    ) -> ResearchMonitoringSnapshot:
        snap = ResearchMonitoringSnapshot(
            client_company_id=client_company_id,
            metric_name=metric_name,
            metric_value=metric_value,
            numerator=numerator,
            denominator=denominator,
            sample_size=sample_size,
            period_start=period_start,
            period_end=period_end,
            limitations=limitations,
        )
        db.add(snap)
        db.flush()
        db.refresh(snap)
        return snap

    def get_latest_by_metric(
        self,
        db: Session,
        *,
        client_company_id: str,
        metric_name: str,
    ) -> Optional[ResearchMonitoringSnapshot]:
        return (
            db.query(ResearchMonitoringSnapshot)
            .filter(
                ResearchMonitoringSnapshot.client_company_id == client_company_id,
                ResearchMonitoringSnapshot.metric_name == metric_name,
            )
            .order_by(ResearchMonitoringSnapshot.computed_at.desc())
            .first()
        )

    def list_by_period(
        self,
        db: Session,
        *,
        client_company_id: str,
        period_start: datetime,
        period_end: datetime,
        limit: int = 100,
        offset: int = 0,
    ) -> List[ResearchMonitoringSnapshot]:
        return (
            db.query(ResearchMonitoringSnapshot)
            .filter(
                ResearchMonitoringSnapshot.client_company_id == client_company_id,
                ResearchMonitoringSnapshot.period_start >= period_start,
                ResearchMonitoringSnapshot.period_end <= period_end,
            )
            .order_by(ResearchMonitoringSnapshot.computed_at.desc())
            .offset(offset)
            .limit(limit)
            .all()
        )


research_monitoring = ResearchMonitoringCRUD(ResearchMonitoringSnapshot)
