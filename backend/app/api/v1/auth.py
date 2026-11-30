"""Main Application Authentication Routes"""

from typing import List, Set

from fastapi import APIRouter, Depends, HTTPException, status, Response, Request
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.api import deps
from app.core.config import settings
from app.core.rate_limit import limiter as user_rate_limiter
from app.services.auth import (
    create_access_token,
    create_refresh_token,
    decode_access_token,
    SESSION_SECRET,
    SESSION_TTL_SECONDS,
)
from app.models.user import User

router = APIRouter()

# Track used refresh tokens for replay protection (single-use)
_used_refresh_tokens: Set[str] = set()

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

    return TokenResponse(
        access_token=token,
        refresh_token=create_refresh_token(
            subject=str(user.id),
            tenant_id=str(user.client_company_id),
        ),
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
) -> dict:
    """Refresh access token using refresh token."""
    # Replay protection: reject already-used refresh tokens
    if refresh_data.refresh_token in _used_refresh_tokens:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Refresh token already used",
        )

    payload = decode_access_token(refresh_data.refresh_token)
    if not payload:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired refresh token",
        )
    # Mark refresh token as used (single-use)
    _used_refresh_tokens.add(refresh_data.refresh_token)
    new_access = create_access_token(
        subject=payload.get("sub", ""),
        role=payload.get("role", "USER"),
        tenant_id=payload.get("tid", ""),
    )
    return {
        "access_token": new_access,
        "refresh_token": create_refresh_token(
            subject=payload.get("sub", ""),
            tenant_id=payload.get("tid", ""),
        ),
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