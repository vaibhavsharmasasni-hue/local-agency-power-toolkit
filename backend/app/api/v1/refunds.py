"""P-05: Refund & Reconciliation Engine API endpoints."""

import uuid
from datetime import datetime, timezone
from typing import Optional, List

from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy import select, func, or_, and_
from sqlalchemy.ext.asyncio import AsyncSession

from app.database_async import get_db_session
from app.api.deps import get_current_user
from app.models.payment import (
    PaymentTransaction,
    RevenueLedgerEntry,
    RefundRequest,
    RefundAuditLog,
    ReconciliationException,
    Invoice,
    CommissionCalculation,
)
from app.schemas.payment import (
    RefundRequestCreate,
    RefundRequestRead,
    RefundRequestListResponse,
    RefundReviewRequest,
    RefundApproveRequest,
    RefundProcessRequest,
    RefundRejectRequest,
    RefundAuditLogRead,
    RefundAuditLogListResponse,
    ReconciliationExceptionRead,
    ReconciliationExceptionListResponse,
    ReconciliationExceptionResolveRequest,
    ReconciliationReportResponse,
)

router = APIRouter(tags=["Refunds & Reconciliation"])


# =============================================================================
# Helper Functions
# =============================================================================

async def _create_refund_audit_log(
    db: AsyncSession,
    tenant_id: str,
    refund_request_id: str,
    event_type: str,
    actor_id: str,
    actor_role: str,
    from_status: Optional[str] = None,
    to_status: Optional[str] = None,
    details: Optional[dict] = None,
) -> RefundAuditLog:
    """Create an audit log entry for a refund request."""
    audit_log = RefundAuditLog(
        tenant_id=tenant_id,
        refund_request_id=refund_request_id,
        event_type=event_type,
        from_status=from_status,
        to_status=to_status,
        actor_id=actor_id,
        actor_role=actor_role,
        details=details or {},
    )
    db.add(audit_log)
    await db.flush()
    return audit_log


async def _create_reconciliation_exception(
    db: AsyncSession,
    tenant_id: str,
    exception_type: str,
    description: str,
    payment_transaction_id: Optional[str] = None,
    ledger_entry_id: Optional[str] = None,
    expected_amount_cents: Optional[int] = None,
    actual_amount_cents: Optional[int] = None,
    severity: str = "WARNING",
    metadata: Optional[dict] = None,
) -> ReconciliationException:
    """Create a reconciliation exception."""
    exception = ReconciliationException(
        tenant_id=tenant_id,
        payment_transaction_id=payment_transaction_id,
        ledger_entry_id=ledger_entry_id,
        exception_type=exception_type,
        severity=severity,
        description=description,
        expected_amount_cents=expected_amount_cents,
        actual_amount_cents=actual_amount_cents,
        payment_metadata=metadata or {},
    )
    db.add(exception)
    await db.flush()
    return exception


# =============================================================================
# Refund Requests
# =============================================================================

@router.post("", response_model=RefundRequestRead, status_code=status.HTTP_201_CREATED)
async def create_refund_request(
    refund_data: RefundRequestCreate,
    db: AsyncSession = Depends(get_db_session),
    current_user: dict = Depends(get_current_user),
):
    """Create a new refund request."""
    tenant_id = current_user["tenant_id"]
    user_id = current_user.get("sub", "unknown")
    
    # Verify payment transaction exists and belongs to tenant
    payment_result = await db.execute(
        select(PaymentTransaction).where(
            PaymentTransaction.id == refund_data.payment_transaction_id,
            PaymentTransaction.tenant_id == tenant_id,
        )
    )
    payment = payment_result.scalar_one_or_none()
    
    if not payment:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Payment transaction not found"
        )
    
    if payment.status != "COMPLETED":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Can only refund completed payments"
        )
    
    # Check if refund amount exceeds payment amount
    if refund_data.amount_cents > payment.amount_cents:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Refund amount cannot exceed payment amount"
        )
    
    # Check for existing refund requests for this payment (prevent over-refund)
    existing_refunds_result = await db.execute(
        select(func.sum(RefundRequest.amount_cents)).where(
            RefundRequest.payment_transaction_id == refund_data.payment_transaction_id,
            RefundRequest.tenant_id == tenant_id,
            RefundRequest.status.in_(["APPROVED", "PROCESSING", "COMPLETED"]),
        )
    )
    total_refunded = existing_refunds_result.scalar_one_or_none() or 0
    
    if total_refunded + refund_data.amount_cents > payment.amount_cents:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Total refund amount would exceed payment amount"
        )
    
    # Check idempotency key
    existing_idempotent = await db.execute(
        select(RefundRequest).where(
            RefundRequest.idempotency_key == refund_data.idempotency_key,
            RefundRequest.tenant_id == tenant_id,
        )
    )
    if existing_idempotent.scalar_one_or_none():
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Refund request with this idempotency key already exists"
        )
    
    # Verify invoice if provided
    if refund_data.invoice_id:
        invoice_result = await db.execute(
            select(Invoice).where(
                Invoice.id == refund_data.invoice_id,
                Invoice.tenant_id == tenant_id,
            )
        )
        invoice = invoice_result.scalar_one_or_none()
        if not invoice:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Invoice not found"
            )
        if invoice.payment_transaction_id != refund_data.payment_transaction_id:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invoice does not belong to this payment transaction"
            )
    
    # Verify commission calculation if provided
    if refund_data.commission_calculation_id:
        commission_result = await db.execute(
            select(CommissionCalculation).where(
                CommissionCalculation.id == refund_data.commission_calculation_id,
                CommissionCalculation.tenant_id == tenant_id,
            )
        )
        commission = commission_result.scalar_one_or_none()
        if not commission:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Commission calculation not found"
            )
        if commission.payment_transaction_id != refund_data.payment_transaction_id:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Commission calculation does not belong to this payment transaction"
            )
    
    # Create refund request
    refund = RefundRequest(
        tenant_id=tenant_id,
        payment_transaction_id=refund_data.payment_transaction_id,
        invoice_id=refund_data.invoice_id,
        commission_calculation_id=refund_data.commission_calculation_id,
        amount_cents=refund_data.amount_cents,
        currency=refund_data.currency,
        status="REQUESTED",
        refund_type=refund_data.refund_type,
        reason=refund_data.reason,
        idempotency_key=refund_data.idempotency_key,
        requested_by=user_id,
    )
    
    db.add(refund)
    await db.flush()
    
    # Create audit log
    await _create_refund_audit_log(
        db=db,
        tenant_id=tenant_id,
        refund_request_id=refund.id,
        event_type="REQUESTED",
        actor_id=user_id,
        actor_role="REQUESTER",
        to_status="REQUESTED",
        details={"refund_type": refund_data.refund_type, "amount_cents": refund_data.amount_cents},
    )
    
    await db.commit()
    await db.refresh(refund)
    
    return refund


@router.get("", response_model=RefundRequestListResponse)
async def list_refund_requests(
    status: Optional[str] = Query(None, pattern="^(REQUESTED|UNDER_REVIEW|APPROVED|PROCESSING|COMPLETED|REJECTED|FAILED)$"),
    payment_transaction_id: Optional[str] = Query(None),
    invoice_id: Optional[str] = Query(None),
    limit: int = Query(50, ge=1, le=100),
    offset: int = Query(0, ge=0),
    db: AsyncSession = Depends(get_db_session),
    current_user: dict = Depends(get_current_user),
):
    """List refund requests for the current tenant."""
    tenant_id = current_user["tenant_id"]
    
    query = select(RefundRequest).where(RefundRequest.tenant_id == tenant_id)
    
    if status:
        query = query.where(RefundRequest.status == status)
    
    if payment_transaction_id:
        query = query.where(RefundRequest.payment_transaction_id == payment_transaction_id)
    
    if invoice_id:
        query = query.where(RefundRequest.invoice_id == invoice_id)
    
    query = query.order_by(RefundRequest.requested_at.desc())
    
    # Get total count
    count_query = select(func.count()).select_from(query.subquery())
    total = (await db.execute(count_query)).scalar_one()
    
    # Apply pagination
    query = query.limit(limit).offset(offset)
    
    result = await db.execute(query)
    refunds = result.scalars().all()
    
    return RefundRequestListResponse(
        refunds=[RefundRequestRead.model_validate(r) for r in refunds],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.get("/{refund_id}", response_model=RefundRequestRead)
async def get_refund_request(
    refund_id: str,
    db: AsyncSession = Depends(get_db_session),
    current_user: dict = Depends(get_current_user),
):
    """Get a specific refund request."""
    tenant_id = current_user["tenant_id"]
    
    result = await db.execute(
        select(RefundRequest).where(
            RefundRequest.id == refund_id,
            RefundRequest.tenant_id == tenant_id,
        )
    )
    refund = result.scalar_one_or_none()
    
    if not refund:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Refund request not found"
        )
    
    return refund


@router.post("/{refund_id}/review", response_model=RefundRequestRead)
async def review_refund_request(
    refund_id: str,
    review_data: RefundReviewRequest,
    db: AsyncSession = Depends(get_db_session),
    current_user: dict = Depends(get_current_user),
):
    """Review a refund request (move to UNDER_REVIEW, APPROVED, or REJECTED)."""
    tenant_id = current_user["tenant_id"]
    user_id = current_user.get("sub", "unknown")
    
    result = await db.execute(
        select(RefundRequest).where(
            RefundRequest.id == refund_id,
            RefundRequest.tenant_id == tenant_id,
        )
    )
    refund = result.scalar_one_or_none()
    
    if not refund:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Refund request not found"
        )
    
    if refund.status != "REQUESTED":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Cannot review refund in status: {refund.status}"
        )
    
    old_status = refund.status
    
    if review_data.status == "UNDER_REVIEW":
        refund.status = "UNDER_REVIEW"
        refund.reviewed_by = user_id
        refund.reviewed_at = datetime.now(timezone.utc)
        await _create_refund_audit_log(
            db, tenant_id, refund_id, "UNDER_REVIEW", user_id, "REVIEWER",
            from_status=old_status, to_status="UNDER_REVIEW",
        )
    
    elif review_data.status == "APPROVED":
        refund.status = "APPROVED"
        refund.reviewed_by = user_id
        refund.reviewed_at = datetime.now(timezone.utc)
        refund.approved_by = user_id
        refund.approved_at = datetime.now(timezone.utc)
        await _create_refund_audit_log(
            db, tenant_id, refund_id, "APPROVED", user_id, "APPROVER",
            from_status=old_status, to_status="APPROVED",
        )
    
    elif review_data.status == "REJECTED":
        refund.status = "REJECTED"
        refund.reviewed_by = user_id
        refund.reviewed_at = datetime.now(timezone.utc)
        refund.rejected_at = datetime.now(timezone.utc)
        refund.rejection_reason = review_data.rejection_reason
        await _create_refund_audit_log(
            db, tenant_id, refund_id, "REJECTED", user_id, "REVIEWER",
            from_status=old_status, to_status="REJECTED",
            details={"rejection_reason": review_data.rejection_reason},
        )
    
    await db.commit()
    await db.refresh(refund)
    
    return refund


@router.post("/{refund_id}/approve", response_model=RefundRequestRead)
async def approve_refund_request(
    refund_id: str,
    _: RefundApproveRequest,
    db: AsyncSession = Depends(get_db_session),
    current_user: dict = Depends(get_current_user),
):
    """Approve a refund request that is under review."""
    tenant_id = current_user["tenant_id"]
    user_id = current_user.get("sub", "unknown")
    
    result = await db.execute(
        select(RefundRequest).where(
            RefundRequest.id == refund_id,
            RefundRequest.tenant_id == tenant_id,
        )
    )
    refund = result.scalar_one_or_none()
    
    if not refund:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Refund request not found"
        )
    
    if refund.status != "UNDER_REVIEW":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Cannot approve refund in status: {refund.status}"
        )
    
    old_status = refund.status
    refund.status = "APPROVED"
    refund.approved_by = user_id
    refund.approved_at = datetime.now(timezone.utc)
    
    await _create_refund_audit_log(
        db, tenant_id, refund_id, "APPROVED", user_id, "APPROVER",
        from_status=old_status, to_status="APPROVED",
    )
    
    await db.commit()
    await db.refresh(refund)
    
    return refund


@router.post("/{refund_id}/process", response_model=RefundRequestRead)
async def process_refund_request(
    refund_id: str,
    process_data: RefundProcessRequest,
    db: AsyncSession = Depends(get_db_session),
    current_user: dict = Depends(get_current_user),
):
    """Process an approved refund (simulate refund execution)."""
    tenant_id = current_user["tenant_id"]
    user_id = current_user.get("sub", "unknown")
    
    result = await db.execute(
        select(RefundRequest).where(
            RefundRequest.id == refund_id,
            RefundRequest.tenant_id == tenant_id,
        )
    )
    refund = result.scalar_one_or_none()
    
    if not refund:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Refund request not found"
        )
    
    if refund.status != "APPROVED":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Cannot process refund in status: {refund.status}"
        )
    
    # Get original payment
    payment_result = await db.execute(
        select(PaymentTransaction).where(
            PaymentTransaction.id == refund.payment_transaction_id,
            PaymentTransaction.tenant_id == tenant_id,
        )
    )
    payment = payment_result.scalar_one_or_none()
    
    if not payment:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Original payment not found"
        )
    
    old_status = refund.status
    refund.status = "PROCESSING"
    refund.processed_by = user_id
    refund.processed_at = datetime.now(timezone.utc)
    refund.simulated_refund_transaction_id = process_data.simulated_refund_transaction_id
    
    await _create_refund_audit_log(
        db, tenant_id, refund_id, "PROCESSING", user_id, "PROCESSOR",
        from_status=old_status, to_status="PROCESSING",
        details={"simulated_refund_transaction_id": process_data.simulated_refund_transaction_id},
    )
    
    # Simulate refund completion
    refund.status = "COMPLETED"
    refund.completed_at = datetime.now(timezone.utc)
    
    # Update original payment status
    payment.status = "REFUNDED"
    
    # Create refund ledger entry (negative amount for refund)
    from app.api.v1.revenue import _create_ledger_entry
    await _create_ledger_entry(
        db=db,
        tenant_id=tenant_id,
        entry_type="REFUND",
        amount_cents=-refund.amount_cents,  # Negative for refund
        description=f"Refund for payment {payment.id}: {refund.reason}",
        correlation_id=f"refund_{refund.id}",
        transaction_id=payment.id,
    )
    
    # Create audit log for completion
    await _create_refund_audit_log(
        db, tenant_id, refund_id, "COMPLETED", user_id, "PROCESSOR",
        from_status="PROCESSING", to_status="COMPLETED",
    )
    
    # If invoice associated, update invoice status
    if refund.invoice_id:
        invoice_result = await db.execute(
            select(Invoice).where(
                Invoice.id == refund.invoice_id,
                Invoice.tenant_id == tenant_id,
            )
        )
        invoice = invoice_result.scalar_one_or_none()
        if invoice:
            # For partial refunds, don't change invoice status
            if refund.refund_type == "FULL":
                invoice.status = "REFUNDED"
    
    # If commission calculation associated, create commission reversal
    if refund.commission_calculation_id:
        commission_result = await db.execute(
            select(CommissionCalculation).where(
                CommissionCalculation.id == refund.commission_calculation_id,
                CommissionCalculation.tenant_id == tenant_id,
            )
        )
        commission = commission_result.scalar_one_or_none()
        if commission and commission.status in ["APPROVED", "PENDING"]:
            # Calculate proportional commission reversal
            refund_ratio = refund.amount_cents / payment.amount_cents
            reversal_amount = int(commission.commission_amount_cents * refund_ratio)
            
            # Create commission reversal ledger entry
            await _create_ledger_entry(
                db=db,
                tenant_id=tenant_id,
                entry_type="COMMISSION",
                amount_cents=-reversal_amount,  # Negative for commission reversal
                description=f"Commission reversal for refund {refund.id}",
                correlation_id=f"refund_commission_{refund.id}",
                transaction_id=payment.id,
            )
    
    await db.commit()
    await db.refresh(refund)
    
    return refund


@router.post("/{refund_id}/reject", response_model=RefundRequestRead)
async def reject_refund_request(
    refund_id: str,
    reject_data: RefundRejectRequest,
    db: AsyncSession = Depends(get_db_session),
    current_user: dict = Depends(get_current_user),
):
    """Reject a refund request."""
    tenant_id = current_user["tenant_id"]
    user_id = current_user.get("sub", "unknown")
    
    result = await db.execute(
        select(RefundRequest).where(
            RefundRequest.id == refund_id,
            RefundRequest.tenant_id == tenant_id,
        )
    )
    refund = result.scalar_one_or_none()
    
    if not refund:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Refund request not found"
        )
    
    if refund.status not in ["REQUESTED", "UNDER_REVIEW"]:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Cannot reject refund in status: {refund.status}"
        )
    
    old_status = refund.status
    refund.status = "REJECTED"
    refund.rejected_at = datetime.now(timezone.utc)
    refund.rejection_reason = reject_data.rejection_reason
    
    await _create_refund_audit_log(
        db, tenant_id, refund_id, "REJECTED", user_id, "REVIEWER",
        from_status=old_status, to_status="REJECTED",
        details={"rejection_reason": reject_data.rejection_reason},
    )
    
    await db.commit()
    await db.refresh(refund)
    
    return refund


# =============================================================================
# Refund Audit Logs
# =============================================================================

@router.get("/{refund_id}/audit-logs", response_model=RefundAuditLogListResponse)
async def list_refund_audit_logs(
    refund_id: str,
    limit: int = Query(50, ge=1, le=100),
    offset: int = Query(0, ge=0),
    db: AsyncSession = Depends(get_db_session),
    current_user: dict = Depends(get_current_user),
):
    """List audit logs for a specific refund request."""
    tenant_id = current_user["tenant_id"]
    
    # Verify refund belongs to tenant
    refund_result = await db.execute(
        select(RefundRequest).where(
            RefundRequest.id == refund_id,
            RefundRequest.tenant_id == tenant_id,
        )
    )
    refund = refund_result.scalar_one_or_none()
    
    if not refund:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Refund request not found"
        )
    
    query = select(RefundAuditLog).where(
        RefundAuditLog.refund_request_id == refund_id,
        RefundAuditLog.tenant_id == tenant_id,
    ).order_by(RefundAuditLog.created_at.desc())
    
    count_query = select(func.count()).select_from(query.subquery())
    total = (await db.execute(count_query)).scalar_one()
    
    query = query.limit(limit).offset(offset)
    
    result = await db.execute(query)
    logs = result.scalars().all()
    
    return RefundAuditLogListResponse(
        logs=[RefundAuditLogRead.model_validate(l) for l in logs],
        total=total,
        limit=limit,
        offset=offset,
    )


# =============================================================================
# Reconciliation
# =============================================================================

@router.get("/reconciliation/report", response_model=ReconciliationReportResponse)
async def get_reconciliation_report(
    start_date: Optional[datetime] = Query(None),
    end_date: Optional[datetime] = Query(None),
    limit: int = Query(100, ge=1, le=500),
    offset: int = Query(0, ge=0),
    db: AsyncSession = Depends(get_db_session),
    current_user: dict = Depends(get_current_user),
):
    """Generate payment-to-ledger reconciliation report."""
    tenant_id = current_user["tenant_id"]
    
    # Get all completed payments in date range
    payments_query = select(PaymentTransaction).where(
        PaymentTransaction.tenant_id == tenant_id,
        PaymentTransaction.status == "COMPLETED",
    )
    
    if start_date:
        payments_query = payments_query.where(PaymentTransaction.completed_at >= start_date)
    if end_date:
        payments_query = payments_query.where(PaymentTransaction.completed_at <= end_date)
    
    payments_result = await db.execute(payments_query)
    payments = payments_result.scalars().all()
    
    # Get all ledger entries in date range
    ledger_query = select(RevenueLedgerEntry).where(
        RevenueLedgerEntry.tenant_id == tenant_id,
    )
    
    if start_date:
        ledger_query = ledger_query.where(RevenueLedgerEntry.created_at >= start_date)
    if end_date:
        ledger_query = ledger_query.where(RevenueLedgerEntry.created_at <= end_date)
    
    ledger_result = await db.execute(ledger_query)
    ledger_entries = ledger_result.scalars().all()
    
    # Match payments to ledger entries
    payment_ids = {p.id for p in payments}
    ledger_by_payment = {}
    for entry in ledger_entries:
        if entry.transaction_id and entry.transaction_id in payment_ids:
            if entry.transaction_id not in ledger_by_payment:
                ledger_by_payment[entry.transaction_id] = []
            ledger_by_payment[entry.transaction_id].append(entry)
    
    exceptions = []
    total_mismatch = 0
    
    for payment in payments:
        entries = ledger_by_payment.get(payment.id, [])
        
        if not entries:
            # Missing ledger entry
            exc = await _create_reconciliation_exception(
                db=db,
                tenant_id=tenant_id,
                exception_type="MISSING_LEDGER_ENTRY",
                description=f"No ledger entry found for completed payment {payment.id}",
                payment_transaction_id=payment.id,
                expected_amount_cents=payment.amount_cents,
                actual_amount_cents=0,
                severity="ERROR",
            )
            exceptions.append(exc)
            total_mismatch += payment.amount_cents
        else:
            # Check for amount mismatches
            total_ledger_amount = sum(e.amount_cents for e in entries)
            if total_ledger_amount != payment.amount_cents:
                exc = await _create_reconciliation_exception(
                    db=db,
                    tenant_id=tenant_id,
                    exception_type="AMOUNT_MISMATCH",
                    description=f"Amount mismatch for payment {payment.id}: payment={payment.amount_cents}, ledger={total_ledger_amount}",
                    payment_transaction_id=payment.id,
                    expected_amount_cents=payment.amount_cents,
                    actual_amount_cents=total_ledger_amount,
                    severity="ERROR",
                )
                exceptions.append(exc)
                total_mismatch += abs(payment.amount_cents - total_ledger_amount)
    
    # Check for ledger entries without matching payment
    for entry in ledger_entries:
        if entry.transaction_id and entry.transaction_id not in payment_ids:
            exc = await _create_reconciliation_exception(
                db=db,
                tenant_id=tenant_id,
                exception_type="MISSING_PAYMENT",
                description=f"Ledger entry {entry.id} references non-existent payment {entry.transaction_id}",
                payment_transaction_id=entry.transaction_id,
                ledger_entry_id=entry.id,
                expected_amount_cents=0,
                actual_amount_cents=entry.amount_cents,
                severity="WARNING",
            )
            exceptions.append(exc)
    
    # Check for duplicate refunds / over-refunded
    # This would be done by checking refund amounts against payment amounts
    
    # Commit any new exceptions
    await db.commit()
    
    # Refresh exceptions to get IDs
    for exc in exceptions:
        await db.refresh(exc)
    
    return ReconciliationReportResponse(
        total_payments=len(payments),
        total_ledger_entries=len(ledger_entries),
        matched_count=len(payments) - len([e for e in exceptions if e.exception_type in ["MISSING_LEDGER_ENTRY", "AMOUNT_MISMATCH"]]),
        exception_count=len(exceptions),
        exceptions=[ReconciliationExceptionRead.model_validate(e) for e in exceptions],
        total_mismatch_amount_cents=total_mismatch,
    )


@router.get("/reconciliation/exceptions", response_model=ReconciliationExceptionListResponse)
async def list_reconciliation_exceptions(
    status: Optional[str] = Query(None, pattern="^(OPEN|INVESTIGATING|RESOLVED|FALSE_POSITIVE)$"),
    exception_type: Optional[str] = Query(None),
    severity: Optional[str] = Query(None),
    limit: int = Query(50, ge=1, le=100),
    offset: int = Query(0, ge=0),
    db: AsyncSession = Depends(get_db_session),
    current_user: dict = Depends(get_current_user),
):
    """List reconciliation exceptions."""
    tenant_id = current_user["tenant_id"]
    
    query = select(ReconciliationException).where(
        ReconciliationException.tenant_id == tenant_id,
    )
    
    if status:
        query = query.where(ReconciliationException.status == status)
    if exception_type:
        query = query.where(ReconciliationException.exception_type == exception_type)
    if severity:
        query = query.where(ReconciliationException.severity == severity)
    
    query = query.order_by(ReconciliationException.created_at.desc())
    
    count_query = select(func.count()).select_from(query.subquery())
    total = (await db.execute(count_query)).scalar_one()
    
    query = query.limit(limit).offset(offset)
    
    result = await db.execute(query)
    exceptions = result.scalars().all()
    
    return ReconciliationExceptionListResponse(
        exceptions=[ReconciliationExceptionRead.model_validate(e) for e in exceptions],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.post("/reconciliation/exceptions/{exception_id}/resolve", response_model=ReconciliationExceptionRead)
async def resolve_reconciliation_exception(
    exception_id: str,
    resolve_data: ReconciliationExceptionResolveRequest,
    db: AsyncSession = Depends(get_db_session),
    current_user: dict = Depends(get_current_user),
):
    """Resolve a reconciliation exception."""
    tenant_id = current_user["tenant_id"]
    user_id = current_user.get("sub", "unknown")
    
    result = await db.execute(
        select(ReconciliationException).where(
            ReconciliationException.id == exception_id,
            ReconciliationException.tenant_id == tenant_id,
        )
    )
    exception = result.scalar_one_or_none()
    
    if not exception:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Reconciliation exception not found"
        )
    
    if exception.status != "OPEN":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Cannot resolve exception in status: {exception.status}"
        )
    
    exception.status = resolve_data.status
    exception.resolved_by = user_id
    exception.resolved_at = datetime.now(timezone.utc)
    exception.resolution_notes = resolve_data.resolution_notes
    
    await db.commit()
    await db.refresh(exception)
    
    return exception