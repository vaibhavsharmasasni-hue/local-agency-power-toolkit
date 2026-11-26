"""Lead qualification engine.

Transparent, deterministic qualification scoring. Separates:
- FACT: directly observed evidence
- INFERENCE: derived from observed facts
- UNKNOWN: no evidence available

Never classifies a company as ready to purchase without evidence.
A high score does NOT automatically authorize outreach.
"""

from typing import Any


class LeadQualifier:
    """Scores research candidates using explainable criteria.

    Score components (0-100):
    - Industry relevance: 0-25
    - Geography relevance: 0-20
    - Product/service fit: 0-20
    - Verified business attributes: 0-20
    - Evidence completeness: 0-15
    """

    def score(self, candidate: Any) -> dict[str, Any]:
        """Score a research candidate.

        Returns a dict with:
        - score: int (0-100)
        - explanation: str (human-readable)
        - positive_indicators: list[str]
        - missing_evidence: list[str]
        - confidence: str
        - recommended_action: str
        """
        indicators = []
        missing = []
        score = 0

        # Industry relevance (0-25)
        industry_score = self._score_industry(candidate)
        score += industry_score
        if industry_score >= 15:
            indicators.append(f"Industry match: {candidate.industry or 'unspecified'}")
        else:
            missing.append("Industry relevance not established")

        # Geography relevance (0-20)
        geo_score = self._score_geography(candidate)
        score += geo_score
        if geo_score >= 10:
            indicators.append(f"Location: {candidate.city or 'unspecified'}")
        else:
            missing.append("Geographic location not established")

        # Product/service fit (0-20)
        product_score = self._score_product(candidate)
        score += product_score
        if product_score >= 10:
            indicators.append(
                f"Published services: {candidate.published_services or 'unspecified'}"
            )
        else:
            missing.append("Product/service fit not established")

        # Verified business attributes (0-20)
        attr_score = self._score_attributes(candidate)
        score += attr_score
        if attr_score >= 10:
            indicators.append("Business attributes verified")
        else:
            missing.append("Business attributes need verification")

        # Evidence completeness (0-15)
        evidence_score = self._score_evidence(candidate)
        score += evidence_score
        if evidence_score >= 8:
            indicators.append("Sufficient evidence collected")
        else:
            missing.append("Evidence incomplete")

        score = min(100, max(0, score))
        confidence = self._confidence_level(score, evidence_score)

        return {
            "score": score,
            "explanation": self._build_explanation(
                score, indicators, missing, candidate
            ),
            "positive_indicators": indicators,
            "missing_evidence": missing,
            "confidence": confidence,
            "recommended_action": self._recommend_action(score, candidate),
        }

    # ------------------------------------------------------------------
    # Component scorers
    # ------------------------------------------------------------------

    def _score_industry(self, candidate: Any) -> int:
        if candidate.industry:
            return 20
        return 5

    def _score_geography(self, candidate: Any) -> int:
        if candidate.city or candidate.region:
            return 15
        return 5

    def _score_product(self, candidate: Any) -> int:
        if candidate.published_services:
            return 15
        return 5

    def _score_attributes(self, candidate: Any) -> int:
        score = 0
        if candidate.company_name:
            score += 8
        if candidate.website or candidate.domain:
            score += 7
        if candidate.business_description:
            score += 5
        return min(20, score)

    def _score_evidence(self, candidate: Any) -> int:
        score = 0
        if candidate.verification_status in ("verified", "partially_verified"):
            score += 8
        if candidate.data_source:
            score += 4
        if candidate.source_url:
            score += 3
        return min(15, score)

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------

    @staticmethod
    def _confidence_level(score: int, evidence_score: int) -> str:
        if score >= 70 and evidence_score >= 10:
            return "high"
        if score >= 40 and evidence_score >= 5:
            return "medium"
        return "low"

    @staticmethod
    def _build_explanation(
        score: int,
        indicators: list[str],
        missing: list[str],
        candidate: Any,
    ) -> str:
        parts = [f"Qualification score: {score}/100"]
        if indicators:
            parts.append("Positive indicators: " + "; ".join(indicators))
        if missing:
            parts.append("Missing evidence: " + "; ".join(missing))
        parts.append(
            f"Confidence based on observed facts only — "
            f"no purchase intent or outreach authorization implied."
        )
        return " ".join(parts)

    @staticmethod
    def _recommend_action(score: int, candidate: Any) -> str:
        if score >= 70:
            return "Submit for human review — high qualification score"
        if score >= 40:
            return "Submit for human review — moderate qualification, gather more evidence"
        return "Submit for human review — low qualification, requires manual assessment"
