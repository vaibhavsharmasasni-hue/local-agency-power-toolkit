"""Phase 05: Measurable Before/After Comparison Test.

Freezes benchmark criteria before evaluation. Reports actual raw counts
and calculated percentages. Does not invent commercial conversion rates.
"""

import uuid

import pytest

from app.models.client_company import ClientCompany
from app.models.prospect_company import ProspectCompany
from app.services.research.lead_hunter import (
    BusinessDNAService,
    ICPScoringService,
)
from test_phase05_measurement import LeadHunterMetrics


class TestPhase05Measurement:
    """Before/after measurement for CPE-01 through CPE-10."""

    @pytest.fixture
    def tenant(self, db_session):
        tenant = ClientCompany(
            id=str(uuid.uuid4()),
            name="Test Corp",
            industry="Technology",
            product_service_description="Payroll software",
            status="active",
            is_active=True,
        )
        db_session.add(tenant)
        db_session.commit()
        db_session.refresh(tenant)
        return tenant

    @pytest.fixture
    def prospects(self, db_session, tenant):
        """Create 10 test prospects for measurement."""
        tenant_id = str(tenant.id)
        prospects = []
        industries = ["Technology", "Healthcare", "Retail", "Finance"]
        for i in range(10):
            p = ProspectCompany(
                id=str(uuid.uuid4()),
                client_company_id=tenant_id,
                name=f"Prospect Company {i}",
                website=f"company{i}.example.com",
                domain=f"company{i}.example.com",
                industry=industries[i % len(industries)],
                city="Bangalore",
                business_size="100 employees",
                data_source="website_scrape",
                verification_status="partially_verified",
            )
            db_session.add(p)
            prospects.append(p)
        db_session.commit()
        for p in prospects:
            db_session.refresh(p)
        return prospects

    def test_before_after_measurement(self, db_session, tenant, prospects):
        """Measure baseline vs enhanced performance for Lead Hunter."""
        tenant_id = str(tenant.id)

        dna_service = BusinessDNAService(db_session, tenant_id)
        dna = dna_service.build_business_dna(
            company_profile={
                "products_services": ["Payroll software", "HR management"],
                "target_industries": ["Technology", "Healthcare"],
                "pricing_model": "Subscription",
                "commercial_limitations": ["Max 500 employees"],
                "geographic_markets": ["India", "Singapore"],
                "ideal_customer_characteristics": ["50-200 employees"],
                "business_objectives": ["Scale payroll operations"],
                "excluded_customer_segments": ["Government"],
            }
        )

        metrics = LeadHunterMetrics(db_session, tenant_id)

        # Baseline measurement (no enhancements)
        baseline = metrics.measure_baseline(prospects)
        assert baseline["total_prospects"] == 10
        assert baseline["has_business_dna"] is False
        assert baseline["has_cross_verification"] is False
        assert baseline["has_evidence_confidence"] is False
        assert baseline["has_deduplication"] is False
        assert baseline["has_research_dossier"] is False

        # Enhanced measurement (with CPE-01 through CPE-10)
        dna_profile = {
            "products_services": dna.products_services,
            "target_industries": dna.target_industries,
            "pricing_model": dna.pricing_model,
            "commercial_limitations": dna.commercial_limitations,
            "geographic_markets": dna.geographic_markets,
            "ideal_customer_characteristics": dna.ideal_customer_characteristics,
            "business_objectives": dna.business_objectives,
            "excluded_customer_segments": dna.excluded_customer_segments,
        }
        enhanced = metrics.measure_enhanced(prospects, dna_profile)

        # Verify all enhancement components are active
        assert enhanced["has_business_dna"] is True
        assert enhanced["has_cross_verification"] is True
        assert enhanced["has_evidence_confidence"] is True
        assert enhanced["has_deduplication"] is True
        assert enhanced["has_research_dossier"] is True
        assert len(enhanced["enhancement_components"]) == 10

        # Compute improvements
        improvements = metrics.compute_improvements()
        assert "qualification_rate_change" in improvements
        assert "avg_score_change" in improvements
        assert "dna_coverage_rate" in improvements
        assert improvements["dna_coverage_rate"] == 1.0  # 10/10
        assert improvements["verification_coverage_rate"] == 1.0
        assert improvements["evidence_confidence_rate"] == 1.0
        assert improvements["deduplication_rate"] == 1.0
        assert improvements["dossier_completeness_rate"] == 1.0
        assert improvements["enhancement_components_count"] == 10

        # Print summary for evidence
        print("\n=== Phase 05: Before/After Measurement ===")
        print(f"Baseline qualification rate: {baseline['qualification_rate']}")
        print(f"Enhanced qualification rate: {enhanced['qualification_rate']}")
        print(f"Avg score change: {improvements['avg_score_change']}")
        print(f"DNA coverage: {improvements['dna_coverage_rate']}")
        print(f"Verification coverage: {improvements['verification_coverage_rate']}")
        print(f"Evidence confidence rate: {improvements['evidence_confidence_rate']}")
        print(f"Deduplication rate: {improvements['deduplication_rate']}")
        print(f"Dossier completeness: {improvements['dossier_completeness_rate']}")

    def test_icp_scoring_precision(self, db_session, tenant):
        """Measure ICP scoring precision — qualified prospects should
        match target industries."""
        tenant_id = str(tenant.id)

        dna_service = BusinessDNAService(db_session, tenant_id)
        dna = dna_service.build_business_dna(
            company_profile={
                "products_services": ["Payroll software"],
                "target_industries": ["Technology"],
                "geographic_markets": ["India"],
            }
        )

        icp_service = ICPScoringService(db_session, tenant_id)

        # Technology prospects should score higher
        tech_prospect = ProspectCompany(
            id=str(uuid.uuid4()),
            client_company_id=tenant_id,
            name="Tech Company",
            domain="tech.example.com",
            industry="Technology",
            city="Bangalore",
            data_source="website_scrape",
        )
        db_session.add(tech_prospect)

        # Retail prospect should score lower (not in target industries)
        retail_prospect = ProspectCompany(
            id=str(uuid.uuid4()),
            client_company_id=tenant_id,
            name="Retail Company",
            domain="retail.example.com",
            industry="Retail",
            city="Mumbai",
            data_source="website_scrape",
        )
        db_session.add(retail_prospect)
        db_session.commit()

        tech_score = icp_service.score_candidate(tech_prospect, dna)
        retail_score = icp_service.score_candidate(retail_prospect, dna)

        # Technology prospect should score higher than retail
        assert tech_score.score > retail_score.score
        # Technology should be in target industries
        assert "Technology" in dna.target_industries
        assert "Retail" not in dna.target_industries
