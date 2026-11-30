from typing import Any

from pydantic import BaseModel, ConfigDict, Field

PRODUCT_SERVICE_APPROVAL_STATES = ["DRAFT", "REVIEW_REQUIRED", "APPROVED", "ARCHIVED"]
PRODUCT_SERVICE_LIFECYCLE_STATES = ["DRAFT", "REVIEW_REQUIRED", "APPROVED", "ARCHIVED"]


class ClientProductServiceCreate(BaseModel):
    name: str = Field(..., max_length=255)
    category: str = Field(..., max_length=100)
    description: str = Field(..., max_length=5000)
    version: str = Field(default="1.0", max_length=50)
    features: list[str] = Field(default_factory=list)
    approved_benefits: list[str] = Field(default_factory=list)
    target_customers: list[str] = Field(default_factory=list)
    suitable_use_cases: list[str] = Field(default_factory=list)
    eligibility_criteria: list[str] = Field(default_factory=list)
    deliverables: list[str] = Field(default_factory=list)
    exclusions: list[str] = Field(default_factory=list)
    limitations: list[str] = Field(default_factory=list)
    dependencies: list[str] = Field(default_factory=list)
    approved_differentiators: list[str] = Field(default_factory=list)
    approved_faqs: list[Any] = Field(default_factory=list)
    supporting_evidence: list[str] = Field(default_factory=list)
    approved_pricing: float | None = None
    currency: str = Field(default="USD", max_length=10)
    pricing_model: str | None = Field(default=None, max_length=100)
    pricing_conditions: list[str] = Field(default_factory=list)
    package_inclusions: list[str] = Field(default_factory=list)
    package_exclusions: list[str] = Field(default_factory=list)
    minimum_commitment: str | None = None
    payment_terms: str | None = None
    cancellation_terms: str | None = None
    tax_information: str | None = None
    discount_authority: str | None = None
    escalation_rules: list[str] = Field(default_factory=list)


class ClientProductServiceRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    client_company_id: str
    name: str
    category: str
    description: str
    version: str
    features: list[str] = Field(default_factory=list)
    approved_benefits: list[str] = Field(default_factory=list)
    target_customers: list[str] = Field(default_factory=list)
    suitable_use_cases: list[str] = Field(default_factory=list)
    eligibility_criteria: list[str] = Field(default_factory=list)
    deliverables: list[str] = Field(default_factory=list)
    exclusions: list[str] = Field(default_factory=list)
    limitations: list[str] = Field(default_factory=list)
    dependencies: list[str] = Field(default_factory=list)
    approved_differentiators: list[str] = Field(default_factory=list)
    approved_faqs: list[Any] = Field(default_factory=list)
    supporting_evidence: list[str] = Field(default_factory=list)
    approval_status: str
    approved_pricing: float | None = None
    currency: str = "USD"
    pricing_model: str | None = None
    pricing_conditions: list[str] = Field(default_factory=list)
    package_inclusions: list[str] = Field(default_factory=list)
    package_exclusions: list[str] = Field(default_factory=list)
    minimum_commitment: str | None = None
    payment_terms: str | None = None
    cancellation_terms: str | None = None
    tax_information: str | None = None
    discount_authority: str | None = None
    escalation_rules: list[str] = Field(default_factory=list)
    knowledge_lifecycle: str = "DRAFT"
    approved_by: str | None = None
    approved_at: str | None = None
    approval_history: list[Any] = Field(default_factory=list)
    version_history: list[Any] = Field(default_factory=list)
    audit_history: list[Any] = Field(default_factory=list)
    is_active: bool = True
    created_at: str | None = None
    updated_at: str | None = None


class ClientProductServiceUpdate(BaseModel):
    name: str | None = None
    category: str | None = None
    description: str | None = None
    version: str | None = None
    features: list[str] | None = None
    approved_benefits: list[str] | None = None
    target_customers: list[str] | None = None
    suitable_use_cases: list[str] | None = None
    eligibility_criteria: list[str] | None = None
    deliverables: list[str] | None = None
    exclusions: list[str] | None = None
    limitations: list[str] | None = None
    dependencies: list[str] | None = None
    approved_differentiators: list[str] | None = None
    approved_faqs: list[Any] | None = None
    supporting_evidence: list[str] | None = None
    approved_pricing: float | None = None
    currency: str | None = None
    pricing_model: str | None = None
    pricing_conditions: list[str] | None = None
    package_inclusions: list[str] | None = None
    package_exclusions: list[str] | None = None
    minimum_commitment: str | None = None
    payment_terms: str | None = None
    cancellation_terms: str | None = None
    tax_information: str | None = None
    discount_authority: str | None = None
    escalation_rules: list[str] | None = None


class ProductKnowledgeRetrievalResult(BaseModel):
    relevant_products: list[ClientProductServiceRead] = Field(default_factory=list)
    approved_claims: list[str] = Field(default_factory=list)
    evidence_backed_claims: list[dict[str, Any]] = Field(default_factory=list)
    compatibility: dict[str, Any] = Field(default_factory=dict)
    missing_information: list[str] = Field(default_factory=list)
    conflicting_evidence: list[str] = Field(default_factory=list)
    clarification_questions: list[str] = Field(default_factory=list)
    commercial_restrictions: list[str] = Field(default_factory=list)
    human_approval_required: bool = True
    abstention_reason: str | None = None


class PaginatedClientProductService(BaseModel):
    items: list[ClientProductServiceRead]
    total: int
    limit: int
    offset: int