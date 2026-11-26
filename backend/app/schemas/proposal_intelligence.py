from typing import Any, Dict, List, Optional

from pydantic import BaseModel, ConfigDict, Field


PROPOSAL_STATUSES = [
    "DRAFT", "INCOMPLETE_INFORMATION", "INTERNAL_REVIEW_REQUIRED",
    "APPROVED_FOR_INTERNAL_USE", "REVISION_REQUIRED", "EXPIRED",
    "REVOKED", "ARCHIVED",
]


class ProposalCreate(BaseModel):
    title: str = Field(..., max_length=255)
    sales_opportunity_context_id: Optional[str] = None
    customer_discovery_id: Optional[str] = None
    negotiation_record_id: Optional[str] = None
    currency: str = "INR"
    line_items: List[Any] = Field(default_factory=list)
    subtotal_paise: Optional[int] = None
    discount_paise: Optional[int] = None
    tax_paise: Optional[int] = None
    total_paise: Optional[int] = None
    scope_of_work: Optional[str] = None
    deliverables: List[Any] = Field(default_factory=list)
    exclusions: List[Any] = Field(default_factory=list)
    approved_payment_terms: Optional[str] = None
    validity_days: Optional[int] = None
    supporting_evidence: List[Any] = Field(default_factory=list)
    status: str = "DRAFT"


class ProposalRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    client_company_id: str
    sales_opportunity_context_id: Optional[str] = None
    customer_discovery_id: Optional[str] = None
    negotiation_record_id: Optional[str] = None
    title: str
    version: int = 1
    status: str = "DRAFT"
    currency: str = "INR"
    line_items: List[Any] = Field(default_factory=list)
    subtotal_paise: Optional[int] = None
    discount_paise: Optional[int] = None
    tax_paise: Optional[int] = None
    total_paise: Optional[int] = None
    scope_of_work: Optional[str] = None
    deliverables: List[Any] = Field(default_factory=list)
    exclusions: List[Any] = Field(default_factory=list)
    approved_payment_terms: Optional[str] = None
    validity_days: Optional[int] = None
    supporting_evidence: List[Any] = Field(default_factory=list)
    approval_history: List[Any] = Field(default_factory=list)
    version_history: List[Any] = Field(default_factory=list)
    audit_history: List[Any] = Field(default_factory=list)
    is_active: bool = True
    created_at: Optional[str] = None
    updated_at: Optional[str] = None


class ProposalUpdate(BaseModel):
    title: Optional[str] = None
    status: Optional[str] = None
    line_items: Optional[List[Any]] = None
    subtotal_paise: Optional[int] = None
    discount_paise: Optional[int] = None
    tax_paise: Optional[int] = None
    total_paise: Optional[int] = None
    scope_of_work: Optional[str] = None
    deliverables: Optional[List[Any]] = None
    exclusions: Optional[List[Any]] = None
    approved_payment_terms: Optional[str] = None
    validity_days: Optional[int] = None


class PaginatedProposal(BaseModel):
    items: List[ProposalRead]
    total: int
    limit: int
    offset: int