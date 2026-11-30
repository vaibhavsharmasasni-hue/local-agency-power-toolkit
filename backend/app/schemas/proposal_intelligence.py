from typing import Any

from pydantic import BaseModel, ConfigDict, Field

PROPOSAL_STATUSES = [
    "DRAFT", "INCOMPLETE_INFORMATION", "INTERNAL_REVIEW_REQUIRED",
    "APPROVED_FOR_INTERNAL_USE", "REVISION_REQUIRED", "EXPIRED",
    "REVOKED", "ARCHIVED",
]


class ProposalCreate(BaseModel):
    title: str = Field(..., max_length=255)
    sales_opportunity_context_id: str | None = None
    customer_discovery_id: str | None = None
    negotiation_record_id: str | None = None
    currency: str = "INR"
    line_items: list[Any] = Field(default_factory=list)
    subtotal_paise: int | None = None
    discount_paise: int | None = None
    tax_paise: int | None = None
    total_paise: int | None = None
    scope_of_work: str | None = None
    deliverables: list[Any] = Field(default_factory=list)
    exclusions: list[Any] = Field(default_factory=list)
    approved_payment_terms: str | None = None
    validity_days: int | None = None
    supporting_evidence: list[Any] = Field(default_factory=list)
    status: str = "DRAFT"


class ProposalRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    client_company_id: str
    sales_opportunity_context_id: str | None = None
    customer_discovery_id: str | None = None
    negotiation_record_id: str | None = None
    title: str
    version: int = 1
    status: str = "DRAFT"
    currency: str = "INR"
    line_items: list[Any] = Field(default_factory=list)
    subtotal_paise: int | None = None
    discount_paise: int | None = None
    tax_paise: int | None = None
    total_paise: int | None = None
    scope_of_work: str | None = None
    deliverables: list[Any] = Field(default_factory=list)
    exclusions: list[Any] = Field(default_factory=list)
    approved_payment_terms: str | None = None
    validity_days: int | None = None
    supporting_evidence: list[Any] = Field(default_factory=list)
    approval_history: list[Any] = Field(default_factory=list)
    version_history: list[Any] = Field(default_factory=list)
    audit_history: list[Any] = Field(default_factory=list)
    is_active: bool = True
    created_at: str | None = None
    updated_at: str | None = None


class ProposalUpdate(BaseModel):
    title: str | None = None
    status: str | None = None
    line_items: list[Any] | None = None
    subtotal_paise: int | None = None
    discount_paise: int | None = None
    tax_paise: int | None = None
    total_paise: int | None = None
    scope_of_work: str | None = None
    deliverables: list[Any] | None = None
    exclusions: list[Any] | None = None
    approved_payment_terms: str | None = None
    validity_days: int | None = None


class PaginatedProposal(BaseModel):
    items: list[ProposalRead]
    total: int
    limit: int
    offset: int