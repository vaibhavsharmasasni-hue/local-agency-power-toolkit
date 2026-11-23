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
