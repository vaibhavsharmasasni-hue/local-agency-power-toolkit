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
    reviewer_actor: str = Depends(deps.get_research_reviewer),
) -> Any:
    """Import an approved candidate as a CRM prospect company.

    Requires an existing approved review decision AND a trusted reviewer
    identity resolved server-side by ``get_research_reviewer``. The
    created prospect has verification_status='unverified' and
    outreach_eligibility defaults to 'UNKNOWN' — no outreach
    permission is granted automatically.

    SECURITY: fail-closed. Until real reviewer authentication exists,
    ``get_research_reviewer`` rejects all calls (403).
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
