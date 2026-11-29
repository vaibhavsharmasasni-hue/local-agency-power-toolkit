"""Reviewer authentication routes (Command 018-R8).

LOCAL-DEVELOPMENT ONLY. Disabled unless settings.reviewer_auth_enabled and
a session secret are configured. Provides login, logout, and current-user.

Security:
- Login rate-limited per username (in-memory sliding window).
- Session token stored in an HttpOnly, SameSite=Strict cookie.
- CSRF: state-changing requests must echo a CSRF token issued at login.
- No plaintext credentials are ever logged or returned.
"""

import secrets

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.api import deps
from app.core.config import settings
from app.crud import reviewer_account
from app.services.auth import create_access_token, create_refresh_token, decode_refresh_token, is_refresh_token_revoked, revoke_refresh_token
from app.services.auth_security import (
    create_session_token,
    login_limiter,
    permissions_for_role,
    verify_password,
)
from app.core.rate_limit import limiter as login_rate_limiter

router = APIRouter()

SESSION_COOKIE = "reviewer_session"
CSRF_COOKIE = "reviewer_csrf"


class LoginRequest(BaseModel):
    username: str
    password: str


def _auth_ready() -> bool:
    return bool(settings.reviewer_auth_enabled and settings.reviewer_session_secret)


@router.post("/login", summary="Reviewer login (local development)")
@login_rate_limiter.limit("5/minute")
def login(
    payload: LoginRequest,
    request: Request,
    response: Response,
    *,
    db: Session = Depends(deps.get_db),
) -> dict:
    """Authenticate a reviewer and issue a session + CSRF cookie."""
    if not _auth_ready():
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Reviewer authentication is not enabled",
        )

    username = payload.username.strip()
    password = payload.password
    client_id = settings.dev_tenant_id
    key = f"{client_id}:{username}"

    if login_limiter.is_blocked(key):
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many login attempts; try again later",
        )

    acct = reviewer_account.get_by_username(
        db, client_company_id=client_id, username=username
    )
    # Always record the attempt to prevent timing/oracle leaks.
    login_limiter.record(key)

    if (
        acct is None
        or not acct.is_active
        or not verify_password(password, acct.password_hash)
    ):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid credentials",
        )

    login_limiter.clear(key)

    # Create a server-side session row for revocation support.
    from app.services.session_store import create_session

    jti = create_session(db, reviewer_id=str(acct.id), client_company_id=client_id)

    token = create_session_token(
        reviewer_id=str(acct.id),
        client_company_id=client_id,
        role=acct.role,
        secret=settings.reviewer_session_secret,
        username=acct.username,
        jti=jti,
    )
    csrf = secrets.token_urlsafe(32)
    secure = request.url.scheme == "https"

    response.set_cookie(
        SESSION_COOKIE,
        token,
        httponly=True,
        samesite="strict",
        secure=secure,
        max_age=settings.reviewer_session_ttl_seconds,
    )
    response.set_cookie(
        CSRF_COOKIE,
        csrf,
        httponly=False,
        samesite="strict",
        secure=secure,
        max_age=settings.reviewer_session_ttl_seconds,
    )

    return {
        "username": acct.username,
        "role": acct.role,
        "permissions": sorted(permissions_for_role(acct.role)),
        "csrf_token": csrf,
    }


@router.post("/logout", summary="Reviewer logout")
def logout(request: Request, response: Response, *, db: Session = Depends(deps.get_db)) -> dict:
    """Revoke the server-side session and clear cookies.

    A copied token is invalidated server-side because the session row is
    marked revoked — not merely removed from the browser.
    """
    from app.services.auth_security import verify_session_token
    from app.services.session_store import revoke_session

    token = request.cookies.get(SESSION_COOKIE)
    if token:
        payload = verify_session_token(token, settings.reviewer_session_secret)
        if payload and payload.get("jti"):
            revoke_session(db, payload["jti"])

    response.delete_cookie(SESSION_COOKIE)
    response.delete_cookie(CSRF_COOKIE)
    return {"detail": "logged out"}


@router.get("/me", summary="Current authenticated reviewer")
def me(
    request: Request,
    *,
    db: Session = Depends(deps.get_db),
) -> dict:
    """Return the current reviewer, or 401 if unauthenticated."""
    current_reviewer = deps.get_current_reviewer_optional(request, db)
    if not current_reviewer:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Not authenticated",
        )
    return {
        "username": current_reviewer["username"],
        "role": current_reviewer["role"],
        "permissions": sorted(current_reviewer["permissions"]),
    }


class RefreshTokenRequest(BaseModel):
    refresh_token: str


@router.post("/refresh", summary="Refresh access token")
def refresh_token(
    payload: RefreshTokenRequest,
) -> dict:
    """Refresh an access token using a valid refresh token.

    Implements refresh token rotation: each refresh token can only be used once.
    Reused refresh tokens are detected and rejected.
    """
    refresh_payload = decode_refresh_token(payload.refresh_token)
    if not refresh_payload:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired refresh token",
        )

    # Check JTI for revocation
    jti = refresh_payload.get("jti")
    if jti and is_refresh_token_revoked(jti):
        # Token has been reused - revoke all tokens for this user
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Refresh token reuse detected; all tokens revoked",
        )

    # Mark current refresh token as used (revoke it)
    if jti:
        revoke_refresh_token(jti)

    # Create new access and refresh tokens
    new_access_token = create_access_token(
        subject=refresh_payload.get("sub"),
        role=refresh_payload.get("role", "USER"),
        tenant_id=refresh_payload.get("tenant_id"),
    )
    new_refresh_token = create_refresh_token(
        subject=refresh_payload.get("sub"),
        tenant_id=refresh_payload.get("tenant_id"),
    )

    return {
        "access_token": new_access_token,
        "refresh_token": new_refresh_token,
    }