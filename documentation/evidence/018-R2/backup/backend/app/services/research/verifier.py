"""Identity verification for research candidates.

Distinguishes between source credibility and company identity
verification. A company mentioned on a website is not automatically
VERIFIED — explicit identity evidence is required.
"""

from typing import Any, Optional


class IdentityVerifier:
    """Verifies research candidate identity using extracted evidence.

    Verification levels:
    - insufficient_evidence: no reliable identity evidence
    - partially_verified: some evidence but not conclusive
    - verified: multiple independent evidence sources confirm identity
    - rejected: evidence contradicts the claimed identity
    """

    def verify(
        self,
        candidate: Any,
        evidence: list[Any],
    ) -> dict[str, str]:
        """Verify a candidate's identity from evidence records.

        Returns a dict with 'status' (verification_status) and
        'confidence' (qualification_confidence).
        """
        if not evidence:
            return {
                "status": "insufficient_evidence",
                "confidence": "low",
            }

        # Count evidence records with verification outcomes
        verified_count = sum(
            1
            for e in evidence
            if getattr(e, "verification_outcome", "") == "verified"
        )
        total = len(evidence)

        # Determine status based on evidence quality
        if verified_count >= 2:
            status = "verified"
            confidence = "high"
        elif verified_count == 1:
            status = "partially_verified"
            confidence = "medium"
        elif total >= 1:
            status = "partially_verified"
            confidence = "low"
        else:
            status = "insufficient_evidence"
            confidence = "low"

        return {"status": status, "confidence": confidence}

    def evaluate_source_credibility(
        self,
        source_classification: Optional[str],
    ) -> str:
        """Evaluate source credibility separately from identity verification.

        Source credibility is NOT the same as company identity verification.
        A credible source mentioning a company does not verify the company.
        """
        credibility_map = {
            "official_registry": "high",
            "company_website": "medium",
            "business_directory": "medium",
            "news_publication": "medium",
            "social_media": "low",
            "unknown": "low",
        }
        return credibility_map.get(
            source_classification or "unknown", "low"
        )
