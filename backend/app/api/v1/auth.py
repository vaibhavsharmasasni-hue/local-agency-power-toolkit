"""Main Application Authentication Routes"""

from typing import List

from fastapi import APIRouter, Depends, HTTPException, status, Response, Request
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.api import deps
from app.core.config import settings
from app.core.rate_limit import limiter as user_rate_limiter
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
def login(
    request: Request,
    response: Response,
    login_data: LoginRequest,
    db: Session = Depends(deps.get_db),
) -> TokenResponse:
    """Authenticate a user and return user information."""
    user = User.authenticate(db, email=login_data.username, password=login_data.password)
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
        expires_at=__import__("datetime").datetime.now(__import__("datetime").timezone.utc)
        + __import__("datetime").timedelta(seconds=SESSION_TTL_SECONDS * 7),
        is_used=False,
    )
    db.add(refresh_record)
    db.commit()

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
def refresh_token(
    refresh_data: RefreshRequest,
    db: Session = Depends(deps.get_db),
) -> dict:
    """Refresh access token using refresh token.

    Uses atomic database check-and-mark (SELECT FOR UPDATE) to ensure
    single-use enforcement across concurrent requests and application restarts.
    """
    from datetime import datetime, timezone

    # Atomic check-and-mark: lock the refresh token row, verify it's unused
    # and not expired, then mark it as used. All within one transaction.
    refresh_record = (
        db.query(RefreshToken)
        .filter(RefreshToken.token == refresh_data.refresh_token)
        .with_for_update()
        .first()
    )

    if refresh_record is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid refresh token",
        )

    if refresh_record.is_used:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Refresh token already used",
        )

    if refresh_record.expires_at < datetime.now(timezone.utc):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Refresh token expired",
        )

    # Mark as used (single-use enforcement)
    refresh_record.is_used = True
    db.commit()

    # Decode to get user context for new token
    payload = decode_access_token(refresh_data.refresh_token)
    if not payload:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid refresh token payload",
        )

    # Create new access token and new refresh token (rotation)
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
        + __import__("datetime").timedelta(seconds=SESSION_TTL_SECONDS * 7),
        is_used=False,
    )
    db.add(new_refresh_record)
    db.commit()

    return {
        "access_token": new_access,
        "refresh_token": new_refresh_value,
    }

@router.get("/me", response_model=TokenResponse)
def get_current_user(
    token: str = Depends(deps.oauth2_scheme),
    db: Session = Depends(deps.get_db),
) -> TokenResponse:
    """Get current authenticated user."""
    payload = decode_access_token(token)
    if not payload:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid authentication credentials",
        )
    user_id = payload.get("sub")
    user = db.query(User).filter(User.id == user_id).first()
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