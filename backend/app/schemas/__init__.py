"""Pydantic schemas shared across the CRM API."""

from datetime import datetime
from decimal import Decimal
from typing import Any, Generic, Optional, TypeVar
from pydantic import BaseModel, Field, EmailStr, validator


# ---------------------------------------------------------------------------
# Dashboard schemas
# ---------------------------------------------------------------------------
class DashboardSummary(BaseModel):
    """Aggregated CRM metrics for the current tenant."""

    # Prospect metrics
    prospect_total: int
    prospect_verified: int
    prospect_unverified: int

    # Contact metrics
    contact_total: int
    contact_outreach_unknown: int
    contact_outreach_eligible: int
    contact_outreach_blocked: int
    contact_outreach_suppressed: int

    # Lead metrics
    lead_total: int
    lead_stages: dict[str, int]

    # Deal metrics
    deal_total: int
    deal_stages: dict[str, int]
    deal_pipeline_by_currency: dict[str, float]

    # System
    last_updated: str

    class Config:
        from_attributes = True


class DashboardResponse(BaseModel):
    summary: DashboardSummary
    recent_activity: list[dict]


class DashboardCta(BaseModel):
    """Call-to-action link for navigation."""

    label: str
    route: str


# ---------------------------------------------------------------------------
# TimestampMixin
# ---------------------------------------------------------------------------
class TimestampMixin(BaseModel):
    created_at: datetime
    updated_at: Optional[datetime] = None


# ---------------------------------------------------------------------------
# Client company schemas
# ---------------------------------------------------------------------------
class ClientCompanyBase(BaseModel):
    name: str = Field(..., min_length=1, max_length=255)
    industry: Optional[str] = Field(None, max_length=100)
    website: Optional[str] = Field(None, max_length=255)
    product_service_description: Optional[str] = None
    status: str = Field("active", max_length=50)
    is_active: bool = True


class ClientCompanyCreate(ClientCompanyBase):
    pass


class ClientCompanyUpdate(BaseModel):
    name: Optional[str] = Field(None, min_length=1, max_length=255)
    industry: Optional[str] = Field(None, max_length=100)
    website: Optional[str] = Field(None, max_length=255)
    product_service_description: Optional[str] = None
    status: Optional[str] = Field(None, max_length=50)
    is_active: Optional[bool] = None


class ClientCompanyRead(ClientCompanyBase, TimestampMixin):
    id: str

    class Config:
        from_attributes = True


# ---------------------------------------------------------------------------
# Prospect company schemas
# ---------------------------------------------------------------------------
class ProspectCompanyBase(BaseModel):
    name: str = Field(..., min_length=1, max_length=255)
    website: Optional[str] = Field(None, max_length=255)
    domain: Optional[str] = Field(None, max_length=100)
    industry: Optional[str] = Field(None, max_length=100)
    city: Optional[str] = Field(None, max_length=100)
    state: Optional[str] = Field(None, max_length=100)
    business_size: Optional[str] = Field(None, max_length=50)
    data_source: Optional[str] = Field(None, max_length=100)
    verification_status: str = Field("unverified", max_length=50)


class ProspectCompanyCreate(ProspectCompanyBase):
    pass


class ProspectCompanyRead(ProspectCompanyBase, TimestampMixin):
    id: str
    client_company_id: str

    class Config:
        from_attributes = True


# ---------------------------------------------------------------------------
# Contact schemas
# ---------------------------------------------------------------------------
class ContactBase(BaseModel):
    prospect_company_id: str
    name: str = Field(..., min_length=1, max_length=255)
    job_title: Optional[str] = Field(None, max_length=255)
    email: Optional[EmailStr] = None
    phone: Optional[str] = Field(None, max_length=50)
    source: Optional[str] = Field(None, max_length=100)
    verification_status: str = Field("unverified", max_length=50)
    outreach_eligibility: str = Field("UNKNOWN", max_length=50)
    is_suppressed: bool = False


class ContactCreate(ContactBase):
    pass


class ContactUpdate(BaseModel):
    name: Optional[str] = Field(None, min_length=1, max_length=255)
    job_title: Optional[str] = Field(None, max_length=255)
    email: Optional[EmailStr] = None
    phone: Optional[str] = Field(None, max_length=50)
    source: Optional[str] = Field(None, max_length=100)
    verification_status: Optional[str] = Field(None, max_length=50)
    outreach_eligibility: Optional[str] = Field(None, max_length=50)
    is_suppressed: Optional[bool] = None


class ContactRead(ContactBase, TimestampMixin):
    id: str
    prospect_company_id: str
    client_company_id: str

    class Config:
        from_attributes = True


# ---------------------------------------------------------------------------
# Lead schemas
# ---------------------------------------------------------------------------
class LeadBase(BaseModel):
    prospect_company_id: str
    contact_id: Optional[str] = None
    source: str = Field("manual", max_length=100)
    qualification_score: int = Field(0, ge=0, le=100)
    qualification_reasoning: Optional[str] = None
    lead_stage: str = Field("new", max_length=50)
    verification_status: str = Field("unverified", max_length=50)
    contact_eligibility: str = Field("UNKNOWN", max_length=50)
    assigned_agent: Optional[str] = Field(None, max_length=50)


class LeadCreate(LeadBase):
    pass


class LeadUpdate(BaseModel):
    source: Optional[str] = Field(None, max_length=100)
    qualification_score: Optional[int] = Field(None, ge=0, le=100)
    qualification_reasoning: Optional[str] = None
    lead_stage: Optional[str] = Field(None, max_length=50)
    verification_status: Optional[str] = Field(None, max_length=50)
    contact_eligibility: Optional[str] = Field(None, max_length=50)
    assigned_agent: Optional[str] = Field(None, max_length=50)


class LeadRead(LeadBase, TimestampMixin):
    id: str
    client_company_id: str
    prospect_company_id: str
    contact_id: Optional[str] = None

    class Config:
        from_attributes = True


# ---------------------------------------------------------------------------
# Deal schemas
# ---------------------------------------------------------------------------
class DealBase(BaseModel):
    lead_id: str
    product_service: Optional[str] = Field(None, max_length=255)
    quoted_amount: Optional[Decimal] = Field(None, ge=0)
    currency: str = Field("USD", max_length=10)
    deal_stage: str = Field("open", max_length=50)
    expected_close_date: Optional[str] = None
    actual_close_date: Optional[str] = None
    lost_reason: Optional[str] = None


class DealCreate(DealBase):
    pass


class DealUpdate(BaseModel):
    product_service: Optional[str] = Field(None, max_length=255)
    quoted_amount: Optional[Decimal] = Field(None, ge=0)
    currency: Optional[str] = Field(None, max_length=10)
    deal_stage: Optional[str] = Field(None, max_length=50)
    expected_close_date: Optional[str] = None
    actual_close_date: Optional[str] = None
    lost_reason: Optional[str] = None


class DealRead(DealBase, TimestampMixin):
    id: str
    client_company_id: str
    lead_id: str

    class Config:
        from_attributes = True


# ---------------------------------------------------------------------------
# CRM activity schemas
# ---------------------------------------------------------------------------
class CrmActivityBase(BaseModel):
    activity_type: str = Field(..., max_length=50)
    occurred_at: Optional[str] = None
    actor_type: str = Field("system", max_length=50)
    activity_summary: Optional[str] = None
    execution_status: str = Field("completed", max_length=50)


class CrmActivityCreate(CrmActivityBase):
    pass


class CrmActivityRead(CrmActivityBase, TimestampMixin):
    id: str
    client_company_id: str
    lead_id: Optional[str] = None
    deal_id: Optional[str] = None

    class Config:
        from_attributes = True


# ---------------------------------------------------------------------------
# Audit event schemas
# ---------------------------------------------------------------------------
class AuditEventBase(BaseModel):
    entity_type: str = Field(..., max_length=50)
    entity_id: str = Field(..., max_length=255)
    event_type: str = Field(..., max_length=50)
    actor: Optional[str] = Field(None, max_length=255)
    correlation_id: Optional[str] = Field(None, max_length=255)
    event_payload: Optional[str] = None


class AuditEventRead(AuditEventBase, TimestampMixin):
    id: str
    client_company_id: str

    class Config:
        from_attributes = True


# ---------------------------------------------------------------------------
# Pagination
# ---------------------------------------------------------------------------
T = TypeVar("T")


class PaginatedResponse(BaseModel, Generic[T]):
    items: list[T]
    total: int
    limit: int
    offset: int


# ---------------------------------------------------------------------------
# Research job schemas
# ---------------------------------------------------------------------------
class ResearchJobBase(BaseModel):
    target_industry: Optional[str] = Field(None, max_length=100)
    target_geography: Optional[str] = Field(None, max_length=100)
    target_product_service: Optional[str] = Field(None, max_length=255)
    max_candidates: int = Field(25, ge=1, le=500)
    research_status: Optional[str] = Field(None, max_length=50)
    error_details: Optional[str] = None


class ResearchJobCreate(ResearchJobBase):
    pass


class ResearchJobUpdate(BaseModel):
    target_industry: Optional[str] = Field(None, max_length=100)
    target_geography: Optional[str] = Field(None, max_length=100)
    target_product_service: Optional[str] = Field(None, max_length=255)
    max_candidates: Optional[int] = Field(None, ge=1, le=500)
    research_status: Optional[str] = Field(None, max_length=50)
    error_details: Optional[str] = None


class ResearchJobRead(ResearchJobBase):
    id: str
    client_company_id: str
    is_deleted: bool
    deleted_at: Optional[datetime] = None
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


# ---------------------------------------------------------------------------
# Research candidate schemas
# ---------------------------------------------------------------------------
class ResearchCandidateBase(BaseModel):
    company_name: str = Field(..., min_length=1, max_length=255)
    website: Optional[str] = Field(None, max_length=255)
    domain: Optional[str] = Field(None, max_length=100)
    industry: Optional[str] = Field(None, max_length=100)
    city: Optional[str] = Field(None, max_length=100)
    region: Optional[str] = Field(None, max_length=100)
    business_description: Optional[str] = None
    published_services: Optional[str] = None
    data_source: Optional[str] = Field(None, max_length=100)
    source_url: Optional[str] = Field(None, max_length=255)
    registration_id: Optional[str] = Field(None, max_length=255)
    registration_namespace: Optional[str] = Field(None, max_length=255)


class ResearchCandidateCreate(ResearchCandidateBase):
    pass


class ResearchCandidateUpdate(BaseModel):
    company_name: Optional[str] = Field(None, min_length=1, max_length=255)
    website: Optional[str] = Field(None, max_length=255)
    domain: Optional[str] = Field(None, max_length=100)
    industry: Optional[str] = Field(None, max_length=100)
    city: Optional[str] = Field(None, max_length=100)
    region: Optional[str] = Field(None, max_length=100)
    business_description: Optional[str] = None
    published_services: Optional[str] = None
    data_source: Optional[str] = Field(None, max_length=100)
    source_url: Optional[str] = Field(None, max_length=255)
    research_status: Optional[str] = Field(None, max_length=50)
    verification_status: Optional[str] = Field(None, max_length=50)
    qualification_score: Optional[int] = Field(None, ge=0, le=100)
    qualification_explanation: Optional[str] = None
    qualification_confidence: Optional[str] = Field(None, max_length=50)
    is_duplicate: Optional[bool] = None
    duplicate_of: Optional[str] = Field(None, max_length=36)


class ResearchCandidateRead(ResearchCandidateBase):
    id: str
    client_company_id: str
    research_job_id: str
    normalized_name: str
    research_status: str
    verification_status: str
    qualification_score: int
    qualification_explanation: Optional[str]
    qualification_confidence: str
    is_duplicate: bool
    duplicate_of: Optional[str]
    is_imported_to_crm: bool
    crm_prospect_id: Optional[str]
    is_deleted: bool
    deleted_at: Optional[datetime]
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


# ---------------------------------------------------------------------------
# Research evidence schemas
# ---------------------------------------------------------------------------
class ResearchEvidenceBase(BaseModel):
    source_url: str = Field(..., max_length=255)
    source_title: Optional[str] = Field(None, max_length=255)
    source_classification: Optional[str] = Field(None, max_length=50)
    fact_supported: str = Field(..., min_length=1)
    confidence: Optional[str] = Field(None, max_length=50)
    verification_outcome: Optional[str] = Field(None, max_length=50)


class ResearchEvidenceCreate(ResearchEvidenceBase):
    pass


class ResearchEvidenceUpdate(BaseModel):
    source_title: Optional[str] = Field(None, max_length=255)
    source_classification: Optional[str] = Field(None, max_length=50)
    fact_supported: Optional[str] = Field(None, min_length=1)
    confidence: Optional[str] = Field(None, max_length=50)
    verification_outcome: Optional[str] = Field(None, max_length=50)


class ResearchEvidenceRead(ResearchEvidenceBase):
    id: str
    client_company_id: str
    candidate_id: str
    observation_timestamp: datetime
    is_deleted: bool
    deleted_at: Optional[datetime]
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


# ---------------------------------------------------------------------------
# Research review schemas
# ---------------------------------------------------------------------------
class ResearchReviewBase(BaseModel):
    reviewer_actor: str = Field(..., min_length=1, max_length=255)
    decision: str = Field(..., min_length=1, max_length=50)
    reason: Optional[str] = None
    crm_import_reference: Optional[str] = Field(None, max_length=36)


class ResearchReviewCreate(ResearchReviewBase):
    pass


class ResearchReviewUpdate(BaseModel):
    decision: Optional[str] = Field(None, min_length=1, max_length=50)
    reason: Optional[str] = None
    crm_import_reference: Optional[str] = Field(None, max_length=36)


class ResearchReviewRead(ResearchReviewBase):
    id: str
    client_company_id: str
    candidate_id: str
    created_at: datetime

    class Config:
        from_attributes = True


# ---------------------------------------------------------------------------
# Business DNA (Stage 01) + ICP (Stage 02) schemas
# ---------------------------------------------------------------------------
from app.schemas.business_profile import (  # noqa: E402
    BusinessProfileBase,
    BusinessProfileCreate,
    BusinessProfileUpdate,
    BusinessProfileRead,
    IdealCustomerProfileBase,
    IdealCustomerProfileCreate,
    IdealCustomerProfileUpdate,
    IdealCustomerProfileRead,
)
from app.schemas.research_monitoring import (  # noqa: E402
    ResearchFeedbackBase,
    ResearchFeedbackCreate,
    ResearchFeedbackRead,
    PaginatedResearchFeedback,
    MetricResult,
    ResearchMonitoringSummary,
    QualityMetric,
    ResearchQualityMetrics,
    FeedbackReasonCount,
    ResearchFeedbackSummary,
    LearningRecommendation,
    LearningRecommendations,
    HealthAlert,
    ResearchHealthAlerts,
    FeedbackQuery,
    MonitoringQuery,
)
from app.schemas.sales_expert import (  # noqa: E402
    SalesOpportunityContextRead,
    SalesOpportunityContextCreate,
    SalesOpportunityContextReadWithBrief,
    SalesPreparationSessionRead,
    SalesPreparationSessionCreate,
    SalesReadinessGate,
    SalesOpportunityIntake,
    SalesCommercialGuardrails,
    PaginatedSalesOpportunityContext,
    PaginatedSalesPreparationSession,
    SALES_READINESS_STATES,
    SALES_SESSION_STATES,
    SALES_POLICY_VERSION,
)
from app.schemas.product_service_intelligence import *  # noqa: F401,F403
from app.schemas.customer_discovery import *  # noqa: F401,F403
from app.schemas.solution_match import *  # noqa: F401,F403
from app.schemas.conversation_intelligence import *  # noqa: F401,F403
from app.schemas.objection_handling import *  # noqa: F401,F403
from app.schemas.negotiation_intelligence import *  # noqa: F401,F403
from app.schemas.proposal_intelligence import *  # noqa: F401,F403

