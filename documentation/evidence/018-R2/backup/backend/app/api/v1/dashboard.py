"""Dashboard analytics API routes.

All endpoints are tenant-scoped and read-only. Tenant identity is
resolved by the backend from get_current_client_id() — the
X-Client-Id header is never read or trusted.
"""

from datetime import datetime, timezone
from typing import Any
from fastapi import APIRouter, Depends, HTTPException, status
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
