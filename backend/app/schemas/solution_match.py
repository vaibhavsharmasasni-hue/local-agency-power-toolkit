from typing import Any, Dict, List, Optional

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
    customer_discovery_id: Optional[str] = None
    sales_opportunity_context_id: Optional[str] = None
    sales_preparation_session_id: Optional[str] = None
    product_service_catalog_id: Optional[str] = None
    disposition: str = "INSUFFICIENT_INFORMATION"
    matched_requirements: List[Any] = Field(default_factory=list)
    unmatched_requirements: List[Any] = Field(default_factory=list)
    supporting_evidence: List[Any] = Field(default_factory=list)
    proposed_benefit: Optional[str] = None
    known_limitations: List[Any] = Field(default_factory=list)
    unresolved_dependencies: List[Any] = Field(default_factory=list)
    clarification_questions: List[Any] = Field(default_factory=list)
    human_approval_required: bool = True
    match_score: float = 0.0
    is_stale: bool = False
    stale_reason: Optional[str] = None
    product_version: Optional[str] = None
    discovery_version: Optional[int] = None
    matching_policy_version: str = "1.0"


class SolutionMatchRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    client_company_id: str
    customer_discovery_id: Optional[str] = None
    sales_opportunity_context_id: Optional[str] = None
    sales_preparation_session_id: Optional[str] = None
    product_service_catalog_id: Optional[str] = None
    disposition: str
    matched_requirements: List[Any] = Field(default_factory=list)
    unmatched_requirements: List[Any] = Field(default_factory=list)
    supporting_evidence: List[Any] = Field(default_factory=list)
    proposed_benefit: Optional[str] = None
    known_limitations: List[Any] = Field(default_factory=list)
    unresolved_dependencies: List[Any] = Field(default_factory=list)
    clarification_questions: List[Any] = Field(default_factory=list)
    human_approval_required: bool = True
    match_score: float = 0.0
    is_stale: bool = False
    stale_reason: Optional[str] = None
    product_version: Optional[str] = None
    discovery_version: Optional[int] = None
    matching_policy_version: str = "1.0"
    audit_history: List[Any] = Field(default_factory=list)
    version_history: List[Any] = Field(default_factory=list)
    is_active: bool = True
    created_at: Optional[str] = None
    updated_at: Optional[str] = None


class SolutionMatchUpdate(BaseModel):
    disposition: Optional[str] = None
    matched_requirements: Optional[List[Any]] = None
    unmatched_requirements: Optional[List[Any]] = None
    supporting_evidence: Optional[List[Any]] = None
    proposed_benefit: Optional[str] = None
    known_limitations: Optional[List[Any]] = None
    unresolved_dependencies: Optional[List[Any]] = None
    clarification_questions: Optional[List[Any]] = None
    human_approval_required: Optional[bool] = None
    match_score: Optional[float] = None
    is_stale: Optional[bool] = None
    stale_reason: Optional[str] = None


class PaginatedSolutionMatch(BaseModel):
    items: List[SolutionMatchRead]
    total: int
    limit: int
    offset: int