from typing import Any, Dict, List, Optional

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
    product_service_catalog_id: Optional[str] = None
    base_price_paise: int
    currency: str = "INR"
    pricing_unit: Optional[str] = None
    max_discount_percent: float = 0.0
    min_approved_price_paise: int
    approved_payment_terms: Optional[str] = None
    contract_duration_months: Optional[int] = None
    offer_validity_days: Optional[int] = None
    approved_concessions: List[Any] = Field(default_factory=list)
    commercial_restrictions: List[Any] = Field(default_factory=list)
    human_approval_threshold: Optional[float] = None
    knowledge_version: Optional[str] = None
    status: str = "APPROVED"


class NegotiationPolicyRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    client_company_id: str
    product_service_catalog_id: Optional[str] = None
    base_price_paise: int
    currency: str = "INR"
    pricing_unit: Optional[str] = None
    max_discount_percent: float = 0.0
    min_approved_price_paise: int
    approved_payment_terms: Optional[str] = None
    contract_duration_months: Optional[int] = None
    offer_validity_days: Optional[int] = None
    approved_concessions: List[Any] = Field(default_factory=list)
    commercial_restrictions: List[Any] = Field(default_factory=list)
    human_approval_threshold: Optional[float] = None
    knowledge_version: Optional[str] = None
    status: str = "APPROVED"
    audit_history: List[Any] = Field(default_factory=list)
    version_history: List[Any] = Field(default_factory=list)
    is_active: bool = True
    created_at: Optional[str] = None
    updated_at: Optional[str] = None


class NegotiationRecordCreate(BaseModel):
    negotiation_policy_id: Optional[str] = None
    conversation_session_id: Optional[str] = None
    conversation_turn_id: Optional[str] = None
    objection_record_id: Optional[str] = None
    request_type: str = "UNKNOWN"
    customer_request: str
    requested_price: Optional[float] = None
    requested_discount_percent: Optional[float] = None
    knowledge_version: Optional[str] = None
    policy_version: Optional[str] = None


class NegotiationRecordRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    client_company_id: str
    negotiation_policy_id: Optional[str] = None
    conversation_session_id: Optional[str] = None
    conversation_turn_id: Optional[str] = None
    objection_record_id: Optional[str] = None
    request_type: str
    customer_request: str
    requested_price_paise: Optional[int] = None
    requested_discount_percent: Optional[float] = None
    calculated_price_paise: Optional[int] = None
    calculated_discount_percent: Optional[float] = None
    disposition: str
    suggested_alternative: Optional[str] = None
    required_approvals: List[Any] = Field(default_factory=list)
    supporting_evidence: List[Any] = Field(default_factory=list)
    missing_information: List[Any] = Field(default_factory=list)
    recommended_action: Optional[str] = None
    status: str
    approval_actor: Optional[str] = None
    approval_timestamp: Optional[str] = None
    knowledge_version: Optional[str] = None
    policy_version: Optional[str] = None
    audit_history: List[Any] = Field(default_factory=list)
    version_history: List[Any] = Field(default_factory=list)
    is_active: bool = True
    created_at: Optional[str] = None
    updated_at: Optional[str] = None


class NegotiationRecordUpdate(BaseModel):
    status: Optional[str] = None
    disposition: Optional[str] = None
    suggested_alternative: Optional[str] = None
    recommended_action: Optional[str] = None


class PaginatedNegotiationRecord(BaseModel):
    items: List[NegotiationRecordRead]
    total: int
    limit: int
    offset: int