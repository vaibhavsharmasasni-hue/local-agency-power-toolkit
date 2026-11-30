from typing import Any

from pydantic import BaseModel, ConfigDict, Field

SOLUTION_MATCH_DISPOSITIONS = [
    "STRONG_MATCH",
    "CONDITIONAL_MATCH",
    "PARTIAL_MATCH",
    "INSUFFICIENT_INFORMATION",
    "NO_SUITABLE_SOLUTION",
    "HUMAN_REVIEW_REQUIRED",
]


class SolutionMatchCreate(BaseModel):
    customer_discovery_id: str | None = None
    sales_opportunity_context_id: str | None = None
    sales_preparation_session_id: str | None = None
    product_service_catalog_id: str | None = None
    disposition: str = "INSUFFICIENT_INFORMATION"
    matched_requirements: list[Any] = Field(default_factory=list)
    unmatched_requirements: list[Any] = Field(default_factory=list)
    supporting_evidence: list[Any] = Field(default_factory=list)
    proposed_benefit: str | None = None
    known_limitations: list[Any] = Field(default_factory=list)
    unresolved_dependencies: list[Any] = Field(default_factory=list)
    clarification_questions: list[Any] = Field(default_factory=list)
    human_approval_required: bool = True
    match_score: float = 0.0
    is_stale: bool = False
    stale_reason: str | None = None
    product_version: str | None = None
    discovery_version: int | None = None
    matching_policy_version: str = "1.0"


class SolutionMatchRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    client_company_id: str
    customer_discovery_id: str | None = None
    sales_opportunity_context_id: str | None = None
    sales_preparation_session_id: str | None = None
    product_service_catalog_id: str | None = None
    disposition: str
    matched_requirements: list[Any] = Field(default_factory=list)
    unmatched_requirements: list[Any] = Field(default_factory=list)
    supporting_evidence: list[Any] = Field(default_factory=list)
    proposed_benefit: str | None = None
    known_limitations: list[Any] = Field(default_factory=list)
    unresolved_dependencies: list[Any] = Field(default_factory=list)
    clarification_questions: list[Any] = Field(default_factory=list)
    human_approval_required: bool = True
    match_score: float = 0.0
    is_stale: bool = False
    stale_reason: str | None = None
    product_version: str | None = None
    discovery_version: int | None = None
    matching_policy_version: str = "1.0"
    audit_history: list[Any] = Field(default_factory=list)
    version_history: list[Any] = Field(default_factory=list)
    is_active: bool = True
    created_at: str | None = None
    updated_at: str | None = None


class SolutionMatchUpdate(BaseModel):
    disposition: str | None = None
    matched_requirements: list[Any] | None = None
    unmatched_requirements: list[Any] | None = None
    supporting_evidence: list[Any] | None = None
    proposed_benefit: str | None = None
    known_limitations: list[Any] | None = None
    unresolved_dependencies: list[Any] | None = None
    clarification_questions: list[Any] | None = None
    human_approval_required: bool | None = None
    match_score: float | None = None
    is_stale: bool | None = None
    stale_reason: str | None = None


class PaginatedSolutionMatch(BaseModel):
    items: list[SolutionMatchRead]
    total: int
    limit: int
    offset: int