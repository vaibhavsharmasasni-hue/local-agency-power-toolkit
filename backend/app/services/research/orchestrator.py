"""Research orchestrator.

Drives the Lead Hunter research pipeline through explicit stages:

    source_discovery -> source_validation -> extraction ->
    verification -> duplicate_detection -> qualification ->
    review_ready -> (human review) -> crm_import

Each stage is a separate, testable function. The orchestrator never
performs outbound network calls itself — it delegates to source adapters.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Optional
from uuid import uuid4

from app.crud import (
    research_job,
    research_candidate,
    research_evidence,
    research_review,
)
from app.models.research_candidate import ResearchCandidate
from app.models.research_evidence import ResearchEvidence
from app.models.research_job import ResearchJob
from app.models.research_review import ResearchReview
from app.schemas.research_candidate import ResearchCandidateCreate
from app.schemas.research_evidence import ResearchEvidenceCreate
from app.schemas.research_job import ResearchJobCreate, ResearchJobUpdate
from app.schemas.research_review import ResearchReviewCreate
from app.services.research.source_adapter import (
    SourceAdapter,
    ExtractedCompany,
    SourceFetchResult,
    is_safe_public_url,
)
from app.services.research.duplicate_detector import DuplicateDetector
from app.services.research.extractor import CompanyExtractor
from app.services.research.qualifier import LeadQualifier
from app.services.research.verifier import IdentityVerifier

# ---------------------------------------------------------------------------
# Stage constants
# ---------------------------------------------------------------------------

STAGE_PENDING = "pending"
STAGE_DISCOVERY = "discovery"
STAGE_VALIDATION = "validation"
STAGE_EXTRACTION = "extraction"
STAGE_VERIFICATION = "verification"
STAGE_DEDUPLICATION = "deduplication"
STAGE_QUALIFICATION = "qualification"
STAGE_REVIEW_READY = "review_ready"
STAGE_COMPLETED = "completed"
STAGE_FAILED = "failed"

VALID_TRANSITIONS = {
    STAGE_PENDING: {STAGE_DISCOVERY, STAGE_FAILED},
    STAGE_DISCOVERY: {STAGE_VALIDATION, STAGE_FAILED},
    STAGE_VALIDATION: {STAGE_EXTRACTION, STAGE_FAILED},
    STAGE_EXTRACTION: {STAGE_VERIFICATION, STAGE_FAILED},
    STAGE_VERIFICATION: {STAGE_DEDUPLICATION, STAGE_FAILED},
    STAGE_DEDUPLICATION: {STAGE_QUALIFICATION, STAGE_FAILED},
    STAGE_QUALIFICATION: {STAGE_REVIEW_READY, STAGE_FAILED},
    STAGE_REVIEW_READY: {STAGE_COMPLETED, STAGE_FAILED},
}


class ResearchOrchestrator:
    """Orchestrates the Lead Hunter research pipeline.

    The orchestrator is stateless with respect to external services —
    all side effects go through the CRUD layer and injected adapters.
    """

    def __init__(
        self,
        db,
        client_company_id: str,
        adapters: Optional[list[SourceAdapter]] = None,
    ):
        self.db = db
        self.client_company_id = client_company_id
        self.adapters = adapters or []
        self.extractor = CompanyExtractor()
        self.verifier = IdentityVerifier()
        self.qualifier = LeadQualifier()
        self.deduplicator = DuplicateDetector(db, client_company_id)

    # ------------------------------------------------------------------
    # Job lifecycle
    # ------------------------------------------------------------------

    def create_job(
        self,
        *,
        target_industry: Optional[str] = None,
        target_geography: Optional[str] = None,
        target_product_service: Optional[str] = None,
        max_candidates: int = 25,
    ) -> ResearchJob:
        """Create a new research job in pending status."""
        from app.schemas.research_job import ResearchJobCreate

        job_in = ResearchJobCreate(
            target_industry=target_industry,
            target_geography=target_geography,
            target_product_service=target_product_service,
            max_candidates=max_candidates,
            research_status=STAGE_PENDING,
        )
        return research_job.create(
            self.db,
            obj_in=job_in,
            client_company_id=self.client_company_id,
        )

    def advance_job(
        self,
        job: ResearchJob,
        *,
        next_stage: str,
        error_details: Optional[str] = None,
    ) -> ResearchJob:
        """Transition a job to the next pipeline stage.

        Raises ValueError if the transition is invalid.
        """
        from app.schemas.research_job import ResearchJobUpdate

        current = job.research_status
        allowed = VALID_TRANSITIONS.get(current, set())
        if next_stage not in allowed:
            raise ValueError(
                f"Invalid stage transition {current} -> {next_stage}"
            )

        update = ResearchJobUpdate(
            research_status=next_stage,
            error_details=error_details,
        )
        return research_job.update(
            self.db,
            id=job.id,
            client_company_id=self.client_company_id,
            obj_in=update,
        )

    # ------------------------------------------------------------------
    # Pipeline stages
    # ------------------------------------------------------------------

    def run_discovery(
        self,
        job: ResearchJob,
        *,
        seed_urls: list[str],
    ) -> list[ResearchCandidate]:
        """Stage 1: source discovery — collect candidate URLs.

        Returns candidate URLs discovered from seed URLs. The actual
        fetching happens in the validation stage.
        """
        candidates = []
        for url in seed_urls:
            if not is_safe_public_url(url):
                continue
            domain = self._extract_domain(url)
            # Use a non-empty placeholder derived from the domain; the real
            # company name is filled in during extraction.
            placeholder = (domain or url).split(".")[0] or "unknown"
            candidate = self._create_candidate(
                job,
                company_name=placeholder,
                website=url,
                domain=domain,
                data_source="discovery",
                source_url=url,
            )
            candidates.append(candidate)
        return candidates

    def run_validation(
        self,
        job: ResearchJob,
        candidates: list[ResearchCandidate],
    ) -> list[ResearchCandidate]:
        """Stage 2: source access validation.

        Validates each candidate's source URL via source adapters.
        Removes candidates whose sources cannot be accessed.
        """
        valid = []
        for candidate in candidates:
            if not candidate.website:
                continue
            adapter = self._find_adapter(candidate.website)
            if adapter is None:
                continue
            if not adapter.validate_source(candidate.website):
                continue
            valid.append(candidate)
        return valid

    def run_extraction(
        self,
        job: ResearchJob,
        candidates: list[ResearchCandidate],
    ) -> list[ResearchCandidate]:
        """Stage 3: company data extraction.

        Fetches each valid source URL and extracts company facts.
        Creates evidence records for every extracted fact.
        """
        extracted = []
        for candidate in candidates:
            if not candidate.source_url:
                continue
            adapter = self._find_adapter(candidate.source_url)
            if adapter is None:
                continue
            result = adapter.fetch(candidate.source_url)
            if not result.success:
                continue

            company = self.extractor.extract(
                result.html_content or "", candidate.source_url
            )
            self._apply_extraction(candidate, company)
            self._create_evidence(candidate, result, company)
            extracted.append(candidate)
        return extracted

    def run_verification(
        self,
        job: ResearchJob,
        candidates: list[ResearchCandidate],
    ) -> list[ResearchCandidate]:
        """Stage 4: identity verification.

        Verifies each candidate's identity using extracted evidence.
        Returns candidates with updated verification_status.
        """
        verified = []
        for candidate in candidates:
            evidence = self._get_evidence(candidate)
            result = self.verifier.verify(candidate, evidence)
            candidate.verification_status = result["status"]
            candidate.qualification_confidence = result["confidence"]
            verified.append(candidate)
        self.db.commit()
        return verified

    def run_deduplication(
        self,
        job: ResearchJob,
        candidates: list[ResearchCandidate],
    ) -> list[ResearchCandidate]:
        """Stage 5: duplicate detection.

        Flags candidates that duplicate existing CRM prospects or
        other candidates in the same job.
        """
        deduped = self.deduplicator.deduplicate(candidates)
        for c in deduped:
            self.db.add(c)
        self.db.commit()
        return deduped

    def run_qualification(
        self,
        job: ResearchJob,
        candidates: list[ResearchCandidate],
    ) -> list[ResearchCandidate]:
        """Stage 6: lead qualification.

        Scores each candidate and produces an explanation.
        """
        qualified = []
        for candidate in candidates:
            result = self.qualifier.score(candidate)
            candidate.qualification_score = result["score"]
            candidate.qualification_explanation = result["explanation"]
            qualified.append(candidate)
        self.db.commit()
        return qualified

    def mark_review_ready(
        self,
        job: ResearchJob,
        candidates: list[ResearchCandidate],
    ) -> None:
        """Stage 7: mark all candidates as ready for human review."""
        for candidate in candidates:
            candidate.research_status = STAGE_REVIEW_READY
            self.db.add(candidate)
        self.db.commit()

    # ------------------------------------------------------------------
    # Offline fixture execution
    # ------------------------------------------------------------------

    def run_offline(
        self,
        job: ResearchJob,
        *,
        fixture_set: str = "default",
        max_candidates: int | None = None,
    ) -> dict[str, Any]:
        """Execute the full pipeline using ONLY bundled synthetic fixtures.

        No network access is performed. Drives the job through every
        stage (discovery -> validation -> extraction -> verification ->
        deduplication -> qualification -> review-ready -> completed),
        persisting each status transition, and returns a summary.

        Fixtures are synthetic (example.com domains); results are clearly
        marked with synthetic provenance and must NOT be represented as real
        discovered companies or commercial results.
        """
        from app.services.research.fixture_adapter import (
            FixtureSourceAdapter,
            get_fixture_set,
        )

        fixture_data = get_fixture_set(fixture_set)
        if fixture_data is None:
            raise ValueError(f"Unknown fixture set: {fixture_set}")

        fixture_adapter = FixtureSourceAdapter(fixtures=fixture_data)
        # Inject the fixture adapter for this run only.
        self.adapters = [fixture_adapter]

        transitions: list[str] = []

        # Stage 1: discovery from fixture seed URLs (bounded).
        job = self.advance_job(job, next_stage=STAGE_DISCOVERY)
        transitions.append(STAGE_DISCOVERY)
        seed_urls = fixture_adapter.seed_urls()
        if max_candidates is not None:
            seed_urls = seed_urls[:max_candidates]
        candidates = self.run_discovery(job, seed_urls=seed_urls)

        # Stage 2: validation (offline string-only SSRF check).
        job = self.advance_job(job, next_stage=STAGE_VALIDATION)
        transitions.append(STAGE_VALIDATION)
        candidates = self.run_validation(job, candidates)

        # Stage 3: extraction from fixture HTML + evidence creation.
        job = self.advance_job(job, next_stage=STAGE_EXTRACTION)
        transitions.append(STAGE_EXTRACTION)
        candidates = self.run_extraction(job, candidates)

        # Mark synthetic provenance so fixture data is never mistaken for
        # real observed public-source evidence.
        from app.services.research.provenance import Provenance

        for c in candidates:
            c.data_source = Provenance.SYNTHETIC_FIXTURE.value
            self.db.add(c)
        self.db.commit()

        # Stage 4: verification.
        job = self.advance_job(job, next_stage=STAGE_VERIFICATION)
        transitions.append(STAGE_VERIFICATION)
        candidates = self.run_verification(job, candidates)

        # Stage 5: deduplication.
        job = self.advance_job(job, next_stage=STAGE_DEDUPLICATION)
        transitions.append(STAGE_DEDUPLICATION)
        candidates = self.run_deduplication(job, candidates)

        # Stage 6: qualification.
        job = self.advance_job(job, next_stage=STAGE_QUALIFICATION)
        transitions.append(STAGE_QUALIFICATION)
        candidates = self.run_qualification(job, candidates)

        # ICP fit assessment (if the job captured an ICP snapshot).
        if job.icp_snapshot:
            from app.services.research.icp_matcher import assess_candidate

            for c in candidates:
                c.icp_assessment = assess_candidate(
                    {
                        "industry": c.industry,
                        "region": c.region,
                        "city": c.city,
                        "company_size": None,
                        "business_description": c.business_description,
                        "published_services": c.published_services,
                    },
                    job.icp_snapshot,
                )
                self.db.add(c)
            self.db.commit()

        # Stage 7: review-ready.
        job = self.advance_job(job, next_stage=STAGE_REVIEW_READY)
        transitions.append(STAGE_REVIEW_READY)
        self.mark_review_ready(job, candidates)

        # Complete the job.
        job = self.advance_job(job, next_stage=STAGE_COMPLETED)
        transitions.append(STAGE_COMPLETED)
        self.db.commit()

        return {
            "job_id": job.id,
            "final_status": job.research_status,
            "transitions": transitions,
            "candidate_count": len(candidates),
            "candidate_ids": [c.id for c in candidates],
            "candidate_names": [c.company_name for c in candidates],
        }

    def run_multi_source(
        self,
        job: ResearchJob,
        *,
        source_ids: list[str],
        max_records: int = 100,
    ) -> dict[str, Any]:
        """Execute multi-source discovery INSIDE an authorized research job.

        Drives the full lifecycle (discovery -> ... -> review-ready ->
        completed) using offline synthetic sources. Persists each normalized
        record as a candidate + evidence, deduplicates, runs qualification,
        and assesses against the job's immutable ICP snapshot. No network.
        """
        from app.services.research.discovery import discover_from_sources
        from app.services.research.provenance import Provenance
        from app.models.research_candidate import ResearchCandidate

        transitions: list[str] = []

        # Stage 1: discovery from multiple offline sources.
        job = self.advance_job(job, next_stage=STAGE_DISCOVERY)
        transitions.append(STAGE_DISCOVERY)
        discovery = discover_from_sources(source_ids, max_records=max_records)

        # Stages 2-5: normalize + persist candidates/evidence with dedup.
        job = self.advance_job(job, next_stage=STAGE_VALIDATION)
        transitions.append(STAGE_VALIDATION)

        candidates: list[ResearchCandidate] = []
        by_reg: dict[str, ResearchCandidate] = {}
        for rec in discovery["records"]:
            reg = (rec.get("registration_id") or "").strip().lower()
            status = rec["duplicate_status"]
            # DISTINCT -> new candidate. CONFIRMED_DUPLICATE -> attach evidence
    # to the existing candidate (both source observations retained).
            candidate = None
            if status == "DISTINCT" or (status == "CONFIRMED_DUPLICATE" and reg not in by_reg):
                candidate = self._create_candidate(
                    job,
                    company_name=rec.get("company_name") or "unknown",
                    website=None,
                    domain=None,
                    data_source=Provenance.SYNTHETIC_FIXTURE.value,
                    source_url=f"offline://{rec.get('source_id')}/{rec.get('source_record_id')}",
                )
                candidate.industry = rec.get("industry")
                candidate.city = rec.get("city")
                candidate.region = rec.get("region")
                candidate.registration_id = reg if reg else None
                candidate.registration_namespace = (rec.get("registration_namespace") or "").strip() or None
                self.db.add(candidate)
                self.db.commit()
                candidates.append(candidate)
                if reg:
                    by_reg[reg] = candidate
            elif status == "CONFIRMED_DUPLICATE" and reg in by_reg:
                # Attach this duplicate observation's evidence to the existing
                # candidate, preserving the original source name/ID.
                candidate = by_reg[reg]

            if candidate is None:
                continue

            # Evidence with provenance — one per source observation.
            self._create_evidence(
                candidate,
                type("R", (), {
                    "url": f"offline://{rec.get('source_id')}/{rec.get('source_record_id')}",
                    "source_title": f"{rec.get('source_id')} record {rec.get('source_record_id')}",
                })(),
                type("C", (), {
                    "business_description": f"Source {rec.get('source_id')} record {rec.get('source_record_id')}: {rec.get('company_name')}",
                    "confidence": "medium",
                    "verification_outcome": "unverified",
                    "source_classification": Provenance.SYNTHETIC_FIXTURE.value,
                })(),
            )
            self.db.commit()

        job = self.advance_job(job, next_stage=STAGE_EXTRACTION)
        transitions.append(STAGE_EXTRACTION)
        job = self.advance_job(job, next_stage=STAGE_VERIFICATION)
        transitions.append(STAGE_VERIFICATION)
        job = self.advance_job(job, next_stage=STAGE_DEDUPLICATION)
        transitions.append(STAGE_DEDUPLICATION)
        job = self.advance_job(job, next_stage=STAGE_QUALIFICATION)
        transitions.append(STAGE_QUALIFICATION)
        candidates = self.run_qualification(job, candidates)

        # ICP assessment against the job's immutable snapshot.
        if job.icp_snapshot:
            from app.services.research.icp_matcher import assess_candidate

            for c in candidates:
                c.icp_assessment = assess_candidate(
                    {
                        "industry": c.industry,
                        "region": c.region,
                        "city": c.city,
                        "company_size": None,
                        "business_description": c.business_description,
                        "published_services": c.published_services,
                    },
                    job.icp_snapshot,
                )
                self.db.add(c)
            self.db.commit()

        job = self.advance_job(job, next_stage=STAGE_REVIEW_READY)
        transitions.append(STAGE_REVIEW_READY)
        self.mark_review_ready(job, candidates)

        job = self.advance_job(job, next_stage=STAGE_COMPLETED)
        transitions.append(STAGE_COMPLETED)
        self.db.commit()

        return {
            "job_id": job.id,
            "final_status": job.research_status,
            "transitions": transitions,
            "source_observations": discovery["total"],
            "distinct_records": discovery["distinct"],
            "confirmed_duplicates": discovery["confirmed_duplicates"],
            "candidate_count": len(candidates),
            "candidate_ids": [c.id for c in candidates],
        }

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------

    def _create_candidate(
        self,
        job: ResearchJob,
        *,
        company_name: str,
        website: Optional[str],
        domain: Optional[str],
        data_source: str,
        source_url: Optional[str],
    ) -> ResearchCandidate:
        from app.schemas.research_candidate import ResearchCandidateCreate
        from app.models.research_candidate import ResearchCandidate

        # Idempotency: on retry, reuse an existing candidate for this job +
        # source_url instead of inserting a duplicate.
        if source_url:
            existing = (
                self.db.query(ResearchCandidate)
                .filter(
                    ResearchCandidate.client_company_id == self.client_company_id,
                    ResearchCandidate.research_job_id == job.id,
                    ResearchCandidate.source_url == source_url,
                )
                .first()
            )
            if existing is not None:
                return existing

        candidate_in = ResearchCandidateCreate(
            company_name=company_name,
            website=website,
            domain=domain,
            industry=None,
            city=None,
            region=None,
            business_description=None,
            published_services=None,
            data_source=data_source,
            source_url=source_url,
        )
        return research_candidate.create(
            self.db,
            obj_in=candidate_in,
            client_company_id=self.client_company_id,
            extra={"research_job_id": job.id},
        )

    def _apply_extraction(
        self,
        candidate: ResearchCandidate,
        company: ExtractedCompany,
    ) -> None:
        candidate.company_name = company.company_name or candidate.company_name
        candidate.website = company.website or candidate.website
        candidate.domain = company.domain or candidate.domain
        candidate.industry = company.industry or candidate.industry
        candidate.city = company.city or candidate.city
        candidate.region = company.region or candidate.region
        candidate.business_description = (
            company.business_description or candidate.business_description
        )
        candidate.published_services = (
            company.published_services or candidate.published_services
        )
        candidate.data_source = company.data_source or candidate.data_source
        candidate.research_status = STAGE_EXTRACTION

    def _create_evidence(
        self,
        candidate: ResearchCandidate,
        result: SourceFetchResult,
        company: ExtractedCompany,
    ) -> None:
        from app.schemas.research_evidence import ResearchEvidenceCreate
        from app.models.research_evidence import ResearchEvidence

        # Idempotency: on retry, do not duplicate evidence for the same
        # candidate + source_url.
        existing = (
            self.db.query(ResearchEvidence)
            .filter(
                ResearchEvidence.client_company_id == self.client_company_id,
                ResearchEvidence.candidate_id == candidate.id,
                ResearchEvidence.source_url == result.url,
            )
            .first()
        )
        if existing is not None:
            return

        evidence_in = ResearchEvidenceCreate(
            source_url=result.url,
            source_title=result.source_title,
            source_classification=getattr(company, "source_classification", None)
            or "unknown",
            fact_supported=company.business_description
            or f"Company discovered at {result.url}",
            confidence=company.confidence,
            verification_outcome=company.verification_outcome,
        )
        research_evidence.create(
            self.db,
            obj_in=evidence_in,
            client_company_id=self.client_company_id,
            extra={"candidate_id": candidate.id},
        )

    def _get_evidence(
        self,
        candidate: ResearchCandidate,
    ):
        return research_evidence.get_by_candidate(
            self.db,
            client_company_id=self.client_company_id,
            candidate_id=candidate.id,
        )

    def _find_adapter(
        self,
        url: str,
    ) -> Optional[SourceAdapter]:
        for adapter in self.adapters:
            if adapter.can_fetch(url):
                return adapter
        return None

    @staticmethod
    def _extract_domain(url: str) -> Optional[str]:
        from urllib.parse import urlparse

        try:
            parsed = urlparse(url)
            return parsed.hostname
        except Exception:
            return None
