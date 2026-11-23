"""CRM integration safety for research candidates.

Implements a review-first import workflow:

    research candidate -> human review -> explicit approval ->
    CRM prospect creation

Never automatically creates verified CRM contacts from unverified
web information. Never automatically sets outreach permission to
PERMITTED or ELIGIBLE.
"""

from __future__ import annotations

from typing import Optional
from uuid import uuid4

from app.crud import prospect_company
from app.models.research_candidate import ResearchCandidate
from app.models.research_review import ResearchReview
from app.schemas.research_candidate import ResearchCandidateUpdate
from app.schemas.research_review import ResearchReviewCreate


class CRMIntegration:
    """Handles safe import of approved research candidates to CRM.

    All imports require an explicit human review decision. No
    automatic outreach permission is granted.
    """

    # Review decisions that permit CRM import
    APPROVED_DECISIONS = {"approved"}

    def __init__(self, db, client_company_id: str):
        self.db = db
        self.client_company_id = client_company_id

    def submit_review(
        self,
        *,
        candidate_id: str,
        reviewer_actor: str,
        decision: str,
        reason: Optional[str] = None,
    ) -> object:
        """Submit a human review decision for a candidate.

        Only 'approved' decisions permit CRM import. 'rejected'
        and 'pending' decisions do not import.
        """
        from app.crud.research_candidate import research_candidate
        from app.schemas.research_review import ResearchReviewCreate

        candidate = research_candidate.get(
            self.db,
            id=candidate_id,
            client_company_id=self.client_company_id,
        )
        if not candidate:
            raise ValueError(f"Candidate {candidate_id} not found")

        if decision not in ("approved", "rejected", "pending"):
            raise ValueError(f"Invalid decision: {decision}")

        review_in = ResearchReviewCreate(
            reviewer_actor=reviewer_actor,
            decision=decision,
            reason=reason,
        )
        review = self._create_review(review_in, candidate_id)

        # If approved, mark candidate for import (but don't import yet)
        if decision == "approved":
            update = ResearchCandidateUpdate(research_status="approved")
            research_candidate.update(
                self.db,
                id=candidate_id,
                client_company_id=self.client_company_id,
                obj_in=update,
            )

        self.db.commit()
        return review

    def import_approved_candidate(
        self,
        *,
        candidate_id: str,
    ) -> object:
        """Import an approved candidate as a CRM prospect company.

        Requires an approved review decision. Creates the prospect
        with verification_status='unverified' and outreach_eligibility
        defaulting to UNKNOWN (never ELIGIBLE or PERMITTED).

        Returns the created prospect company.
        """
        from app.crud.research_candidate import research_candidate
        from app.models.research_review import ResearchReview
        from app.schemas import ProspectCompanyCreate

        candidate = research_candidate.get(
            self.db,
            id=candidate_id,
            client_company_id=self.client_company_id,
        )
        if not candidate:
            raise ValueError(f"Candidate {candidate_id} not found")

        # Verify an approved review exists
        approved_review = (
            self.db.query(ResearchReview)
            .filter(
                ResearchReview.client_company_id == self.client_company_id,
                ResearchReview.candidate_id == candidate_id,
                ResearchReview.decision == "approved",
            )
            .first()
        )
        if not approved_review:
            raise ValueError(
                f"Candidate {candidate_id} has no approved review decision"
            )

        # Check already imported
        if candidate.is_imported_to_crm:
            raise ValueError(
                f"Candidate {candidate_id} already imported to CRM"
            )

        # Create prospect company — verification_status defaults to
        # 'unverified', outreach_eligibility defaults to 'UNKNOWN'.
        # No outreach permission is granted automatically.
        prospect_in = ProspectCompanyCreate(
            name=candidate.company_name,
            website=candidate.website,
            industry=candidate.industry,
            verification_status="unverified",
        )
        prospect = prospect_company.create(
            self.db,
            obj_in=prospect_in,
            client_company_id=self.client_company_id,
        )

        # Mark candidate as imported
        update = {
            "is_imported_to_crm": True,
            "crm_prospect_id": str(prospect.id),
        }
        for field, value in update.items():
            setattr(candidate, field, value)
        self.db.add(candidate)
        self.db.commit()

        return prospect

    def reject_candidate(
        self,
        *,
        candidate_id: str,
        reviewer_actor: str,
        reason: str,
    ) -> object:
        """Reject a candidate (no CRM import)."""
        return self.submit_review(
            candidate_id=candidate_id,
            reviewer_actor=reviewer_actor,
            decision="rejected",
            reason=reason or "Rejected by human review",
        )

    # ------------------------------------------------------------------
    # Internal
    # ------------------------------------------------------------------

    def _create_review(
        self,
        review_in: object,
        candidate_id: str,
    ) -> object:
        from app.models.research_review import ResearchReview

        review = ResearchReview(
            client_company_id=self.client_company_id,
            candidate_id=candidate_id,
            reviewer_actor=review_in.reviewer_actor,
            decision=review_in.decision,
            reason=review_in.reason,
            crm_import_reference=review_in.crm_import_reference,
        )
        self.db.add(review)
        self.db.flush()
        self.db.refresh(review)
        return review
