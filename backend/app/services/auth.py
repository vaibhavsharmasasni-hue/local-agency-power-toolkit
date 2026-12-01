"""Main Application Authentication and Authorization Service"""

from typing import Optional, Dict, Set, List
from enum import Enum
from dataclasses import dataclass
from fastapi import Depends, HTTPException, status
from pydantic import BaseModel
import time
import json
import base64
import hmac
import hashlib
import uuid
from datetime import timedelta

from app.core.config import settings
from app.services.auth_security import verify_session_token, hash_password

SESSION_SECRET = getattr(settings, 'reviewer_session_secret', '') or 'default-secret-key-change-in-production'
SESSION_TTL_SECONDS = getattr(settings, 'reviewer_session_ttl_seconds', 3600)

# ---------------------------------------------------------------------------
# User Roles
# ---------------------------------------------------------------------------

class AppRole(str, Enum):
    """Application roles."""
    ADMIN = "admin"
    MANAGER = "manager"
    SALES_REP = "sales_rep"
    SUPPORT = "support"
    USER = "user"
    AGENT = "agent"

# ---------------------------------------------------------------------------
# Permission Definitions
# ---------------------------------------------------------------------------

class Permission(str, Enum):
    """Application permissions."""
    VIEW_DASHBOARD = "view_dashboard"
    MANAGE_CAMPAIGNS = "manage_campaigns"
    MANAGE_COACHING = "manage_coaching"
    MANAGE_CUSTOMERS = "manage_customers"
    MANAGE_CONTENT = "manage_content"
    MANAGE_ANALYTICS = "manage_analytics"
    MANAGE_SYSTEM = "manage_system"
    VIEW_ANALYTICS = "view_analytics"
    VIEW_CUSTOMER_PROFILE = "view_customer_profile"
    VIEW_CAMPAIGN_ANALYTICS = "view_campaign_analytics"
    MANAGE_ORDERS = "manage_orders"
    VIEW_ORDERS = "view_orders"
    MANAGE_PAYMENTS = "manage_payments"
    VIEW_PAYMENTS = "view_payments"
    MANAGE_SYSTEM_SETTINGS = "manage_system_settings"
    VIEW_SYSTEM_LOGS = "view_system_logs"
    VIEW_USER_MANAGEMENT = "view_user_management"
    MANAGE_USER_PERMISSIONS = "manage_user_permissions"

# ---------------------------------------------------------------------------
# Role-Permission Mapping
# ---------------------------------------------------------------------------

ROLE_PERMISSIONS: Dict[AppRole, Set[Permission]] = {
    AppRole.ADMIN: {
        Permission.VIEW_DASHBOARD,
        Permission.MANAGE_CAMPAIGNS,
        Permission.MANAGE_COACHING,
        Permission.MANAGE_CUSTOMERS,
        Permission.MANAGE_CONTENT,
        Permission.MANAGE_ANALYTICS,
        Permission.MANAGE_SYSTEM,
        Permission.VIEW_ANALYTICS,
        Permission.VIEW_CUSTOMER_PROFILE,
        Permission.VIEW_CAMPAIGN_ANALYTICS,
        Permission.MANAGE_ORDERS,
        Permission.VIEW_ORDERS,
        Permission.MANAGE_PAYMENTS,
        Permission.VIEW_PAYMENTS,
        Permission.MANAGE_SYSTEM_SETTINGS,
        Permission.VIEW_SYSTEM_LOGS,
        Permission.VIEW_USER_MANAGEMENT,
        Permission.MANAGE_USER_PERMISSIONS,
    },
    AppRole.MANAGER: {
        Permission.VIEW_DASHBOARD,
        Permission.MANAGE_CAMPAIGNS,
        Permission.MANAGE_COACHING,
        Permission.MANAGE_CUSTOMERS,
        Permission.MANAGE_CONTENT,
        Permission.MANAGE_ANALYTICS,
        Permission.VIEW_ANALYTICS,
        Permission.VIEW_CUSTOMER_PROFILE,
        Permission.VIEW_CAMPAIGN_ANALYTICS,
        Permission.MANAGE_ORDERS,
        Permission.VIEW_ORDERS,
        Permission.MANAGE_PAYMENTS,
        Permission.VIEW_PAYMENTS,
        Permission.MANAGE_USER_PERMISSIONS,
    },
    AppRole.SALES_REP: {
        Permission.VIEW_DASHBOARD,
        Permission.MANAGE_CAMPAIGNS,
        Permission.MANAGE_CUSTOMERS,
        Permission.VIEW_ANALYTICS,
        Permission.VIEW_CUSTOMER_PROFILE,
        Permission.VIEW_CAMPAIGN_ANALYTICS,
        Permission.MANAGE_ORDERS,
        Permission.VIEW_ORDERS,
        Permission.MANAGE_PAYMENTS,
        Permission.VIEW_PAYMENTS,
    },
    AppRole.SUPPORT: {
        Permission.VIEW_DASHBOARD,
        Permission.MANAGE_CUSTOMERS,
        Permission.MANAGE_CONTENT,
        Permission.VIEW_ANALYTICS,
        Permission.VIEW_CUSTOMER_PROFILE,
        Permission.VIEW_CAMPAIGN_ANALYTICS,
        Permission.MANAGE_ORDERS,
        Permission.VIEW_ORDERS,
        Permission.MANAGE_PAYMENTS,
        Permission.VIEW_PAYMENTS,
    },
    AppRole.USER: {
        Permission.VIEW_DASHBOARD,
        Permission.VIEW_CUSTOMER_PROFILE,
        Permission.VIEW_CAMPAIGN_ANALYTICS,
        Permission.VIEW_ORDERS,
        Permission.VIEW_PAYMENTS,
    },
    AppRole.AGENT: {
        Permission.VIEW_DASHBOARD,
        Permission.VIEW_CUSTOMER_PROFILE,
        Permission.VIEW_CAMPAIGN_ANALYTICS,
        Permission.VIEW_ORDERS,
        Permission.VIEW_PAYMENTS,
    },
}

def get_permissions_for_role(role: str) -> Set[str]:
    """Get permissions for a given role string."""
    try:
        app_role = AppRole(role)
        return {p.value for p in ROLE_PERMISSIONS.get(app_role, set())}
    except ValueError:
        return set()

def check_permission(role: str, required_permission: str) -> bool:
    """Check if a role has a specific permission."""
    return required_permission in get_permissions_for_role(role)

@dataclass
class UserContext:
    """User context extracted from authentication token."""
    user_id: str
    email: str
    role: str
    tenant_id: str
    permissions: Set[str]
    is_active: bool = True

def verify_user_context(token: str, secret: str) -> Optional[UserContext]:
    """Verify session token and return UserContext."""
    payload = verify_session_token(token, secret)
    if not payload:
        return None
    return UserContext(
        user_id=payload.get("sub", ""),
        email=payload.get("uname", ""),
        role=payload.get("role", ""),
        tenant_id=payload.get("tid", ""),
        permissions=set(payload.get("permissions", [])),
        is_active=True,
    )


def decode_access_token(token: str) -> Optional[dict]:
    """Decode and verify an access token.

    Returns the token payload dict or None if invalid/expired.
    """
    return verify_session_token(token, SESSION_SECRET)


def create_access_token(subject: str, role: str = "USER", tenant_id: str = "", expires_delta: Optional[timedelta] = None) -> str:
    """Create an HMAC-signed access token."""
    now = int(time.time())
    if expires_delta is not None:
        exp = now + int(expires_delta.total_seconds())
    else:
        exp = now + SESSION_TTL_SECONDS
    payload_b64 = _b64e(json.dumps({
        "sub": subject,
        "role": role,
        "tid": tenant_id,
        "tenant_id": tenant_id,  # Compatibility with conftest override_get_current_user
        "iat": now,
        "exp": exp,
    }, separators=(",", ":")).encode("utf-8"))
    sig = _sign(payload_b64, SESSION_SECRET)
    return f"{payload_b64}.{sig}"


def create_refresh_token(subject: str, tenant_id: str = "") -> str:
    """Create an HMAC-signed refresh token."""
    payload_b64 = _b64e(json.dumps({
        "sub": subject,
        "tid": tenant_id,
        "type": "refresh",
        "jti": str(uuid.uuid4()),  # Unique JWT ID prevents collisions
        "iat": int(time.time()),
        "exp": int(time.time()) + SESSION_TTL_SECONDS * 7,
    }, separators=(",", ":")).encode("utf-8"))
    sig = _sign(payload_b64, SESSION_SECRET)
    return f"{payload_b64}.{sig}"


def _b64e(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).decode("ascii").rstrip("=")


def _sign(payload_b64: str, secret: str) -> str:
    return hmac.new(
        secret.encode("utf-8"), payload_b64.encode("ascii"), hashlib.sha256
    ).hexdigest()