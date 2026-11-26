"""Pydantic schemas for AI Sales Expert (Week 4, SE-01, Command 019-R1)."""

from datetime import datetime
from typing import Optional, List, Dict, Any
from pydantic import BaseModel, Field


# ---------------------------------------------------------------------------
# Sales readiness gate constants
# ---------------------------------------------------------------------------

SALES_READINESS_STATES = [
    "RESEARCH_CONTEXT_AVAILABLE",
    "FURTHER_RESEARCH_REQUIRED",
    "HUMAN_REVIEW_REQUIRED",
    "INTERNAL_PREPARATION_ALLOWED",
    "SOURCE_RESTRICTED",
    "EXCLUDED",
]

SALES_SESSION_STATES = [
    "CREATED",
    "ACTIVE",
    "REVOKED",
    "COMPLETED",
]

SALES_POLICY_VERSION = "1.0"
SALES_EXPERT_POLICY_VERSION = "1.0"


# ---------------------------------------------------------------------------
# Sales opportunity context schemas
# ---------------------------------------------------------------------------

class SalesOpportunityContextRead(BaseModel):
    id: str
    client_company_id: str
    candidate_id: str
    research_job_id: str
    crm_opportunity_reference: Optional[str] = None
    brief_schema_version: str = "1.0"
    research_priority: Optional[str] = None
    company_name: str
    readiness_state: str
    authorization_level: str = "NOT_GRANTED"
    context_snapshot: Optional[Dict[str, Any]] = None
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class SalesOpportunityContextCreate(BaseModel):
    candidate_id: str = Field(..., max_length=36)
    research_job_id: str = Field(..., max_length=36)
    crm_opportunity_reference: Optional[str] = Field(None, max_length=255)
    brief_schema_version: str = Field("1.0", max_length=50)
    research_priority: Optional[str] = Field(None, max_length=50)
    company_name: str = Field(..., max_length=255)


class SalesOpportunityContextReadWithBrief(SalesOpportunityContextRead):
    """Extended read that includes the linked opportunity brief summary."""
    opportunity_brief_disposition: Optional[str] = None
    observed_facts_count: int = 0
    hypotheses_count: int = 0
    missing_information_count: int = 0
    blocking_factors: List[str] = Field(default_factory=list)


# ---------------------------------------------------------------------------
# Sales preparation session schemas
# ---------------------------------------------------------------------------

class SalesPreparationSessionRead(BaseModel):
    id: str
    client_company_id: str
    candidate_id: str
    research_job_id: str
    sales_opportunity_context_id: str
    session_state: str
    sales_policy_version: str
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class SalesPreparationSessionCreate(BaseModel):
    sales_opportunity_context_id: str = Field(..., max_length=36)


# ---------------------------------------------------------------------------
# Sales readiness gate schemas
# ---------------------------------------------------------------------------

class SalesReadinessGate(BaseModel):
    """Server-side eligibility assessment for Sales Expert intake."""
    candidate_id: str
    research_job_id: str
    readiness_state: str  # One of SALES_READINESS_STATES
    authorization_level: str = "NOT_GRANTED"
    blocking_reasons: List[str] = Field(default_factory=list)
    missing_prerequisites: List[str] = Field(default_factory=list)
    evidence_ids_preserved: bool = True
    human_review_completed: bool = False
    identity_conflict_unresolved: bool = False
    source_restricted: bool = False
    explicitly_excluded: bool = False
    crm_import_approved: bool = False
    crm_import_grants_outreach: bool = False  # Always False
    evaluated_at: datetime


# ---------------------------------------------------------------------------
# Sales opportunity intake (full context for Sales Expert)
# ---------------------------------------------------------------------------

class SalesOpportunityIntake(BaseModel):
    """Full sales opportunity intake context from Lead Hunter brief."""
    candidate_id: str
    research_job_id: str
    tenant_id: str
    crm_opportunity_reference: Optional[str] = None
    opportunity_brief_reference: Optional[str] = None
    brief_schema_version: str = "1.0"
    research_priority: Optional[str] = None
    company_name: str
    company_intelligence: Optional[dict] = None
    business_need_hypotheses: List[dict] = Field(default_factory=list)
    buyer_role_hypotheses: List[dict] = Field(default_factory=list)
    supporting_evidence_ids: List[str] = Field(default_factory=list)
    contextual_evidence_ids: List[str] = Field(default_factory=list)
    suggested_discovery_questions: List[str] = Field(default_factory=list)
    missing_information: List[str] = Field(default_factory=list)
    identity_limitations: List[str] = Field(default_factory=list)
    screening_restrictions: List[str] = Field(default_factory=list)
    human_review_status: Optional[str] = None
    authorization_level: str = "NOT_GRANTED"
    readiness_state: str = "RESEARCH_CONTEXT_AVAILABLE"
    sales_policy_version: str = "1.0"
    created_at: datetime


# ---------------------------------------------------------------------------
# Sales commercial guardrails (internal contract)
# ---------------------------------------------------------------------------

class SalesCommercialGuardrails(BaseModel):
    """Internal contract for future sales policies. All fields default to
    UNKNOWN/NOT_AUTHORIZED — no invented pricing or commitments."""
    approved_products_services: List[str] = Field(default_factory=list)
    approved_claims: List[str] = Field(default_factory=list)
    pricing_available: bool = False
    discount_authority: str = "NONE"  # NONE | LIMITED | FULL
    commercial_exclusions: List[str] = Field(default_factory=list)
    required_human_approvals: List[str] = Field(default_factory=list)
    pricing_unknown: bool = True
    no_invented_quotations: bool = True
    no_invented_discounts: bool = True
    no_payment_execution: bool = True
    no_contract_execution: bool = True
    policy_version: str = "1.0"


# ---------------------------------------------------------------------------
# Paginated response
# ---------------------------------------------------------------------------

class PaginatedSalesOpportunityContext(BaseModel):
    items: List[SalesOpportunityContextRead]
    total: int
    limit: int
    offset: int


class PaginatedSalesPreparationSession(BaseModel):
    items: List[SalesPreparationSessionRead]
    total: int
    limit: int
    offset: int