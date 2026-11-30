"""Dashboard analytics API routes.

All endpoints are tenant-scoped and read-only. Tenant identity is
resolved by the backend from get_current_client_id() — the
X-Client-Id header is never read or trusted.
"""

from datetime import datetime, timezone
from typing import Any

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api import deps
from app.crud import dashboard as dashboard_crud
from app.schemas import DashboardResponse

router = APIRouter()


@router.get(
    "/summary",
    response_model=DashboardResponse,
    summary="Get aggregated CRM metrics for the current tenant",
)
def get_dashboard_summary(
    *,
    db: Session = Depends(deps.get_db),
    current_client_id: str = Depends(deps.get_current_client_id),
) -> Any:
    """Return real, tenant-scoped CRM metrics computed by the database.

    All counts use SQL COUNT/GROUP BY — no result sets are materialized
    in Python merely to count records. Soft-deleted records are excluded.
    Deal amounts are grouped by currency (no cross-currency summation).
    """
    prospect = dashboard_crud.get_prospect_metrics(db, current_client_id)
    contacts = dashboard_crud.get_contact_metrics(db, current_client_id)
    leads = dashboard_crud.get_lead_metrics(db, current_client_id)
    deals = dashboard_crud.get_deal_metrics(db, current_client_id)
    recent = dashboard_crud.get_recent_activities(db, current_client_id)

    summary = {
        "prospect_total": prospect["total"],
        "prospect_verified": prospect["verified"],
        "prospect_unverified": prospect["unverified"],
        "contact_total": contacts["total"],
        "contact_outreach_unknown": contacts["unknown"],
        "contact_outreach_eligible": contacts["eligible"],
        "contact_outreach_blocked": contacts["blocked"],
        "contact_outreach_suppressed": contacts["suppressed"],
        "lead_total": leads["total"],
        "lead_stages": leads["stages"],
        "deal_total": deals["total"],
        "deal_stages": deals["stages"],
        "deal_pipeline_by_currency": deals["pipeline_by_currency"],
        "last_updated": datetime.now(timezone.utc).isoformat(),
    }

    return DashboardResponse(summary=summary, recent_activity=recent)


# =============================================================================
# Financial Command Center - Financial Dashboard Endpoints
# =============================================================================

@router.get(
    "/financial/summary",
    summary="Get financial summary for the current tenant",
)
def get_financial_summary(
    *,
    db: Session = Depends(deps.get_db),
    current_client_id: str = Depends(deps.get_current_client_id),
    period_days: int = Query(30, ge=1, le=365),
) -> Any:
    """Return financial summary: gross collections, refunds, net, outstanding, commissions."""
    return dashboard_crud.get_financial_summary(db, current_client_id, period_days)


@router.get(
    "/financial/revenue-trend",
    summary="Get revenue trend over time",
)
def get_revenue_trend(
    *,
    db: Session = Depends(deps.get_db),
    current_client_id: str = Depends(deps.get_current_client_id),
    period_days: int = Query(30, ge=1, le=365),
    granularity: str = Query("DAILY", pattern="^(DAILY|WEEKLY|MONTHLY)$"),
) -> Any:
    """Return revenue trend over time periods with gross, net, MRR, ARR."""
    return dashboard_crud.get_revenue_trend(db, current_client_id, period_days, granularity)


@router.get(
    "/financial/payments",
    summary="Get payment metrics",
)
def get_payment_metrics(
    *,
    db: Session = Depends(deps.get_db),
    current_client_id: str = Depends(deps.get_current_client_id),
    period_days: int = Query(30, ge=1, le=365),
) -> Any:
    """Return payment metrics: completed, failed, pending counts and amounts."""
    return dashboard_crud.get_payment_metrics(db, current_client_id, period_days)


@router.get(
    "/financial/invoices",
    summary="Get invoice metrics",
)
def get_invoice_metrics(
    *,
    db: Session = Depends(deps.get_db),
    current_client_id: str = Depends(deps.get_current_client_id),
    period_days: int = Query(30, ge=1, le=365),
) -> Any:
    """Return invoice metrics: open, paid, overdue, aging."""
    return dashboard_crud.get_invoice_metrics(db, current_client_id, period_days)


@router.get(
    "/financial/commissions",
    summary="Get commission metrics",
)
def get_commission_metrics(
    *,
    db: Session = Depends(deps.get_db),
    current_client_id: str = Depends(deps.get_current_client_id),
    period_days: int = Query(30, ge=1, le=365),
) -> Any:
    """Return commission metrics: pending, approved, paid, clawback."""
    return dashboard_crud.get_commission_metrics(db, current_client_id, period_days)


@router.get(
    "/financial/transactions",
    summary="Get recent financial transactions",
)
def get_recent_transactions(
    *,
    db: Session = Depends(deps.get_db),
    current_client_id: str = Depends(deps.get_current_client_id),
    limit: int = Query(20, ge=1, le=100),
) -> Any:
    """Return recent financial transactions (payments, refunds, commissions)."""
    return dashboard_crud.get_recent_transactions(db, current_client_id, limit=limit)


@router.get(
    "/financial/analytics",
    summary="Get pre-computed analytics snapshots",
)
def get_analytics_snapshots(
    *,
    db: Session = Depends(deps.get_db),
    current_client_id: str = Depends(deps.get_current_client_id),
    limit: int = Query(10, ge=1, le=50),
) -> Any:
    """Return pre-computed analytics snapshots from RevenueAnalytics table."""
    return dashboard_crud.get_analytics_snapshots(db, current_client_id, limit)
