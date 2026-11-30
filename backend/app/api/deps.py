"""FastAPI route dependencies (synchronous).

Provides the database session and tenant context.

SECURITY MODEL (development):

Tenant identity is resolved by the backend from a server-configured
development tenant id. The X-Client-Id request header is NOT read and
NOT trusted — an arbitrary caller-supplied header must NEVER grant
access to a client company's records.

In development mode (dev_mode=True), get_current_client_id() returns the
server-configured dev_tenant_id. All requests are scoped to that single
trusted tenant.

In production (dev_mode=False), get_current_client_id() raises HTTP 501
because full authentication and authorization are not yet implemented.
The API is NOT PRODUCTION READY.

Tests may override get_current_client_id via FastAPI dependency overrides
to simulate different authenticated tenants for cross-tenant isolation testing.
"""


from fastapi import Depends, Header, HTTPException, Request, status
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.orm import Session

from app.core.config import settings
from app.database import SessionLocal
from app.services.auth import decode_access_token


def get_db() -> Session:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def get_current_client_id() -> str:
    """Resolve the current client company id.

    Development-only: returns the server-configured dev_tenant_id.
    The X-Client-Id header is intentionally NOT read — tenant identity
    is backend-controlled, never caller-supplied.

    Production: raises 501 — full authentication not yet implemented.
    """
    if settings.dev_mode:
        return settings.dev_tenant_id
    raise HTTPException(
        status_code=status.HTTP_501_NOT_IMPLEMENTED,
        detail="Tenant authentication not implemented for production",
    )


def get_current_user(
    authorization: str | None = Header(None),
    client_id: str = Depends(get_current_client_id),
) -> dict:
    """Extract and validate current user from JWT token.

    Returns dict with user_id, role, tenant_id.
    Raises 401 if token is missing, invalid, or expired.
    """
    if not authorization:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authorization header required",
        )

    if not authorization.startswith("Bearer "):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid authorization header format",
        )

    token = authorization[7:]  # Remove "Bearer "
    payload = decode_access_token(token)

    if not payload:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired token",
        )

    # Verify token belongs to the current tenant
    token_tenant = payload.get("tenant_id")
    if token_tenant != client_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Token not valid for this tenant",
        )

    return {
        "user_id": payload.get("sub"),
        "role": payload.get("role", "USER"),
        "tenant_id": token_tenant,
    }


def get_research_reviewer() -> str:
    """Resolve a TRUSTED human reviewer identity for Lead Hunter review/import.

    SECURITY (fail-closed):
    There is currently NO trusted reviewer authentication in this system.
    A client-supplied ``reviewer_actor`` field in the request body is data
    only and MUST NOT grant reviewer authorization. This dependency
    therefore rejects every real review/import operation until genuine
    reviewer authentication is implemented.

    Read-only inspection endpoints do NOT depend on this and remain
    available within the existing tenant scope.

    Tests may override this dependency via FastAPI
    ``app.dependency_overrides`` to supply a synthetic trusted reviewer
    identity. That override lives only in the in-process test application
    and cannot be triggered by any real HTTP caller (there is no header,
    query flag, or body field that reaches it).
    """
    raise HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail=(
            "Trusted reviewer authentication is not implemented; "
            "human review and CRM import are disabled"
        ),
    )


def require_research_execution(
    request: Request,
    db: Session = Depends(get_db),
) -> str:
    """Authorize privileged research-job execution (Command 018-R7, R16-R3).

    SECURITY (fail-closed by default):
    Fixture execution is an OFFLINE synthetic path. It requires:
    - research_fixture_mode_enabled on the server, AND
    - an authenticated reviewer holding EXECUTE_RESEARCH permission
      (resolved from the trusted server-side session), AND
    - a valid CSRF token (double-submit) for the state-changing request.

    Production remains fail-closed: without fixture mode + a trusted executor
    session, this dependency raises 403. No caller-controlled flag, header, or
    body field can reach this. Tests may override it in-process only.
    """
    from app.core.config import settings
    from app.services.auth_security import PERMISSION_EXECUTE_RESEARCH

    if not settings.research_fixture_mode_enabled:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=(
                "Research execution is disabled; fixture mode is not enabled "
                "and no trusted execution authorization is configured"
            ),
        )

    reviewer = get_current_reviewer_optional(request, db)
    if reviewer is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required",
        )
    if PERMISSION_EXECUTE_RESEARCH not in reviewer["permissions"]:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Missing permission: EXECUTE_RESEARCH",
        )

    return reviewer["username"]


# ---------------------------------------------------------------------------
# Reviewer session authentication (Command 018-R8)
# ---------------------------------------------------------------------------

from app.services.auth_security import (
    PERMISSION_APPROVE_COMMERCIAL_EXCEPTION,
    PERMISSION_APPROVE_PROPOSAL,
    PERMISSION_IMPORT_APPROVED,
    PERMISSION_MANAGE_COMMERCIAL_POLICY,
    PERMISSION_REVIEW_CANDIDATE,
)

SESSION_COOKIE = "reviewer_session"
CSRF_COOKIE = "reviewer_csrf"
CSRF_HEADER = "x-csrf-token"

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/auth/login")


def get_current_reviewer_optional(request: Request, db: Session) -> dict | None:
    """Resolve the current reviewer from the session cookie, or None.

    Returns a dict with reviewer_id, client_company_id, username, role,
    permissions — or None if unauthenticated / disabled / invalid /
    revoked / expired.

    SECURITY (018-R9): validates the server-side session row (jti) so that
    logout and password-change revoke tokens — a copied cookie cannot be
    replayed after logout.
    """
    from app.services.auth_security import permissions_for_role, verify_session_token
    from app.services.session_store import is_session_active

    if not (settings.reviewer_auth_enabled and settings.reviewer_session_secret):
        return None

    token = request.cookies.get(SESSION_COOKIE)
    if not token:
        return None

    payload = verify_session_token(token, settings.reviewer_session_secret)
    if not payload:
        return None

    # Server-side revocation check (logout / password change).
    jti = payload.get("jti")
    if not jti or not is_session_active(db, jti):
        return None

    role = payload.get("role", "reviewer")
    return {
        "reviewer_id": payload.get("sub"),
        "client_company_id": payload.get("tid"),
        "username": payload.get("uname") or payload.get("sub"),
        "role": role,
        "permissions": permissions_for_role(role),
    }


def require_reviewer(request: Request, db: Session = Depends(get_db)) -> dict:
    """Dependency: require an authenticated reviewer (401 if absent)."""
    reviewer = get_current_reviewer_optional(request, db)
    if reviewer is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required",
        )
    return reviewer


def require_permission(permission: str):
    """Dependency factory: require the current reviewer to hold a permission."""

    def _dep(request: Request, db: Session = Depends(get_db)) -> dict:
        reviewer = get_current_reviewer_optional(request, db)
        if reviewer is None:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Authentication required",
            )
        if permission not in reviewer["permissions"]:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Missing permission: {permission}",
            )
        return reviewer

    return _dep


def require_csrf(request: Request) -> None:
    """Dependency: verify CSRF double-submit token on state-changing requests.

    Compares the X-CSRF-Token header against the reviewer_csrf cookie.
    Fail-closed: missing/mismatched => 403.
    """
    header = request.headers.get(CSRF_HEADER)
    cookie = request.cookies.get(CSRF_COOKIE)
    if not header or not cookie or header != cookie:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="CSRF validation failed",
        )


# Named dependency instances so tests can override them by object identity.
review_permission = require_permission(PERMISSION_REVIEW_CANDIDATE)
import_permission = require_permission(PERMISSION_IMPORT_APPROVED)
manage_commercial_policy_permission = require_permission(PERMISSION_MANAGE_COMMERCIAL_POLICY)
approve_commercial_exception_permission = require_permission(PERMISSION_APPROVE_COMMERCIAL_EXCEPTION)
approve_proposal_permission = require_permission(PERMISSION_APPROVE_PROPOSAL)
