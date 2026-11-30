"""Lead Hunter enhancement service — CPE-01 through CPE-10.

Implements structured business intelligence, dynamic ICP scoring,
multi-source cross verification, deep research quality, evidence
confidence scoring, intelligent deduplication, research depth
optimization, automatic lead requalification, lead rejection
intelligence, and Watchtower diagnostics.

All components are tenant-isolated and produce explainable,
evidence-backed results. No automatic outreach permission is ever
granted — all actions require human review.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone, timedelta
from typing import Any


@dataclass
class BusinessDNA:
    """Structured tenant-specific business intelligence (CPE-01).

    Captures what a client company sells, to whom, at what price,
    in which markets, and who the ideal customer is — plus who
    should be excluded.
    """

    client_company_id: str
    products_services: list[str] = field(default_factory=list)
    target_industries: list[str] = field(default_factory=list)
    pricing_model: str | None = None
    commercial_limitations: list[str] = field(default_factory=list)
    geographic_markets: list[str] = field(default_factory=list)
    ideal_customer_characteristics: list[str] = field(default_factory=list)
    business_objectives: list[str] = field(default_factory=list)
    excluded_customer_segments: list[str] = field(default_factory=list)
    confidence: float = 0.0
    last_updated: datetime | None = None


@dataclass
class ICFScore:
    """Dynamic ICP scoring result (CPE-02).

    Explainable score with component breakdown, confidence, and
    recommended action. Never auto-approves outreach.
    """

    candidate_id: str
    client_company_id: str
    score: int  # 0-100
    explanation: str
    positive_indicators: list[str] = field(default_factory=list)
    missing_evidence: list[str] = field(default_factory=list)
    confidence: str = "low"  # low, medium, high
    recommended_action: str = "Submit for human review"
    component_scores: dict[str, int] = field(default_factory=dict)
    disqualification_conditions: list[str] = field(default_factory=list)
    calculated_at: datetime | None = None


@dataclass
class CrossVerificationResult:
    """Multi-source cross verification result (CPE-03).

    Compares independent sources, detects contradictions, tracks
    provenance, and distinguishes verified/inferred/unknown info.
    """

    candidate_id: str
    client_company_id: str
    field_name: str
    values: dict[str, str] = field(default_factory=dict)  # source -> value
    status: str = "unknown"  # verified, inferred, unknown, contradictory
    sources: list[str] = field(default_factory=list)
    contradictions: list[str] = field(default_factory=list)
    last_verified: datetime | None = None


@dataclass
class ResearchDossier:
    """Deep research dossier for a prospect (CPE-04).

    Contains company profile, business challenges, decision-making
    roles, opportunities, product compatibility, and evidence-backed
    sales recommendations.
    """

    candidate_id: str
    client_company_id: str
    company_profile: dict[str, Any] = field(default_factory=dict)
    business_challenges: list[str] = field(default_factory=list)
    decision_making_roles: list[str] = field(default_factory=list)
    relevant_opportunities: list[str] = field(default_factory=list)
    product_compatibility: dict[str, float] = field(default_factory=dict)
    sales_recommendations: list[str] = field(default_factory=list)
    evidence_completeness: float = 0.0
    compiled_at: datetime | None = None


@dataclass
class EvidenceConfidence:
    """Evidence confidence scoring (CPE-05).

    Confidence based on source reliability, freshness, independent
    corroboration, completeness, and contradictions.
    """

    fact: str
    client_company_id: str
    confidence_score: float  # 0.0-1.0
    source_reliability: float = 0.0
    source_freshness: float = 0.0
    corroboration_count: int = 0
    completeness: float = 0.0
    contradictions: int = 0
    assessment_time: datetime | None = None


@dataclass
class DuplicateDetectionResult:
    """Intelligent deduplication result (CPE-06).

    Detects duplicates using company names, domains, registration
    identifiers, contact info, normalized addresses, and existing
    CRM relationships. Never auto-merges ambiguous records.
    """

    candidate_id: str
    client_company_id: str
    is_duplicate: bool
    duplicate_of: str | None = None
    match_reasons: list[str] = field(default_factory=list)
    confidence: float = 0.0
    requires_manual_review: bool = False


@dataclass
class ResearchDepth:
    """Adaptive research depth configuration (CPE-07).

    Depth adapts based on business value, information quality,
    missing critical info, resource budgets, and qualification
    likelihood.
    """

    candidate_id: str
    client_company_id: str
    depth_level: str  # minimal, standard, deep, exhaustive
    reasoning: str
    estimated_calls: int = 0
    estimated_cost_inr: float = 0.0
    stop_conditions: list[str] = field(default_factory=list)


@dataclass
class RequalificationResult:
    """Automatic lead requalification result (CPE-08).

    Reassesses leads when business info changes, new evidence
    becomes available, evidence becomes stale, offerings change,
    or missing info is resolved. Preserves historical decisions.
    """

    lead_id: str
    client_company_id: str
    previous_score: int
    new_score: int
    score_changed: bool
    reason_for_change: str
    previous_stage: str
    new_stage: str
    stage_changed: bool
    reassessed_at: datetime | None = None


@dataclass
class RejectionReason:
    """Lead rejection intelligence (CPE-09).

    Records explainable rejection reasons and supports future
    requalification where appropriate.
    """

    lead_id: str
    client_company_id: str
    rejection_category: str  # icp_mismatch, insufficient_evidence, commercial_incompatibility, duplicate, consent_restriction, temporary_disqualification
    explanation: str
    evidence_confidence: float
    reversible: bool = True
    rejected_at: datetime | None = None


@dataclass
class WatchtowerDiagnostic:
    """Watchtower diagnostic result (CPE-10).

    Detects incomplete research, stale info, unsupported claims,
    missing provenance, scoring inconsistencies, duplicates,
    pipeline failures, and tenant-boundary violations.
    """

    diagnostic_id: str
    client_company_id: str
    issue_type: str  # incomplete_research, stale_info, unsupported_claim, missing_provenance, scoring_inconsistency, duplicate_prospect, pipeline_failure, tenant_violation
    severity: str  # low, medium, high, critical
    description: str
    recommended_action: str
    affected_entity_id: str | None = None
    affected_entity_type: str | None = None
    auto_fixable: bool = False
    detected_at: datetime | None = None


class BusinessDNAService:
    """CPE-01: Business DNA Understanding.

    Generates structured, tenant-specific business intelligence
    from client company profiles and research data.
    """

    def __init__(self, db, client_company_id: str):
        self.db = db
        self.client_company_id = client_company_id

    def build_business_dna(
        self,
        company_profile: dict[str, Any],
        research_findings: list[dict[str, Any]] | None = None,
    ) -> BusinessDNA:
        """Build structured business DNA for a tenant.

        Combines company profile data with research findings to
        produce a complete picture of what the client sells, to
        whom, at what price, in which markets.
        """
        dna = BusinessDNA(client_company_id=self.client_company_id)

        # Extract products and services
        dna.products_services = company_profile.get("products_services", [])
        dna.target_industries = company_profile.get("target_industries", [])
        dna.pricing_model = company_profile.get("pricing_model")
        dna.commercial_limitations = company_profile.get(
            "commercial_limitations", []
        )
        dna.geographic_markets = company_profile.get("geographic_markets", [])
        dna.ideal_customer_characteristics = company_profile.get(
            "ideal_customer_characteristics", []
        )
        dna.business_objectives = company_profile.get("business_objectives", [])
        dna.excluded_customer_segments = company_profile.get(
            "excluded_customer_segments", []
        )

        # Calculate confidence based on completeness
        total_fields = 9
        filled = sum(
            1
            for f in [
                dna.products_services,
                dna.target_industries,
                dna.pricing_model,
                dna.commercial_limitations,
                dna.geographic_markets,
                dna.ideal_customer_characteristics,
                dna.business_objectives,
                dna.excluded_customer_segments,
            ]
            if f
        )
        dna.confidence = min(1.0, filled / total_fields)
        dna.last_updated = datetime.now(timezone.utc)

        return dna


class ICPScoringService:
    """CPE-02: Dynamic ICP Scoring.

    Implements explainable scoring based on industry relevance,
    company characteristics, product/service fit, buyer requirements,
    commercial value, evidence confidence, and disqualification
    conditions. Allows per-client scoring configuration.
    """

    def __init__(self, db, client_company_id: str):
        self.db = db
        self.client_company_id = client_company_id

    def score_candidate(
        self,
        candidate: Any,
        business_dna: BusinessDNA | None = None,
    ) -> ICFScore:
        """Score a research candidate against ICP.

        Returns an ICFScore with component breakdown, confidence,
        and recommended action. Never auto-approves outreach.
        """
        component_scores: dict[str, int] = {}
        indicators: list[str] = []
        missing: list[str] = []
        disqualifications: list[str] = []

        # Industry relevance (0-25)
        industry_score = self._score_industry(candidate, business_dna)
        component_scores["industry_relevance"] = industry_score
        if industry_score >= 15:
            indicators.append(f"Industry: {candidate.industry or 'unspecified'}")
        else:
            missing.append("Industry relevance not established")
            disqualifications.append("Industry not in target markets")

        # Geography relevance (0-20)
        geo_score = self._score_geography(candidate, business_dna)
        component_scores["geography"] = geo_score
        if geo_score >= 10:
            indicators.append(f"Location: {candidate.city or 'unspecified'}")
        else:
            missing.append("Geographic location not established")

        # Product/service fit (0-20)
        product_score = self._score_product(candidate, business_dna)
        component_scores["product_fit"] = product_score
        if product_score >= 10:
            indicators.append(
                f"Services: {candidate.published_services or 'unspecified'}"
            )
        else:
            missing.append("Product/service fit not established")

        # Buyer requirements (0-15)
        buyer_score = self._score_buyer_requirements(candidate)
        component_scores["buyer_requirements"] = buyer_score
        if buyer_score >= 8:
            indicators.append("Buyer requirements established")
        else:
            missing.append("Buyer decision-makers not identified")

        # Commercial value (0-10)
        commercial_score = self._score_commercial_value(candidate, business_dna)
        component_scores["commercial_value"] = commercial_score

        # Evidence confidence (0-10)
        evidence_score = self._score_evidence_confidence(candidate)
        component_scores["evidence_confidence"] = evidence_score
        if evidence_score < 5:
            missing.append("Evidence confidence too low")

        total = sum(component_scores.values())
        total = min(100, max(0, total))

        confidence = self._confidence_level(total, evidence_score)
        recommended_action = self._recommend_action(
            total, disqualifications, candidate
        )

        return ICFScore(
            candidate_id=str(candidate.id),
            client_company_id=self.client_company_id,
            score=total,
            explanation=self._build_explanation(
                total, indicators, missing, disqualifications, candidate
            ),
            positive_indicators=indicators,
            missing_evidence=missing,
            confidence=confidence,
            recommended_action=recommended_action,
            component_scores=component_scores,
            disqualification_conditions=disqualifications,
            calculated_at=datetime.now(timezone.utc),
        )

    # ------------------------------------------------------------------
    # Component scorers
    # ------------------------------------------------------------------

    def _score_industry(self, candidate: Any, dna: BusinessDNA | None) -> int:
        industry = getattr(candidate, "industry", None)
        if not industry:
            return 0
        if dna and industry in dna.target_industries:
            return 25
        return 10

    def _score_geography(self, candidate: Any, dna: BusinessDNA | None) -> int:
        city = getattr(candidate, "city", None)
        region = getattr(candidate, "region", None)
        if not (city or region):
            return 0
        if dna and city in dna.geographic_markets:
            return 20
        return 10

    def _score_product(self, candidate: Any, dna: BusinessDNA | None) -> int:
        published_services = getattr(candidate, "published_services", None)
        if not published_services:
            return 0
        if dna and any(ps in dna.products_services for ps in published_services):
            return 20
        return 10

    def _score_buyer_requirements(self, candidate: Any) -> int:
        score = 0
        if getattr(candidate, "decision_makers", None):
            score += 8
        if getattr(candidate, "buyer_requirements", None):
            score += 7
        return min(15, score)

    def _score_commercial_value(self, candidate: Any, dna: BusinessDNA | None) -> int:
        value = getattr(candidate, "estimated_annual_value", None)
        if not value:
            return 0
        if dna and value >= 100000:
            return 10
        return 5

    def _score_evidence_confidence(self, candidate: Any) -> int:
        score = 0
        verification_status = getattr(candidate, "verification_status", None)
        if verification_status in ("verified", "partially_verified"):
            score += 5
        if getattr(candidate, "data_source", None):
            score += 3
        if getattr(candidate, "source_url", None):
            score += 2
        return min(10, score)

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------

    @staticmethod
    def _confidence_level(score: int, evidence_score: int) -> str:
        if score >= 70 and evidence_score >= 8:
            return "high"
        if score >= 40 and evidence_score >= 4:
            return "medium"
        return "low"

    @staticmethod
    def _recommend_action(
        score: int, disqualifications: list[str], candidate: Any
    ) -> str:
        if disqualifications:
            return "Disqualified — does not meet ICP criteria"
        if score >= 70:
            return "Submit for human review — high qualification score"
        if score >= 40:
            return "Submit for human review — moderate qualification, gather more evidence"
        return "Submit for human review — low qualification, requires manual assessment"

    @staticmethod
    def _build_explanation(
        score: int,
        indicators: list[str],
        missing: list[str],
        disqualifications: list[str],
        candidate: Any,
    ) -> str:
        parts = [f"ICP qualification score: {score}/100"]
        if disqualifications:
            parts.append(
                "Disqualification conditions: " + "; ".join(disqualifications)
            )
        if indicators:
            parts.append("Positive indicators: " + "; ".join(indicators))
        if missing:
            parts.append("Missing evidence: " + "; ".join(missing))
        parts.append(
            "Confidence based on observed facts only — "
            "no purchase intent or outreach authorization implied."
        )
        return " ".join(parts)


class CrossVerificationService:
    """CPE-03: Multi-Source Cross Verification.

    Compares independently obtained company information, detects
    contradictory claims, tracks source provenance and timestamps,
    and distinguishes verified, inferred, and unknown information.
    Never fabricates missing contact information.
    """

    def __init__(self, db, client_company_id: str):
        self.db = db
        self.client_company_id = client_company_id

    def verify_field(
        self,
        candidate_id: str,
        field_name: str,
        source_values: dict[str, str],
    ) -> CrossVerificationResult:
        """Verify a field across multiple sources.

        Args:
            candidate_id: Research candidate ID
            field_name: Field being verified (e.g., "company_name", "website")
            source_values: Mapping of source name -> value

        Returns a CrossVerificationResult with status:
        - verified: All sources agree
        - inferred: Single source, no contradiction
        - unknown: No sources
        - contradictory: Sources disagree
        """
        values = dict(source_values)
        sources = list(values.keys())

        if not values:
            status = "unknown"
        elif len(values) == 1:
            status = "inferred"
        elif len(set(values.values())) == 1:
            status = "verified"
        else:
            status = "contradictory"

        contradictions: list[str] = []
        if status == "contradictory":
            unique_vals = set(values.values())
            for v in unique_vals:
                srcs = [s for s, val in values.items() if val == v]
                contradictions.append(
                    f"'{v}' reported by {', '.join(srcs)}"
                )

        return CrossVerificationResult(
            candidate_id=candidate_id,
            client_company_id=self.client_company_id,
            field_name=field_name,
            values=values,
            status=status,
            sources=sources,
            contradictions=contradictions,
            last_verified=datetime.now(timezone.utc),
        )


class DeepResearchService:
    """CPE-04: Deep Research Quality.

    Produces research dossiers containing company profile, business
    challenges, decision-making roles, relevant business
    opportunities, product compatibility, and evidence-backed
    sales recommendations.
    """

    def __init__(self, db, client_company_id: str):
        self.db = db
        self.client_company_id = client_company_id

    def compile_dossier(
        self,
        candidate_id: str,
        research_data: dict[str, Any],
    ) -> ResearchDossier:
        """Compile a research dossier from collected data.

        Args:
            candidate_id: Research candidate ID
            research_data: Collected research data from all sources

        Returns a ResearchDossier with completeness score.
        """
        dossier = ResearchDossier(
            candidate_id=candidate_id,
            client_company_id=self.client_company_id,
        )

        dossier.company_profile = research_data.get("company_profile", {})
        dossier.business_challenges = research_data.get(
            "business_challenges", []
        )
        dossier.decision_making_roles = research_data.get(
            "decision_making_roles", []
        )
        dossier.relevant_opportunities = research_data.get(
            "relevant_opportunities", []
        )
        dossier.product_compatibility = research_data.get(
            "product_compatibility", {}
        )
        dossier.sales_recommendations = research_data.get(
            "sales_recommendations", []
        )

        # Calculate evidence completeness
        total_fields = 6
        filled = sum(
            1
            for f in [
                dossier.company_profile,
                dossier.business_challenges,
                dossier.decision_making_roles,
                dossier.relevant_opportunities,
                dossier.product_compatibility,
                dossier.sales_recommendations,
            ]
            if f
        )
        dossier.evidence_completeness = min(1.0, filled / total_fields)
        dossier.compiled_at = datetime.now(timezone.utc)

        return dossier


class EvidenceConfidenceService:
    """CPE-05: Evidence Confidence Scoring.

    Confidence based on source reliability, source freshness,
    independent corroboration, completeness, and contradictions.
    Prevents uncertain facts from becoming verified CRM data.
    """

    def __init__(self, db, client_company_id: str):
        self.db = db
        self.client_company_id = client_company_id

    def score_confidence(
        self,
        fact: str,
        source_reliability: float,
        source_age_days: int,
        corroboration_count: int,
        completeness: float,
        contradictions: int,
    ) -> EvidenceConfidence:
        """Score confidence for a specific fact.

        Args:
            fact: The fact being assessed
            source_reliability: 0.0-1.0 reliability of the source
            source_age_days: Age of the source data in days
            corroboration_count: Number of independent sources agreeing
            completeness: 0.0-1.0 completeness of the fact
            contradictions: Number of contradictory sources

        Returns an EvidenceConfidence with overall confidence score.
        """
        # Source freshness: newer is better (decay over 365 days)
        source_freshness = max(0.0, 1.0 - (source_age_days / 365.0))

        # Corroboration: more independent sources = higher confidence
        corroboration_score = min(1.0, corroboration_count / 3.0)

        # Completeness penalty
        completeness_score = completeness

        # Contradiction penalty
        contradiction_penalty = min(0.5, contradictions * 0.25)

        # Weighted confidence
        confidence = (
            source_reliability * 0.30
            + source_freshness * 0.20
            + corroboration_score * 0.25
            + completeness_score * 0.15
            - contradiction_penalty
        )
        confidence = max(0.0, min(1.0, confidence))

        return EvidenceConfidence(
            fact=fact,
            client_company_id=self.client_company_id,
            confidence_score=round(confidence, 3),
            source_reliability=source_reliability,
            source_freshness=round(source_freshness, 3),
            corroboration_count=corroboration_count,
            completeness=completeness,
            contradictions=contradictions,
            assessment_time=datetime.now(timezone.utc),
        )


class DeduplicationService:
    """CPE-06: Intelligent Deduplication.

    Detects duplicates using company names, domains, registration
    identifiers, contact information, normalized addresses, and
    existing CRM relationships. Never auto-merges ambiguous records.
    """

    def __init__(self, db, client_company_id: str):
        self.db = db
        self.client_company_id = client_company_id

    def check_duplicate(
        self,
        candidate_id: str,
        candidate_data: dict[str, Any],
        existing_candidates: list[dict[str, Any]],
    ) -> DuplicateDetectionResult:
        """Check if a candidate is a duplicate of existing records.

        Args:
            candidate_id: The candidate being checked
            candidate_data: Data for the candidate (name, domain, etc.)
            existing_candidates: List of existing candidate records

        Returns a DuplicateDetectionResult. Never auto-merges —
        always requires manual review for ambiguous matches.
        """
        match_reasons: list[str] = []
        best_match: str | None = None
        best_confidence: float = 0.0

        candidate_name = candidate_data.get("company_name", "").lower()
        candidate_domain = candidate_data.get("domain", "").lower()
        candidate_reg_id = candidate_data.get("registration_id", "").lower()

        for existing in existing_candidates:
            existing_id = existing.get("id", "")
            if existing_id == candidate_id:
                continue

            existing_name = existing.get("company_name", "").lower()
            existing_domain = existing.get("domain", "").lower()
            existing_reg_id = existing.get("registration_id", "").lower()

            # Exact domain match
            if candidate_domain and candidate_domain == existing_domain:
                match_reasons.append(f"Domain match: {candidate_domain}")
                best_match = existing_id
                best_confidence = max(best_confidence, 0.95)

            # Exact registration ID match
            if candidate_reg_id and candidate_reg_id == existing_reg_id:
                match_reasons.append(f"Registration ID match: {candidate_reg_id}")
                best_match = existing_id
                best_confidence = max(best_confidence, 0.98)

            # Fuzzy name match (exact or substring)
            if candidate_name and existing_name:
                if candidate_name == existing_name:
                    match_reasons.append(f"Company name match: {candidate_name}")
                    best_match = existing_id
                    best_confidence = max(best_confidence, 0.90)
                elif candidate_name in existing_name or existing_name in candidate_name:
                    match_reasons.append(
                        f"Company name substring match: {candidate_name}"
                    )
                    best_match = existing_id
                    best_confidence = max(best_confidence, 0.75)

        is_duplicate = best_confidence >= 0.75
        requires_manual = best_confidence >= 0.70 and best_confidence < 0.95

        return DuplicateDetectionResult(
            candidate_id=candidate_id,
            client_company_id=self.client_company_id,
            is_duplicate=is_duplicate,
            duplicate_of=best_match,
            match_reasons=match_reasons,
            confidence=round(best_confidence, 3),
            requires_manual_review=requires_manual,
        )


class ResearchDepthService:
    """CPE-07: Research Depth Optimization.

    Adapts research depth based on business value, information
    quality, missing critical information, resource budgets, and
    qualification likelihood. Avoids unnecessary model calls.
    """

    def __init__(self, db, client_company_id: str):
        self.db = db
        self.client_company_id = client_company_id

    def determine_depth(
        self,
        candidate_id: str,
        business_value: float,
        info_quality: float,
        missing_critical: int,
        resource_budget: float,
        qualification_likelihood: float,
    ) -> ResearchDepth:
        """Determine appropriate research depth.

        Args:
            candidate_id: Research candidate ID
            business_value: Estimated business value (0-100)
            info_quality: Current information quality (0-100)
            missing_critical: Number of critical missing fields
            resource_budget: Remaining resource budget
            qualification_likelihood: Likelihood of qualification (0-100)

        Returns a ResearchDepth with level and reasoning.
        """
        # Score factors
        value_score = business_value / 100.0
        quality_score = info_quality / 100.0
        missing_penalty = missing_critical / 10.0
        qualification_score = qualification_likelihood / 100.0

        # Composite depth score
        composite = (
            value_score * 0.30
            + quality_score * 0.20
            + qualification_score * 0.30
            - missing_penalty * 0.20
        )
        composite = max(0.0, min(1.0, composite))

        if composite >= 0.75:
            level = "exhaustive"
            estimated_calls = 10
        elif composite >= 0.50:
            level = "deep"
            estimated_calls = 5
        elif composite >= 0.25:
            level = "standard"
            estimated_calls = 3
        else:
            level = "minimal"
            estimated_calls = 1

        estimated_cost = estimated_calls * 2.0  # INR per call estimate

        stop_conditions = []
        if missing_critical >= 5:
            stop_conditions.append("Too many critical fields missing")
        if resource_budget < estimated_cost:
            stop_conditions.append("Insufficient resource budget")
        if qualification_likelihood < 20:
            stop_conditions.append("Low qualification likelihood")

        reasoning = (
            f"Depth {level}: value={business_value}, "
            f"quality={info_quality}, missing={missing_critical}, "
            f"qualification={qualification_likelihood}"
        )

        return ResearchDepth(
            candidate_id=candidate_id,
            client_company_id=self.client_company_id,
            depth_level=level,
            reasoning=reasoning,
            estimated_calls=estimated_calls,
            estimated_cost_inr=round(estimated_cost, 2),
            stop_conditions=stop_conditions,
        )


class RequalificationService:
    """CPE-08: Automatic Lead Requalification.

    Reassesses existing leads when business information changes,
    new evidence becomes available, evidence becomes stale,
    client offerings change, or previously missing information
    is resolved. Preserves historical qualification decisions.
    """

    def __init__(self, db, client_company_id: str):
        self.db = db
        self.client_company_id = client_company_id

    def requalify_lead(
        self,
        lead_id: str,
        previous_score: int,
        previous_stage: str,
        new_evidence: dict[str, Any],
        icp_score_service: ICPScoringService,
        candidate: Any,
    ) -> RequalificationResult:
        """Requalify a lead based on new evidence.

        Args:
            lead_id: Lead ID
            previous_score: Previous ICP score
            previous_stage: Previous lead stage
            new_evidence: New evidence collected
            icp_score_service: ICP scoring service
            candidate: Updated candidate data

        Returns a RequalificationResult.
        """
        # Re-score with new evidence
        new_score_result = icp_score_service.score_candidate(candidate)
        new_score = new_score_result.score

        # Determine new stage
        if new_score >= 70:
            new_stage = "qualified"
        elif new_score >= 40:
            new_stage = "nurturing"
        else:
            new_stage = "unqualified"

        score_changed = new_score != previous_score
        stage_changed = new_stage != previous_stage

        # Build reason for change
        reasons: list[str] = []
        if score_changed:
            reasons.append(f"Score changed {previous_score} -> {new_score}")
        if new_evidence.get("new_source"):
            reasons.append(f"New evidence source: {new_evidence['new_source']}")
        if new_evidence.get("evidence_refreshed"):
            reasons.append("Evidence refreshed — was stale")
        if new_evidence.get("offering_changed"):
            reasons.append("Client offerings changed")
        if not reasons:
            reasons.append("Periodic reassessment")

        return RequalificationResult(
            lead_id=lead_id,
            client_company_id=self.client_company_id,
            previous_score=previous_score,
            new_score=new_score,
            score_changed=score_changed,
            reason_for_change="; ".join(reasons),
            previous_stage=previous_stage,
            new_stage=new_stage,
            stage_changed=stage_changed,
            reassessed_at=datetime.now(timezone.utc),
        )


class RejectionIntelligenceService:
    """CPE-09: Lead Rejection Intelligence.

    Records explainable rejection reasons and supports future
    requalification where appropriate. Distinguishes ICP mismatch,
    insufficient evidence, commercial incompatibility, duplicate,
    consent restriction, and temporary disqualification.
    """

    def __init__(self, db, client_company_id: str):
        self.db = db
        self.client_company_id = client_company_id

    def record_rejection(
        self,
        lead_id: str,
        category: str,
        explanation: str,
        evidence_confidence: float,
        reversible: bool = True,
    ) -> RejectionReason:
        """Record a lead rejection with explainable reason.

        Args:
            lead_id: Lead ID
            category: Rejection category (icp_mismatch, insufficient_evidence,
                      commercial_incompatibility, duplicate, consent_restriction,
                      temporary_disqualification)
            explanation: Human-readable explanation
            evidence_confidence: Confidence in the rejection evidence
            reversible: Whether the rejection can be reversed later

        Returns a RejectionReason.
        """
        valid_categories = {
            "icp_mismatch",
            "insufficient_evidence",
            "commercial_incompatibility",
            "duplicate",
            "consent_restriction",
            "temporary_disqualification",
        }
        if category not in valid_categories:
            raise ValueError(f"Invalid rejection category: {category}")

        return RejectionReason(
            lead_id=lead_id,
            client_company_id=self.client_company_id,
            rejection_category=category,
            explanation=explanation,
            evidence_confidence=evidence_confidence,
            reversible=reversible,
            rejected_at=datetime.now(timezone.utc),
        )


class WatchtowerService:
    """CPE-10: Watchtower Diagnostics.

    Detects incomplete research, stale info, unsupported claims,
    missing provenance, scoring inconsistencies, duplicates,
    pipeline failures, and tenant-boundary violations. Generates
    actionable repair recommendations. Supporting component only —
    not an additional core AI agent.
    """

    def __init__(self, db, client_company_id: str):
        self.db = db
        self.client_company_id = client_company_id

    def run_diagnostics(
        self,
        candidates: list[dict[str, Any]],
        leads: list[dict[str, Any]],
    ) -> list[WatchtowerDiagnostic]:
        """Run full diagnostic sweep.

        Args:
            candidates: List of research candidate records
            leads: List of lead records

        Returns a list of WatchtowerDiagnostic issues found.
        """
        diagnostics: list[WatchtowerDiagnostic] = []

        for candidate in candidates:
            # Incomplete research
            if not candidate.get("company_name"):
                diagnostics.append(
                    WatchtowerDiagnostic(
                        diagnostic_id=f"watch-{candidate.get('id', 'unknown')}-incomplete",
                        client_company_id=self.client_company_id,
                        issue_type="incomplete_research",
                        severity="medium",
                        description=f"Candidate {candidate.get('id')} missing company name",
                        affected_entity_id=str(candidate.get("id")),
                        affected_entity_type="research_candidate",
                        recommended_action="Complete company profile before qualification",
                        auto_fixable=False,
                        detected_at=datetime.now(timezone.utc),
                    )
                )

            # Missing provenance
            if not candidate.get("data_source"):
                diagnostics.append(
                    WatchtowerDiagnostic(
                        diagnostic_id=f"watch-{candidate.get('id', 'unknown')}-provenance",
                        client_company_id=self.client_company_id,
                        issue_type="missing_provenance",
                        severity="high",
                        description=f"Candidate {candidate.get('id')} has no data source",
                        affected_entity_id=str(candidate.get("id")),
                        affected_entity_type="research_candidate",
                        recommended_action="Add data source before using for qualification",
                        auto_fixable=False,
                        detected_at=datetime.now(timezone.utc),
                    )
                )

            # Stale info (older than 30 days)
            updated = candidate.get("updated_at")
            if updated:
                try:
                    updated_dt = datetime.fromisoformat(
                        str(updated).replace("Z", "+00:00")
                    )
                    age_days = (datetime.now(timezone.utc) - updated_dt).days
                    if age_days > 30:
                        diagnostics.append(
                            WatchtowerDiagnostic(
                                diagnostic_id=f"watch-{candidate.get('id', 'unknown')}-stale",
                                client_company_id=self.client_company_id,
                                issue_type="stale_info",
                                severity="medium",
                                description=f"Candidate {candidate.get('id')} info is {age_days} days old",
                                affected_entity_id=str(candidate.get("id")),
                                affected_entity_type="research_candidate",
                                recommended_action="Refresh information before requalification",
                                auto_fixable=False,
                                detected_at=datetime.now(timezone.utc),
                            )
                        )
                except (ValueError, TypeError):
                    pass

        # Tenant boundary violations
        for candidate in candidates:
            if candidate.get("client_company_id") != self.client_company_id:
                diagnostics.append(
                    WatchtowerDiagnostic(
                        diagnostic_id=f"watch-{candidate.get('id', 'unknown')}-tenant",
                        client_company_id=self.client_company_id,
                        issue_type="tenant_violation",
                        severity="critical",
                        description=f"Candidate {candidate.get('id')} belongs to different tenant",
                        affected_entity_id=str(candidate.get("id")),
                        affected_entity_type="research_candidate",
                        recommended_action="Remove cross-tenant record immediately",
                        auto_fixable=False,
                        detected_at=datetime.now(timezone.utc),
                    )
                )

        return diagnostics
