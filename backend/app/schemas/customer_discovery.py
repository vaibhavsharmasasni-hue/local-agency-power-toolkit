from typing import Any

from pydantic import BaseModel, ConfigDict, Field

DISCOVERY_READINESS_STATES = [
    "DISCOVERY_NOT_STARTED",
    "DISCOVERY_IN_PROGRESS",
    "INSUFFICIENT_INFORMATION",
    "CONFLICT_REQUIRES_REVIEW",
    "READY_FOR_SOLUTION_MATCHING",
    "NOT_APPLICABLE",
]

PROVENANCE_TYPES = [
    "CUSTOMER_STATED",
    "CUSTOMER_CONFIRMED",
    "RESEARCH_HYPOTHESIS",
    "APPROVED_PRODUCT_FACT",
    "CONFLICTING_INFORMATION",
    "UNKNOWN",
]


class CustomerDiscoveryCreate(BaseModel):
    sales_opportunity_context_id: str | None = None
    sales_preparation_session_id: str | None = None
    research_candidate_id: str | None = None
    business_situation: dict[str, Any] = Field(default_factory=dict)
    business_problems: dict[str, Any] = Field(default_factory=dict)
    requirements: dict[str, Any] = Field(default_factory=dict)
    commercial_context: dict[str, Any] = Field(default_factory=dict)
    discovery_questions: list[Any] = Field(default_factory=list)
    evidence_provenance: list[Any] = Field(default_factory=list)
    discovery_readiness: str = "DISCOVERY_NOT_STARTED"


class CustomerDiscoveryRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    client_company_id: str
    sales_opportunity_context_id: str | None = None
    sales_preparation_session_id: str | None = None
    research_candidate_id: str | None = None
    business_situation: dict[str, Any] = Field(default_factory=dict)
    business_problems: dict[str, Any] = Field(default_factory=dict)
    requirements: dict[str, Any] = Field(default_factory=dict)
    commercial_context: dict[str, Any] = Field(default_factory=dict)
    discovery_questions: list[Any] = Field(default_factory=list)
    evidence_provenance: list[Any] = Field(default_factory=list)
    discovery_readiness: str = "DISCOVERY_NOT_STARTED"
    version: int = 1
    version_history: list[Any] = Field(default_factory=list)
    audit_history: list[Any] = Field(default_factory=list)
    is_active: bool = True
    created_at: str | None = None
    updated_at: str | None = None


class CustomerDiscoveryUpdate(BaseModel):
    business_situation: dict[str, Any] | None = None
    business_problems: dict[str, Any] | None = None
    requirements: dict[str, Any] | None = None
    commercial_context: dict[str, Any] | None = None
    discovery_questions: list[Any] | None = None
    evidence_provenance: list[Any] | None = None
    discovery_readiness: str | None = None


class DiscoveryQuestionResult(BaseModel):
    questions: list[dict[str, Any]] = Field(default_factory=list)
    spin_questions: list[dict[str, Any]] = Field(default_factory=list)
    bant_questions: list[dict[str, Any]] = Field(default_factory=list)
    missing_info: list[str] = Field(default_factory=list)


class PaginatedCustomerDiscovery(BaseModel):
    items: list[CustomerDiscoveryRead]
    total: int
    limit: int
    offset: int