"""Simulation API routes — SIMULATION_ONLY.

All simulation endpoints are for testing and development only.
No live calls or external messages are ever made.
"""

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from pydantic import BaseModel
from typing import Optional, List
import uuid
from datetime import datetime

from app.database_async import get_db_session
from app.api.deps import get_current_user

router = APIRouter(prefix="/simulation", tags=["simulation"])


class SimulationCallCreate(BaseModel):
    campaign_id: str
    from_number: str
    to_number: str
    contact_id: str
    direction: str = "OUTBOUND"
    simulate_events: bool = True


class SimulationCallResponse(BaseModel):
    id: str
    campaign_id: str
    contact_id: str
    phone_number: str
    status: str
    duration_seconds: Optional[int] = None
    outcome: Optional[str] = None
    created_at: Optional[str] = None
    completed_at: Optional[str] = None
    current_state: str = "SIMULATED"


@router.get("/calls", response_model=List[SimulationCallResponse])
async def list_simulation_calls(
    campaign_id: Optional[str] = None,
    contact_id: Optional[str] = None,
    status_filter: Optional[str] = None,
    limit: int = 50,
    offset: int = 0,
    db: AsyncSession = Depends(get_db_session),
    current_user: dict = Depends(get_current_user),
):
    """List simulation calls for the current tenant."""
    tenant_id = current_user["tenant_id"]

    # For now, return empty list since we don't have a SimulationCall model
    # In a real implementation, this would query the database
    return []


@router.post("/calls", response_model=SimulationCallResponse, status_code=status.HTTP_201_CREATED)
async def create_simulation_call(
    payload: SimulationCallCreate,
    db: AsyncSession = Depends(get_db_session),
    current_user: dict = Depends(get_current_user),
):
    """Create a new simulation call."""
    tenant_id = current_user["tenant_id"]

    # Create a simulation call (in-memory for now)
    call = SimulationCallResponse(
        id=str(uuid.uuid4()),
        campaign_id=payload.campaign_id,
        contact_id=payload.contact_id,
        phone_number=payload.to_number,
        status="SIMULATED",
        current_state="SIMULATED",
        created_at=datetime.utcnow().isoformat(),
    )

    return call


@router.post("/calls/{call_id}/end", response_model=SimulationCallResponse)
async def end_simulation_call(
    call_id: str,
    db: AsyncSession = Depends(get_db_session),
    current_user: dict = Depends(get_current_user),
):
    """End a simulation call."""
    # For now, just return the call with ENDED state
    call = SimulationCallResponse(
        id=call_id,
        campaign_id="",
        contact_id="",
        phone_number="",
        status="ENDED",
        current_state="ENDED",
        duration_seconds=60,
        outcome="COMPLETED",
        created_at=datetime.utcnow().isoformat(),
        completed_at=datetime.utcnow().isoformat(),
    )

    return call


@router.get("/calls/{call_id}", response_model=SimulationCallResponse)
async def get_simulation_call(
    call_id: str,
    db: AsyncSession = Depends(get_db_session),
    current_user: dict = Depends(get_current_user),
):
    """Get a simulation call by ID."""
    # For now, return a mock call
    call = SimulationCallResponse(
        id=call_id,
        campaign_id="",
        contact_id="",
        phone_number="",
        status="ENDED",
        current_state="ENDED",
        duration_seconds=60,
        outcome="COMPLETED",
        created_at=datetime.utcnow().isoformat(),
        completed_at=datetime.utcnow().isoformat(),
    )

    return call