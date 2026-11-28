"""Telephony API routes — T-05 Inbound Call Intelligence.

SIMULATION-ONLY. No live telephony endpoints exposed publicly.
All endpoints are local-development only.
"""

from __future__ import annotations

from typing import Any, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from pydantic import BaseModel, Field

from app.api.deps import get_current_user
from app.core.rate_limit import limiter
from app.database_async import get_db_session
from app.services.telephony.inbound_handler import (
    InboundCallHandler,
    InboundCallRequest,
)

router = APIRouter(prefix="/telephony", tags=["telephony"])


class InboundCallRequestModel(BaseModel):
    phone_number: str = Field(..., description="Caller phone number")
    caller_name: Optional[str] = Field(None, description="Caller name if known")
    language: str = Field("en", description="Preferred language")
    correlation_id: Optional[str] = Field(None, description="Idempotency correlation ID")
    metadata: dict[str, Any] = Field(default_factory=dict)


class InboundCallResponse(BaseModel):
    success: bool
    call_id: str
    state: str
    contact_id: Optional[str] = None
    contact_resolved: bool = False
    is_unknown_caller: bool = False
    campaign_id: Optional[str] = None
    outcome: Optional[str] = None
    message: str
    escalation_required: bool = False


class CallStateResponse(BaseModel):
    call_id: str
    state: str


class CallEndRequest(BaseModel):
    outcome: str = Field(..., description="Call outcome classification")
    reason: str = Field("completed", description="End reason")


class CallEscalateRequest(BaseModel):
    reason: str = Field("escalated", description="Escalation reason")


@router.post(
    "/calls/inbound",
    response_model=InboundCallResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Handle simulated inbound call event",
)
@limiter.limit("30/minute")
async def handle_inbound_call(
    request: Request,
    payload: InboundCallRequestModel,
    db=Depends(get_db_session),
    current_user: dict = Depends(get_current_user),
) -> Any:
    """Process an incoming call event end-to-end.

    Simulation-only. No live telephony provider activation.
    """
    tenant_id = current_user["tenant_id"]

    handler = InboundCallHandler(session=db, tenant_id=tenant_id)

    inbound_request = InboundCallRequest(
        phone_number=payload.phone_number,
        caller_name=payload.caller_name,
        tenant_id=tenant_id,
        language=payload.language,
        correlation_id=payload.correlation_id,
        metadata=payload.metadata,
    )

    result = await handler.handle_incoming_call(inbound_request)

    if not result.success:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=result.message,
        )

    return InboundCallResponse(
        success=result.success,
        call_id=result.call_id,
        state=result.state.value,
        contact_id=result.contact_id,
        contact_resolved=result.contact_resolved,
        is_unknown_caller=result.is_unknown_caller,
        campaign_id=result.campaign_id,
        outcome=result.outcome,
        message=result.message,
        escalation_required=result.escalation_required,
    )


@router.get(
    "/calls/{call_id}/state",
    response_model=CallStateResponse,
    summary="Get current call state",
)
@limiter.limit("60/minute")
async def get_call_state(
    request: Request,
    call_id: str,
    db=Depends(get_db_session),
    current_user: dict = Depends(get_current_user),
) -> Any:
    """Get the current state of a simulated call."""
    tenant_id = current_user["tenant_id"]
    handler = InboundCallHandler(session=db, tenant_id=tenant_id)

    state = await handler.get_call_state(call_id)
    if state is None:
        raise HTTPException(status_code=404, detail="Call not found")

    return CallStateResponse(call_id=call_id, state=state.value)


@router.post(
    "/calls/{call_id}/end",
    response_model=InboundCallResponse,
    summary="End an inbound call with classified outcome",
)
@limiter.limit("30/minute")
async def end_call(
    request: Request,
    call_id: str,
    payload: CallEndRequest,
    db=Depends(get_db_session),
    current_user: dict = Depends(get_current_user),
) -> Any:
    """End a simulated call with a classified outcome."""
    tenant_id = current_user["tenant_id"]
    handler = InboundCallHandler(session=db, tenant_id=tenant_id)

    result = await handler.end_inbound_call(call_id, payload.outcome, payload.reason)

    if not result.success:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=result.message,
        )

    return InboundCallResponse(
        success=result.success,
        call_id=result.call_id,
        state=result.state.value,
        contact_id=result.contact_id,
        contact_resolved=result.contact_resolved,
        is_unknown_caller=result.is_unknown_caller,
        campaign_id=result.campaign_id,
        outcome=result.outcome,
        message=result.message,
        escalation_required=result.escalation_required,
    )


@router.post(
    "/calls/{call_id}/escalate",
    response_model=InboundCallResponse,
    summary="Escalate an inbound call to human agent",
)
@limiter.limit("10/minute")
async def escalate_call(
    request: Request,
    call_id: str,
    payload: CallEscalateRequest,
    db=Depends(get_db_session),
    current_user: dict = Depends(get_current_user),
) -> Any:
    """Escalate a simulated call to a human agent."""
    tenant_id = current_user["tenant_id"]
    handler = InboundCallHandler(session=db, tenant_id=tenant_id)

    result = await handler.escalate_inbound_call(call_id, payload.reason)

    if not result.success:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=result.message,
        )

    return InboundCallResponse(
        success=result.success,
        call_id=result.call_id,
        state=result.state.value,
        contact_id=result.contact_id,
        contact_resolved=result.contact_resolved,
        is_unknown_caller=result.is_unknown_caller,
        campaign_id=result.campaign_id,
        outcome=result.outcome,
        message=result.message,
        escalation_required=result.escalation_required,
    )


@router.get(
    "/calls/{call_id}/events",
    summary="Get full call event history",
)
@limiter.limit("60/minute")
async def get_call_events(
    request: Request,
    call_id: str,
    db=Depends(get_db_session),
    current_user: dict = Depends(get_current_user),
) -> Any:
    """Get the complete event history for a simulated call."""
    tenant_id = current_user["tenant_id"]
    handler = InboundCallHandler(session=db, tenant_id=tenant_id)

    events = await handler.get_call_events(call_id)
    return {
        "call_id": call_id,
        "event_count": len(events),
        "events": [
            {
                "timestamp": e.timestamp.isoformat(),
                "from_state": e.from_state.value,
                "to_state": e.to_state.value,
                "reason": e.reason,
                "metadata": e.metadata,
            }
            for e in events
        ],
    }
