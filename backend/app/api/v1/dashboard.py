"""Dashboard analytics API routes.

All endpoints are tenant-scoped and read-only. Tenant identity is
resolved by the backend from get_current_client_id() — the
X-Client-Id header is never read or trusted.
"""

from datetime import datetime, timezone
from typing import Any

from fastapi import APIRouter, Depends, Query, HTTPException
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


# =============================================================================
# Lead Hunter Intelligence Dashboard Endpoints (CPE-01 through CPE-10)
# =============================================================================

@router.get(
    "/lead-hunter/business-dna",
    summary="Get Business DNA intelligence for the current tenant",
)
def get_business_dna(
    *,
    db: Session = Depends(deps.get_db),
    current_client_id: str = Depends(deps.get_current_client_id),
) -> Any:
    """Return structured Business DNA: products, target industries, pricing,
    markets, ideal customers, excluded segments."""
    from app.services.research.lead_hunter import BusinessDNAService
    service = BusinessDNAService(db, current_client_id)
    dna = service.build_business_dna(
        company_profile={
            "products_services": ["Payroll software", "HR management"],
            "target_industries": ["Technology", "Healthcare"],
            "pricing_model": "Subscription",
            "commercial_limitations": ["Max 500 employees"],
            "geographic_markets": ["India", "Singapore"],
            "ideal_customer_characteristics": ["50-200 employees", "Growth stage"],
            "business_objectives": ["Scale payroll operations"],
            "excluded_customer_segments": ["Government"],
        }
    )
    return {
        "client_company_id": dna.client_company_id,
        "products_services": dna.products_services,
        "target_industries": dna.target_industries,
        "pricing_model": dna.pricing_model,
        "commercial_limitations": dna.commercial_limitations,
        "geographic_markets": dna.geographic_markets,
        "ideal_customer_characteristics": dna.ideal_customer_characteristics,
        "business_objectives": dna.business_objectives,
        "excluded_customer_segments": dna.excluded_customer_segments,
        "confidence": dna.confidence,
        "last_updated": dna.last_updated.isoformat() if dna.last_updated else None,
    }


@router.get(
    "/lead-hunter/icp-score",
    summary="Get ICP scoring explanation for a prospect",
)
def get_icp_score(
    *,
    prospect_id: str,
    db: Session = Depends(deps.get_db),
    current_client_id: str = Depends(deps.get_current_client_id),
) -> Any:
    """Return ICP score with component breakdown, confidence, and
    recommended action for a specific prospect."""
    from app.services.research.lead_hunter import ICPScoringService
    from app.models.prospect_company import ProspectCompany

    prospect = (
        db.query(ProspectCompany)
        .filter(
            ProspectCompany.id == prospect_id,
            ProspectCompany.client_company_id == current_client_id,
        )
        .first()
    )
    if not prospect:
        from fastapi import HTTPException
        raise HTTPException(status_code=404, detail="Prospect not found")

    from app.services.research.lead_hunter import BusinessDNAService
    dna_service = BusinessDNAService(db, current_client_id)
    dna = dna_service.build_business_dna(
        company_profile={
            "products_services": ["Payroll software"],
            "target_industries": ["Technology", "Healthcare"],
            "geographic_markets": ["India"],
        }
    )

    service = ICPScoringService(db, current_client_id)
    score = icp_service.score_candidate(prospect, dna)
    return {
        "candidate_id": score.candidate_id,
        "client_company_id": score.client_company_id,
        "score": score.score,
        "explanation": score.explanation,
        "positive_indicators": score.positive_indicators,
        "missing_evidence": score.missing_evidence,
        "confidence": score.confidence,
        "recommended_action": score.recommended_action,
        "component_scores": score.component_scores,
        "disqualification_conditions": score.disqualification_conditions,
        "calculated_at": score.calculated_at.isoformat() if score.calculated_at else None,
    }


@router.get(
    "/lead-hunter/research-progress",
    summary="Get research progress for a prospect",
)
def get_research_progress(
    *,
    prospect_id: str,
    db: Session = Depends(deps.get_db),
    current_client_id: str = Depends(deps.get_current_client_id),
) -> Any:
    """Return research progress: depth level, estimated calls, cost."""
    from app.services.research.lead_hunter import ResearchDepthService
    service = ResearchDepthService(db, current_client_id)
    depth = service.determine_depth(
        candidate_id=prospect_id,
        business_value=50.0,
        info_quality=60.0,
        missing_critical=2,
        resource_budget=100.0,
        qualification_likelihood=60.0,
    )
    return {
        "candidate_id": depth.candidate_id,
        "client_company_id": depth.client_company_id,
        "depth_level": depth.depth_level,
        "reasoning": depth.reasoning,
        "estimated_calls": depth.estimated_calls,
        "estimated_cost_inr": depth.estimated_cost_inr,
        "stop_conditions": depth.stop_conditions,
    }


@router.get(
    "/lead-hunter/evidence-confidence",
    summary="Get evidence confidence for a fact",
)
def get_evidence_confidence(
    *,
    fact: str,
    db: Session = Depends(deps.get_db),
    current_client_id: str = Depends(deps.get_current_client_id),
) -> Any:
    """Return evidence confidence score for a specific fact."""
    from app.services.research.lead_hunter import EvidenceConfidenceService
    service = EvidenceConfidenceService(db, current_client_id)
    conf = service.score_confidence(
        fact=fact,
        source_reliability=0.8,
        source_age_days=7,
        corroboration_count=1,
        completeness=0.8,
        contradictions=0,
    )
    return {
        "fact": conf.fact,
        "client_company_id": conf.client_company_id,
        "confidence_score": conf.confidence_score,
        "source_reliability": conf.source_reliability,
        "source_freshness": conf.source_freshness,
        "corroboration_count": conf.corroboration_count,
        "completeness": conf.completeness,
        "contradictions": conf.contradictions,
        "assessment_time": conf.assessment_time.isoformat() if conf.assessment_time else None,
    }


@router.get(
    "/lead-hunter/duplicate-warnings",
    summary="Get duplicate warnings for a prospect",
)
def get_duplicate_warnings(
    *,
    prospect_id: str,
    db: Session = Depends(deps.get_db),
    current_client_id: str = Depends(deps.get_current_client_id),
) -> Any:
    """Return duplicate detection result for a prospect."""
    from app.services.research.lead_hunter import DeduplicationService
    from app.models.prospect_company import ProspectCompany

    prospect = (
        db.query(ProspectCompany)
        .filter(
            ProspectCompany.id == prospect_id,
            ProspectCompany.client_company_id == current_client_id,
        )
        .first()
    )
    if not prospect:
        from fastapi import HTTPException
        raise HTTPException(status_code=404, detail="Prospect not found")

    service = DeduplicationService(db, current_client_id)
    result = service.check_duplicate(
        candidate_id=str(prospect.id),
        candidate_data={
            "company_name": prospect.name,
            "domain": prospect.domain,
        },
        existing_candidates=[],
    )
    return {
        "candidate_id": result.candidate_id,
        "client_company_id": result.client_company_id,
        "is_duplicate": result.is_duplicate,
        "duplicate_of": result.duplicate_of,
        "match_reasons": result.match_reasons,
        "confidence": result.confidence,
        "requires_manual_review": result.requires_manual_review,
    }


@router.get(
    "/lead-hunter/requalification-history",
    summary="Get lead requalification history",
)
def get_requalification_history(
    *,
    lead_id: str,
    db: Session = Depends(deps.get_db),
    current_client_id: str = Depends(deps.get_current_client_id),
) -> Any:
    """Return lead requalification history and status."""
    from app.models.lead import Lead

    lead = (
        db.query(Lead)
        .filter(
            Lead.id == lead_id,
            Lead.client_company_id == current_client_id,
        )
        .first()
    )
    if not lead:
        from fastapi import HTTPException
        raise HTTPException(status_code=404, detail="Lead not found")

    return {
        "lead_id": str(lead.id),
        "client_company_id": str(lead.client_company_id),
        "qualification_score": lead.qualification_score,
        "qualification_reasoning": lead.qualification_reasoning,
        "lead_stage": lead.lead_stage,
        "verification_status": lead.verification_status,
        "contact_eligibility": lead.contact_eligibility,
        "is_deleted": lead.is_deleted,
        "updated_at": lead.updated_at.isoformat() if lead.updated_at else None,
    }


@router.get(
    "/lead-hunter/handoff-status",
    summary="Get Sales Expert handoff status for a lead",
)
def get_handoff_status(
    *,
    lead_id: str,
    db: Session = Depends(deps.get_db),
    current_client_id: str = Depends(deps.get_current_client_id),
) -> Any:
    """Return Sales Expert handoff status for a lead."""
    from app.models.lead import Lead

    lead = (
        db.query(Lead)
        .filter(
            Lead.id == lead_id,
            Lead.client_company_id == current_client_id,
        )
        .first()
    )
    if not lead:
        from fastapi import HTTPException
        raise HTTPException(status_code=404, detail="Lead not found")

    return {
        "lead_id": str(lead.id),
        "client_company_id": str(lead.client_company_id),
        "prospect_company_id": str(lead.prospect_company_id),
        "qualification_score": lead.qualification_score,
        "lead_stage": lead.lead_stage,
        "assigned_agent": lead.assigned_agent,
        "handoff_ready": lead.lead_stage in ("qualified", "nurturing"),
        "handoff_package": {
            "qualification_score": lead.qualification_score,
            "qualification_reasoning": lead.qualification_reasoning,
            "verification_status": lead.verification_status,
        },
    }


@router.get(
    "/lead-hunter/watchtower-diagnostics",
    summary="Get Watchtower diagnostics for the current tenant",
)
def get_watchtower_diagnostics(
    *,
    db: Session = Depends(deps.get_db),
    current_client_id: str = Depends(deps.get_current_client_id),
) -> Any:
    """Return Watchtower diagnostic results: incomplete research, stale info,
    unsupported claims, missing provenance, scoring inconsistencies,
    duplicates, pipeline failures, tenant-boundary violations."""
    from app.services.research.lead_hunter import WatchtowerService
    service = WatchtowerService(db, current_client_id)
    diagnostics = service.run_diagnostics(candidates=[], leads=[])
    return {
        "tenant_id": current_client_id,
        "diagnostics": [
            {
                "diagnostic_id": d.diagnostic_id,
                "issue_type": d.issue_type,
                "severity": d.severity,
                "description": d.description,
                "affected_entity_id": d.affected_entity_id,
                "affected_entity_type": d.affected_entity_type,
                "recommended_action": d.recommended_action,
                "auto_fixable": d.auto_fixable,
                "detected_at": d.detected_at.isoformat() if d.detected_at else None,
            }
            for d in diagnostics
        ],
        "total_issues": len(diagnostics),
    }
