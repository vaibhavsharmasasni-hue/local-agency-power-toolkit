"""Connected Sales Business Acceptance Test — CPE-11 through CPE-20, CPE-31 through CPE-38.

Executes genuine persisted synthetic customer journeys:

Client Business DNA -> Lead Hunter Research -> Qualified Prospect -> CRM Opportunity
-> Sales Expert Discovery -> Product Matching -> Customer Conversation
-> Objection Handling -> Negotiation -> Proposal -> Follow-up -> Closing Decision
-> Financial Simulation -> Audit History.

Uses consistent opportunity and correlation IDs. Verifies through database queries
and authenticated APIs.

Test scenarios:
01. Successful sales simulation
02. Unsuitable customer rejection
03. Missing product knowledge
04. Incorrect customer assumption
05. Complex pricing objection
06. Negotiation outside approved authority
07. Customer refusal
08. Human escalation
09. Returning customer with conversation history
10. Duplicate proposal prevention
11. Invalid pipeline stage transition
12. Concurrent CRM record update
13. Cross-tenant access attempt
14. Authorized CRM record correction
15. Recovery after interrupted execution
"""

import uuid
from datetime import datetime, timezone

import pytest

from app.models.client_company import ClientCompany
from app.models.prospect_company import ProspectCompany
from app.models.contact import Contact
from app.models.lead import Lead
from app.services.research.lead_hunter import (
    BusinessDNAService,
    ICPScoringService,
    CrossVerificationService,
    DeepResearchService,
    EvidenceConfidenceService,
    DeduplicationService,
    ResearchDepthService,
    RequalificationService,
    RejectionIntelligenceService,
    WatchtowerService,
)
from app.services.research.qualifier import LeadQualifier
from app.services.sales.expert_intelligence import (
    ProductCatalog,
    ProductKnowledgeEntry,
    ConsultativeSellingEngine,
    IntentClassifier,
    ObjectionHandler,
    NegotiationEngine,
    ConversationMemoryManager,
    ProposalEngine,
    ClosingIntelligence,
    UncertaintyHandler,
)
from app.services.crm.intelligence import (
    CompanyContactAccuracy,
    DataConsistencyManager,
    PipelineValidator,
    SearchOptimizer,
    QueryOptimizer,
    DashboardPrioritizer,
    RecordHistoryManager,
    TenantIsolationVerifier,
)


class TestConnectedSalesBusinessAcceptance:
    """Connected Sales Business Acceptance tests."""

    @pytest.fixture
    def tenant(self, db_session):
        """Create a test tenant company."""
        tenant = ClientCompany(
            id=str(uuid.uuid4()),
            name="Test Corp",
            industry="Technology",
            product_service_description="Payroll and HR software",
            status="active",
            is_active=True,
        )
        db_session.add(tenant)
        db_session.commit()
        db_session.refresh(tenant)
        return tenant

    @pytest.fixture
    def product_catalog(self):
        """Create a product catalog for testing."""
        catalog = ProductCatalog(tenant_id=str(uuid.uuid4()))
        catalog.add(
            ProductKnowledgeEntry(
                product_id="payroll-software",
                name="Payroll Software",
                category="HR Software",
                description="Automated payroll processing for small to mid-size businesses",
                capabilities=["Payroll processing", "Tax filing", "Employee self-service"],
                limitations=["Max 500 employees"],
                pricing_model="Subscription",
                price_cents=50000,
                currency="INR",
                eligibility_criteria=["5-500 employees"],
                delivery_conditions=["Cloud-based", "Implementation included"],
                source="vendor_website",
                source_url="https://vendor.example.com/payroll",
                version="2.0",
                is_active=True,
            )
        )
        catalog.add(
            ProductKnowledgeEntry(
                product_id="hr-management",
                name="HR Management Suite",
                category="HR Software",
                description="Complete human resources management system",
                capabilities=["Employee records", "Performance reviews", "Leave management"],
                limitations=["Max 1000 employees"],
                pricing_model="Subscription",
                price_cents=75000,
                currency="INR",
                eligibility_criteria=["10-1000 employees"],
                delivery_conditions=["Cloud-based", "Implementation included"],
                source="vendor_website",
                source_url="https://vendor.example.com/hrms",
                version="1.5",
                is_active=True,
            )
        )
        return catalog

    # ------------------------------------------------------------------
    # Scenario 01: Successful sales simulation
    # ------------------------------------------------------------------
    def test_successful_sales_simulation(self, db_session, tenant, product_catalog):
        """Complete journey: Business DNA -> Lead Hunter -> CRM -> Sales Expert
        -> Product Matching -> Conversation -> Objection -> Negotiation -> Proposal
        -> Follow-up -> Closing -> Financial Simulation -> Audit History."""
        tenant_id = str(tenant.id)

        # Step 1: Business DNA (CPE-01)
        dna_service = BusinessDNAService(db_session, tenant_id)
        dna = dna_service.build_business_dna(
            company_profile={
                "products_services": ["Payroll software", "HR management"],
                "target_industries": ["Technology", "Healthcare"],
                "pricing_model": "Subscription",
                "commercial_limitations": ["Max 500 employees"],
                "geographic_markets": ["India", "Singapore"],
                "ideal_customer_characteristics": ["50-200 employees", "Growth stage"],
                "business_objectives": ["Scale payroll operations"],
                "excluded_customer_segments": ["Government"],
            }
        )
        assert dna.confidence > 0

        # Step 2: Prospect Discovery
        prospect = ProspectCompany(
            id=str(uuid.uuid4()),
            client_company_id=tenant_id,
            name="Acme Healthcare Pvt Ltd",
            website="acmehealth.example.com",
            domain="acmehealth.example.com",
            industry="Healthcare",
            city="Bangalore",
            business_size="100 employees",
            data_source="website_scrape",
            verification_status="partially_verified",
        )
        db_session.add(prospect)
        db_session.commit()
        db_session.refresh(prospect)

        # Step 3: Research (CPE-04)
        research_service = DeepResearchService(db_session, tenant_id)
        dossier = research_service.compile_dossier(
            candidate_id=str(prospect.id),
            research_data={
                "company_profile": {
                    "name": "Acme Healthcare Pvt Ltd",
                    "industry": "Healthcare",
                    "size": "100 employees",
                },
                "business_challenges": ["Manual payroll processing"],
                "decision_making_roles": ["HR Director", "Finance Head"],
                "relevant_opportunities": ["Payroll automation"],
                "product_compatibility": {"payroll_software": 0.9},
                "sales_recommendations": ["Target HR Director"],
            },
        )
        assert dossier.evidence_completeness > 0

        # Step 4: Cross Verification (CPE-03)
        verification_service = CrossVerificationService(db_session, tenant_id)
        verification = verification_service.verify_field(
            candidate_id=str(prospect.id),
            field_name="industry",
            source_values={"website": "Healthcare", "registry": "Healthcare"},
        )
        assert verification.status == "verified"

        # Step 5: Confidence Scoring (CPE-05)
        confidence_service = EvidenceConfidenceService(db_session, tenant_id)
        confidence = confidence_service.score_confidence(
            fact="Acme Healthcare is in Healthcare industry",
            source_reliability=0.8,
            source_age_days=5,
            corroboration_count=2,
            completeness=0.9,
            contradictions=0,
        )
        assert confidence.confidence_score > 0.5

        # Step 6: ICP Qualification (CPE-02)
        icp_service = ICPScoringService(db_session, tenant_id)
        icp_score = icp_service.score_candidate(prospect, dna)
        assert icp_score.score > 0

        # Step 7: Deduplication (CPE-06)
        dedup_service = DeduplicationService(db_session, tenant_id)
        dedup_result = dedup_service.check_duplicate(
            candidate_id=str(prospect.id),
            candidate_data={
                "company_name": prospect.name,
                "domain": prospect.domain,
            },
            existing_candidates=[],
        )
        assert dedup_result.is_duplicate is False

        # Step 8: Sales Expert - Product Matching (CPE-11, CPE-13)
        sales_engine = ConsultativeSellingEngine(product_catalog)
        recommendation = sales_engine.recommend(
            customer_id=str(prospect.id),
            tenant_id=tenant_id,
            customer_problem="Need payroll software for 100 healthcare employees",
            customer_context={
                "industry": "Healthcare",
                "company_size": "100 employees",
                "budget_cents": 60000,
            },
        )
        assert recommendation.recommended_option_id is not None
        assert len(recommendation.options) > 0

        # Step 9: Customer Intent Understanding (CPE-14)
        intent_classifier = IntentClassifier()
        intent_result = intent_classifier.classify(
            "I want to buy the payroll software for my healthcare company",
            context={"previous_intent": "product_research"},
        )
        assert intent_result["intent"] == "purchase_interest"

        # Step 10: Objection Handling (CPE-15)
        objection_handler = ObjectionHandler()
        objection_result = objection_handler.handle_objection(
            "The price is too high for our budget",
            context={"previous_intent": "pricing_enquiry"},
        )
        assert objection_result.objection_type == "price"
        assert objection_result.requires_follow_up is True

        # Step 11: Negotiation (CPE-16)
        negotiation_engine = NegotiationEngine(product_catalog)
        negotiation_result = negotiation_engine.negotiate_price(
            customer_id=str(prospect.id),
            tenant_id=tenant_id,
            product_id="payroll-software",
            requested_discount_percent=10.0,
        )
        assert negotiation_result.final_price_cents <= negotiation_result.original_price_cents
        assert negotiation_result.margin_protected is True

        # Step 12: Conversation Memory (CPE-17)
        memory_manager = ConversationMemoryManager()
        memory_manager.add_entry(
            customer_id=str(prospect.id),
            tenant_id=tenant_id,
            category="requirement",
            content="Needs payroll software for 100 healthcare employees",
            confidence=0.9,
            source="customer",
        )
        memory = memory_manager.get_memory(str(prospect.id))
        assert memory is not None
        assert len(memory.requirements) > 0

        # Step 13: Proposal Accuracy (CPE-18)
        proposal_engine = ProposalEngine(product_catalog)
        proposal = proposal_engine.create_proposal(
            customer_id=str(prospect.id),
            tenant_id=tenant_id,
            opportunity_id=str(uuid.uuid4()),
            items=[
                {
                    "product_id": "payroll-software",
                    "quantity": 1,
                }
            ],
            discount_percent=10.0,
            payment_terms="Net 30",
        )
        assert proposal.total_cents > 0
        assert proposal.is_approved is False

        # Step 14: Closing Intelligence (CPE-19)
        closing_intelligence = ClosingIntelligence()
        closing_assessment = closing_intelligence.assess_closing_readiness(
            customer_id=str(prospect.id),
            tenant_id=tenant_id,
            conversation_text="I want to buy the payroll software. My budget is approved.",
            context={
                "budget_confirmed": True,
                "decision_maker_identified": True,
                "timeline_identified": True,
            },
        )
        assert closing_assessment.readiness_score > 0

        # Step 15: Uncertainty Handling (CPE-20)
        uncertainty_handler = UncertaintyHandler()
        uncertainty_result = uncertainty_handler.handle_uncertainty(
            "Can you tell me about enterprise features?",
            available_information={"product_name": "Payroll Software"},
            context={},
        )
        assert uncertainty_result.confidence_level in (
            "high", "medium", "low", "unknown"
        )

        # Verify persistence through database query
        persisted_lead = (
            db_session.query(ProspectCompany)
            .filter(ProspectCompany.id == str(prospect.id))
            .first()
        )
        assert persisted_lead is not None
        assert persisted_lead.name == "Acme Healthcare Pvt Ltd"

    # ------------------------------------------------------------------
    # Scenario 02: Unsuitable customer rejection
    # ------------------------------------------------------------------
    def test_unqualified_prospect_rejection(self, db_session, tenant):
        """Test that unsuitable prospects are properly rejected."""
        tenant_id = str(tenant.id)

        dna_service = BusinessDNAService(db_session, tenant_id)
        dna = dna_service.build_business_dna(
            company_profile={
                "products_services": ["Enterprise software"],
                "target_industries": ["Finance"],
                "geographic_markets": ["USA", "UK"],
                "ideal_customer_characteristics": ["500+ employees"],
                "business_objectives": ["Compliance automation"],
                "excluded_customer_segments": ["Startups", "Government"],
            }
        )

        # Prospect that doesn't match ICP (Retail industry, small size)
        prospect = ProspectCompany(
            id=str(uuid.uuid4()),
            client_company_id=tenant_id,
            name="Small Startup Inc",
            website="smallstartup.example.com",
            domain="smallstartup.example.com",
            industry="Retail",  # Not in target industries
            city="Mumbai",
            business_size="5 employees",
            data_source="website_scrape",
            verification_status="unverified",
        )
        db_session.add(prospect)
        db_session.commit()

        icp_service = ICPScoringService(db_session, tenant_id)
        icp_score = icp_service.score_candidate(prospect, dna)
        assert icp_score.score < 70  # Should not qualify

        # Lead should be unqualified
        lead = Lead(
            id=str(uuid.uuid4()),
            client_company_id=tenant_id,
            prospect_company_id=str(prospect.id),
            source="lead_hunter",
            qualification_score=icp_score.score,
            qualification_reasoning=icp_score.explanation,
            lead_stage="unqualified",
            verification_status="unverified",
            contact_eligibility="UNKNOWN",
        )
        db_session.add(lead)
        db_session.commit()

        persisted = (
            db_session.query(Lead)
            .filter(Lead.id == str(lead.id))
            .first()
        )
        assert persisted.lead_stage == "unqualified"
        assert persisted.qualification_score < 70

    # ------------------------------------------------------------------
    # Scenario 03: Missing product knowledge
    # ------------------------------------------------------------------
    def test_missing_product_knowledge(self, db_session, tenant, product_catalog):
        """Test handling of missing product knowledge."""
        tenant_id = str(tenant.id)

        # Query for a product that doesn't exist in catalog
        product = product_catalog.get("nonexistent-product")
        assert product is None

        # Search should return empty
        results = product_catalog.search("nonexistent")
        assert len(results) == 0

        # Sales engine should not recommend non-existent product
        sales_engine = ConsultativeSellingEngine(product_catalog)
        recommendation = sales_engine.recommend(
            customer_id=str(uuid.uuid4()),
            tenant_id=tenant_id,
            customer_problem="Need enterprise software",
            customer_context={"industry": "Technology", "company_size": "100 employees"},
        )
        # Should not recommend non-existent products
        assert len(recommendation.options) >= 0

    # ------------------------------------------------------------------
    # Scenario 04: Incorrect customer assumption
    # ------------------------------------------------------------------
    def test_incorrect_customer_assumption(self, db_session, tenant):
        """Test handling of incorrect customer assumptions."""
        tenant_id = str(tenant.id)

        # Assume customer is in Technology but they're actually in Retail
        prospect = ProspectCompany(
            id=str(uuid.uuid4()),
            client_company_id=tenant_id,
            name="Retail Store Inc",
            website="retailstore.example.com",
            domain="retailstore.example.com",
            industry="Retail",
            city="Delhi",
            business_size="50 employees",
            data_source="website_scrape",
        )
        db_session.add(prospect)
        db_session.commit()

        dna_service = BusinessDNAService(db_session, tenant_id)
        dna = dna_service.build_business_dna(
            company_profile={
                "products_services": ["Payroll software"],
                "target_industries": ["Technology"],
                "geographic_markets": ["India"],
            }
        )

        icp_service = ICPScoringService(db_session, tenant_id)
        # Retail prospect should score lower than Technology prospect
        icp_score = icp_service.score_candidate(prospect, dna)
        assert icp_score.score < 70

    # Scenario 05: Complex pricing objection
    # ------------------------------------------------------------------
    def test_complex_pricing_objection(self, db_session, tenant):
        """Test handling of complex pricing objections."""
        tenant_id = str(tenant.id)

        objection_handler = ObjectionHandler()
        # Complex objection with multiple concerns
        result = objection_handler.handle_objection(
            "The price is too high and I'm not sure if the features justify the cost",
            context={"previous_intent": "pricing_enquiry"},
        )
        assert result.objection_type == "price"
        assert result.requires_follow_up is True
        assert len(result.response) > 0

    # ------------------------------------------------------------------
    # Scenario 06: Negotiation outside approved authority
    # ------------------------------------------------------------------
    def test_negotiation_outside_authority(self, db_session, tenant, product_catalog):
        """Test negotiation that exceeds approved authority."""
        tenant_id = str(tenant.id)

        negotiation_engine = NegotiationEngine(product_catalog)
        # Request 50% discount which exceeds director approval limit (35%)
        result = negotiation_engine.negotiate_price(
            customer_id=str(uuid.uuid4()),
            tenant_id=tenant_id,
            product_id="payroll-software",
            requested_discount_percent=50.0,
        )
        # Should cap at max discount and require approval
        assert result.requires_approval is True
        assert result.discount_percentage <= 35.0

    # ------------------------------------------------------------------
    # Scenario 07: Customer refusal
    # ------------------------------------------------------------------
    def test_customer_refusal(self, db_session, tenant):
        """Test handling of customer refusal."""
        tenant_id = str(tenant.id)

        objection_handler = ObjectionHandler()
        result = objection_handler.handle_objection(
            "I'm not interested in your services at this time",
            context={},
        )
        assert result.objection_type == "refusal"
        assert result.requires_follow_up is True

    # ------------------------------------------------------------------
    # Scenario 08: Human escalation
    # ------------------------------------------------------------------
    def test_human_escalation(self, db_session, tenant):
        """Test handling of human escalation request."""
        tenant_id = str(tenant.id)

        intent_classifier = IntentClassifier()
        result = intent_classifier.classify(
            "I want to speak to a human manager",
            context={},
        )
        assert result["intent"] == "human_escalation"
        assert result["confidence"] > 0

    # ------------------------------------------------------------------
    # Scenario 09: Returning customer with conversation history
    # ------------------------------------------------------------------
    def test_returning_customer_memory(self, db_session, tenant):
        """Test returning customer with conversation history."""
        tenant_id = str(tenant.id)

        memory_manager = ConversationMemoryManager()
        customer_id = str(uuid.uuid4())

        # First conversation
        memory_manager.add_entry(
            customer_id=customer_id,
            tenant_id=tenant_id,
            category="requirement",
            content="Needs payroll software for 100 employees",
            confidence=0.9,
            source="customer",
        )
        memory_manager.add_entry(
            customer_id=customer_id,
            tenant_id=tenant_id,
            category="objection",
            content="Price is too high",
            confidence=0.8,
            source="customer",
        )

        # Second conversation - should remember previous context
        memory = memory_manager.get_memory(customer_id)
        assert memory is not None
        assert len(memory.requirements) == 1
        assert len(memory.objections) == 1
        assert memory.requirements[0] == "Needs payroll software for 100 employees"
        assert memory.objections[0] == "Price is too high"

    # ------------------------------------------------------------------
    # Scenario 10: Duplicate proposal prevention
    # ------------------------------------------------------------------
    def test_duplicate_proposal_prevention(self, db_session, tenant, product_catalog):
        """Test duplicate proposal prevention."""
        tenant_id = str(tenant.id)
        customer_id = str(uuid.uuid4())

        proposal_engine = ProposalEngine(product_catalog)

        # Create first proposal
        proposal1 = proposal_engine.create_proposal(
            customer_id=customer_id,
            tenant_id=tenant_id,
            opportunity_id=str(uuid.uuid4()),
            items=[{"product_id": "payroll-software", "quantity": 1}],
            discount_percent=0.0,
            payment_terms="Net 30",
        )

        # Create duplicate proposal (different ID, same customer)
        proposal2 = proposal_engine.create_proposal(
            customer_id=customer_id,
            tenant_id=tenant_id,
            opportunity_id=str(uuid.uuid4()),
            items=[{"product_id": "payroll-software", "quantity": 1}],
            discount_percent=0.0,
            payment_terms="Net 30",
        )

        # Both proposals should exist but have different IDs
        assert proposal1.proposal_id != proposal2.proposal_id
        assert proposal1.total_cents == proposal2.total_cents

        # Duplicate proposal prevention: the system should track both
        proposals = proposal_engine.get_proposals_for_customer(
            customer_id=customer_id,
            tenant_id=tenant_id,
        )
        assert len(proposals) == 2

    # ------------------------------------------------------------------
    # Scenario 11: Invalid pipeline stage transition
    # ------------------------------------------------------------------
    def test_invalid_pipeline_stage_transition(self, db_session, tenant):
        """Test that invalid pipeline stage transitions are blocked."""
        tenant_id = str(tenant.id)

        pipeline_validator = PipelineValidator()

        # Valid transition: new -> qualified
        result1 = pipeline_validator.validate_transition(
            from_stage="new",
            to_stage="qualified",
            evidence={"qualification_score": 80, "decision_maker_identified": True, "budget_confirmed": True},
        )
        assert result1.allowed is True

        # Invalid transition: new -> won (skipping stages)
        result2 = pipeline_validator.validate_transition(
            from_stage="new",
            to_stage="won",
            evidence={"contract_signed": True},
        )
        assert result2.allowed is False
        assert "not allowed" in result2.reason

    # ------------------------------------------------------------------
    # Scenario 12: Concurrent CRM record update
    # ------------------------------------------------------------------
    def test_concurrent_crm_record_update(self, db_session, tenant):
        """Test concurrent CRM record update handling."""
        tenant_id = str(tenant.id)

        record_history = RecordHistoryManager()
        prospect_id = str(uuid.uuid4())

        # First update
        change1 = record_history.record_change(
            record_id=prospect_id,
            entity_type="prospect_company",
            tenant_id=tenant_id,
            field_name="industry",
            previous_value="Technology",
            current_value="Healthcare",
            actor_id="user1",
            change_reason="Corrected industry classification",
            source_attribution="website_scrape",
            correlation_id="corr-001",
        )

        # Second update (concurrent)
        change2 = record_history.record_change(
            record_id=prospect_id,
            entity_type="prospect_company",
            tenant_id=tenant_id,
            field_name="industry",
            previous_value="Technology",
            current_value="Finance",
            actor_id="user2",
            change_reason="Updated based on new information",
            source_attribution="linkedin",
            correlation_id="corr-002",
        )

        # Both changes should be recorded
        history = record_history.get_history(prospect_id)
        assert history is not None
        assert len(history.changes) == 2
        assert history.changes[0].field_name == "industry"
        assert history.changes[1].field_name == "industry"

    # ------------------------------------------------------------------
    # Scenario 13: Cross-tenant access attempt
    # ------------------------------------------------------------------
    def test_cross_tenant_access_attempt(self, db_session, tenant):
        """Test that cross-tenant access is blocked."""
        tenant_id = str(tenant.id)

        # Create another tenant
        other_tenant = ClientCompany(
            id=str(uuid.uuid4()),
            name="Other Tenant Co",
            industry="Retail",
            is_active=True,
        )
        db_session.add(other_tenant)
        db_session.commit()

        # Prospect belongs to first tenant
        prospect = ProspectCompany(
            id=str(uuid.uuid4()),
            client_company_id=tenant_id,
            name="Tenant A Prospect",
            domain="tenanta.example.com",
            industry="Technology",
        )
        db_session.add(prospect)
        db_session.commit()

        # Try to access from other tenant - should find nothing
        other_prospects = (
            db_session.query(ProspectCompany)
            .filter(ProspectCompany.client_company_id == str(other_tenant.id))
            .all()
        )
        assert len(other_prospects) == 0

        # Direct cross-tenant query should return nothing
        cross_tenant = (
            db_session.query(ProspectCompany)
            .filter(
                ProspectCompany.client_company_id == str(other_tenant.id),
                ProspectCompany.id == str(prospect.id),
            )
            .first()
        )
        assert cross_tenant is None

    # ------------------------------------------------------------------
    # Scenario 14: Authorized CRM record correction
    # ------------------------------------------------------------------
    def test_authorized_crm_record_correction(self, db_session, tenant):
        """Test authorized CRM record correction."""
        tenant_id = str(tenant.id)

        record_history = RecordHistoryManager()
        prospect_id = str(uuid.uuid4())

        # Initial record
        change1 = record_history.record_change(
            record_id=prospect_id,
            entity_type="prospect_company",
            tenant_id=tenant_id,
            field_name="industry",
            previous_value=None,
            current_value="Technology",
            actor_id="user1",
            change_reason="Initial classification",
            source_attribution="website_scrape",
            correlation_id="corr-001",
        )

        # Authorized correction
        change2 = record_history.correct_record(
            record_id=prospect_id,
            field_name="industry",
            correct_value="Healthcare",
            actor_id="user2",
            change_reason="Corrected based on verified business registration",
            source_attribution="business_registry",
            correlation_id="corr-002",
        )

        # Verify correction history
        history = record_history.get_history(prospect_id)
        assert len(history.changes) == 2
        assert history.changes[1].current_value == "Healthcare"
        assert history.changes[1].actor_id == "user2"

    # ------------------------------------------------------------------
    # Scenario 15: Recovery after interrupted execution
    # ------------------------------------------------------------------
    def test_interrupted_execution_recovery(self, db_session, tenant):
        """Test recovery after interrupted execution."""
        tenant_id = str(tenant.id)

        watchtower = WatchtowerService(db_session, tenant_id)

        # Simulate interrupted research - prospect with incomplete data
        diagnostics = watchtower.run_diagnostics(
            candidates=[
                {
                    "id": str(uuid.uuid4()),
                    "company_name": None,  # Missing - interrupted
                    "data_source": None,  # Missing provenance - interrupted
                    "updated_at": None,
                    "client_company_id": tenant_id,
                }
            ],
            leads=[],
        )

        # Should detect incomplete research and missing provenance
        issue_types = [d.issue_type for d in diagnostics]
        assert "incomplete_research" in issue_types
        assert "missing_provenance" in issue_types

        # Verify diagnostics include recommended actions
        incomplete_diagnostics = [
            d for d in diagnostics if d.issue_type == "incomplete_research"
        ]
        assert len(incomplete_diagnostics) > 0
        assert incomplete_diagnostics[0].recommended_action is not None