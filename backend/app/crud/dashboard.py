"""CRUD operations for dashboard analytics.

All queries are tenant-scoped and exclude soft-deleted records.
Aggregation is performed on the database side using COUNT/GROUP BY
so full result sets are never materialized in Python merely to count.
"""

from decimal import Decimal
from typing import Any
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.crm_activity import CrmActivity
from app.models.deal import Deal
from app.models.lead import Lead
from app.models.contact import Contact
from app.models.prospect_company import ProspectCompany


def _active_filter(model: Any) -> Any:
    """Return a filter expression excluding soft-deleted records."""
    return model.is_deleted == False  # noqa: E712


def get_prospect_metrics(
    db: Session, client_company_id: str
) -> dict[str, int]:
    """Return prospect counts: total, verified, unverified."""
    total = (
        db.query(func.count(ProspectCompany.id))
        .filter(
            ProspectCompany.client_company_id == client_company_id,
            _active_filter(ProspectCompany),
        )
        .scalar()
        or 0
    )
    verified = (
        db.query(func.count(ProspectCompany.id))
        .filter(
            ProspectCompany.client_company_id == client_company_id,
            _active_filter(ProspectCompany),
            ProspectCompany.verification_status == "verified",
        )
        .scalar()
        or 0
    )
    unverified = total - verified
    return {
        "total": total,
        "verified": verified,
        "unverified": unverified,
    }


def get_contact_metrics(
    db: Session, client_company_id: str
) -> dict[str, int]:
    """Return contact counts: total and outreach eligibility breakdown."""
    total = (
        db.query(func.count(Contact.id))
        .filter(
            Contact.client_company_id == client_company_id,
            _active_filter(Contact),
        )
        .scalar()
        or 0
    )

    rows = (
        db.query(
            Contact.outreach_eligibility,
            func.count(Contact.id),
        )
        .filter(
            Contact.client_company_id == client_company_id,
            _active_filter(Contact),
        )
        .group_by(Contact.outreach_eligibility)
        .all()
    )

    breakdown: dict[str, int] = {elig: int(cnt) for elig, cnt in rows}

    return {
        "total": total,
        "unknown": breakdown.get("UNKNOWN", 0),
        "eligible": breakdown.get("ELIGIBLE", 0),
        "blocked": breakdown.get("BLOCKED", 0),
        "suppressed": breakdown.get("SUPPRESSED", 0),
    }


def get_lead_metrics(
    db: Session, client_company_id: str
) -> dict[str, Any]:
    """Return lead counts: total and stage breakdown."""
    total = (
        db.query(func.count(Lead.id))
        .filter(
            Lead.client_company_id == client_company_id,
            _active_filter(Lead),
        )
        .scalar()
        or 0
    )

    rows = (
        db.query(
            Lead.lead_stage,
            func.count(Lead.id),
        )
        .filter(
            Lead.client_company_id == client_company_id,
            _active_filter(Lead),
        )
        .group_by(Lead.lead_stage)
        .all()
    )

    stages: dict[str, int] = {stage: int(cnt) for stage, cnt in rows}

    return {
        "total": total,
        "stages": stages,
    }


def get_deal_metrics(
    db: Session, client_company_id: str
) -> dict[str, Any]:
    """Return deal counts, stage breakdown, and currency-separated pipeline value.

    Deal amounts are grouped by currency — different currencies are never
    summed together because no verified exchange-rate conversion exists.
    """
    total = (
        db.query(func.count(Deal.id))
        .filter(
            Deal.client_company_id == client_company_id,
            _active_filter(Deal),
        )
        .scalar()
        or 0
    )

    rows = (
        db.query(
            Deal.deal_stage,
            func.count(Deal.id),
        )
        .filter(
            Deal.client_company_id == client_company_id,
            _active_filter(Deal),
        )
        .group_by(Deal.deal_stage)
        .all()
    )

    stages: dict[str, int] = {stage: int(cnt) for stage, cnt in rows}

    currency_rows = (
        db.query(
            Deal.currency,
            func.coalesce(func.sum(Deal.quoted_amount), Decimal("0")),
        )
        .filter(
            Deal.client_company_id == client_company_id,
            _active_filter(Deal),
            Deal.quoted_amount.isnot(None),
        )
        .group_by(Deal.currency)
        .all()
    )

    pipeline_by_currency: dict[str, float] = {
        currency: float(total_amount)
        for currency, total_amount in currency_rows
    }

    return {
        "total": total,
        "stages": stages,
        "pipeline_by_currency": pipeline_by_currency,
    }


def get_recent_activities(
    db: Session, client_company_id: str, *, limit: int = 10
) -> list[dict[str, Any]]:
    """Return the most recent CRM activities, ordered by created_at desc."""
    rows = (
        db.query(CrmActivity)
        .filter(
            CrmActivity.client_company_id == client_company_id,
            _active_filter(CrmActivity),
        )
        .order_by(CrmActivity.created_at.desc())
        .limit(limit)
        .all()
    )

    return [
        {
            "id": str(r.id),
            "activity_type": r.activity_type,
            "activity_summary": r.activity_summary,
            "actor_type": r.actor_type,
            "execution_status": r.execution_status,
            "lead_id": str(r.lead_id) if r.lead_id else None,
            "deal_id": str(r.deal_id) if r.deal_id else None,
            "created_at": r.created_at.isoformat() if r.created_at else None,
        }
        for r in rows
    ]
