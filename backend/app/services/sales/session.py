"""Sales preparation session service (Week 4, SE-01, Command 019-R1).

Manages local internal sales preparation sessions bound to a tenant,
opportunity, research job, and immutable research context. Supports safe
read-only preparation and clearly authorized local state changes.
No fabricated conversations or simulated customer interactions.
"""

from datetime import datetime, timezone
from typing import Any, Optional

from sqlalchemy.orm import Session

from app.crud import sales_opportunity_context, sales_preparation_session
from app.services.sales.context import SALES_CONTEXT_POLICY_VERSION


def _now() -> datetime:
    return datetime.now(timezone.utc)


def create_preparation_session(
    db: Session,
    *,
    client_company_id: str,
    candidate_id: str,
    research_job_id: str,
    sales_opportunity_context_id: str,
    sales_policy_version: str = SALES_CONTEXT_POLICY_VERSION,
) -> dict:
    """Create a new sales preparation session.

    Returns the session as a dict. Duplicate sessions for the same context
    are allowed (idempotent by context_id — returns existing if found).
    """
    # Check for existing session for this context (idempotent)
    existing = sales_preparation_session.get_by_context(
        db,
        client_company_id=client_company_id,
        sales_opportunity_context_id=sales_opportunity_context_id,
    )
    if existing:
        return {
            "id": str(existing.id),
            "client_company_id": existing.client_company_id,
            "candidate_id": existing.candidate_id,
            "research_job_id": existing.research_job_id,
            "sales_opportunity_context_id": existing.sales_opportunity_context_id,
            "session_state": existing.session_state,
            "sales_policy_version": existing.sales_policy_version,
            "created_at": existing.created_at,
            "updated_at": existing.updated_at,
            "is_duplicate": True,
        }

    session = sales_preparation_session.create_session(
        db,
        client_company_id=client_company_id,
        candidate_id=candidate_id,
        research_job_id=research_job_id,
        sales_opportunity_context_id=sales_opportunity_context_id,
        session_state="CREATED",
        sales_policy_version=sales_policy_version,
    )
    db.commit()

    return {
        "id": str(session.id),
        "client_company_id": session.client_company_id,
        "candidate_id": session.candidate_id,
        "research_job_id": session.research_job_id,
        "sales_opportunity_context_id": session.sales_opportunity_context_id,
        "session_state": session.session_state,
        "sales_policy_version": session.sales_policy_version,
        "created_at": session.created_at,
        "updated_at": session.updated_at,
        "is_duplicate": False,
    }


def get_session_state(
    db: Session,
    *,
    session_id: str,
    client_company_id: str,
) -> Optional[dict]:
    """Retrieve session state. Returns None if not found or cross-tenant."""
    session = sales_preparation_session.get_by_id(
        db, id=session_id, client_company_id=client_company_id
    )
    if not session:
        return None
    return {
        "id": str(session.id),
        "client_company_id": session.client_company_id,
        "candidate_id": session.candidate_id,
        "research_job_id": session.research_job_id,
        "sales_opportunity_context_id": session.sales_opportunity_context_id,
        "session_state": session.session_state,
        "sales_policy_version": session.sales_policy_version,
        "created_at": session.created_at,
        "updated_at": session.updated_at,
    }


def update_session_state(
    db: Session,
    *,
    session_id: str,
    client_company_id: str,
    new_state: str,
) -> Optional[dict]:
    """Update session state. Revoked sessions cannot be reactivated."""
    session = sales_preparation_session.get_by_id(
        db, id=session_id, client_company_id=client_company_id
    )
    if not session:
        return None
    if session.session_state == "REVOKED":
        return None  # Revoked sessions cannot be reactivated
    if new_state not in ("CREATED", "ACTIVE", "COMPLETED", "REVOKED"):
        return None
    updated = sales_preparation_session.update_state(
        db, id=session_id, client_company_id=client_company_id, session_state=new_state
    )
    if updated:
        db.commit()
        db.refresh(updated)
    if not updated:
        return None
    return {
        "id": str(updated.id),
        "client_company_id": updated.client_company_id,
        "candidate_id": updated.candidate_id,
        "research_job_id": updated.research_job_id,
        "sales_opportunity_context_id": updated.sales_opportunity_context_id,
        "session_state": updated.session_state,
        "sales_policy_version": updated.sales_policy_version,
        "created_at": updated.created_at,
        "updated_at": updated.updated_at,
    }