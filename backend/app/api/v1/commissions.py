"""P-04: Commission Calculation API endpoints."""

import uuid
from datetime import datetime, timezone, timedelta
from typing import Optional, List, Dict
from fastapi import APIRouter, Depends, Query, status, HTTPException
from sqlalchemy import select, desc, func, and_, or_
from sqlalchemy.ext.asyncio import AsyncSession

from app.database_async import get_db_session
from app.api.deps import get_current_user
from app.models.payment import (
    CommissionRule,
    CommissionCalculation,
    PaymentTransaction,
)
from app.models.call_history import CallRecord
from app.schemas.payment import (
    CommissionRuleCreate,
    CommissionRuleRead,
    CommissionRuleListResponse,
    CommissionCalculationRead,
    CommissionCalculationListResponse,
    CommissionCalculateRequest,
    CommissionApproveRequest,
    CommissionPayoutScheduleResponse,
)

router = APIRouter(prefix="/commissions", tags=["commissions"])


# =============================================================================
# Commission Rules
# =============================================================================

@router.post("/rules", response_model=CommissionRuleRead, status_code=status.HTTP_201_CREATED)
async def create_commission_rule(
    rule_data: CommissionRuleCreate,
    db: AsyncSession = Depends(get_db_session),
    current_user: dict = Depends(get_current_user),
):
    """Create a new commission rule."""
    tenant_id = current_user["tenant_id"]
    
    rule = CommissionRule(
        tenant_id=tenant_id,
        name=rule_data.name,
        rule_type=rule_data.rule_type,
        config=rule_data.config,
        is_active=rule_data.is_active,
        effective_from=rule_data.effective_from,
        effective_to=rule_data.effective_to,
    )
    
    db.add(rule)
    await db.commit()
    await db.refresh(rule)
    
    return rule


@router.get("/rules", response_model=CommissionRuleListResponse)
async def list_commission_rules(
    is_active: Optional[bool] = Query(None),
    rule_type: Optional[str] = Query(None, pattern="^(FLAT_RATE|TIERED|VOLUME_BASED|SPLIT)$"),
    limit: int = Query(50, ge=1, le=100),
    offset: int = Query(0, ge=0),
    db: AsyncSession = Depends(get_db_session),
    current_user: dict = Depends(get_current_user),
):
    """List commission rules for the current tenant."""
    tenant_id = current_user["tenant_id"]
    
    query = select(CommissionRule).where(CommissionRule.tenant_id == tenant_id)
    
    if is_active is not None:
        query = query.where(CommissionRule.is_active == is_active)
    
    if rule_type:
        query = query.where(CommissionRule.rule_type == rule_type)
    
    query = query.order_by(desc(CommissionRule.created_at))
    
    # Get total count
    count_query = select(func.count()).select_from(query.subquery())
    total = (await db.execute(count_query)).scalar_one()
    
    # Apply pagination
    query = query.limit(limit).offset(offset)
    
    result = await db.execute(query)
    rules = result.scalars().all()
    
    return CommissionRuleListResponse(
        rules=[CommissionRuleRead.model_validate(r) for r in rules],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.get("/rules/{rule_id}", response_model=CommissionRuleRead)
async def get_commission_rule(
    rule_id: str,
    db: AsyncSession = Depends(get_db_session),
    current_user: dict = Depends(get_current_user),
):
    """Get a specific commission rule."""
    tenant_id = current_user["tenant_id"]
    
    result = await db.execute(
        select(CommissionRule).where(
            CommissionRule.id == rule_id,
            CommissionRule.tenant_id == tenant_id
        )
    )
    rule = result.scalar_one_or_none()
    
    if not rule:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Commission rule not found"
        )
    
    return rule


# =============================================================================
# Commission Calculation
# =============================================================================

def _calculate_commission(rule: CommissionRule, gross_amount_cents: int) -> Dict:
    """Calculate commission based on rule configuration."""
    rule_type = rule.rule_type
    config = rule.config
    
    if rule_type == "FLAT_RATE":
        rate_percent = config.get("rate_percent", 0)
        commission = int(gross_amount_cents * rate_percent / 100)
        return {
            "commission_amount_cents": commission,
            "split_details": {"default": commission}
        }
    
    elif rule_type == "TIERED":
        tiers = config.get("tiers", [])  # [{"threshold": 100000, "rate_percent": 10}, ...]
        remaining = gross_amount_cents
        total_commission = 0
        split_details = {}
        
        for i, tier in enumerate(tiers):
            threshold = tier.get("threshold", 0)
            rate = tier.get("rate_percent", 0)
            tier_amount = min(remaining, threshold) if threshold > 0 else remaining
            tier_commission = int(tier_amount * rate / 100)
            total_commission += tier_commission
            split_details[f"tier_{i+1}"] = tier_commission
            remaining -= tier_amount
            if remaining <= 0:
                break
        
        return {
            "commission_amount_cents": total_commission,
            "split_details": split_details
        }
    
    elif rule_type == "VOLUME_BASED":
        thresholds = config.get("thresholds", [])  # [{"min_amount": 100000, "rate_percent": 5}, ...]
        rate = config.get("base_rate_percent", 0)
        
        for threshold in thresholds:
            if gross_amount_cents >= threshold.get("min_amount", 0):
                rate = threshold.get("rate_percent", rate)
        
        commission = int(gross_amount_cents * rate / 100)
        return {
            "commission_amount_cents": commission,
            "split_details": {"volume_based": commission}
        }
    
    elif rule_type == "SPLIT":
        split_ratios = config.get("split_ratios", {})  # {"agent_1": 0.6, "agent_2": 0.4}
        total_ratio = sum(split_ratios.values())
        
        if total_ratio == 0:
            return {"commission_amount_cents": 0, "split_details": {}}
        
        commission = int(gross_amount_cents * config.get("total_rate_percent", 10) / 100)
        split_details = {}
        
        for agent, ratio in split_ratios.items():
            agent_amount = int(commission * ratio / total_ratio)
            split_details[agent] = agent_amount
        
        return {
            "commission_amount_cents": commission,
            "split_details": split_details
        }
    
    return {"commission_amount_cents": 0, "split_details": {}}


@router.post("/calculate", response_model=List[CommissionCalculationRead])
async def calculate_commissions(
    calc_request: CommissionCalculateRequest,
    db: AsyncSession = Depends(get_db_session),
    current_user: dict = Depends(get_current_user),
):
    """Calculate commissions for payments in a period."""
    tenant_id = current_user["tenant_id"]
    
    # Get active rules for tenant
    rules_result = await db.execute(
        select(CommissionRule).where(
            CommissionRule.tenant_id == tenant_id,
            CommissionRule.is_active == True,
            CommissionRule.effective_from <= datetime.now(timezone.utc),
            or_(
                CommissionRule.effective_to.is_(None),
                CommissionRule.effective_to >= datetime.now(timezone.utc)
            )
        )
    )
    rules = rules_result.scalars().all()
    
    if not rules:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No active commission rules found for tenant"
        )
    
    # Get payments in period
    payments_query = select(PaymentTransaction).where(
        PaymentTransaction.tenant_id == tenant_id,
        PaymentTransaction.status == "COMPLETED",
    )
    
    if calc_request.period_start:
        payments_query = payments_query.where(
            PaymentTransaction.completed_at >= calc_request.period_start
        )
    
    if calc_request.period_end:
        payments_query = payments_query.where(
            PaymentTransaction.completed_at <= calc_request.period_end
        )
    
    if calc_request.payment_ids:
        payments_query = payments_query.where(
            PaymentTransaction.id.in_(calc_request.payment_ids)
        )
    
    payments_result = await db.execute(payments_query)
    payments = payments_result.scalars().all()
    
    if not payments:
        return []
    
    # Get call records for payment context
    payment_ids = [p.id for p in payments]
    call_records_result = await db.execute(
        select(CallRecord).where(CallRecord.id.in_(payment_ids))
    )
    call_records = {cr.id: cr for cr in call_records_result.scalars().all()}
    
    # Calculate commissions for each payment
    calculations = []
    
    for payment in payments:
        # Check if commission already calculated for this payment
        existing = await db.execute(
            select(CommissionCalculation).where(
                CommissionCalculation.payment_transaction_id == payment.id,
                CommissionCalculation.tenant_id == tenant_id
            )
        )
        if existing.scalar_one_or_none():
            continue  # Skip already calculated
        
        # Apply first matching rule (or all rules if multiple applicable)
        for rule in rules:
            calc_result = _calculate_commission(rule, payment.amount_cents)
            
            call_record_id = None
            if payment.call_record_id:
                call_record_id = payment.call_record_id
            elif payment.id in call_records:
                call_record_id = payment.id
            
            calculation = CommissionCalculation(
                tenant_id=tenant_id,
                rule_id=rule.id,
                call_record_id=call_record_id,
                payment_transaction_id=payment.id,
                gross_amount_cents=payment.amount_cents,
                commission_amount_cents=calc_result["commission_amount_cents"],
                split_details=calc_result["split_details"],
                status="PENDING",
            )
            
            db.add(calculation)
            calculations.append(calculation)
    
    await db.commit()
    
    # Refresh all calculations
    for calc in calculations:
        await db.refresh(calc)
    
    return [CommissionCalculationRead.model_validate(c) for c in calculations]


@router.get("", response_model=CommissionCalculationListResponse)
async def list_commission_calculations(
    status: Optional[str] = Query(None, pattern="^(PENDING|APPROVED|PAID|CLAWED_BACK)$"),
    rule_id: Optional[str] = Query(None),
    payment_transaction_id: Optional[str] = Query(None),
    limit: int = Query(50, ge=1, le=100),
    offset: int = Query(0, ge=0),
    db: AsyncSession = Depends(get_db_session),
    current_user: dict = Depends(get_current_user),
):
    """List commission calculations for the current tenant."""
    tenant_id = current_user["tenant_id"]
    
    query = select(CommissionCalculation).where(
        CommissionCalculation.tenant_id == tenant_id
    )
    
    if status:
        query = query.where(CommissionCalculation.status == status)
    
    if rule_id:
        query = query.where(CommissionCalculation.rule_id == rule_id)
    
    if payment_transaction_id:
        query = query.where(CommissionCalculation.payment_transaction_id == payment_transaction_id)
    
    query = query.order_by(desc(CommissionCalculation.calculated_at))
    
    # Get total count
    count_query = select(func.count()).select_from(query.subquery())
    total = (await db.execute(count_query)).scalar_one()
    
    # Apply pagination
    query = query.limit(limit).offset(offset)
    
    result = await db.execute(query)
    calculations = result.scalars().all()
    
    return CommissionCalculationListResponse(
        calculations=[CommissionCalculationRead.model_validate(c) for c in calculations],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.get("/{calculation_id}", response_model=CommissionCalculationRead)
async def get_commission_calculation(
    calculation_id: str,
    db: AsyncSession = Depends(get_db_session),
    current_user: dict = Depends(get_current_user),
):
    """Get a specific commission calculation."""
    tenant_id = current_user["tenant_id"]
    
    result = await db.execute(
        select(CommissionCalculation).where(
            CommissionCalculation.id == calculation_id,
            CommissionCalculation.tenant_id == tenant_id
        )
    )
    calculation = result.scalar_one_or_none()
    
    if not calculation:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Commission calculation not found"
        )
    
    return calculation


@router.patch("/{calculation_id}/approve", response_model=CommissionCalculationRead)
async def approve_commission(
    calculation_id: str,
    approve_data: CommissionApproveRequest,
    db: AsyncSession = Depends(get_db_session),
    current_user: dict = Depends(get_current_user),
):
    """Approve a commission for payout."""
    tenant_id = current_user["tenant_id"]
    
    result = await db.execute(
        select(CommissionCalculation).where(
            CommissionCalculation.id == calculation_id,
            CommissionCalculation.tenant_id == tenant_id
        )
    )
    calculation = result.scalar_one_or_none()
    
    if not calculation:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Commission calculation not found"
        )
    
    if calculation.status != "PENDING":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Cannot approve commission with status {calculation.status}"
        )
    
    calculation.status = "APPROVED"
    calculation.approved_at = datetime.now(timezone.utc)
    calculation.approved_by = current_user.get("reviewer_id", current_user.get("sub", "unknown"))
    
    await db.commit()
    await db.refresh(calculation)
    
    return calculation


@router.get("/payouts/schedule", response_model=CommissionPayoutScheduleResponse)
async def get_payout_schedule(
    status: str = Query("APPROVED", pattern="^(PENDING|APPROVED|PAID)$"),
    limit: int = Query(50, ge=1, le=100),
    offset: int = Query(0, ge=0),
    db: AsyncSession = Depends(get_db_session),
    current_user: dict = Depends(get_current_user),
):
    """Get commission payout schedule."""
    tenant_id = current_user["tenant_id"]
    
    query = select(CommissionCalculation).where(
        CommissionCalculation.tenant_id == tenant_id,
        CommissionCalculation.status == status
    ).order_by(CommissionCalculation.approved_at, CommissionCalculation.calculated_at)
    
    # Get total count
    count_query = select(func.count()).select_from(query.subquery())
    total = (await db.execute(count_query)).scalar_one()
    
    # Apply pagination
    query = query.limit(limit).offset(offset)
    
    result = await db.execute(query)
    calculations = result.scalars().all()
    
    total_amount = sum(c.commission_amount_cents for c in calculations)
    
    return CommissionPayoutScheduleResponse(
        payouts=[CommissionCalculationRead.model_validate(c) for c in calculations],
        total=total,
        total_amount_cents=total_amount,
        limit=limit,
        offset=offset,
    )


@router.post("/{calculation_id}/pay", response_model=CommissionCalculationRead)
async def mark_commission_paid(
    calculation_id: str,
    db: AsyncSession = Depends(get_db_session),
    current_user: dict = Depends(get_current_user),
):
    """Mark a commission as paid out."""
    tenant_id = current_user["tenant_id"]
    
    result = await db.execute(
        select(CommissionCalculation).where(
            CommissionCalculation.id == calculation_id,
            CommissionCalculation.tenant_id == tenant_id
        )
    )
    calculation = result.scalar_one_or_none()
    
    if not calculation:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Commission calculation not found"
        )
    
    if calculation.status != "APPROVED":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Cannot pay commission with status {calculation.status}"
        )
    
    calculation.status = "PAID"
    calculation.paid_at = datetime.now(timezone.utc)
    
    await db.commit()
    await db.refresh(calculation)
    
    return calculation


@router.post("/{calculation_id}/clawback", response_model=CommissionCalculationRead)
async def clawback_commission(
    calculation_id: str,
    reason: str = Query(..., min_length=1, max_length=500),
    db: AsyncSession = Depends(get_db_session),
    current_user: dict = Depends(get_current_user),
):
    """Clawback a commission (e.g., due to refund)."""
    tenant_id = current_user["tenant_id"]
    
    result = await db.execute(
        select(CommissionCalculation).where(
            CommissionCalculation.id == calculation_id,
            CommissionCalculation.tenant_id == tenant_id
        )
    )
    calculation = result.scalar_one_or_none()
    
    if not calculation:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Commission calculation not found"
        )
    
    if calculation.status not in ["APPROVED", "PAID"]:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Cannot clawback commission with status {calculation.status}"
        )
    
    calculation.status = "CLAWED_BACK"
    calculation.payment_metadata = calculation.payment_metadata or {}
    calculation.payment_metadata["clawback_reason"] = reason
    calculation.payment_metadata["clawback_at"] = datetime.now(timezone.utc).isoformat()
    
    await db.commit()
    await db.refresh(calculation)
    
    return calculation