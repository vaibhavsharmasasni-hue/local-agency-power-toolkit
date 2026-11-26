from typing import Any, Dict, List, Optional

from pydantic import BaseModel, ConfigDict, Field


PRODUCT_SERVICE_APPROVAL_STATES = ["DRAFT", "REVIEW_REQUIRED", "APPROVED", "ARCHIVED"]
PRODUCT_SERVICE_LIFECYCLE_STATES = ["DRAFT", "REVIEW_REQUIRED", "APPROVED", "ARCHIVED"]


class ClientProductServiceCreate(BaseModel):
    name: str = Field(..., max_length=255)
    category: str = Field(..., max_length=100)
    description: str = Field(..., max_length=5000)
    version: str = Field(default="1.0", max_length=50)
    features: List[str] = Field(default_factory=list)
    approved_benefits: List[str] = Field(default_factory=list)
    target_customers: List[str] = Field(default_factory=list)
    suitable_use_cases: List[str] = Field(default_factory=list)
    eligibility_criteria: List[str] = Field(default_factory=list)
    deliverables: List[str] = Field(default_factory=list)
    exclusions: List[str] = Field(default_factory=list)
    limitations: List[str] = Field(default_factory=list)
    dependencies: List[str] = Field(default_factory=list)
    approved_differentiators: List[str] = Field(default_factory=list)
    approved_faqs: List[Any] = Field(default_factory=list)
    supporting_evidence: List[str] = Field(default_factory=list)
    approved_pricing: Optional[float] = None
    currency: str = Field(default="USD", max_length=10)
    pricing_model: Optional[str] = Field(default=None, max_length=100)
    pricing_conditions: List[str] = Field(default_factory=list)
    package_inclusions: List[str] = Field(default_factory=list)
    package_exclusions: List[str] = Field(default_factory=list)
    minimum_commitment: Optional[str] = None
    payment_terms: Optional[str] = None
    cancellation_terms: Optional[str] = None
    tax_information: Optional[str] = None
    discount_authority: Optional[str] = None
    escalation_rules: List[str] = Field(default_factory=list)


class ClientProductServiceRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    client_company_id: str
    name: str
    category: str
    description: str
    version: str
    features: List[str] = Field(default_factory=list)
    approved_benefits: List[str] = Field(default_factory=list)
    target_customers: List[str] = Field(default_factory=list)
    suitable_use_cases: List[str] = Field(default_factory=list)
    eligibility_criteria: List[str] = Field(default_factory=list)
    deliverables: List[str] = Field(default_factory=list)
    exclusions: List[str] = Field(default_factory=list)
    limitations: List[str] = Field(default_factory=list)
    dependencies: List[str] = Field(default_factory=list)
    approved_differentiators: List[str] = Field(default_factory=list)
    approved_faqs: List[Any] = Field(default_factory=list)
    supporting_evidence: List[str] = Field(default_factory=list)
    approval_status: str
    approved_pricing: Optional[float] = None
    currency: str = "USD"
    pricing_model: Optional[str] = None
    pricing_conditions: List[str] = Field(default_factory=list)
    package_inclusions: List[str] = Field(default_factory=list)
    package_exclusions: List[str] = Field(default_factory=list)
    minimum_commitment: Optional[str] = None
    payment_terms: Optional[str] = None
    cancellation_terms: Optional[str] = None
    tax_information: Optional[str] = None
    discount_authority: Optional[str] = None
    escalation_rules: List[str] = Field(default_factory=list)
    knowledge_lifecycle: str = "DRAFT"
    approved_by: Optional[str] = None
    approved_at: Optional[str] = None
    approval_history: List[Any] = Field(default_factory=list)
    version_history: List[Any] = Field(default_factory=list)
    audit_history: List[Any] = Field(default_factory=list)
    is_active: bool = True
    created_at: Optional[str] = None
    updated_at: Optional[str] = None


class ClientProductServiceUpdate(BaseModel):
    name: Optional[str] = None
    category: Optional[str] = None
    description: Optional[str] = None
    version: Optional[str] = None
    features: Optional[List[str]] = None
    approved_benefits: Optional[List[str]] = None
    target_customers: Optional[List[str]] = None
    suitable_use_cases: Optional[List[str]] = None
    eligibility_criteria: Optional[List[str]] = None
    deliverables: Optional[List[str]] = None
    exclusions: Optional[List[str]] = None
    limitations: Optional[List[str]] = None
    dependencies: Optional[List[str]] = None
    approved_differentiators: Optional[List[str]] = None
    approved_faqs: Optional[List[Any]] = None
    supporting_evidence: Optional[List[str]] = None
    approved_pricing: Optional[float] = None
    currency: Optional[str] = None
    pricing_model: Optional[str] = None
    pricing_conditions: Optional[List[str]] = None
    package_inclusions: Optional[List[str]] = None
    package_exclusions: Optional[List[str]] = None
    minimum_commitment: Optional[str] = None
    payment_terms: Optional[str] = None
    cancellation_terms: Optional[str] = None
    tax_information: Optional[str] = None
    discount_authority: Optional[str] = None
    escalation_rules: Optional[List[str]] = None


class ProductKnowledgeRetrievalResult(BaseModel):
    relevant_products: List[ClientProductServiceRead] = Field(default_factory=list)
    approved_claims: List[str] = Field(default_factory=list)
    evidence_backed_claims: List[Dict[str, Any]] = Field(default_factory=list)
    compatibility: Dict[str, Any] = Field(default_factory=dict)
    missing_information: List[str] = Field(default_factory=list)
    conflicting_evidence: List[str] = Field(default_factory=list)
    clarification_questions: List[str] = Field(default_factory=list)
    commercial_restrictions: List[str] = Field(default_factory=list)
    human_approval_required: bool = True
    abstention_reason: Optional[str] = None


class PaginatedClientProductService(BaseModel):
    items: List[ClientProductServiceRead]
    total: int
    limit: int
    offset: int