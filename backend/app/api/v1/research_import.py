"""CRM import API routes.

Review-first import of approved research candidates as CRM prospect
companies. Never automatically creates verified contacts or grants
outreach permission.
"""

from typing import Any

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.api import deps
from app.services.research.crm_integration import CRMIntegration

router = APIRouter()


@router.post(
    "/{candidate_id}/import/",
    summary="Import an approved research candidate as a CRM prospect",
)
def import_approved_candidate(
    *,
    db: Session = Depends(deps.get_db),
    candidate_id: str,
    current_client_id: str = Depends(deps.get_current_client_id),
    reviewer: dict = Depends(deps.import_permission),
    _csrf: None = Depends(deps.require_csrf),
) -> Any:
    """Import an approved candidate as a CRM prospect company.

    SECURITY: requires an authenticated reviewer holding the SEPARATE
    IMPORT_APPROVED_CANDIDATE permission (approval alone is insufficient),
    plus a valid CSRF token. The created prospect is 'unverified' with
    outreach_eligibility 'UNKNOWN' — no outreach permission is granted.

    Reviewer identity and tenant are derived from the trusted session.
    """
    crm = CRMIntegration(db, current_client_id)
    try:
        prospect = crm.import_approved_candidate(candidate_id=candidate_id)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        )

    return {
        "prospect_id": str(prospect.id),
        "prospect_name": prospect.name,
        "verification_status": prospect.verification_status,
        "message": "Prospect imported. Outreach eligibility defaults to UNKNOWN — no outreach permission granted.",
    }
