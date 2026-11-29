"""System settings API routes."""

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from typing import Dict, Any, Optional
import re
from datetime import datetime
from sqlalchemy.ext.asyncio import AsyncSession
from app.api.deps import get_current_user
from app.database_async import get_db_session

router = APIRouter(prefix="/settings", tags=["settings"])


class SystemSettingsResponse(BaseModel):
    """System settings response."""
    timezone: str = "UTC"
    business_hours_start: str = "09:00"
    business_hours_end: str = "17:00"
    default_language: str = "en"
    max_discount_percent: int = 15
    currency: str = "INR"
    simulation_only: bool = True


class SystemSettingsUpdate(BaseModel):
    """System settings update request."""
    timezone: Optional[str] = Field(None, pattern="^[A-Za-z_\/+-]+$")
    business_hours_start: Optional[str] = Field(None, pattern="^\d{2}:\d{2}$")
    business_hours_end: Optional[str] = Field(None, pattern="^\d{2}:\d{2}$")
    default_language: Optional[str] = Field(None, pattern="^[a-z]{2}(-[A-Z]{2})?$")
    max_discount_percent: Optional[int] = Field(None, ge=0, le=100)
    currency: Optional[str] = Field(None, pattern="^[A-Z]{3}$")
    recording_storage_path: Optional[str] = None


def validate_storage_path(path: str) -> bool:
    """Validate storage path to prevent path traversal."""
    if not path:
        return True
    # Check for path traversal attempts
    if '..' in path or path.startswith('/') or re.search(r'[a-zA-Z]:\\\\', path):
        return False
    return True


@router.get("/system", response_model=SystemSettingsResponse)
async def get_system_settings(
    current_user: dict = Depends(get_current_user),
):
    """Get system settings."""
    # Return default settings
    return SystemSettingsResponse()


@router.patch("/system", response_model=SystemSettingsResponse)
async def update_system_settings(
    payload: SystemSettingsUpdate,
    current_user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    """Update system settings."""
    # Only admins can update system settings
    if current_user.get("role") != "ADMIN":
        raise HTTPException(status_code=403, detail="Only admins can update system settings")

    # Validate recording storage path for path traversal
    if payload.recording_storage_path and not validate_storage_path(payload.recording_storage_path):
        raise HTTPException(status_code=400, detail="Invalid storage path: path traversal detected")

    # Create audit event
    from app.models.audit_event import AuditEvent
    import json
    tenant_id = current_user["tenant_id"]
    audit = AuditEvent(
        client_company_id=tenant_id,
        entity_type="settings",
        entity_id="system",
        event_type="updated",
        actor=current_user.get("username", current_user["user_id"]),
        correlation_id=current_user.get("correlation_id", f"settings-update-{datetime.utcnow().isoformat()}"),
        event_payload=json.dumps(payload.model_dump(exclude_none=True)),
    )
    db.add(audit)
    await db.commit()

    # In a real implementation, this would update settings in the database
    return SystemSettingsResponse(
        timezone=payload.timezone or "UTC",
        business_hours_start=payload.business_hours_start or "09:00",
        business_hours_end=payload.business_hours_end or "17:00",
        default_language=payload.default_language or "en",
        max_discount_percent=payload.max_discount_percent or 15,
        currency=payload.currency or "INR",
        simulation_only=True,
    )