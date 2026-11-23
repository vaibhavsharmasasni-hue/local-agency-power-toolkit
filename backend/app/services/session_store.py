"""Server-side reviewer session store (Command 018-R9).

Enables logout and password-change to revoke session tokens server-side,
so a copied HMAC token cannot be replayed after logout.

LOCAL-DEVELOPMENT ONLY. Backed by the reviewer_sessions table.
"""

from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.config import settings


def _now() -> datetime:
    return datetime.now(timezone.utc)


def create_session(
    db: Session,
    *,
    reviewer_id: str,
    client_company_id: str,
) -> str:
    """Create a session row and return its jti (session id)."""
    jti = str(uuid.uuid4())
    expires = _now() + timedelta(seconds=settings.reviewer_session_ttl_seconds)
    db.execute(
        text(
            "INSERT INTO reviewer_sessions "
            "(id, reviewer_id, client_company_id, expires_at, revoked, created_at) "
            "VALUES (:id, :rid, :tid, :exp, 0, :created)"
        ),
        {
            "id": jti,
            "rid": reviewer_id,
            "tid": client_company_id,
            "exp": expires,
            "created": _now(),
        },
    )
    db.commit()
    return jti


def is_session_active(db: Session, jti: str) -> bool:
    """Return True if the session exists, is not revoked, and not expired."""
    if not jti:
        return False
    row = db.execute(
        text("SELECT revoked, expires_at FROM reviewer_sessions WHERE id = :id"),
        {"id": jti},
    ).first()
    if row is None:
        return False
    revoked = row[0]
    expires_at = row[1]
    if revoked:
        return False
    if isinstance(expires_at, str):
        try:
            expires_at = datetime.fromisoformat(expires_at)
        except ValueError:
            return False
    if expires_at is not None and expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=timezone.utc)
    if expires_at is not None and expires_at < _now():
        return False
    return True


def revoke_session(db: Session, jti: str) -> None:
    """Mark a session revoked (logout / password change). Idempotent."""
    if not jti:
        return
    db.execute(
        text("UPDATE reviewer_sessions SET revoked = 1 WHERE id = :id"),
        {"id": jti},
    )
    db.commit()


def revoke_all_for_reviewer(db: Session, reviewer_id: str) -> None:
    """Revoke every session for a reviewer (password change)."""
    db.execute(
        text("UPDATE reviewer_sessions SET revoked = 1 WHERE reviewer_id = :rid"),
        {"rid": reviewer_id},
    )
    db.commit()


def purge_expired(db: Session) -> int:
    """Delete expired sessions. Returns rows removed."""
    result = db.execute(
        text("DELETE FROM reviewer_sessions WHERE expires_at < :now"),
        {"now": _now()},
    )
    db.commit()
    return result.rowcount if hasattr(result, "rowcount") else 0