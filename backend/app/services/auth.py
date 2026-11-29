"""Authentication service for JWT token management."""

import jwt
from datetime import datetime, timedelta, timezone
from typing import Optional, Set
import uuid
import bcrypt

from app.core.config import settings


# JWT Configuration
JWT_SECRET_KEY = getattr(settings, 'jwt_secret_key', 'dev-secret-change-in-production')
JWT_ALGORITHM = "RS256"
ACCESS_TOKEN_EXPIRE_MINUTES = getattr(settings, 'access_token_expire_minutes', 15)
REFRESH_TOKEN_EXPIRE_DAYS = getattr(settings, 'refresh_token_expire_days', 7)

# In-memory store for used refresh token JTIs (for testing and development)
# In production, this would be a Redis set or database table
_used_refresh_token_jtis: Set[str] = set()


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


def create_access_token(
    subject: str,
    role: str = "USER",
    tenant_id: str = None,
    expires_delta: Optional[timedelta] = None,
) -> str:
    """Create a JWT access token."""
    if expires_delta:
        expire = datetime.now(timezone.utc) + expires_delta
    else:
        expire = datetime.now(timezone.utc) + timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)

    to_encode = {
        "sub": subject,
        "role": role,
        "tenant_id": tenant_id or str(uuid.uuid4()),
        "exp": expire,
        "iat": datetime.now(timezone.utc),
        "type": "access",
    }

    # Use RS256 if private key is available, otherwise HS256
    if hasattr(settings, 'jwt_private_key') and settings.jwt_private_key:
        encoded_jwt = jwt.encode(to_encode, settings.jwt_private_key, algorithm="RS256")
    else:
        encoded_jwt = jwt.encode(to_encode, JWT_SECRET_KEY, algorithm="HS256")

    return encoded_jwt


def create_refresh_token(
    subject: str,
    tenant_id: str = None,
    expires_delta: Optional[timedelta] = None,
) -> str:
    """Create a JWT refresh token."""
    if expires_delta:
        expire = datetime.now(timezone.utc) + expires_delta
    else:
        expire = datetime.now(timezone.utc) + timedelta(days=REFRESH_TOKEN_EXPIRE_DAYS)

    to_encode = {
        "sub": subject,
        "tenant_id": tenant_id or str(uuid.uuid4()),
        "exp": expire,
        "iat": datetime.now(timezone.utc),
        "type": "refresh",
        "jti": str(uuid.uuid4()),  # Unique token ID for revocation tracking
    }

    if hasattr(settings, 'jwt_private_key') and settings.jwt_private_key:
        encoded_jwt = jwt.encode(to_encode, settings.jwt_private_key, algorithm="RS256")
    else:
        encoded_jwt = jwt.encode(to_encode, JWT_SECRET_KEY, algorithm="HS256")

    return encoded_jwt


def decode_token(token: str) -> Optional[dict]:
    """Decode and validate a JWT token."""
    try:
        if hasattr(settings, 'jwt_public_key') and settings.jwt_public_key:
            payload = jwt.decode(token, settings.jwt_public_key, algorithms=["RS256"])
        else:
            payload = jwt.decode(token, JWT_SECRET_KEY, algorithms=["HS256"])
        return payload
    except jwt.ExpiredSignatureError:
        return None
    except jwt.InvalidTokenError:
        return None


def decode_access_token(token: str) -> Optional[dict]:
    """Decode and validate an access token."""
    payload = decode_token(token)
    if payload and payload.get("type") == "access":
        return payload
    return None


def decode_refresh_token(token: str) -> Optional[dict]:
    """Decode and validate a refresh token."""
    payload = decode_token(token)
    if payload and payload.get("type") == "refresh":
        return payload
    return None


def get_token_jti(token: str) -> Optional[str]:
    """Extract JTI from refresh token."""
    payload = decode_refresh_token(token)
    if payload:
        return payload.get("jti")
    return None


def is_refresh_token_revoked(jti: str) -> bool:
    """Check if a refresh token JTI has been revoked/used."""
    return jti in _used_refresh_token_jtis


def revoke_refresh_token(jti: str) -> None:
    """Mark a refresh token JTI as revoked/used."""
    _used_refresh_token_jtis.add(jti)


def clear_revoked_refresh_tokens() -> None:
    """Clear all revoked refresh tokens (for testing)."""
    _used_refresh_token_jtis.clear()