from typing import Any, Dict, List, Optional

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
    sales_opportunity_context_id: Optional[str] = None
    sales_preparation_session_id: Optional[str] = None
    research_candidate_id: Optional[str] = None
    business_situation: Dict[str, Any] = Field(default_factory=dict)
    business_problems: Dict[str, Any] = Field(default_factory=dict)
    requirements: Dict[str, Any] = Field(default_factory=dict)
    commercial_context: Dict[str, Any] = Field(default_factory=dict)
    discovery_questions: List[Any] = Field(default_factory=list)
    evidence_provenance: List[Any] = Field(default_factory=list)
    discovery_readiness: str = "DISCOVERY_NOT_STARTED"


class CustomerDiscoveryRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    client_company_id: str
    sales_opportunity_context_id: Optional[str] = None
    sales_preparation_session_id: Optional[str] = None
    research_candidate_id: Optional[str] = None
    business_situation: Dict[str, Any] = Field(default_factory=dict)
    business_problems: Dict[str, Any] = Field(default_factory=dict)
    requirements: Dict[str, Any] = Field(default_factory=dict)
    commercial_context: Dict[str, Any] = Field(default_factory=dict)
    discovery_questions: List[Any] = Field(default_factory=list)
    evidence_provenance: List[Any] = Field(default_factory=list)
    discovery_readiness: str = "DISCOVERY_NOT_STARTED"
    version: int = 1
    version_history: List[Any] = Field(default_factory=list)
    audit_history: List[Any] = Field(default_factory=list)
    is_active: bool = True
    created_at: Optional[str] = None
    updated_at: Optional[str] = None


class CustomerDiscoveryUpdate(BaseModel):
    business_situation: Optional[Dict[str, Any]] = None
    business_problems: Optional[Dict[str, Any]] = None
    requirements: Optional[Dict[str, Any]] = None
    commercial_context: Optional[Dict[str, Any]] = None
    discovery_questions: Optional[List[Any]] = None
    evidence_provenance: Optional[List[Any]] = None
    discovery_readiness: Optional[str] = None


class DiscoveryQuestionResult(BaseModel):
    questions: List[Dict[str, Any]] = Field(default_factory=list)
    spin_questions: List[Dict[str, Any]] = Field(default_factory=list)
    bant_questions: List[Dict[str, Any]] = Field(default_factory=list)
    missing_info: List[str] = Field(default_factory=list)


class PaginatedCustomerDiscovery(BaseModel):
    items: List[CustomerDiscoveryRead]
    total: int
    limit: int
    offset: int