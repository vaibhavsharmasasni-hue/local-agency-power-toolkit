from typing import Any

from pydantic import BaseModel, ConfigDict, Field

NEGOTIATION_REQUEST_TYPES = [
    "PRICE_NEGOTIATION", "DISCOUNT_REQUEST", "BUDGET_MISMATCH",
    "PAYMENT_TERMS_REQUEST", "CONTRACT_TERM_REQUEST", "PACKAGE_CHANGE",
    "QUANTITY_NEGOTIATION", "ADDITIONAL_SERVICE_REQUEST", "UNKNOWN",
]

NEGOTIATION_DISPOSITIONS = [
    "WITHIN_APPROVED_POLICY", "CONDITIONAL_OPTION_AVAILABLE",
    "OUTSIDE_APPROVED_POLICY", "APPROVAL_REQUIRED",
    "INSUFFICIENT_INFORMATION", "NEGOTIATION_TERMINATED",
]

NEGOTIATION_STATUSES = [
    "CUSTOMER_REQUEST", "DRAFT_COUNTEROFFER", "POLICY_EVALUATED",
    "APPROVAL_REQUIRED", "APPROVED_FOR_INTERNAL_USE", "REJECTED",
    "EXPIRED", "SUPERSEDED",
]


class NegotiationPolicyCreate(BaseModel):
    product_service_catalog_id: str | None = None
    base_price_paise: int
    currency: str = "INR"
    pricing_unit: str | None = None
    max_discount_percent: float = 0.0
    min_approved_price_paise: int
    approved_payment_terms: str | None = None
    contract_duration_months: int | None = None
    offer_validity_days: int | None = None
    approved_concessions: list[Any] = Field(default_factory=list)
    commercial_restrictions: list[Any] = Field(default_factory=list)
    human_approval_threshold: float | None = None
    knowledge_version: str | None = None
    status: str = "APPROVED"


class NegotiationPolicyRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    client_company_id: str
    product_service_catalog_id: str | None = None
    base_price_paise: int
    currency: str = "INR"
    pricing_unit: str | None = None
    max_discount_percent: float = 0.0
    min_approved_price_paise: int
    approved_payment_terms: str | None = None
    contract_duration_months: int | None = None
    offer_validity_days: int | None = None
    approved_concessions: list[Any] = Field(default_factory=list)
    commercial_restrictions: list[Any] = Field(default_factory=list)
    human_approval_threshold: float | None = None
    knowledge_version: str | None = None
    status: str = "APPROVED"
    audit_history: list[Any] = Field(default_factory=list)
    version_history: list[Any] = Field(default_factory=list)
    is_active: bool = True
    created_at: str | None = None
    updated_at: str | None = None


class NegotiationRecordCreate(BaseModel):
    negotiation_policy_id: str | None = None
    conversation_session_id: str | None = None
    conversation_turn_id: str | None = None
    objection_record_id: str | None = None
    request_type: str = "UNKNOWN"
    customer_request: str
    requested_price: float | None = None
    requested_discount_percent: float | None = None
    knowledge_version: str | None = None
    policy_version: str | None = None


class NegotiationRecordRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    client_company_id: str
    negotiation_policy_id: str | None = None
    conversation_session_id: str | None = None
    conversation_turn_id: str | None = None
    objection_record_id: str | None = None
    request_type: str
    customer_request: str
    requested_price_paise: int | None = None
    requested_discount_percent: float | None = None
    calculated_price_paise: int | None = None
    calculated_discount_percent: float | None = None
    disposition: str
    suggested_alternative: str | None = None
    required_approvals: list[Any] = Field(default_factory=list)
    supporting_evidence: list[Any] = Field(default_factory=list)
    missing_information: list[Any] = Field(default_factory=list)
    recommended_action: str | None = None
    status: str
    approval_actor: str | None = None
    approval_timestamp: str | None = None
    knowledge_version: str | None = None
    policy_version: str | None = None
    audit_history: list[Any] = Field(default_factory=list)
    version_history: list[Any] = Field(default_factory=list)
    is_active: bool = True
    created_at: str | None = None
    updated_at: str | None = None


class NegotiationRecordUpdate(BaseModel):
    status: str | None = None
    disposition: str | None = None
    suggested_alternative: str | None = None
    recommended_action: str | None = None


class PaginatedNegotiationRecord(BaseModel):
    items: list[NegotiationRecordRead]
    total: int
    limit: int
    offset: int