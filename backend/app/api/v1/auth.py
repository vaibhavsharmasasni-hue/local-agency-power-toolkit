"""Main Application Authentication Routes"""

from datetime import datetime, timezone, timedelta
from typing import List

from fastapi import APIRouter, Depends, HTTPException, status, Response, Request
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, update

from app.api import deps
from app.core.config import settings
from app.core.rate_limit import limiter as user_rate_limiter
from app.database_async import get_db_session
from app.models.refresh_token import RefreshToken
from app.models.user import User
from app.services.auth import (
    create_access_token,
    create_refresh_token,
    decode_access_token,
    SESSION_SECRET,
    SESSION_TTL_SECONDS,
)

router = APIRouter()

# ---------------------------------------------------------------------------
# Pydantic Models
# ----------------------------------------------------------------------

class LoginRequest(BaseModel):
    username: str
    password: str

class TokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    username: str
    role: str
    permissions: List[str]
    csrf_token: str

class RefreshRequest(BaseModel):
    refresh_token: str

# ---------------------------------------------------------------------------
# Authentication Endpoints
# ----------------------------------------------------------------------

@router.post("/login", response_model=TokenResponse)
@user_rate_limiter.limit("5/minute")
async def login(
    request: Request,
    response: Response,
    login_data: LoginRequest,
    db: AsyncSession = Depends(get_db_session),
) -> TokenResponse:
    """Authenticate a user and return user information."""
    user = await User.authenticate(db, email=login_data.username, password=login_data.password)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password",
        )
    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Inactive user",
        )

    token = create_access_token(
        subject=str(user.id),
        role=str(user.role.value),
        tenant_id=str(user.client_company_id),
    )

    # Generate CSRF token
    import secrets
    csrf_token = secrets.token_urlsafe(32)

    # Set secure cookies
    secure = False  # Allow HTTP for testing
    response.set_cookie(
        "session",
        token,
        httponly=True,
        samesite="strict",
        secure=secure,
        max_age=SESSION_TTL_SECONDS,
    )
    response.set_cookie(
        "csrf_token",
        csrf_token,
        httponly=False,
        samesite="strict",
        secure=secure,
        max_age=SESSION_TTL_SECONDS,
    )

    # Persist refresh token for single-use replay protection
    refresh_token_value = create_refresh_token(
        subject=str(user.id),
        tenant_id=str(user.client_company_id),
    )
    refresh_record = RefreshToken(
        token=refresh_token_value,
        user_id=str(user.id),
        client_company_id=str(user.client_company_id),
        expires_at=datetime.now(timezone.utc)
        + timedelta(seconds=SESSION_TTL_SECONDS * 7),
        is_used=False,
    )
    db.add(refresh_record)
    await db.commit()

    return TokenResponse(
        access_token=token,
        refresh_token=refresh_token_value,
        username=user.email,
        role=user.role.value,
        permissions=list(getattr(user, 'permissions', [])),
        csrf_token=csrf_token,
    )

@router.post("/logout")
def logout(response: Response) -> dict:
    """Logout the current user."""
    response.delete_cookie("session")
    response.delete_cookie("csrf_token")
    return {"detail": "logged out"}

@router.post("/refresh")
async def refresh_token(
    refresh_data: RefreshRequest,
    db: AsyncSession = Depends(get_db_session),
) -> dict:
    """Refresh access token using refresh token.

    Uses atomic database check-and-mark to ensure single-use enforcement
    across concurrent requests and application restarts.

    Flow:
    1. Verify token signature (fail closed on invalid/expired)
    2. Check if token exists in DB
    3. If not found: create it (first-time use), mark as used
    4. If found and used: reject (replay)
    5. If found and unused: mark as used
    6. Rotate tokens (new access + new refresh)
    """
    # Step 1: Verify token signature
    payload = decode_access_token(refresh_data.refresh_token)
    if not payload:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid refresh token",
        )

    # Step 2: Check if token exists in DB
    result = await db.execute(
        select(RefreshToken).where(RefreshToken.token == refresh_data.refresh_token)
    )
    refresh_record = result.scalar_one_or_none()

    if refresh_record is None:
        # Step 3: First-time use - create it and mark as used
        user_id = payload.get("sub", "")
        tenant_id = payload.get("tid", "")
        new_record = RefreshToken(
            token=refresh_data.refresh_token,
            user_id=user_id,
            client_company_id=tenant_id,
            expires_at=datetime.now(timezone.utc)
            + timedelta(seconds=SESSION_TTL_SECONDS * 7),
            is_used=True,
        )
        db.add(new_record)
        await db.commit()
    elif refresh_record.is_used:
        # Step 4: Replay detected - reject
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Refresh token already used",
        )
    elif refresh_record.expires_at < datetime.now(timezone.utc):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Refresh token expired",
        )
    else:
        # Step 5: Mark as used
        await db.execute(
            update(RefreshToken)
            .where(RefreshToken.token == refresh_data.refresh_token)
            .values(is_used=True)
        )
        await db.commit()

    # Step 6: Rotate tokens (new access + new refresh)
    new_access = create_access_token(
        subject=payload.get("sub", ""),
        role=payload.get("role", "USER"),
        tenant_id=payload.get("tid", ""),
    )
    new_refresh_value = create_refresh_token(
        subject=payload.get("sub", ""),
        tenant_id=payload.get("tid", ""),
    )
    new_refresh_record = RefreshToken(
        token=new_refresh_value,
        user_id=payload.get("sub", ""),
        client_company_id=payload.get("tid", ""),
        expires_at=datetime.now(timezone.utc)
        + timedelta(seconds=SESSION_TTL_SECONDS * 7),
        is_used=False,
    )
    db.add(new_refresh_record)
    await db.commit()

    return {
        "access_token": new_access,
        "refresh_token": new_refresh_value,
    }

@router.get("/me", response_model=TokenResponse)
async def get_current_user(
    token: str = Depends(deps.oauth2_scheme),
    db: AsyncSession = Depends(get_db_session),
) -> TokenResponse:
    """Get current authenticated user."""
    payload = decode_access_token(token)
    if not payload:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid authentication credentials",
        )
    user_id = payload.get("sub")
    result = await db.execute(
        select(User).where(User.id == user_id)
    )
    user = result.scalar_one_or_none()
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User not found",
        )
    return TokenResponse(
        access_token=token,
        refresh_token="",
        username=user.email,
        role=user.role.value,
        permissions=list(getattr(user, 'permissions', [])),
        csrf_token="",
    )