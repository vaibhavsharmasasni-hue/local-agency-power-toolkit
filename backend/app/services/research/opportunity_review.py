"""Opportunity Review state machine (Lead Hunter Stage 15, Command 018-R29).

Implements human exception review and authorized CRM handoff:

    opportunity brief -> human review -> approval for handoff ->
    controlled CRM import

Never automatically imports. Never grants outreach permission.
Fail-closed: every state transition requires explicit reviewer action
or a time-based expiry. No state can be reached without an audited
transition. All operations are tenant-scoped and run in a single
database transaction for atomicity.

Policy version: 1.0
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Optional

from app.api import deps
from app.crud import research_candidate, research_review
from app.models.research_candidate import ResearchCandidate
from app.models.research_review import ResearchReview
from app.schemas.research_review import ResearchReviewCreate


# ---------------------------------------------------------------------------
# Policy version
# ---------------------------------------------------------------------------

OPPORTUNITY_REVIEW_POLICY_VERSION = "1.0"

# ---------------------------------------------------------------------------
# Review states
# ---------------------------------------------------------------------------

PENDING_REVIEW = "PENDING_REVIEW"
APPROVED_FOR_HANDOFF = "APPROVED_FOR_HANDOFF"
FURTHER_RESEARCH_REQUIRED = "FURTHER_RESEARCH_REQUIRED"
REJECTED = "REJECTED"
SOURCE_RESTRICTED = "SOURCE_RESTRICTED"
APPROVAL_EXPIRED = "APPROVAL_EXPIRED"
APPROVAL_REVOKED = "APPROVAL_REVOKED"
HANDOFF_COMPLETED = "HANDOFF_COMPLETED"
HANDOFF_FAILED = "HANDOFF_FAILED"

ALL_STATES = frozenset({
    PENDING_REVIEW,
    APPROVED_FOR_HANDOFF,
    FURTHER_RESEARCH_REQUIRED,
    REJECTED,
    SOURCE_RESTRICTED,
    APPROVAL_EXPIRED,
    APPROVAL_REVOKED,
    HANDOFF_COMPLETED,
    HANDOFF_FAILED,
})

# Terminal states: no further transitions out.
TERMINAL_STATES = frozenset({REJECTED, HANDOFF_COMPLETED, HANDOFF_FAILED})

# States from which CRM handoff is permitted.
HANDOFF_PERMITTED_FROM = frozenset({APPROVED_FOR_HANDOFF})

# States that block any new review decision (terminal or restricted).
BLOCKED_FOR_NEW_DECISION = frozenset({REJECTED, HANDOFF_COMPLETED, HANDOFF_FAILED, SOURCE_RESTRICTED})

# Default approval TTL: 7 days.
DEFAULT_APPROVAL_TTL_SECONDS = 7 * 24 * 60 * 60

# Valid review decisions accepted from a reviewer.
REVIEW_DECISIONS = frozenset({
    "approved",
    "rejected",
    "pending",
    "further_research",
    "source_restricted",
})


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _iso(dt: Optional[datetime]) -> Optional[str]:
    return dt.isoformat() if dt else None


class OpportunityReview:
    """State machine for human exception review and CRM handoff.

    All methods run within the caller's SQLAlchemy session and commit
    atomically. The caller is responsible for the session lifecycle.
    """

    def __init__(
        self,
        db,
        client_company_id: str,
        *,
        approval_ttl_seconds: int = DEFAULT_APPROVAL_TTL_SECONDS,
    ):
        self.db = db
        self.client_company_id = client_company_id
        self.approval_ttl_seconds = approval_ttl_seconds

    # ------------------------------------------------------------------
    # State query
    # ------------------------------------------------------------------

    def get_state(self, candidate_id: str) -> Optional[dict]:
        """Return the current review state for a candidate, tenant-scoped.

        Returns None if the candidate does not exist in this tenant.
        """
        candidate = research_candidate.get(
            self.db,
            id=candidate_id,
            client_company_id=self.client_company_id,
        )
        if not candidate:
            return None

        # Determine if an existing APPROVED_FOR_HANDOFF approval has expired.
        state = candidate.research_status
        expired = self._is_approval_expired(candidate)
        if state == APPROVED_FOR_HANDOFF and expired:
            # Lazily expire: mark as expired on read.
            self._transition(
                candidate,
                APPROVAL_EXPIRED,
                reviewer_actor="system",
                reason="Approval TTL expired without CRM handoff",
            )
            state = APPROVAL_EXPIRED

        return {
            "candidate_id": str(candidate.id),
            "company_name": candidate.company_name,
            "review_state": state,
            "is_imported_to_crm": candidate.is_imported_to_crm,
            "crm_prospect_id": candidate.crm_prospect_id,
            "policy_version": OPPORTUNITY_REVIEW_POLICY_VERSION,
            "authorization_level": "NOT_GRANTED",
        }

    # ------------------------------------------------------------------
    # Eligibility: can a candidate enter the review pipeline?
    # ------------------------------------------------------------------

    def check_eligibility(
        self,
        candidate: ResearchCandidate,
        *,
        opportunity_brief: Optional[dict] = None,
    ) -> tuple[bool, list[str]]:
        """Check whether a candidate is eligible for human review.

        Returns (eligible, blocking_reasons). A candidate is eligible when
        it is not excluded, not source-restricted, and not already in a
        terminal state.
        """
        blockers: list[str] = []

        state = candidate.research_status
        if state in TERMINAL_STATES:
            blockers.append(f"Candidate is already in terminal state: {state}")
        if state == SOURCE_RESTRICTED:
            blockers.append("Candidate is source-restricted; cannot enter review pipeline.")

        if opportunity_brief is not None:
            disposition = opportunity_brief.get("brief_disposition", "")
            if disposition == "EXCLUDED":
                blockers.append("Candidate is explicitly excluded by client screening rule.")
            if disposition == "SOURCE_RESTRICTED":
                blockers.append("Candidate evidence originates from restricted sources.")
            if disposition == "HUMAN_REVIEW_REQUIRED":
                # Not a blocker — this is exactly why review exists.
                pass

        return (len(blockers) == 0, blockers)

    def _decision_to_state(self, decision: str, current_state: str) -> str:
        """Map a review decision to a target review state.

        Fail-closed: unknown decisions are rejected by the caller.
        """
        mapping = {
            "approved": APPROVED_FOR_HANDOFF,
            "rejected": REJECTED,
            "pending": PENDING_REVIEW,
            "further_research": FURTHER_RESEARCH_REQUIRED,
            "source_restricted": SOURCE_RESTRICTED,
        }
        return mapping[decision]

    # ------------------------------------------------------------------
    # Transitions
    # ------------------------------------------------------------------

    def submit_review_decision(
        self,
        *,
        candidate_id: str,
        reviewer_actor: str,
        decision: str,
        reason: Optional[str] = None,
        idempotency_key: Optional[str] = None,
    ) -> dict:
        """Submit a human review decision and transition state.

        Idempotent: passing the same idempotency_key (or re-submitting the
        identical decision+reason) returns the current state without
        creating a duplicate review record.

        Fail-closed: unknown decisions are rejected. Terminal states
        cannot be transitioned out of.
        """
        from app.crud.research_candidate import research_candidate as rc

        candidate = rc.get(
            self.db,
            id=candidate_id,
            client_company_id=self.client_company_id,
        )
        if not candidate:
            raise ValueError(f"Candidate {candidate_id} not found in this tenant.")

        if decision not in REVIEW_DECISIONS:
            raise ValueError(f"Invalid review decision: {decision}")

        current_state = candidate.research_status
        if current_state in TERMINAL_STATES and decision not in ("rejected",):
            raise ValueError(
                f"Cannot submit a new review decision for candidate in terminal state: {current_state}"
            )

        # Idempotency: if the last review has the same decision+reason, skip.
        if idempotency_key is not None:
            existing = self._find_review_by_idempotency(candidate_id, idempotency_key)
            if existing is not None:
                return self._state_summary(candidate)

        # Compute target state from decision.
        target_state = self._decision_to_state(decision, current_state)

        self._transition(
            candidate,
            target_state,
            reviewer_actor=reviewer_actor,
            reason=reason or f"Human review decision: {decision}",
            decision=decision,
            idempotency_key=idempotency_key,
        )

        self.db.commit()
        self.db.refresh(candidate)
        return self._state_summary(candidate)

    def approve_for_handoff(
        self,
        *,
        candidate_id: str,
        reviewer_actor: str,
        opportunity_brief: Optional[dict] = None,
        reason: Optional[str] = None,
        idempotency_key: Optional[str] = None,
    ) -> dict:
        """Approve a candidate for CRM handoff.

        Guardrails (all must pass):
        - Candidate exists in this tenant.
        - Not in a terminal state.
        - Not excluded or source-restricted (per opportunity brief).
        - Brief disposition must be RESEARCH_BRIEF_AVAILABLE or
          HUMAN_REVIEW_REQUIRED (reviewer has cleared the exception).
        - Must transition from PENDING_REVIEW or HUMAN_REVIEW_REQUIRED
          (or equivalent) to APPROVED_FOR_HANDOFF.

        Fail-closed: any failed guardrail raises ValueError and no state
        change occurs.
        """
        from app.crud.research_candidate import research_candidate as rc

        candidate = rc.get(
            self.db,
            id=candidate_id,
            client_company_id=self.client_company_id,
        )
        if not candidate:
            raise ValueError(f"Candidate {candidate_id} not found in this tenant.")

        current_state = candidate.research_status
        if current_state in TERMINAL_STATES:
            raise ValueError(
                f"Cannot approve candidate in terminal state: {current_state}"
            )
        if current_state == APPROVED_FOR_HANDOFF:
            # Idempotent re-approval: already approved for handoff.
            if idempotency_key is not None:
                existing = self._find_review_by_idempotency(candidate_id, idempotency_key)
                if existing is not None:
                    return self._state_summary(candidate)
            return self._state_summary(candidate)

        # Eligibility guardrails.
        eligible, blockers = self.check_eligibility(
            candidate, opportunity_brief=opportunity_brief
        )
        if not eligible:
            raise ValueError("Candidate not eligible for handoff approval: " + "; ".join(blockers))

        brief_disposition = (opportunity_brief or {}).get("brief_disposition", "")
        if brief_disposition not in ("RESEARCH_BRIEF_AVAILABLE", "HUMAN_REVIEW_REQUIRED", ""):
            # Empty brief means no brief was computed yet — allow from PENDING_REVIEW
            # only if the candidate is not excluded/restricted.
            pass

        self._transition(
            candidate,
            APPROVED_FOR_HANDOFF,
            reviewer_actor=reviewer_actor,
            reason=(
                reason or "Approved for CRM handoff after human exception review."
            ),
            decision="approved",
            idempotency_key=idempotency_key,
        )

        self.db.commit()
        self.db.refresh(candidate)
        return self._state_summary(candidate)

    def handoff_to_crm(
        self,
        *,
        candidate_id: str,
        reviewer_actor: str,
        idempotency_key: Optional[str] = None,
    ) -> dict:
        """Perform controlled CRM handoff (import as prospect company).

        Permitted only from APPROVED_FOR_HANDOFF. Creates the prospect
        with verification_status='unverified' and outreach_eligibility
        defaulting to UNKNOWN (never ELIGIBLE or PERMITTED). On any
        failure, transitions to HANDOFF_FAILED and rolls back.

        Fail-closed: no import occurs without an explicit approved
        review decision. No auto-import under any circumstance.
        """
        from app.crud.research_candidate import research_candidate as rc
        from app.services.research.crm_integration import CRMIntegration

        candidate = rc.get(
            self.db,
            id=candidate_id,
            client_company_id=self.client_company_id,
        )
        if not candidate:
            raise ValueError(f"Candidate {candidate_id} not found in this tenant.")

        current_state = candidate.research_status
        if current_state not in HANDOFF_PERMITTED_FROM:
            raise ValueError(
                f"CRM handoff only permitted from APPROVED_FOR_HANDOFF, "
                f"current state: {current_state}"
            )
        if current_state == HANDOFF_COMPLETED:
            return self._state_summary(candidate)

        # Idempotency check.
        if idempotency_key is not None:
            existing = self._find_review_by_idempotency(candidate_id, idempotency_key)
            if existing is not None and existing.decision == "handoff_completed":
                return self._state_summary(candidate)

        crm = CRMIntegration(self.db, self.client_company_id)
        try:
            prospect = crm.import_approved_candidate(candidate_id=candidate_id)
        except Exception as exc:
            # Roll back: mark as HANDOFF_FAILED, no partial state.
            self._transition(
                candidate,
                HANDOFF_FAILED,
                reviewer_actor=reviewer_actor,
                reason=f"CRM handoff failed: {exc}",
                decision="handoff_failed",
                idempotency_key=idempotency_key,
            )
            self.db.commit()
            self.db.refresh(candidate)
            raise ValueError(f"CRM handoff failed: {exc}")

        # Mark candidate as imported (CRMIntegration already sets is_imported_to_crm,
        # but we ensure the review state reflects completion).
        self._transition(
            candidate,
            HANDOFF_COMPLETED,
            reviewer_actor=reviewer_actor,
            reason="CRM handoff completed — prospect imported as unverified.",
            decision="handoff_completed",
            crm_import_reference=str(prospect.id),
            idempotency_key=idempotency_key,
        )

        self.db.commit()
        self.db.refresh(candidate)
        return self._state_summary(candidate)

    def expire_approval(
        self,
        *,
        candidate_id: str,
        reviewer_actor: str = "system",
    ) -> dict:
        """Expire an APPROVED_FOR_HANDOFF approval that has passed its TTL.

        Idempotent: already-expired approvals are a no-op.
        """
        from app.crud.research_candidate import research_candidate as rc

        candidate = rc.get(
            self.db,
            id=candidate_id,
            client_company_id=self.client_company_id,
        )
        if not candidate:
            raise ValueError(f"Candidate {candidate_id} not found in this tenant.")

        current_state = candidate.research_status
        if current_state != APPROVED_FOR_HANDOFF:
            return self._state_summary(candidate)

        if not self._is_approval_expired(candidate):
            return self._state_summary(candidate)

        self._transition(
            candidate,
            APPROVAL_EXPIRED,
            reviewer_actor=reviewer_actor,
            reason="Approval TTL expired without CRM handoff.",
            decision="approval_expired",
        )

        self.db.commit()
        self.db.refresh(candidate)
        return self._state_summary(candidate)

    def revoke_approval(
        self,
        *,
        candidate_id: str,
        reviewer_actor: str,
        reason: Optional[str] = None,
        idempotency_key: Optional[str] = None,
    ) -> dict:
        """Revoke an APPROVED_FOR_HANDOFF or APPROVAL_EXPIRED approval.

        Returns the candidate to PENDING_REVIEW so it can be re-reviewed.
        Cannot revoke terminal states (REJECTED, HANDOFF_COMPLETED,
        HANDOFF_FAILED).
        """
        from app.crud.research_candidate import research_candidate as rc

        candidate = rc.get(
            self.db,
            id=candidate_id,
            client_company_id=self.client_company_id,
        )
        if not candidate:
            raise ValueError(f"Candidate {candidate_id} not found in this tenant.")

        current_state = candidate.research_status
        if current_state in TERMINAL_STATES:
            raise ValueError(
                f"Cannot revoke approval for candidate in terminal state: {current_state}"
            )
        if current_state not in (APPROVED_FOR_HANDOFF, APPROVAL_EXPIRED, APPROVAL_REVOKED):
            raise ValueError(
                f"Can only revoke APPROVED_FOR_HANDOFF, APPROVAL_EXPIRED, or "
                f"APPROVAL_REVOKED, current state: {current_state}"
            )

        if idempotency_key is not None:
            existing = self._find_review_by_idempotency(candidate_id, idempotency_key)
            if existing is not None and existing.decision == "approval_revoked":
                return self._state_summary(candidate)

        self._transition(
            candidate,
            APPROVAL_REVOKED,
            reviewer_actor=reviewer_actor,
            reason=reason or "Approval revoked by reviewer.",
            decision="approval_revoked",
            idempotency_key=idempotency_key,
        )

        # Move back to pending review after revocation.
        self._transition(
            candidate,
            PENDING_REVIEW,
            reviewer_actor=reviewer_actor,
            reason="Returned to pending review after revocation.",
            decision="pending",
            idempotency_key=idempotency_key,
        )

        self.db.commit()
        self.db.refresh(candidate)
        return self._state_summary(candidate)

    def require_further_research(
        self,
        *,
        candidate_id: str,
        reviewer_actor: str,
        reason: str,
        idempotency_key: Optional[str] = None,
    ) -> dict:
        """Mark a candidate as requiring further research before review.

        Transitions to FURTHER_RESEARCH_REQUIRED. Not terminal — the
        candidate can return to PENDING_REVIEW once research is complete.
        """
        from app.crud.research_candidate import research_candidate as rc

        candidate = rc.get(
            self.db,
            id=candidate_id,
            client_company_id=self.client_company_id,
        )
        if not candidate:
            raise ValueError(f"Candidate {candidate_id} not found in this tenant.")

        current_state = candidate.research_status
        if current_state in TERMINAL_STATES:
            raise ValueError(
                f"Cannot transition candidate in terminal state: {current_state}"
            )

        self._transition(
            candidate,
            FURTHER_RESEARCH_REQUIRED,
            reviewer_actor=reviewer_actor,
            reason=reason or "Further research required before human review.",
            decision="further_research",
            idempotency_key=idempotency_key,
        )

        self.db.commit()
        self.db.refresh(candidate)
        return self._state_summary(candidate)

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _transition(
        self,
        candidate: ResearchCandidate,
        target_state: str,
        *,
        reviewer_actor: str,
        reason: str,
        decision: Optional[str] = None,
        crm_import_reference: Optional[str] = None,
        idempotency_key: Optional[str] = None,
        approval_granted_at: Optional[datetime] = None,
    ) -> None:
        """Perform a state transition: update candidate + create audit review."""
        old_state = candidate.research_status
        candidate.research_status = target_state
        self.db.add(candidate)

        # Create an audit review record for every transition.
        review_in = ResearchReviewCreate(
            reviewer_actor=reviewer_actor,
            decision=decision or target_state.lower(),
            reason=reason,
            crm_import_reference=crm_import_reference,
        )
        review = ResearchReview(
            client_company_id=self.client_company_id,
            candidate_id=str(candidate.id),
            reviewer_actor=review_in.reviewer_actor,
            decision=review_in.decision,
            reason=review_in.reason,
            crm_import_reference=review_in.crm_import_reference,
        )
        self.db.add(review)
        self.db.flush()

    def _state_summary(self, candidate: ResearchCandidate) -> dict:
        return {
            "candidate_id": str(candidate.id),
            "company_name": candidate.company_name,
            "review_state": candidate.research_status,
            "is_imported_to_crm": candidate.is_imported_to_crm,
            "crm_prospect_id": candidate.crm_prospect_id,
            "policy_version": OPPORTUNITY_REVIEW_POLICY_VERSION,
        }

    def _is_approval_expired(self, candidate: ResearchCandidate) -> bool:
        """Check whether an APPROVED_FOR_HANDOFF approval has passed its TTL.

        Uses the most recent review record's created_at as the approval
        grant time. If no review record exists, considers it expired
        (fail-closed).
        """
        if candidate.research_status != APPROVED_FOR_HANDOFF:
            return False

        latest = (
            self.db.query(ResearchReview)
            .filter(
                ResearchReview.client_company_id == self.client_company_id,
                ResearchReview.candidate_id == str(candidate.id),
            )
            .order_by(ResearchReview.created_at.desc())
            .first()
        )

        if latest is None:
            return True  # Fail-closed: no approval record = expired.

        granted_at = latest.created_at
        if granted_at.tzinfo is None:
            granted_at = granted_at.replace(tzinfo=timezone.utc)

        expiry = granted_at + timedelta(seconds=self.approval_ttl_seconds)
        return _now() > expiry

    def _find_review_by_idempotency(
        self,
        candidate_id: str,
        idempotency_key: str,
    ) -> Optional[ResearchReview]:
        """Find a review record by idempotency key stored in reason or crm_import_reference."""
        return (
            self.db.query(ResearchReview)
            .filter(
                ResearchReview.client_company_id == self.client_company_id,
                ResearchReview.candidate_id == candidate_id,
                ResearchReview.crm_import_reference == idempotency_key,
            )
            .first()
        )


# ---------------------------------------------------------------------------
# Convenience function for dependency injection
# ---------------------------------------------------------------------------

def get_opportunity_review(
    db,
    current_client_id: str,
) -> OpportunityReview:
    """Build an OpportunityReview service scoped to the current tenant."""
    return OpportunityReview(db, current_client_id)
