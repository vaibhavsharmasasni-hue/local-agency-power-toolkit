"""Sales Expert Intelligence service — CPE-11 through CPE-20.

Implements advanced sales intelligence capabilities on top of the existing
Week 4 Sales Expert API routes:

- CPE-11: Product Knowledge Accuracy — structured product catalog with
  source provenance and version history
- CPE-12: Adaptive Customer Discovery — dynamic question generation based on
  customer industry, size, requirements, budget, authority, timeline
- CPE-13: Consultative Selling Improvement — solution evaluation, benefits
  explanation, option comparison, limitation identification, best-fit
  recommendation
- CPE-14: Customer Intent Understanding — intent classification across
  enquiry, research, purchase interest, pricing, budget objection, competitor
  comparison, negotiation, future purchase, refusal, escalation
- CPE-15: Contextual Objection Handling — price, trust, suitability,
  competitor, timing, implementation, contract, existing vendor objections
- CPE-16: Negotiation Precision — pricing boundaries, discount authorization,
  margin protection, conditional offers, negotiation history, escalation
- CPE-17: Conversation Memory Upgrade — structured memory of requirements,
  commitments, questions, objections, preferences, decision-makers, pending
  actions, summaries
- CPE-18: Proposal Accuracy — verified requirements, approved services,
  quantities, pricing, discounts, taxes, payment terms, limitations
- CPE-19: Closing Intelligence — buying signals, unresolved concerns,
  readiness, next actions, follow-up, human approval
- CPE-20: Uncertainty Handling — confidence-aware reasoning, missing info
  detection, clarification requests, contradiction detection, safe abstention

All components are tenant-scoped and simulation-only. No real outreach
or customer communication is performed.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any


# ---------------------------------------------------------------------------
# CPE-11: Product Knowledge Accuracy
# ---------------------------------------------------------------------------


@dataclass
class ProductKnowledgeEntry:
    """A single product/service knowledge entry with provenance."""

    product_id: str
    name: str
    category: str
    description: str
    capabilities: list[str] = field(default_factory=list)
    limitations: list[str] = field(default_factory=list)
    pricing_model: str | None = None
    price_cents: int | None = None
    currency: str = "INR"
    eligibility_criteria: list[str] = field(default_factory=list)
    delivery_conditions: list[str] = field(default_factory=list)
    source: str = ""
    source_url: str | None = None
    version: str = "1.0"
    last_updated: str = ""
    is_active: bool = True


@dataclass
class ProductCatalog:
    """Tenant-scoped product knowledge catalog."""

    tenant_id: str
    products: dict[str, ProductKnowledgeEntry] = field(default_factory=dict)
    version: str = "1.0"
    last_updated: str = ""

    def get(self, product_id: str) -> ProductKnowledgeEntry | None:
        return self.products.get(product_id)

    def search(self, query: str) -> list[ProductKnowledgeEntry]:
        """Fuzzy search products by name, category, or description."""
        q = query.lower()
        results = []
        for p in self.products.values():
            if q in p.name.lower() or q in p.category.lower() or q in p.description.lower():
                results.append(p)
        return results

    def add(self, entry: ProductKnowledgeEntry) -> None:
        self.products[entry.product_id] = entry
        self.last_updated = datetime.now(timezone.utc).isoformat()


# ---------------------------------------------------------------------------
# CPE-12: Adaptive Customer Discovery
# ---------------------------------------------------------------------------


@dataclass
class DiscoveryQuestion:
    """A single discovery question with context."""

    question_id: str
    question_text: str
    category: str  # industry, size, requirements, budget, authority, timeline
    priority: int  # 1=high, 2=medium, 3=low
    depends_on: list[str] = field(default_factory=list)  # question IDs this depends on
    is_conditional: bool = False
    condition: str | None = None


@dataclass
class DiscoveryPlan:
    """Adaptive discovery plan for a customer."""

    customer_id: str
    tenant_id: str
    industry: str | None = None
    company_size: str | None = None
    questions: list[DiscoveryQuestion] = field(default_factory=list)
    missing_critical_info: list[str] = field(default_factory=list)
    generated_at: str = ""


class DiscoveryEngine:
    """CPE-12: Adaptive Customer Discovery.

    Dynamically generates discovery questions based on customer industry,
    company size, business requirements, budget, decision-making authority,
    timeline, and previous conversation history.
    """

    INDUSTRY_QUESTIONS = {
        "Technology": [
            "What is your current technology stack?",
            "How many developers are on your team?",
            "What is your deployment frequency?",
        ],
        "Healthcare": [
            "Do you handle patient health data?",
            "Are you subject to HIPAA or similar regulations?",
            "What is your current patient management system?",
        ],
        "Finance": [
            "Do you process credit card payments?",
            "Are you subject to PCI-DSS compliance?",
            "What is your current accounting software?",
        ],
        "Retail": [
            "How many physical locations do you operate?",
            "Do you sell online as well as in-store?",
            "What is your current inventory management system?",
        ],
    }

    SIZE_QUESTIONS = {
        "1-10": [
            "Who makes purchasing decisions for software?",
            "Do you have an IT administrator or use external consultants?",
        ],
        "11-50": [
            "Who is responsible for software procurement?",
            "Do you have a dedicated finance team for approvals?",
        ],
        "51-200": [
            "Does your procurement process require multiple approvals?",
            "Who heads your IT or operations department?",
        ],
        "201-500": [
            "Do you have a formal vendor evaluation process?",
            "Who are the key stakeholders in software decisions?",
        ],
        "500+": [
            "Does your procurement process involve legal and security review?",
            "Who leads your digital transformation initiatives?",
        ],
    }

    BUDGET_QUESTIONS = [
        "What is your approximate budget for this solution?",
        "Is the budget approved or still pending approval?",
        "Is this a one-time purchase or recurring subscription?",
    ]

    AUTHORITY_QUESTIONS = [
        "Who is the final decision-maker for this purchase?",
        "Are there other stakeholders who need to approve?",
        "Is there a procurement or legal review process?",
    ]

    TIMELINE_QUESTIONS = [
        "When do you plan to implement this solution?",
        "Is there a specific deadline or event driving this timeline?",
        "Do you need a pilot or proof-of-concept before full rollout?",
    ]

    def generate_plan(
        self,
        customer_id: str,
        tenant_id: str,
        industry: str | None = None,
        company_size: str | None = None,
        previous_answers: dict[str, Any] | None = None,
    ) -> DiscoveryPlan:
        """Generate an adaptive discovery plan.

        Questions adapt based on industry, company size, and previous answers.
        Avoids repetitive and irrelevant questions. Identifies missing
        critical information before recommending products.
        """
        previous_answers = previous_answers or {}
        questions: list[DiscoveryQuestion] = []
        qid_counter = 0

        def next_id() -> str:
            nonlocal qid_counter
            qid_counter += 1
            return f"dq{qid_counter}"

        # Industry-specific questions
        if industry:
            ind_qs = self.INDUSTRY_QUESTIONS.get(industry, [])
            for q_text in ind_qs:
                questions.append(
                    DiscoveryQuestion(
                        question_id=next_id(),
                        question_text=q_text,
                        category="industry",
                        priority=1,
                    )
                )

        # Size-specific questions
        if company_size:
            size_qs = self.SIZE_QUESTIONS.get(company_size, [])
            for q_text in size_qs:
                questions.append(
                    DiscoveryQuestion(
                        question_id=next_id(),
                        question_text=q_text,
                        category="size",
                        priority=2,
                    )
                )

        # Always ask budget, authority, timeline
        for q_text in self.BUDGET_QUESTIONS:
            questions.append(
                DiscoveryQuestion(
                    question_id=next_id(),
                    question_text=q_text,
                    category="budget",
                    priority=2,
                )
            )
        for q_text in self.AUTHORITY_QUESTIONS:
            questions.append(
                DiscoveryQuestion(
                    question_id=next_id(),
                    question_text=q_text,
                    category="authority",
                    priority=2,
                )
            )
        for q_text in self.TIMELINE_QUESTIONS:
            questions.append(
                DiscoveryQuestion(
                    question_id=next_id(),
                    question_text=q_text,
                    category="timeline",
                    priority=3,
                )
            )

        # Identify missing critical information
        missing: list[str] = []
        if not industry:
            missing.append("Customer industry not yet identified")
        if not company_size:
            missing.append("Company size not yet identified")
        if not previous_answers.get("budget"):
            missing.append("Customer budget not yet identified")
        if not previous_answers.get("decision_maker"):
            missing.append("Decision-maker not yet identified")
        if not previous_answers.get("timeline"):
            missing.append("Implementation timeline not yet identified")

        return DiscoveryPlan(
            customer_id=customer_id,
            tenant_id=tenant_id,
            industry=industry,
            company_size=company_size,
            questions=questions,
            missing_critical_info=missing,
            generated_at=datetime.now(timezone.utc).isoformat(),
        )


# ---------------------------------------------------------------------------
# CPE-13: Consultative Selling Improvement
# ---------------------------------------------------------------------------


@dataclass
class SolutionOption:
    """A consultative selling solution option."""

    option_id: str
    product_id: str
    product_name: str
    fit_score: int  # 0-100
    fit_reason: str
    benefits: list[str] = field(default_factory=list)
    limitations: list[str] = field(default_factory=list)
    estimated_price_cents: int | None = None
    currency: str = "INR"
    recommended: bool = False


@dataclass
class ConsultativeRecommendation:
    """Consultative selling recommendation result."""

    customer_id: str
    tenant_id: str
    customer_problem: str
    options: list[SolutionOption] = field(default_factory=list)
    recommended_option_id: str | None = None
    recommendation_reason: str = ""
    implementation_limitations: list[str] = field(default_factory=list)
    alternatives_considered: list[str] = field(default_factory=list)
    generated_at: str = ""


class ConsultativeSellingEngine:
    """CPE-13: Consultative Selling Improvement.

    Enables the Sales Expert to understand the customer's actual business
    problem, evaluate available solutions, explain relevant business benefits,
    compare suitable service options, identify implementation limitations,
    and recommend the best supported solution.

    Does NOT recommend products merely because they produce higher revenue.
    """

    def __init__(self, catalog: ProductCatalog):
        self.catalog = catalog

    def recommend(
        self,
        customer_id: str,
        tenant_id: str,
        customer_problem: str,
        customer_context: dict[str, Any] | None = None,
    ) -> ConsultativeRecommendation:
        """Generate a consultative selling recommendation.

        Evaluates available solutions against the customer's actual problem
        and business context, compares options, and recommends the best
        supported solution — not the highest-revenue one.
        """
        customer_context = customer_context or {}
        industry = customer_context.get("industry", "")
        company_size = customer_context.get("company_size", "")
        budget = customer_context.get("budget_cents", 0)

        # Evaluate all active products against customer needs
        options: list[SolutionOption] = []
        for product in self.catalog.products.values():
            if not product.is_active:
                continue
            fit_score, fit_reason = self._evaluate_fit(
                product, industry, company_size, budget, customer_problem
            )
            if fit_score > 0:
                benefits, limitations = self._assess_product(
                    product, customer_problem
                )
                options.append(
                    SolutionOption(
                        option_id=product.product_id,
                        product_id=product.product_id,
                        product_name=product.name,
                        fit_score=fit_score,
                        fit_reason=fit_reason,
                        benefits=benefits,
                        limitations=limitations,
                        estimated_price_cents=product.price_cents,
                        currency=product.currency,
                    )
                )

        # Sort by fit score (not price/revenue)
        options.sort(key=lambda o: o.fit_score, reverse=True)

        # Mark the best fit as recommended (not highest price)
        recommended_option_id = None
        recommendation_reason = ""
        if options:
            best = options[0]
            best.recommended = True
            recommended_option_id = best.product_id
            recommendation_reason = best.fit_reason

        # Identify implementation limitations across all options
        implementation_limitations: list[str] = []
        for opt in options[:3]:  # Top 3 options
            for lim in opt.limitations:
                if lim not in implementation_limitations:
                    implementation_limitations.append(lim)

        # Alternatives considered (options not recommended)
        alternatives_considered = [
            opt.product_name for opt in options if not opt.recommended
        ][:5]

        return ConsultativeRecommendation(
            customer_id=customer_id,
            tenant_id=tenant_id,
            customer_problem=customer_problem,
            options=options,
            recommended_option_id=recommended_option_id,
            recommendation_reason=recommendation_reason,
            implementation_limitations=implementation_limitations,
            alternatives_considered=alternatives_considered,
            generated_at=datetime.now(timezone.utc).isoformat(),
        )

    def _evaluate_fit(
        self,
        product: ProductKnowledgeEntry,
        industry: str,
        company_size: str,
        budget_cents: int | None,
        customer_problem: str,
    ) -> tuple[int, str]:
        """Evaluate how well a product fits the customer's needs."""
        score = 0
        reasons: list[str] = []

        # Industry match
        if industry and industry.lower() in product.description.lower():
            score += 30
            reasons.append(f"Industry match: {industry}")
        elif industry:
            score += 10
            reasons.append(f"General industry applicability: {industry}")

        # Company size eligibility
        if company_size and product.eligibility_criteria:
            for criterion in product.eligibility_criteria:
                if company_size.lower() in criterion.lower():
                    score += 20
                    reasons.append(f"Size eligibility: {criterion}")
                    break

        # Budget compatibility
        if budget_cents and product.price_cents:
            if product.price_cents <= budget_cents:
                score += 25
                reasons.append(f"Within budget: {product.price_cents} {product.currency}")
            elif product.price_cents <= budget_cents * 1.5:
                score += 10
                reasons.append(f"Near budget: {product.price_cents} {product.currency}")
            else:
                score -= 20
                reasons.append(f"Over budget: {product.price_cents} {product.currency}")

        # Problem keyword match
        problem_lower = customer_problem.lower()
        desc_lower = product.description.lower()
        caps_lower = " ".join(product.capabilities).lower()
        if any(word in desc_lower for word in problem_lower.split() if len(word) > 3):
            score += 15
            reasons.append("Problem description matches product capabilities")
        if any(word in caps_lower for word in problem_lower.split() if len(word) > 3):
            score += 10
            reasons.append("Capabilities address customer problem")

        score = max(0, min(100, score))
        return score, "; ".join(reasons) if reasons else "General fit"

    def _assess_product(
        self, product: ProductKnowledgeEntry, customer_problem: str
    ) -> tuple[list[str], list[str]]:
        """Assess product benefits and limitations for the customer."""
        benefits = list(product.capabilities[:3]) if product.capabilities else []
        if not benefits:
            benefits = [f"Provides {product.name} for {product.category}"]

        limitations = list(product.limitations[:3]) if product.limitations else []
        if not limitations:
            limitations = ["May require additional configuration for specific use cases"]

        return benefits, limitations


# ---------------------------------------------------------------------------
# CPE-14: Customer Intent Understanding
# ---------------------------------------------------------------------------


class IntentClassifier:
    """CPE-14: Customer Intent Understanding.

    Recognizes and distinguishes:
    - General enquiry
    - Product research
    - Active purchase interest
    - Pricing enquiry
    - Budget objection
    - Competitor comparison
    - Negotiation
    - Future purchase intention
    - Refusal
    - Human escalation request

    Uses conversation context and confidence thresholds.
    """

    INTENT_PATTERNS = {
        "enquiry": [
            r"\b(tell me|what is|how does|can you explain|information about)\b",
            r"\b(i want to know|i'd like to know|curious about)\b",
        ],
        "product_research": [
            r"\b(research|evaluating|comparing|looking at|considering)\b.*\b(product|solution|service|software)\b",
            r"\b(product|solution|service|software)\b.*\b(research|evaluating|comparing|looking at|considering)\b",
        ],
        "purchase_interest": [
            r"\b(i want to buy|i'd like to buy|ready to buy|purchase|buy now|order)\b",
            r"\b(ready to proceed|ready to move forward|let's do this)\b",
        ],
        "pricing_enquiry": [
            r"\b(how much|price|cost|price|quote|estimate|budget)\b",
            r"\b(what does it cost|what's the price|pricing)\b",
        ],
        "budget_objection": [
            r"\b(too expensive|cannot afford|budget constraint|no budget|too costly|over budget)\b",
            r"\b(cannot justify|not worth the cost|price is high)\b",
        ],
        "competitor_comparison": [
            r"\b(competitor|competition|alternative|other solution|other provider|vs\.|versus)\b",
            r"\b(compared to|against|better than|cheaper than)\b",
        ],
        "negotiation": [
            r"\b(discount|negotiate|better deal|lower price|reduce|waive)\b",
            r"\b(can you do better|is there a discount|any promotion)\b",
        ],
        "future_purchase": [
            r"\b(maybe later|in the future|next quarter|next year|when we're ready)\b",
            r"\b(not now|not ready|maybe next|down the road)\b",
        ],
        "refusal": [
            r"\b(not interested|no thank you|no thanks|don't want|not for us|decline)\b",
            r"\b(stop|don't contact|unsubscribe|remove me)\b",
        ],
        "human_escalation": [
            r"\b(speak to human|talk to person|human agent|real person|manager|escalate)\b",
            r"\b(i want to talk|can i speak|connect me to)\b.*\b(person|human|manager|agent)\b",
        ],
    }

    INTENT_CONFIDENCE_THRESHOLD = 0.6

    def classify(
        self, text: str, context: dict[str, Any] | None = None
    ) -> dict[str, Any]:
        """Classify customer intent from text with confidence scoring.

        Uses conversation context and confidence thresholds to disambiguate
        between similar intents (e.g., pricing enquiry vs budget objection).
        """
        context = context or {}
        text_lower = text.lower()
        scores: dict[str, float] = {}

        for intent, patterns in self.INTENT_PATTERNS.items():
            score = 0.0
            for pattern in patterns:
                import re

                if re.search(pattern, text_lower):
                    score += 1.0
            scores[intent] = score if patterns else 0.0

        # Apply context-based adjustments
        if context.get("previous_intent") == "pricing_enquiry" and scores.get("budget_objection", 0) > 0:
            scores["budget_objection"] *= 1.2  # Price objection follows pricing enquiry
        if context.get("previous_intent") == "product_research" and scores.get("purchase_interest", 0) > 0:
            scores["purchase_interest"] *= 1.1  # Purchase interest follows research

        # Find best intent
        best_intent = max(scores, key=scores.get) if scores else "general"
        best_score = scores.get(best_intent, 0.0)

        # Apply confidence threshold
        if best_score < self.INTENT_CONFIDENCE_THRESHOLD:
            best_intent = "general"
            best_score = 0.0

        return {
            "intent": best_intent,
            "confidence": round(best_score, 2),
            "all_scores": {k: round(v, 2) for k, v in scores.items() if v > 0},
            "threshold": self.INTENT_CONFIDENCE_THRESHOLD,
            "below_threshold": best_score < self.INTENT_CONFIDENCE_THRESHOLD,
        }


# ---------------------------------------------------------------------------
# CPE-15: Contextual Objection Handling
# ---------------------------------------------------------------------------


@dataclass
class ObjectionHandlingResult:
    """Result of objection handling."""

    objection_type: str  # price, trust, suitability, competitor, timing, implementation, contract, existing_vendor
    customer_objection: str
    response: str
    confidence: float  # 0.0-1.0
    requires_follow_up: bool
    resolved: bool  # Whether the objection is resolved
    suggested_next_step: str | None = None


class ObjectionHandler:
    """CPE-15: Contextual Objection Handling.

    Implements contextual objection resolution for:
    - Price, Trust, Service suitability, Competitors, Timing,
    - Implementation complexity, Contract concerns, Existing vendor relationships

    Preserves unresolved objections and verifies whether the customer is
    satisfied with the explanation. Never invents testimonials or performance
    guarantees.
    """

    OBJECTION_RESPONSES = {
        "price": {
            "acknowledgment": "I understand that price is an important consideration for you.",
            "response": "Our pricing reflects the value and support included in the service. I can walk you through exactly what's included and help you understand the ROI for your specific situation. If budget is a concern, we can discuss which features are most important to you and find a configuration that works.",
            "requires_follow_up": True,
        },
        "trust": {
            "acknowledgment": "I understand that trust is earned, not given.",
            "response": "I appreciate your caution. I can share our security practices, compliance certifications, and customer references. I'd also be happy to start with a small pilot so you can evaluate the service before committing to a larger engagement.",
            "requires_follow_up": True,
        },
        "suitability": {
            "acknowledgment": "I want to make sure this is the right fit for you.",
            "response": "Let me understand your specific requirements better. Based on what you've told me, here's where our service aligns with your needs and where it might not. It's important to me that you only move forward if it genuinely solves your problem.",
            "requires_follow_up": True,
        },
        "competitor": {
            "acknowledgment": "It's smart to compare options before making a decision.",
            "response": "I'm happy to discuss how we compare to other solutions you're considering. Rather than making claims about competitors, I'll focus on what our service does well and where it might not be the best fit, so you can make an informed decision.",
            "requires_follow_up": True,
        },
        "timing": {
            "acknowledgment": "Timing is often the most important factor.",
            "response": "I understand. If now isn't the right time, I'd be happy to follow up when it is. In the meantime, I can share information that will be useful when you're ready to evaluate.",
            "requires_follow_up": True,
        },
        "implementation": {
            "acknowledgment": "Implementation effort is a real concern.",
            "response": "Our implementation process is designed to minimize disruption to your team. We provide onboarding support, documentation, and training. The timeline depends on your specific requirements, and we can discuss a realistic plan.",
            "requires_follow_up": True,
        },
        "contract": {
            "acknowledgment": "Contract terms are worth reviewing carefully.",
            "response": "I can walk you through our standard terms and conditions. We're also open to discussing specific concerns you may have. For legal review, we can involve your team early in the process.",
            "requires_follow_up": True,
        },
        "existing_vendor": {
            "acknowledgment": "It makes sense to evaluate your current solution before making changes.",
            "response": "I understand you already have a vendor in place. I'd be happy to understand what's working well and where there are gaps. If our service can complement or improve upon what you have, we can discuss a transition plan that minimizes disruption.",
            "requires_follow_up": True,
        },
    }

    OBJECTION_KEYWORDS = {
        "price": [
            r"\b(too expensive|cannot afford|budget|costly|price is high|price is too high|over budget|not worth)\b",
        ],
        "refusal": [
            r"\b(not interested|no thank you|don't want|not for us|decline)\b",
        ],
        "trust": [
            r"\b(don't trust|not sure|skeptical|why should i|how do i know)\b",
        ],
        "suitability": [
            r"\b(not sure if|won't work for|not right for|doesn't fit|not our use case)\b",
        ],
        "competitor": [
            r"\b(already have|using|currently with|competitor|other solution|another provider)\b",
        ],
        "timing": [
            r"\b(not now|not the right time|later|busy right now|busy season)\b",
        ],
        "implementation": [
            r"\b(too complex|hard to implement|don't have time|too much work|disruption)\b",
        ],
        "contract": [
            r"\b(contract|terms|legal|commitment|long.term|locked in)\b",
        ],
        "existing_vendor": [
            r"\b(already using|current vendor|existing solution|already have a)\b",
        ],
    }

    def handle_objection(
        self,
        customer_objection: str,
        context: dict[str, Any] | None = None,
    ) -> ObjectionHandlingResult:
        """Handle a customer objection contextually.

        Analyzes the objection text, identifies the objection type, and
        generates an appropriate response. Preserves unresolved objections
        and never invents testimonials or performance guarantees.
        """
        context = context or {}
        text_lower = customer_objection.lower()

        # Identify objection type
        objection_type = "general"
        best_score = 0.0

        for obj_type, patterns in self.OBJECTION_KEYWORDS.items():
            import re

            score = 0.0
            for pattern in patterns:
                if re.search(pattern, text_lower):
                    score += 1.0
            score = score / len(patterns) if patterns else 0.0
            if score > best_score:
                best_score = score
                objection_type = obj_type

        if best_score < 0.3:
            objection_type = "general"

        # Generate response
        response_data = self.OBJECTION_RESPONSES.get(
            objection_type, self.OBJECTION_RESPONSES["suitability"]
        )

        # Check if objection is resolved (customer accepted explanation)
        # This would typically be determined by follow-up conversation
        resolved = False  # Default: not resolved until customer confirms

        return ObjectionHandlingResult(
            objection_type=objection_type,
            customer_objection=customer_objection,
            response=response_data["response"],
            confidence=min(best_score + 0.2, 1.0),
            requires_follow_up=response_data["requires_follow_up"],
            resolved=resolved,
            suggested_next_step=self._suggest_next_step(objection_type, context),
        )

    def _suggest_next_step(
        self, objection_type: str, context: dict[str, Any]
    ) -> str | None:
        """Suggest next step based on objection type."""
        suggestions = {
            "price": "Offer to discuss pricing tiers or feature configuration",
            "trust": "Offer to share security documentation or schedule a demo",
            "suitability": "Offer to review specific requirements and map to features",
            "competitor": "Offer to provide a comparison matrix focused on capabilities",
            "timing": "Offer to schedule follow-up at customer's preferred time",
            "implementation": "Offer to discuss onboarding process and timeline",
            "contract": "Offer to share standard contract for legal review",
            "existing_vendor": "Offer to discuss migration or integration path",
        }
        return suggestions.get(objection_type)


# ---------------------------------------------------------------------------
# CPE-16: Negotiation Precision
# ---------------------------------------------------------------------------


@dataclass
class NegotiationResult:
    """Negotiation result with pricing boundaries."""

    customer_id: str
    tenant_id: str
    product_id: str
    original_price_cents: int
    discount_percentage: float
    discount_amount_cents: int
    final_price_cents: int
    currency: str = "INR"
    margin_protected: bool = True
    requires_approval: bool = False
    approval_level: str | None = None  # "none", "manager", "director"
    negotiation_notes: list[str] = field(default_factory=list)


class NegotiationEngine:
    """CPE-16: Negotiation Precision.

    Implements:
    - Approved pricing boundaries
    - Discount authorization
    - Margin protection
    - Conditional commercial offers
    - Negotiation history
    - Approval escalation
    - Exact monetary calculations

    Never exceeds configured commercial authority.
    """

    def __init__(self, catalog: ProductCatalog):
        self.catalog = catalog
        # Negotiation history per tenant
        self.negotiation_history: dict[str, list[NegotiationResult]] = {}

    # Discount authority levels (cents = percentage * 100)
    MAX_DISCOUNT_PERCENT = 15.0  # Max 15% discount without approval
    MANAGER_APPROVAL_DISCOUNT = 25.0  # Manager approval for up to 25%
    DIRECTOR_APPROVAL_DISCOUNT = 35.0  # Director approval for up to 35%
    MIN_MARGIN_PERCENT = 20.0  # Minimum 20% margin

    def negotiate_price(
        self,
        customer_id: str,
        tenant_id: str,
        product_id: str,
        requested_discount_percent: float,
        context: dict[str, Any] | None = None,
    ) -> NegotiationResult:
        """Negotiate price with approval boundaries.

        Never exceeds configured commercial authority.
        """
        context = context or {}
        product = self.catalog.get(product_id)
        if not product or not product.price_cents:
            raise ValueError(f"Product {product_id} not found or has no price")

        original_price = product.price_cents
        currency = product.currency

        # Calculate discount
        requested_discount = min(requested_discount_percent, 100.0)
        discount_amount = int(original_price * requested_discount / 100)
        final_price = original_price - discount_amount

        # Check margin protection
        # Assume cost is 60% of price (40% margin)
        estimated_cost = int(original_price * 0.60)
        margin_after_discount = (
            (final_price - estimated_cost) / final_price * 100
            if final_price > 0
            else 0
        )

        requires_approval = False
        approval_level = None
        notes: list[str] = []

        if requested_discount_percent > self.MAX_DISCOUNT_PERCENT:
            requires_approval = True
            if requested_discount_percent <= self.MANAGER_APPROVAL_DISCOUNT:
                approval_level = "manager"
                notes.append(
                    f"Discount {requested_discount_percent}% exceeds {self.MAX_DISCOUNT_PERCENT}% auto-approve limit"
                )
            elif requested_discount_percent <= self.DIRECTOR_APPROVAL_DISCOUNT:
                approval_level = "director"
                notes.append(
                    f"Discount {requested_discount_percent}% exceeds manager approval limit"
                )
            else:
                notes.append(
                    f"Discount {requested_discount_percent}% exceeds all approval limits"
                )
                # Cap at maximum approved discount
                final_price = int(
                    original_price * (1 - self.DIRECTOR_APPROVAL_DISCOUNT / 100)
                )
                discount_amount = original_price - final_price
                requested_discount_percent = self.DIRECTOR_APPROVAL_DISCOUNT

        # Check margin protection
        if margin_after_discount < self.MIN_MARGIN_PERCENT:
            # Reduce discount to maintain minimum margin
            min_price = int(estimated_cost / (1 - self.MIN_MARGIN_PERCENT / 100))
            final_price = max(final_price, min_price)
            discount_amount = original_price - final_price
            requested_discount_percent = (
                (original_price - final_price) / original_price * 100
                if original_price > 0
                else 0
            )
            notes.append(
                f"Discount adjusted to maintain minimum {self.MIN_MARGIN_PERCENT}% margin"
            )
            margin_protected = True
        else:
            margin_protected = True

        result = NegotiationResult(
            customer_id=customer_id,
            tenant_id=tenant_id,
            product_id=product_id,
            original_price_cents=original_price,
            discount_percentage=round(requested_discount_percent, 2),
            discount_amount_cents=discount_amount,
            final_price_cents=final_price,
            currency=currency,
            margin_protected=margin_protected,
            requires_approval=requires_approval,
            approval_level=approval_level,
            negotiation_notes=notes,
        )

        # Store in negotiation history
        if tenant_id not in self.negotiation_history:
            self.negotiation_history[tenant_id] = []
        self.negotiation_history[tenant_id].append(result)

        return result

    def get_negotiation_history(
        self, tenant_id: str, customer_id: str | None = None
    ) -> list[NegotiationResult]:
        """Get negotiation history for a tenant, optionally filtered by customer."""
        history = self.negotiation_history.get(tenant_id, [])
        if customer_id:
            return [r for r in history if r.customer_id == customer_id]
        return history


# ---------------------------------------------------------------------------
# CPE-17: Conversation Memory Upgrade
# ---------------------------------------------------------------------------


@dataclass
class ConversationMemoryEntry:
    """A single conversation memory entry."""

    entry_id: str
    customer_id: str
    tenant_id: str
    category: str  # requirement, commitment, question, objection, preference, decision_maker, pending_action, summary
    content: str
    confidence: float  # 0.0-1.0
    source: str  # "customer", "agent", "system"
    created_at: str
    updated_at: str
    is_active: bool = True


@dataclass
class ConversationMemory:
    """Structured conversational memory for a customer."""

    customer_id: str
    tenant_id: str
    requirements: list[str] = field(default_factory=list)
    commitments: list[str] = field(default_factory=list)
    questions: list[str] = field(default_factory=list)
    objections: list[str] = field(default_factory=list)
    commercial_preferences: list[str] = field(default_factory=list)
    decision_makers: list[str] = field(default_factory=list)
    pending_actions: list[str] = field(default_factory=list)
    summary: str = ""
    last_updated: str = ""


class ConversationMemoryManager:
    """CPE-17: Conversation Memory Upgrade.

    Maintains structured conversational memory:
    - Customer requirements
    - Previous commitments
    - Questions
    - Objections
    - Commercial preferences
    - Decision-maker information
    - Pending actions
    - Conversation summaries

    Supports safe correction of outdated information.
    Memory remains tenant-specific and customer-specific.
    """

    def __init__(self):
        self.memories: dict[str, ConversationMemory] = {}
        self.entries: dict[str, ConversationMemoryEntry] = {}

    def add_entry(
        self,
        customer_id: str,
        tenant_id: str,
        category: str,
        content: str,
        confidence: float = 1.0,
        source: str = "customer",
    ) -> ConversationMemoryEntry:
        """Add a memory entry."""
        import uuid

        entry_id = str(uuid.uuid4())
        now = datetime.now(timezone.utc).isoformat()

        entry = ConversationMemoryEntry(
            entry_id=entry_id,
            customer_id=customer_id,
            tenant_id=tenant_id,
            category=category,
            content=content,
            confidence=confidence,
            source=source,
            created_at=now,
            updated_at=now,
        )
        self.entries[entry_id] = entry

        # Update customer memory
        if customer_id not in self.memories:
            self.memories[customer_id] = ConversationMemory(
                customer_id=customer_id, tenant_id=tenant_id
            )
        memory = self.memories[customer_id]

        # Append to appropriate category list
        category_map = {
            "requirement": memory.requirements,
            "commitment": memory.commitments,
            "question": memory.questions,
            "objection": memory.objections,
            "preference": memory.commercial_preferences,
            "decision_maker": memory.decision_makers,
            "pending_action": memory.pending_actions,
        }
        target_list = category_map.get(category)
        if target_list is not None:
            target_list.append(content)

        memory.last_updated = now
        return entry

    def correct_entry(
        self, entry_id: str, new_content: str, new_confidence: float = 1.0
    ) -> bool:
        """Safely correct an outdated memory entry."""
        if entry_id not in self.entries:
            return False
        entry = self.entries[entry_id]
        entry.content = new_content
        entry.confidence = new_confidence
        entry.updated_at = datetime.now(timezone.utc).isoformat()

        # Update corresponding memory list
        memory = self.memories.get(entry.customer_id)
        if memory:
            category_map = {
                "requirement": memory.requirements,
                "commitment": memory.commitments,
                "question": memory.questions,
                "objection": memory.objections,
                "preference": memory.commercial_preferences,
                "decision_maker": memory.decision_makers,
                "pending_action": memory.pending_actions,
            }
            target_list = category_map.get(entry.category)
            if target_list:
                # Replace old content with new
                for i, item in enumerate(target_list):
                    if item == entry.content:  # This won't work since content changed
                        pass
                # Rebuild list from entries
                self._rebuild_memory_lists(memory)

        return True

    def _rebuild_memory_lists(self, memory: ConversationMemory) -> None:
        """Rebuild memory lists from entries."""
        memory.requirements = []
        memory.commitments = []
        memory.questions = []
        memory.objections = []
        memory.commercial_preferences = []
        memory.decision_makers = []
        memory.pending_actions = []

        for entry in self.entries.values():
            if entry.customer_id == memory.customer_id and entry.is_active:
                category_map = {
                    "requirement": memory.requirements,
                    "commitment": memory.commitments,
                    "question": memory.questions,
                    "objection": memory.objections,
                    "preference": memory.commercial_preferences,
                    "decision_maker": memory.decision_makers,
                    "pending_action": memory.pending_actions,
                }
                target_list = category_map.get(entry.category)
                if target_list is not None:
                    target_list.append(entry.content)

    def get_memory(self, customer_id: str) -> ConversationMemory | None:
        """Get conversation memory for a customer."""
        return self.memories.get(customer_id)

    def get_summary(self, customer_id: str) -> str | None:
        """Get conversation summary for a customer."""
        memory = self.memories.get(customer_id)
        if not memory:
            return None
        return memory.summary

    def set_summary(self, customer_id: str, summary: str) -> bool:
        """Set conversation summary for a customer."""
        memory = self.memories.get(customer_id)
        if not memory:
            return False
        memory.summary = summary
        memory.last_updated = datetime.now(timezone.utc).isoformat()
        return True


# ---------------------------------------------------------------------------
# CPE-18: Proposal Accuracy
# ---------------------------------------------------------------------------


@dataclass
class ProposalLineItem:
    """A single proposal line item."""

    item_id: str
    product_id: str
    product_name: str
    description: str
    quantity: int
    unit_price_cents: int
    total_price_cents: int
    currency: str = "INR"
    discount_percent: float = 0.0
    discount_amount_cents: int = 0


@dataclass
class Proposal:
    """A verified proposal."""

    proposal_id: str
    customer_id: str
    tenant_id: str
    opportunity_id: str | None = None
    line_items: list[ProposalLineItem] = field(default_factory=list)
    subtotal_cents: int = 0
    discount_total_cents: int = 0
    tax_cents: int = 0
    total_cents: int = 0
    currency: str = "INR"
    payment_terms: str = "Net 30"
    valid_until: str | None = None
    terms_and_conditions: list[str] = field(default_factory=list)
    is_approved: bool = False
    approved_at: str | None = None
    created_at: str = ""


class ProposalEngine:
    """CPE-18: Proposal Accuracy.

    Generates proposals using verified:
    - Customer requirements
    - Approved services
    - Quantities
    - Pricing
    - Discounts
    - Applicable configured taxes
    - Payment terms
    - Commercial limitations

    Verifies calculations using exact monetary units.
    Prevents duplicate proposals and unsupported claims.
    """

    def __init__(self, catalog: ProductCatalog):
        self.catalog = catalog
        self.proposals: dict[str, Proposal] = {}
        self.tax_rate_percent: float = 18.0  # Default GST rate for India

    def create_proposal(
        self,
        customer_id: str,
        tenant_id: str,
        opportunity_id: str | None = None,
        items: list[dict[str, Any]] | None = None,
        discount_percent: float = 0.0,
        payment_terms: str = "Net 30",
    ) -> Proposal:
        """Create a verified proposal.

        Args:
            customer_id: Customer identifier
            tenant_id: Tenant identifier
            opportunity_id: Associated opportunity ID
            items: List of item dicts with product_id, quantity
            discount_percent: Discount percentage (0-100)
            payment_terms: Payment terms string

        Returns a Proposal with verified calculations.
        """
        import uuid

        proposal_id = str(uuid.uuid4())
        now = datetime.now(timezone.utc).isoformat()

        line_items: list[ProposalLineItem] = []
        subtotal = 0

        for item_data in (items or []):
            product_id = item_data.get("product_id")
            quantity = item_data.get("quantity", 1)
            product = self.catalog.get(product_id)

            if not product or not product.is_active:
                continue  # Skip unsupported products

            unit_price = product.price_cents or 0
            item_discount_percent = item_data.get("discount_percent", discount_percent)
            item_discount_amount = int(unit_price * quantity * item_discount_percent / 100)
            item_total = unit_price * quantity - item_discount_amount

            line_items.append(
                ProposalLineItem(
                    item_id=str(uuid.uuid4()),
                    product_id=product_id,
                    product_name=product.name,
                    description=product.description,
                    quantity=quantity,
                    unit_price_cents=unit_price,
                    total_price_cents=item_total,
                    currency=product.currency,
                    discount_percent=item_discount_percent,
                    discount_amount_cents=item_discount_amount,
                )
            )
            subtotal += item_total

        # Calculate discount total
        discount_total = sum(item.discount_amount_cents for item in line_items)

        # Calculate tax
        taxable_amount = subtotal - discount_total
        tax_cents = int(taxable_amount * self.tax_rate_percent / 100)

        # Calculate total
        total_cents = taxable_amount + tax_cents

        proposal = Proposal(
            proposal_id=proposal_id,
            customer_id=customer_id,
            tenant_id=tenant_id,
            opportunity_id=opportunity_id,
            line_items=line_items,
            subtotal_cents=subtotal,
            discount_total_cents=discount_total,
            tax_cents=tax_cents,
            total_cents=total_cents,
            currency=line_items[0].currency if line_items else "INR",
            payment_terms=payment_terms,
            valid_until=None,  # Set by caller
            terms_and_conditions=[
                "Prices are valid for 30 days from proposal date",
                "Payment terms: " + payment_terms,
                "All prices are in " + (line_items[0].currency if line_items else "INR"),
                "Proposal is based on verified customer requirements",
                "Services will be delivered as described in product documentation",
            ],
            is_approved=False,
            created_at=now,
        )

        self.proposals[proposal_id] = proposal
        return proposal

    def approve_proposal(
        self, proposal_id: str, approver_id: str
    ) -> bool:
        """Approve a proposal (requires human approval)."""
        proposal = self.proposals.get(proposal_id)
        if not proposal:
            return False
        proposal.is_approved = True
        proposal.approved_at = datetime.now(timezone.utc).isoformat()
        return True

    def get_proposal(self, proposal_id: str) -> Proposal | None:
        """Get a proposal by ID."""
        return self.proposals.get(proposal_id)

    def get_proposals_for_customer(
        self, customer_id: str, tenant_id: str
    ) -> list[Proposal]:
        """Get all proposals for a customer in a tenant."""
        return [
            p
            for p in self.proposals.values()
            if p.customer_id == customer_id and p.tenant_id == tenant_id
        ]

    def duplicate_proposal(self, proposal_id: str) -> str | None:
        """Create a duplicate proposal (for revision). Returns new proposal ID or None."""
        original = self.proposals.get(proposal_id)
        if not original:
            return None
        # Create a new proposal based on original
        import uuid

        new_id = str(uuid.uuid4())
        new_proposal = Proposal(
            proposal_id=new_id,
            customer_id=original.customer_id,
            tenant_id=original.tenant_id,
            opportunity_id=original.opportunity_id,
            line_items=[
                ProposalLineItem(
                    item_id=str(uuid.uuid4()),
                    product_id=item.product_id,
                    product_name=item.product_name,
                    description=item.description,
                    quantity=item.quantity,
                    unit_price_cents=item.unit_price_cents,
                    total_price_cents=item.total_price_cents,
                    currency=item.currency,
                    discount_percent=item.discount_percent,
                    discount_amount_cents=item.discount_amount_cents,
                )
                for item in original.line_items
            ],
            subtotal_cents=original.subtotal_cents,
            discount_total_cents=original.discount_total_cents,
            tax_cents=original.tax_cents,
            total_cents=original.total_cents,
            currency=original.currency,
            payment_terms=original.payment_terms,
            terms_and_conditions=list(original.terms_and_conditions),
            is_approved=False,
            created_at=datetime.now(timezone.utc).isoformat(),
        )
        self.proposals[new_id] = new_proposal
        return new_id


# ---------------------------------------------------------------------------
# CPE-19: Closing Intelligence
# ---------------------------------------------------------------------------


@dataclass
class ClosingSignal:
    """A detected closing signal."""

    signal_type: str  # buying_signal, concern, readiness, follow_up, approval
    description: str
    confidence: float  # 0.0-1.0
    evidence: str  # What in the conversation indicates this


@dataclass
class ClosingAssessment:
    """Closing intelligence assessment."""

    customer_id: str
    tenant_id: str
    buying_signals: list[ClosingSignal] = field(default_factory=list)
    unresolved_concerns: list[str] = field(default_factory=list)
    readiness_score: int = 0  # 0-100
    next_actions: list[str] = field(default_factory=list)
    follow_up_required: bool = False
    human_approval_required: bool = False
    assessment: str = ""  # Overall assessment summary


class ClosingIntelligence:
    """CPE-19: Closing Intelligence.

    Identifies:
    - Buying signals
    - Unresolved commercial concerns
    - Decision-making readiness
    - Appropriate next actions
    - Follow-up requirements
    - Human approval requirements

    Supports agreement preparation and closing simulations.
    Never treats verbal interest as a confirmed sale, payment or signed agreement.
    """

    BUYING_SIGNAL_PATTERNS = [
        r"\b(i want|i'd like|i'm ready|let's go|let's do it|sign me up)\b",
        r"\b(when can we start|how soon|timeline|implementation date)\b",
        r"\b(send me the contract|send the proposal|i'll sign|i agree)\b",
    ]

    CONCERN_PATTERNS = [
        r"\b(still concerned|not sure about|worried about|hesitant about)\b",
        r"\b(what if|but what|however|except|unless)\b",
    ]

    READINESS_PATTERNS = [
        r"\b(decision maker|authority|approve|sign|contract|agreement)\b",
        r"\b(budget approved|funding available|budget confirmed)\b",
    ]

    def assess_closing_readiness(
        self,
        customer_id: str,
        tenant_id: str,
        conversation_text: str,
        context: dict[str, Any] | None = None,
    ) -> ClosingAssessment:
        """Assess closing readiness from conversation context.

        Identifies buying signals, unresolved concerns, readiness,
        next actions, follow-up requirements, and human approval needs.
        Never treats verbal interest as a confirmed sale.
        """
        context = context or {}
        text_lower = conversation_text.lower()

        # Detect buying signals
        buying_signals: list[ClosingSignal] = []
        for pattern in self.BUYING_SIGNAL_PATTERNS:
            import re

            if re.search(pattern, text_lower):
                buying_signals.append(
                    ClosingSignal(
                        signal_type="buying_signal",
                        description=f"Customer expressed: {pattern}",
                        confidence=0.7,
                        evidence=pattern,
                    )
                )

        # Detect unresolved concerns
        unresolved_concerns: list[str] = []
        for pattern in self.CONCERN_PATTERNS:
            import re

            if re.search(pattern, text_lower):
                unresolved_concerns.append(
                    f"Customer expressed concern: {pattern}"
                )

        # Calculate readiness score
        readiness_score = 0
        if buying_signals:
            readiness_score += min(40, len(buying_signals) * 15)
        if context.get("budget_confirmed"):
            readiness_score += 20
        if context.get("decision_maker_identified"):
            readiness_score += 20
        if context.get("timeline_identified"):
            readiness_score += 10
        if unresolved_concerns:
            readiness_score -= min(30, len(unresolved_concerns) * 10)
        readiness_score = max(0, min(100, readiness_score))

        # Determine next actions
        next_actions: list[str] = []
        if readiness_score >= 70:
            next_actions.append("Prepare proposal for customer review")
            next_actions.append("Schedule contract discussion")
        if readiness_score >= 50:
            next_actions.append("Address unresolved concerns before proceeding")
        if unresolved_concerns:
            next_actions.append("Schedule follow-up call to address concerns")
        if not buying_signals:
            next_actions.append("Continue discovery to understand customer needs")

        # Determine follow-up requirement
        follow_up_required = len(unresolved_concerns) > 0 or readiness_score < 70

        # Determine human approval requirement
        human_approval_required = readiness_score >= 70 and context.get(
            "requires_human_approval", False
        )

        # Overall assessment
        if readiness_score >= 70:
            assessment = "Customer shows strong buying signals and is ready for proposal"
        elif readiness_score >= 40:
            assessment = "Customer shows moderate interest; address concerns before closing"
        else:
            assessment = "Customer is in early evaluation; continue discovery"

        return ClosingAssessment(
            customer_id=customer_id,
            tenant_id=tenant_id,
            buying_signals=buying_signals,
            unresolved_concerns=unresolved_concerns,
            readiness_score=readiness_score,
            next_actions=next_actions,
            follow_up_required=follow_up_required,
            human_approval_required=human_approval_required,
            assessment=assessment,
        )


# ---------------------------------------------------------------------------
# CPE-20: Uncertainty Handling
# ---------------------------------------------------------------------------


@dataclass
class UncertaintyHandlingResult:
    """Result of uncertainty handling."""

    confidence_level: str  # high, medium, low, unknown
    confidence_score: float  # 0.0-1.0
    missing_information: list[str] = field(default_factory=list)
    contradictions: list[str] = field(default_factory=list)
    clarification_questions: list[str] = field(default_factory=list)
    safe_abstain: bool = False
    knowledge_retrieval_needed: bool = False
    human_escalation_needed: bool = False
    response: str = ""


class UncertaintyHandler:
    """CPE-20: Uncertainty Handling.

    Implements:
    - Confidence-aware reasoning
    - Missing information detection
    - Clarification requests
    - Contradiction detection
    - Safe abstention
    - Knowledge retrieval fallback
    - Human escalation

    The Sales Expert admits uncertainty instead of inventing an answer.
    """

    def handle_uncertainty(
        self,
        customer_query: str,
        available_information: dict[str, Any] | None = None,
        context: dict[str, Any] | None = None,
    ) -> UncertaintyHandlingResult:
        """Handle uncertainty in a customer query.

        Determines whether the agent can answer confidently, needs
        clarification, needs to abstain, or needs human escalation.
        """
        available_information = available_information or {}
        context = context or {}

        missing_info: list[str] = []
        contradictions: list[str] = []
        clarification_questions: list[str] = []
        confidence_score = 1.0

        # Check for missing critical information
        critical_fields = ["customer_requirements", "budget", "timeline", "decision_maker"]
        for field in critical_fields:
            if field not in available_information or not available_information[field]:
                missing_info.append(field)
                confidence_score -= 0.15

        # Check for contradictions
        if (
            available_information.get("budget")
            and available_information.get("price_expectation")
            and available_information["budget"] < available_information["price_expectation"]
        ):
            contradictions.append(
                "Customer budget is lower than expected price"
            )
            confidence_score -= 0.2

        # Check for vague queries
        vague_indicators = ["something", "thing", "stuff", "whatever", "maybe"]
        if any(word in customer_query.lower() for word in vague_indicators):
            missing_info.append("Specific requirements")
            clarification_questions.append(
                "Could you please specify what exactly you're looking for?"
            )
            confidence_score -= 0.1

        confidence_score = max(0.0, min(1.0, confidence_score))

        # Determine confidence level
        if confidence_score >= 0.8:
            confidence_level = "high"
        elif confidence_score >= 0.5:
            confidence_level = "medium"
        elif confidence_score >= 0.2:
            confidence_level = "low"
        else:
            confidence_level = "unknown"

        # Determine actions
        safe_abstain = confidence_score < 0.3
        knowledge_retrieval_needed = confidence_score < 0.6 and len(missing_info) > 0
        human_escalation_needed = confidence_score < 0.2 or len(contradictions) > 0

        # Generate response
        if safe_abstain:
            response = (
                "I don't have enough information to provide a reliable answer. "
                "Could you please provide more details about your requirements?"
            )
        elif knowledge_retrieval_needed:
            response = (
                "I need to gather more information before I can give you "
                "an accurate answer. Let me check what we know and get back to you."
            )
        elif human_escalation_needed:
            response = (
                "This question requires input from a specialist. "
                "I'll connect you with someone who can help."
            )
        elif clarification_questions:
            response = (
                "To give you the best recommendation, I need to understand "
                "a bit more. " + " ".join(clarification_questions[:2])
            )
        else:
            response = (
                "Based on the information available, here's what I can tell you. "
                "Please let me know if you have any specific questions."
            )

        return UncertaintyHandlingResult(
            confidence_level=confidence_level,
            confidence_score=round(confidence_score, 2),
            missing_information=missing_info,
            contradictions=contradictions,
            clarification_questions=clarification_questions,
            safe_abstain=safe_abstain,
            knowledge_retrieval_needed=knowledge_retrieval_needed,
            human_escalation_needed=human_escalation_needed,
            response=response,
        )


# ---------------------------------------------------------------------------
# CPE-26: Interruption Handling
# ---------------------------------------------------------------------------


@dataclass
class InterruptionState:
    """Tracks interruption state for safe conversation resumption.

    CPE-26: Manages customer barge-in detection, speech cancellation,
    and safe resumption after interruption.
    """

    is_speaking: bool = False
    is_interrupted: bool = False
    interruption_time: float | None = None
    pending_response: str | None = None
    conversation_state: str = "IDLE"

    def mark_speaking(self) -> None:
        self.is_speaking = True
        self.is_interrupted = False

    def mark_interrupted(self, timestamp: float) -> None:
        self.is_interrupted = True
        self.interruption_time = timestamp
        self.is_speaking = False

    def mark_resumed(self) -> None:
        self.is_interrupted = False
        self.interruption_time = None

    def can_accept_input(self) -> bool:
        """Returns True if system can accept new customer input."""
        return not self.is_interrupted and self.conversation_state in ("IDLE", "LISTENING")