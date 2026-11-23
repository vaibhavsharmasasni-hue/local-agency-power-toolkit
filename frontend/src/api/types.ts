/* eslint-disable @typescript-eslint/no-explicit-any */
// Auto-generated TypeScript contracts mirroring FastAPI Pydantic schemas.
// Keep these in sync with backend/app/schemas/__init__.py

export interface TimestampMixin {
  created_at: string;
  updated_at: string | null;
}

// ---------- Client company ----------
export interface ClientCompanyBase {
  name: string;
  industry: string | null;
  website: string | null;
  product_service_description: string | null;
  status: string;
  is_active: boolean;
}

export interface ClientCompanyCreate extends ClientCompanyBase {}

export interface ClientCompanyUpdate {
  name?: string | null;
  industry?: string | null;
  website?: string | null;
  product_service_description?: string | null;
  status?: string | null;
  is_active?: boolean | null;
}

export interface ClientCompanyRead extends ClientCompanyBase, TimestampMixin {
  id: string;
}

// ---------- Prospect company ----------
export interface ProspectCompanyBase {
  name: string;
  website: string | null;
  domain: string | null;
  industry: string | null;
  city: string | null;
  state: string | null;
  business_size: string | null;
  data_source: string | null;
  verification_status: string;
}

export interface ProspectCompanyCreate extends ProspectCompanyBase {}

export interface ProspectCompanyRead extends ProspectCompanyBase, TimestampMixin {
  id: string;
  client_company_id: string;
}

// ---------- Contact ----------
export interface ContactBase {
  prospect_company_id: string;
  name: string;
  job_title: string | null;
  email: string | null;
  phone: string | null;
  source: string | null;
  verification_status: string;
  outreach_eligibility: string;
  is_suppressed: boolean;
}

export interface ContactCreate extends ContactBase {}

export interface ContactUpdate {
  name?: string | null;
  job_title?: string | null;
  email?: string | null;
  phone?: string | null;
  source?: string | null;
  verification_status?: string | null;
  outreach_eligibility?: string | null;
  is_suppressed?: boolean | null;
}

export interface ContactRead extends ContactBase, TimestampMixin {
  id: string;
  client_company_id: string;
}

// ---------- Lead ----------
export interface LeadBase {
  prospect_company_id: string;
  contact_id: string | null;
  source: string;
  qualification_score: number;
  qualification_reasoning: string | null;
  lead_stage: string;
  verification_status: string;
  contact_eligibility: string;
  assigned_agent: string | null;
}

export interface LeadCreate extends LeadBase {}

export interface LeadUpdate {
  source?: string | null;
  qualification_score?: number | null;
  qualification_reasoning?: string | null;
  lead_stage?: string | null;
  verification_status?: string | null;
  contact_eligibility?: string | null;
  assigned_agent?: string | null;
}

export interface LeadRead extends LeadBase, TimestampMixin {
  id: string;
  client_company_id: string;
  prospect_company_id: string;
  contact_id: string | null;
}

// ---------- Deal ----------
export interface DealBase {
  lead_id: string;
  product_service: string | null;
  quoted_amount: number | null;
  currency: string;
  deal_stage: string;
  expected_close_date: string | null;
  actual_close_date: string | null;
  lost_reason: string | null;
}

export interface DealCreate extends DealBase {}

export interface DealUpdate {
  product_service?: string | null;
  quoted_amount?: number | null;
  currency?: string | null;
  deal_stage?: string | null;
  expected_close_date?: string | null;
  actual_close_date?: string | null;
  lost_reason?: string | null;
}

export interface DealRead extends DealBase, TimestampMixin {
  id: string;
  client_company_id: string;
  lead_id: string;
}

// ---------- CRM activity ----------
export interface CrmActivityBase {
  activity_type: string;
  occurred_at: string | null;
  actor_type: string;
  activity_summary: string | null;
  execution_status: string;
}

export interface CrmActivityCreate extends CrmActivityBase {}

export interface CrmActivityRead extends CrmActivityBase, TimestampMixin {
  id: string;
  client_company_id: string;
  lead_id: string | null;
  deal_id: string | null;
}

// ---------- Audit event ----------
export interface AuditEventBase {
  entity_type: string;
  entity_id: string;
  event_type: string;
  actor: string | null;
  correlation_id: string | null;
  event_payload: string | null;
}

export interface AuditEventRead extends AuditEventBase, TimestampMixin {
  id: string;
  client_company_id: string;
}

// ---------- Pagination ----------
export interface PaginatedResponse<T> {
  items: T[];
  total: number;
  limit: number;
  offset: number;
}

// ---------- Error ----------
export interface ApiError {
  detail: string;
  status?: number;
}

// ---------- Dashboard ----------
export interface DashboardSummary {
  prospect_total: number;
  prospect_verified: number;
  prospect_unverified: number;
  contact_total: number;
  contact_outreach_unknown: number;
  contact_outreach_eligible: number;
  contact_outreach_blocked: number;
  contact_outreach_suppressed: number;
  lead_total: number;
  lead_stages: Record<string, number>;
  deal_total: number;
  deal_stages: Record<string, number>;
  deal_pipeline_by_currency: Record<string, number>;
  last_updated: string;
}

export interface DashboardResponse {
  summary: DashboardSummary;
  recent_activity: Array<{
    id: string;
    activity_type: string;
    activity_summary: string | null;
    actor_type: string;
    execution_status: string;
    lead_id: string | null;
    deal_id: string | null;
    created_at: string | null;
  }>;
}
