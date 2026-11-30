"""CRUD operations for dashboard analytics.

All queries are tenant-scoped and exclude soft-deleted records.
Aggregation is performed on the database side using COUNT/GROUP BY
so full result sets are never materialized in Python merely to count.
"""

from datetime import datetime, timezone, timedelta
from decimal import Decimal
from typing import Any

from sqlalchemy import func, or_
from sqlalchemy.orm import Session

from app.models.contact import Contact
from app.models.crm_activity import CrmActivity
from app.models.deal import Deal
from app.models.lead import Lead
from app.models.payment import (
    CommissionCalculation,
    CustomerSubscription,
    Invoice,
    PaymentTransaction,
    RefundRequest,
    RevenueAnalytics,
    RevenueLedgerEntry,
    SubscriptionPlan,
)
from app.models.prospect_company import ProspectCompany


def _active_filter(model: Any) -> Any:
    """Return a filter expression excluding soft-deleted records."""
    return model.is_deleted == False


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
            func.coalesce(func.sum(Deal.quoted_amount), Decimal(0)),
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


# =============================================================================
# Financial Command Center - Financial Dashboard Functions
# =============================================================================

def _active_filter(model: Any) -> Any:
    """Return a filter expression excluding soft-deleted records."""
    return model.is_deleted == False


def get_financial_summary(
    db: Session, client_company_id: str, period_days: int = 30
) -> dict[str, Any]:
    """Return financial summary: gross, refunds, net, outstanding, commissions."""
    period_start = datetime.now(timezone.utc) - timedelta(days=period_days)
    period_end = datetime.now(timezone.utc)
    
    # Gross collections: completed payments in period
    gross = (
        db.query(func.coalesce(func.sum(PaymentTransaction.amount_cents), 0))
        .filter(
            PaymentTransaction.tenant_id == client_company_id,
            PaymentTransaction.status == "COMPLETED",
            PaymentTransaction.completed_at >= period_start,
            PaymentTransaction.completed_at <= period_end,
        )
        .scalar()
        or 0
    )
    
    # Refunds: completed refunds in period
    refunds = (
        db.query(func.coalesce(func.sum(RefundRequest.amount_cents), 0))
        .filter(
            RefundRequest.tenant_id == client_company_id,
            RefundRequest.status == "COMPLETED",
            RefundRequest.completed_at >= period_start,
            RefundRequest.completed_at <= period_end,
        )
        .scalar()
        or 0
    )
    
    # Outstanding invoices: OPEN/DRAFT invoices
    outstanding = (
        db.query(func.coalesce(func.sum(Invoice.amount_cents), 0))
        .filter(
            Invoice.tenant_id == client_company_id,
            Invoice.status.in_(["OPEN", "DRAFT"]),
            Invoice.due_date <= period_end,
        )
        .scalar()
        or 0
    )
    
    # Commission liability: approved but unpaid
    commission_liability = (
        db.query(func.coalesce(func.sum(CommissionCalculation.commission_amount_cents), 0))
        .filter(
            CommissionCalculation.tenant_id == client_company_id,
            CommissionCalculation.status == "APPROVED",
        )
        .scalar()
        or 0
    )
    
    # Commission paid in period
    commission_paid = (
        db.query(func.coalesce(func.sum(CommissionCalculation.commission_amount_cents), 0))
        .filter(
            CommissionCalculation.tenant_id == client_company_id,
            CommissionCalculation.status == "PAID",
            CommissionCalculation.paid_at >= period_start,
            CommissionCalculation.paid_at <= period_end,
        )
        .scalar()
        or 0
    )
    
    return {
        "period_start": period_start.isoformat(),
        "period_end": period_end.isoformat(),
        "gross_collections_cents": int(gross),
        "refunds_cents": int(refunds),
        "net_collections_cents": int(gross - refunds),
        "outstanding_invoices_cents": int(outstanding),
        "commission_liability_cents": int(commission_liability),
        "commission_paid_cents": int(commission_paid),
        "currency": "INR",
    }


def get_revenue_trend(
    db: Session, client_company_id: str, period_days: int = 30, granularity: str = "DAILY"
) -> list[dict[str, Any]]:
    """Return revenue trend over time periods."""
    period_end = datetime.now(timezone.utc)
    period_start = period_end - timedelta(days=period_days)
    
    if granularity == "DAILY":
        interval_days = 1
    elif granularity == "WEEKLY":
        interval_days = 7
    elif granularity == "MONTHLY":
        interval_days = 30
    else:
        interval_days = 1
    
    periods = []
    current = period_start
    while current <= period_end:
        next_period = current + timedelta(days=interval_days)
        if next_period > period_end:
            next_period = period_end + timedelta(seconds=1)
        periods.append((current, next_period - timedelta(seconds=1)))
        current = next_period
    
    trend_points = []
    for p_start, p_end in periods:
        # Gross collections
        gross = (
            db.query(func.coalesce(func.sum(PaymentTransaction.amount_cents), 0))
            .filter(
                PaymentTransaction.tenant_id == client_company_id,
                PaymentTransaction.status == "COMPLETED",
                PaymentTransaction.completed_at >= p_start,
                PaymentTransaction.completed_at <= p_end,
            )
            .scalar()
            or 0
        )
        
        # Refunds
        refunds = (
            db.query(func.coalesce(func.sum(RefundRequest.amount_cents), 0))
            .filter(
                RefundRequest.tenant_id == client_company_id,
                RefundRequest.status == "COMPLETED",
                RefundRequest.completed_at >= p_start,
                RefundRequest.completed_at <= p_end,
            )
            .scalar()
            or 0
        )
        
        # MRR
        mrr = (
            db.query(func.coalesce(func.sum(SubscriptionPlan.amount_cents), 0))
            .select_from(
                CustomerSubscription.__table__.join(SubscriptionPlan, CustomerSubscription.plan_id == SubscriptionPlan.id)
            )
            .filter(
                CustomerSubscription.tenant_id == client_company_id,
                CustomerSubscription.status == "ACTIVE",
                CustomerSubscription.current_period_start <= p_end,
                or_(
                    CustomerSubscription.current_period_end.is_(None),
                    CustomerSubscription.current_period_end >= p_start,
                ),
            )
            .scalar()
            or 0
        )
        
        trend_points.append({
            "period": p_start.strftime("%Y-%m-%d"),
            "gross_collections_cents": int(gross),
            "refunds_cents": int(refunds),
            "net_collections_cents": int(gross - refunds),
            "mrr_cents": int(mrr),
            "arr_cents": int(mrr * 12),
        })
    
    return trend_points


def get_payment_metrics(
    db: Session, client_company_id: str, period_days: int = 30
) -> dict[str, Any]:
    """Return payment metrics: completed, failed, pending counts and amounts."""
    period_start = datetime.now(timezone.utc) - timedelta(days=period_days)
    period_end = datetime.now(timezone.utc)
    
    # Completed payments
    completed = (
        db.query(
            func.count(PaymentTransaction.id),
            func.coalesce(func.sum(PaymentTransaction.amount_cents), 0),
        )
        .filter(
            PaymentTransaction.tenant_id == client_company_id,
            PaymentTransaction.status == "COMPLETED",
            PaymentTransaction.completed_at >= period_start,
            PaymentTransaction.completed_at <= period_end,
        )
        .first()
    )
    
    # Failed payments
    failed = (
        db.query(
            func.count(PaymentTransaction.id),
            func.coalesce(func.sum(PaymentTransaction.amount_cents), 0),
        )
        .filter(
            PaymentTransaction.tenant_id == client_company_id,
            PaymentTransaction.status == "FAILED",
            PaymentTransaction.created_at >= period_start,
            PaymentTransaction.created_at <= period_end,
        )
        .first()
    )
    
    # Pending payments
    pending = (
        db.query(
            func.count(PaymentTransaction.id),
            func.coalesce(func.sum(PaymentTransaction.amount_cents), 0),
        )
        .filter(
            PaymentTransaction.tenant_id == client_company_id,
            PaymentTransaction.status == "PENDING",
            PaymentTransaction.created_at >= period_start,
            PaymentTransaction.created_at <= period_end,
        )
        .first()
    )
    
    return {
        "completed": {"count": int(completed[0]) if completed else 0, "amount_cents": int(completed[1]) if completed else 0},
        "failed": {"count": int(failed[0]) if failed else 0, "amount_cents": int(failed[1]) if failed else 0},
        "pending": {"count": int(pending[0]) if pending else 0, "amount_cents": int(pending[1]) if pending else 0},
    }


def get_invoice_metrics(
    db: Session, client_company_id: str, period_days: int = 30
) -> dict[str, Any]:
    """Return invoice metrics: open, paid, overdue, aging."""
    period_end = datetime.now(timezone.utc)
    
    # Open invoices
    open_invoices = (
        db.query(
            func.count(Invoice.id),
            func.coalesce(func.sum(Invoice.amount_cents), 0),
        )
        .filter(
            Invoice.tenant_id == client_company_id,
            Invoice.status.in_(["OPEN", "DRAFT"]),
        )
        .first()
    )
    
    # Paid invoices in period
    period_start = period_end - timedelta(days=period_days)
    paid_invoices = (
        db.query(
            func.count(Invoice.id),
            func.coalesce(func.sum(Invoice.amount_cents), 0),
        )
        .filter(
            Invoice.tenant_id == client_company_id,
            Invoice.status == "PAID",
            Invoice.paid_at >= period_start,
            Invoice.paid_at <= period_end,
        )
        .first()
    )
    
    # Overdue invoices (OPEN with due_date < now)
    overdue_invoices = (
        db.query(
            func.count(Invoice.id),
            func.coalesce(func.sum(Invoice.amount_cents), 0),
        )
        .filter(
            Invoice.tenant_id == client_company_id,
            Invoice.status.in_(["OPEN", "DRAFT"]),
            Invoice.due_date < period_end,
        )
        .first()
    )
    
    return {
        "open": {"count": int(open_invoices[0]) if open_invoices else 0, "amount_cents": int(open_invoices[1]) if open_invoices else 0},
        "paid": {"count": int(paid_invoices[0]) if paid_invoices else 0, "amount_cents": int(paid_invoices[1]) if paid_invoices else 0},
        "overdue": {"count": int(overdue_invoices[0]) if overdue_invoices else 0, "amount_cents": int(overdue_invoices[1]) if overdue_invoices else 0},
    }


def get_commission_metrics(
    db: Session, client_company_id: str, period_days: int = 30
) -> dict[str, Any]:
    """Return commission metrics: pending, approved, paid, clawback."""
    period_start = datetime.now(timezone.utc) - timedelta(days=period_days)
    period_end = datetime.now(timezone.utc)
    
    # Pending commissions (CALCULATED)
    pending = (
        db.query(
            func.count(CommissionCalculation.id),
            func.coalesce(func.sum(CommissionCalculation.commission_amount_cents), 0),
        )
        .filter(
            CommissionCalculation.tenant_id == client_company_id,
            CommissionCalculation.status == "CALCULATED",
        )
        .first()
    )
    
    # Approved commissions (liability)
    approved = (
        db.query(
            func.count(CommissionCalculation.id),
            func.coalesce(func.sum(CommissionCalculation.commission_amount_cents), 0),
        )
        .filter(
            CommissionCalculation.tenant_id == client_company_id,
            CommissionCalculation.status == "APPROVED",
        )
        .first()
    )
    
    # Paid commissions in period
    paid = (
        db.query(
            func.count(CommissionCalculation.id),
            func.coalesce(func.sum(CommissionCalculation.commission_amount_cents), 0),
        )
        .filter(
            CommissionCalculation.tenant_id == client_company_id,
            CommissionCalculation.status == "PAID",
            CommissionCalculation.paid_at >= period_start,
            CommissionCalculation.paid_at <= period_end,
        )
        .first()
    )
    
    # Commission reversals (clawbacks)
    clawbacks = (
        db.query(
            func.count(RevenueLedgerEntry.id),
            func.coalesce(func.sum(RevenueLedgerEntry.amount_cents), 0),
        )
        .filter(
            RevenueLedgerEntry.tenant_id == client_company_id,
            RevenueLedgerEntry.entry_type == "COMMISSION",
            RevenueLedgerEntry.amount_cents < 0,
            RevenueLedgerEntry.created_at >= period_start,
            RevenueLedgerEntry.created_at <= period_end,
        )
        .first()
    )
    
    return {
        "pending": {"count": int(pending[0]) if pending else 0, "amount_cents": int(pending[1]) if pending else 0},
        "approved": {"count": int(approved[0]) if approved else 0, "amount_cents": int(approved[1]) if approved else 0},
        "paid": {"count": int(paid[0]) if paid else 0, "amount_cents": int(paid[1]) if paid else 0},
        "clawbacks": {"count": int(clawbacks[0]) if clawbacks else 0, "amount_cents": int(clawbacks[1]) if clawbacks else 0},
    }


def get_recent_transactions(
    db: Session, client_company_id: str, *, limit: int = 20
) -> list[dict[str, Any]]:
    """Return recent financial transactions (payments, refunds, commissions)."""
    # Recent payments
    payments = (
        db.query(PaymentTransaction)
        .filter(
            PaymentTransaction.tenant_id == client_company_id,
        )
        .order_by(PaymentTransaction.created_at.desc())
        .limit(limit)
        .all()
    )
    
    # Recent refunds
    refunds = (
        db.query(RefundRequest)
        .filter(
            RefundRequest.tenant_id == client_company_id,
        )
        .order_by(RefundRequest.requested_at.desc())
        .limit(limit)
        .all()
    )
    
    # Combine and sort by created_at
    all_txns = []
    for p in payments:
        all_txns.append({
            "id": str(p.id),
            "type": "payment",
            "status": p.status,
            "amount_cents": int(p.amount_cents),
            "currency": p.currency,
            "description": f"Payment {p.id[:8]}...",
            "created_at": p.created_at.isoformat() if p.created_at else None,
            "completed_at": p.completed_at.isoformat() if p.completed_at else None,
        })
    
    for r in refunds:
        all_txns.append({
            "id": str(r.id),
            "type": "refund",
            "status": r.status,
            "amount_cents": int(r.amount_cents),
            "currency": r.currency,
            "description": f"Refund {r.id[:8]}...",
            "created_at": r.requested_at.isoformat() if r.requested_at else None,
            "completed_at": r.completed_at.isoformat() if r.completed_at else None,
        })
    
    # Sort by created_at desc
    all_txns.sort(key=lambda x: x["created_at"] or "", reverse=True)
    
    return all_txns[:limit]


def get_analytics_snapshots(
    db: Session, client_company_id: str, limit: int = 10
) -> list[dict[str, Any]]:
    """Return pre-computed analytics snapshots."""
    snapshots = (
        db.query(RevenueAnalytics)
        .filter(
            RevenueAnalytics.tenant_id == client_company_id,
        )
        .order_by(RevenueAnalytics.period_start.desc())
        .limit(limit)
        .all()
    )
    
    return [
        {
            "id": str(s.id),
            "period_start": s.period_start.isoformat() if s.period_start else None,
            "period_end": s.period_end.isoformat() if s.period_end else None,
            "granularity": s.granularity,
            "gross_collections_cents": int(s.gross_collections_cents),
            "refunds_cents": int(s.refunds_cents),
            "net_collections_cents": int(s.net_collections_cents),
            "outstanding_invoices_cents": int(s.outstanding_invoices_cents),
            "commission_liability_cents": int(s.commission_liability_cents),
            "commission_paid_cents": int(s.commission_paid_cents),
            "mrr_cents": int(s.mrr_cents),
            "arr_cents": int(s.arr_cents),
            "computed_at": s.computed_at.isoformat() if s.computed_at else None,
        }
        for s in snapshots
    ]
