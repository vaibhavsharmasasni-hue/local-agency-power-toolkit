"""Revenue Ledger API routes (P-02)."""

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, desc
from pydantic import BaseModel
from typing import Optional, List
from datetime import datetime, date, timezone
import uuid

from app.database_async import get_db_session
from app.api.deps import get_current_user
from app.models.payment import RevenueLedgerEntry, RevenueLedgerSnapshot, PaymentTransaction

router = APIRouter(tags=["revenue"])


class LedgerEntryResponse(BaseModel):
    id: str
    tenant_id: str
    transaction_id: Optional[str]
    entry_type: str
    amount_cents: int
    running_balance_cents: int
    description: str
    correlation_id: str
    created_at: str


class LedgerListResponse(BaseModel):
    entries: List[LedgerEntryResponse]
    total: int
    limit: int
    offset: int


class LedgerSummaryResponse(BaseModel):
    tenant_id: str
    current_balance_cents: int
    total_revenue_cents: int
    total_refunds_cents: int
    net_revenue_cents: int
    entry_count: int
    period_start: Optional[str] = None
    period_end: Optional[str] = None


class SnapshotResponse(BaseModel):
    id: str
    tenant_id: str
    as_of_date: str
    total_revenue_cents: int
    total_refunds_cents: int
    net_revenue_cents: int
    entry_count: int
    created_at: str


async def _create_ledger_entry(
    db: AsyncSession,
    tenant_id: str,
    entry_type: str,
    amount_cents: int,
    description: str,
    correlation_id: str,
    transaction_id: Optional[str] = None,
) -> RevenueLedgerEntry:
    """Create an immutable ledger entry with running balance."""
    
    # Get current running balance
    last_entry = await db.execute(
        select(RevenueLedgerEntry)
        .where(RevenueLedgerEntry.tenant_id == tenant_id)
        .order_by(desc(RevenueLedgerEntry.created_at))
        .limit(1)
    )
    last_entry = last_entry.scalar_one_or_none()
    
    current_balance = last_entry.running_balance_cents if last_entry else 0
    new_balance = current_balance + amount_cents
    
    # Create new entry
    entry = RevenueLedgerEntry(
        tenant_id=tenant_id,
        transaction_id=transaction_id,
        entry_type=entry_type,
        amount_cents=amount_cents,
        running_balance_cents=new_balance,
        description=description,
        correlation_id=correlation_id,
    )
    
    db.add(entry)
    return entry


@router.post("/entries", response_model=LedgerEntryResponse, status_code=status.HTTP_201_CREATED)
async def create_ledger_entry(
    entry_type: str = Query(..., pattern="^(REVENUE|REFUND|ADJUSTMENT|COMMISSION)$"),
    amount_cents: int = Query(..., description="Signed amount: positive for revenue, negative for refund"),
    description: str = Query(..., min_length=1, max_length=500),
    correlation_id: str = Query(..., min_length=1, max_length=100),
    transaction_id: Optional[str] = Query(None),
    db: AsyncSession = Depends(get_db_session),
    current_user: dict = Depends(get_current_user),
):
    """Create a new immutable ledger entry.
    
    - Appends to ledger (no UPDATE/DELETE allowed)
    - Maintains running balance
    - Requires correlation_id for audit trail
    """
    tenant_id = current_user["tenant_id"]
    
    # Validate transaction belongs to tenant if provided
    if transaction_id:
        txn = await db.execute(
            select(PaymentTransaction).where(
                PaymentTransaction.id == transaction_id,
                PaymentTransaction.tenant_id == tenant_id
            )
        )
        if not txn.scalar_one_or_none():
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Transaction not found"
            )
    
    entry = await _create_ledger_entry(
        db=db,
        tenant_id=tenant_id,
        entry_type=entry_type,
        amount_cents=amount_cents,
        description=description,
        correlation_id=correlation_id,
        transaction_id=transaction_id,
    )
    
    await db.commit()
    await db.refresh(entry)
    
    return LedgerEntryResponse(
        id=entry.id,
        tenant_id=entry.tenant_id,
        transaction_id=entry.transaction_id,
        entry_type=entry.entry_type,
        amount_cents=entry.amount_cents,
        running_balance_cents=entry.running_balance_cents,
        description=entry.description,
        correlation_id=entry.correlation_id,
        created_at=entry.created_at.isoformat() if entry.created_at else "",
    )


@router.get("/", response_model=LedgerListResponse)
async def list_ledger_entries(
    entry_type: Optional[str] = Query(None, pattern="^(REVENUE|REFUND|ADJUSTMENT|COMMISSION)$"),
    correlation_id: Optional[str] = Query(None),
    limit: int = Query(50, ge=1, le=100),
    offset: int = Query(0, ge=0),
    db: AsyncSession = Depends(get_db_session),
    current_user: dict = Depends(get_current_user),
):
    """List ledger entries for the current tenant."""
    tenant_id = current_user["tenant_id"]
    
    query = select(RevenueLedgerEntry).where(
        RevenueLedgerEntry.tenant_id == tenant_id
    )
    
    if entry_type:
        query = query.where(RevenueLedgerEntry.entry_type == entry_type)
    
    if correlation_id:
        query = query.where(RevenueLedgerEntry.correlation_id == correlation_id)
    
    query = query.order_by(desc(RevenueLedgerEntry.created_at))
    
    # Get total count
    count_query = select(func.count()).select_from(query.subquery())
    total = (await db.execute(count_query)).scalar_one()
    
    # Apply pagination
    query = query.limit(limit).offset(offset)
    
    result = await db.execute(query)
    entries = result.scalars().all()
    
    return LedgerListResponse(
        entries=[
            LedgerEntryResponse(
                id=e.id,
                tenant_id=e.tenant_id,
                transaction_id=e.transaction_id,
                entry_type=e.entry_type,
                amount_cents=e.amount_cents,
                running_balance_cents=e.running_balance_cents,
                description=e.description,
                correlation_id=e.correlation_id,
                created_at=e.created_at.isoformat() if e.created_at else "",
            )
            for e in entries
        ],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.get("/summary", response_model=LedgerSummaryResponse)
async def get_ledger_summary(
    period_start: Optional[date] = Query(None),
    period_end: Optional[date] = Query(None),
    db: AsyncSession = Depends(get_db_session),
    current_user: dict = Depends(get_current_user),
):
    """Get current ledger summary with optional period filter."""
    tenant_id = current_user["tenant_id"]
    
    query = select(RevenueLedgerEntry).where(
        RevenueLedgerEntry.tenant_id == tenant_id
    )
    
    if period_start:
        query = query.where(RevenueLedgerEntry.created_at >= period_start)
    
    if period_end:
        query = query.where(RevenueLedgerEntry.created_at <= period_end)
    
    # Get all entries for period
    result = await db.execute(query)
    entries = result.scalars().all()
    
    # Calculate totals
    total_revenue = sum(e.amount_cents for e in entries if e.amount_cents > 0)
    total_refunds = abs(sum(e.amount_cents for e in entries if e.amount_cents < 0))
    net_revenue = total_revenue - total_refunds
    
    # Current balance from latest entry
    latest = await db.execute(
        select(RevenueLedgerEntry)
        .where(RevenueLedgerEntry.tenant_id == tenant_id)
        .order_by(desc(RevenueLedgerEntry.created_at))
        .limit(1)
    )
    latest = latest.scalar_one_or_none()
    current_balance = latest.running_balance_cents if latest else 0
    
    return LedgerSummaryResponse(
        tenant_id=tenant_id,
        current_balance_cents=current_balance,
        total_revenue_cents=total_revenue,
        total_refunds_cents=total_refunds,
        net_revenue_cents=net_revenue,
        entry_count=len(entries),
        period_start=period_start.isoformat() if period_start else None,
        period_end=period_end.isoformat() if period_end else None,
    )


@router.get("/snapshots", response_model=List[SnapshotResponse])
async def list_snapshots(
    limit: int = Query(50, ge=1, le=100),
    offset: int = Query(0, ge=0),
    db: AsyncSession = Depends(get_db_session),
    current_user: dict = Depends(get_current_user),
):
    """List historical ledger snapshots."""
    tenant_id = current_user["tenant_id"]
    
    query = select(RevenueLedgerSnapshot).where(
        RevenueLedgerSnapshot.tenant_id == tenant_id
    ).order_by(desc(RevenueLedgerSnapshot.as_of_date))
    
    query = query.limit(limit).offset(offset)
    
    result = await db.execute(query)
    snapshots = result.scalars().all()
    
    return [
        SnapshotResponse(
            id=s.id,
            tenant_id=s.tenant_id,
            as_of_date=s.as_of_date.isoformat() if s.as_of_date else "",
            total_revenue_cents=s.total_revenue_cents,
            total_refunds_cents=s.total_refunds_cents,
            net_revenue_cents=s.net_revenue_cents,
            entry_count=s.entry_count,
            created_at=s.created_at.isoformat() if s.created_at else "",
        )
        for s in snapshots
    ]


@router.post("/snapshots", response_model=SnapshotResponse, status_code=status.HTTP_201_CREATED)
async def create_snapshot(
    as_of_date: date = Query(...),
    db: AsyncSession = Depends(get_db_session),
    current_user: dict = Depends(get_current_user),
):
    """Create a ledger snapshot for a specific date."""
    tenant_id = current_user["tenant_id"]
    
    # Calculate totals up to as_of_date
    query = select(RevenueLedgerEntry).where(
        RevenueLedgerEntry.tenant_id == tenant_id,
        RevenueLedgerEntry.created_at <= as_of_date
    )
    
    result = await db.execute(query)
    entries = result.scalars().all()
    
    total_revenue = sum(e.amount_cents for e in entries if e.amount_cents > 0)
    total_refunds = abs(sum(e.amount_cents for e in entries if e.amount_cents < 0))
    net_revenue = total_revenue - total_refunds
    
    # Check if snapshot already exists
    existing = await db.execute(
        select(RevenueLedgerSnapshot).where(
            RevenueLedgerSnapshot.tenant_id == tenant_id,
            RevenueLedgerSnapshot.as_of_date == as_of_date
        )
    )
    existing = existing.scalar_one_or_none()
    
    if existing:
        # Update existing
        existing.total_revenue_cents = total_revenue
        existing.total_refunds_cents = total_refunds
        existing.net_revenue_cents = net_revenue
        existing.entry_count = len(entries)
        snapshot = existing
    else:
        # Create new
        snapshot = RevenueLedgerSnapshot(
            tenant_id=tenant_id,
            as_of_date=datetime.combine(as_of_date, datetime.min.time(), tzinfo=timezone.utc),
            total_revenue_cents=total_revenue,
            total_refunds_cents=total_refunds,
            net_revenue_cents=net_revenue,
            entry_count=len(entries),
        )
        db.add(snapshot)
    
    await db.commit()
    await db.refresh(snapshot)
    
    return SnapshotResponse(
        id=snapshot.id,
        tenant_id=snapshot.tenant_id,
        as_of_date=snapshot.as_of_date.isoformat() if snapshot.as_of_date else "",
        total_revenue_cents=snapshot.total_revenue_cents,
        total_refunds_cents=snapshot.total_refunds_cents,
        net_revenue_cents=snapshot.net_revenue_cents,
        entry_count=snapshot.entry_count,
        created_at=snapshot.created_at.isoformat() if snapshot.created_at else "",
    )