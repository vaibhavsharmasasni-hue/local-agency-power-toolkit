"""Main Application Authentication Routes"""

from typing import List

from fastapi import APIRouter, Depends, HTTPException, status, Response, Request
from fastapi.security import OAuth2PasswordRequestForm
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.api import deps
from app.core.config import settings
from app.core.rate_limit import limiter as user_rate_limiter
from app.services.auth_security import (
    create_session_token,
    verify_session_token,
)
from app.models.user import User

router = APIRouter()

# ---------------------------------------------------------------------------
# Pydantic Models
# ----------------------------------------------------------------------

class LoginRequest(BaseModel):
    email: str
    password: str

class TokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    username: str
    role: str
    permissions: List[str]
    csrf_token: str

# ---------------------------------------------------------------------------
# Authentication Endpoints
# ----------------------------------------------------------------------

@router.post("/login", response_model=TokenResponse)
@user_rate_limiter.limit("10/minute")
def login(
    request: object,
    response: Response,
    form_data: OAuth2PasswordRequestForm = Depends(),
    db: Session = Depends(deps.get_db),
) -> TokenResponse:
    """Authenticate a user and return user information."""
    user = User.authenticate(db, email=form_data.username, password=form_data.password)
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

    token = create_session_token(
        reviewer_id=str(user.id),
        client_company_id=user.client_company_id,
        role=str(user.role.value),
        secret=settings.session_secret,
        username=user.email,
    )

    # Generate CSRF token
    import secrets
    csrf_token = secrets.token_urlsafe(32)

    # Set secure cookies
    secure = True  # Set to False for local development over HTTP
    response.set_cookie(
        "session",
        token,
        httponly=True,
        samesite="strict",
        secure=secure,
        max_age=settings.session_ttl_seconds,
    )
    response.set_cookie(
        "csrf_token",
        csrf_token,
        httponly=False,
        samesite="strict",
        secure=secure,
        max_age=settings.session_ttl_seconds,
    )

    return TokenResponse(
        access_token=token,
        refresh_token="",
        username=user.email,
        role=user.role.value,
        permissions=list(user.permissions) if hasattr(user, 'permissions') else [],
        csrf_token=csrf_token,
    )

@router.post("/logout")
def logout(response: Response) -> dict:
    """Logout the current user."""
    response.delete_cookie("session")
    response.delete_cookie("csrf_token")
    return {"detail": "logged out"}

@router.post("/refresh")
def refresh_token(refresh_token: str) -> dict:
    """Refresh access token using refresh token."""
    payload = verify_session_token(refresh_token, settings.session_secret)
    if not payload:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired refresh token",
        )
    return {
        "access_token": "new_access_token",
        "refresh_token": "new_refresh_token",
    }

@router.get("/me", response_model=TokenResponse)
def get_current_user(
    token: str = Depends(deps.oauth2_scheme),
    db: Session = Depends(deps.get_db),
) -> TokenResponse:
    """Get current authenticated user."""
    payload = verify_session_token(token, settings.session_secret)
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
        permissions=list(user.permissions) if hasattr(user, 'permissions') else [],
        csrf_token="",
    )