"""Local-development reviewer authentication security primitives (018-R8).

Provides:
- bcrypt password hashing (never plaintext)
- HMAC-signed session tokens (stdlib hmac + base64, no external deps)
- Login rate limiting (in-memory, per-process)
- Session expiry
- Permission definitions

LOCAL-DEVELOPMENT ONLY. Disabled unless settings.reviewer_auth_enabled.
Production must fail closed until a reviewed identity provider exists.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import time
from dataclasses import dataclass
from typing import Optional

import bcrypt

from app.core.config import settings

# ---------------------------------------------------------------------------
# Permissions
# ---------------------------------------------------------------------------

PERMISSION_VIEW_RESEARCH = "VIEW_RESEARCH"
PERMISSION_REVIEW_CANDIDATE = "REVIEW_CANDIDATE"
PERMISSION_IMPORT_APPROVED = "IMPORT_APPROVED_CANDIDATE"
PERMISSION_EXECUTE_RESEARCH = "EXECUTE_RESEARCH"
PERMISSION_MANAGE_COMMERCIAL_POLICY = "MANAGE_COMMERCIAL_POLICY"
PERMISSION_APPROVE_COMMERCIAL_EXCEPTION = "APPROVE_COMMERCIAL_EXCEPTION"
PERMISSION_APPROVE_PROPOSAL = "APPROVE_PROPOSAL"

ROLE_PERMISSIONS: dict[str, set[str]] = {
    # A reviewer may view and decide, but NOT import to CRM by default.
    "reviewer": {PERMISSION_VIEW_RESEARCH, PERMISSION_REVIEW_CANDIDATE},
    # Import is a separate, explicit authorization — never automatic.
    "import_manager": {
        PERMISSION_VIEW_RESEARCH,
        PERMISSION_REVIEW_CANDIDATE,
        PERMISSION_IMPORT_APPROVED,
    },
    # Local-development executor: may run OFFLINE FIXTURE research jobs.
    # This role NEVER grants live external-source access or outreach.
    "research_executor": {
        PERMISSION_VIEW_RESEARCH,
        PERMISSION_REVIEW_CANDIDATE,
        PERMISSION_EXECUTE_RESEARCH,
    },
}


def permissions_for_role(role: str) -> set[str]:
    return set(ROLE_PERMISSIONS.get(role, set()))


# ---------------------------------------------------------------------------
# Password hashing
# ---------------------------------------------------------------------------

def hash_password(plaintext: str) -> str:
    """Return a bcrypt hash. Never stores or returns plaintext."""
    if not plaintext:
        raise ValueError("password must not be empty")
    return bcrypt.hashpw(plaintext.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


def verify_password(plaintext: str, hashed: str) -> bool:
    """Constant-time bcrypt verification. Returns False on any error."""
    try:
        return bcrypt.checkpw(plaintext.encode("utf-8"), hashed.encode("utf-8"))
    except Exception:
        return False


# ---------------------------------------------------------------------------
# Session tokens (HMAC-signed)
# ---------------------------------------------------------------------------

def _b64e(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).decode("ascii").rstrip("=")


def _b64d(data: str) -> bytes:
    pad = "=" * (-len(data) % 4)
    return base64.urlsafe_b64decode(data + pad)


def _sign(payload_b64: str, secret: str) -> str:
    return hmac.new(
        secret.encode("utf-8"), payload_b64.encode("ascii"), hashlib.sha256
    ).hexdigest()


def create_session_token(
    *,
    reviewer_id: str,
    client_company_id: str,
    role: str,
    secret: str,
    username: str = "",
    jti: str = "",
) -> str:
    """Create an HMAC-signed session token with expiry.

    Returns None-equivalent (raises) if no secret configured — fail closed.
    ``jti`` is the server-side session id used for revocation checks.
    """
    if not secret:
        raise RuntimeError("session secret not configured; refusing to issue token")
    payload = {
        "sub": reviewer_id,
        "tid": client_company_id,
        "role": role,
        "uname": username,
        "jti": jti,
        "iat": int(time.time()),
        "exp": int(time.time()) + settings.reviewer_session_ttl_seconds,
    }
    payload_b64 = _b64e(json.dumps(payload, separators=(",", ":")).encode("utf-8"))
    sig = _sign(payload_b64, secret)
    return f"{payload_b64}.{sig}"


def verify_session_token(token: str, secret: str) -> Optional[dict]:
    """Verify signature + expiry. Returns payload dict or None (fail closed)."""
    if not secret:
        return None
    try:
        payload_b64, sig = token.split(".", 1)
    except ValueError:
        return None
    expected = _sign(payload_b64, secret)
    if not hmac.compare_digest(expected, sig):
        return None
    try:
        payload = json.loads(_b64d(payload_b64).decode("utf-8"))
    except Exception:
        return None
    if int(payload.get("exp", 0)) < int(time.time()):
        return None
    return payload


# ---------------------------------------------------------------------------
# Login rate limiting (in-memory, per-process)
# ---------------------------------------------------------------------------

@dataclass
class _AttemptWindow:
    count: int
    first_ts: float


class LoginRateLimiter:
    """Simple in-memory per-username rate limiter with sliding window."""

    def __init__(self) -> None:
        self._windows: dict[str, _AttemptWindow] = {}

    def reset(self) -> None:
        self._windows.clear()

    def is_blocked(self, key: str) -> bool:
        window = self._windows.get(key)
        if not window:
            return False
        if time.time() - window.first_ts > settings.reviewer_login_window_seconds:
            return False
        return window.count >= settings.reviewer_login_max_attempts

    def record(self, key: str) -> None:
        now = time.time()
        window = self._windows.get(key)
        if not window or now - window.first_ts > settings.reviewer_login_window_seconds:
            self._windows[key] = _AttemptWindow(count=1, first_ts=now)
        else:
            window.count += 1

    def clear(self, key: str) -> None:
        self._windows.pop(key, None)


login_limiter = LoginRateLimiter()