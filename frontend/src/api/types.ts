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

// ---------- Research Job ----------
export interface ResearchJobBase {
  target_industry: string | null;
  target_geography: string | null;
  target_product_service: string | null;
  max_candidates: number;
  research_status: string;
  error_details: string | null;
}

export interface ResearchJobCreate extends ResearchJobBase {}

export interface ResearchJobUpdate extends ResearchJobBase {}

export interface ResearchJobRead extends ResearchJobBase {
  id: string;
  client_company_id: string;
  created_at: string;
  updated_at: string;
}

// ---------- Research Candidate ----------
export interface ResearchCandidateBase {
  company_name: string;
  website: string | null;
  domain: string | null;
  industry: string | null;
  city: string | null;
  region: string | null;
  business_description: string | null;
  published_services: string | null;
  data_source: string | null;
  source_url: string | null;
  research_status: string;
  verification_status: string;
  qualification_score: number;
  qualification_explanation: string | null;
  qualification_confidence: string;
  is_duplicate: boolean;
  duplicate_of: string | null;
  is_imported_to_crm: boolean;
  crm_prospect_id: string | null;
}

export interface ResearchCandidateCreate extends ResearchCandidateBase {}

export interface ResearchCandidateUpdate extends ResearchCandidateBase {}

export interface ResearchCandidateRead extends ResearchCandidateBase {
  id: string;
  client_company_id: string;
  research_job_id: string;
  normalized_name: string;
  is_deleted: boolean;
  deleted_at: string | null;
  created_at: string;
  updated_at: string;
}

// ---------- Research Evidence ----------
export interface ResearchEvidenceBase {
  source_url: string;
  source_title: string | null;
  source_classification: string | null;
  fact_supported: string;
  confidence: string | null;
  verification_outcome: string | null;
}

export interface ResearchEvidenceCreate extends ResearchEvidenceBase {}

export interface ResearchEvidenceRead extends ResearchEvidenceBase {
  id: string;
  client_company_id: string;
  candidate_id: string;
  observation_timestamp: string;
  is_deleted: boolean;
  deleted_at: string | null;
  created_at: string;
  updated_at: string;
}

// ---------- Research Review ----------
export interface ResearchReviewBase {
  reviewer_actor?: string | null;
  decision: string;
  reason?: string | null;
  crm_import_reference?: string | null;
}

export interface ResearchReviewCreate extends ResearchReviewBase {}

export interface ResearchReviewRead extends ResearchReviewBase {
  id: string;
  client_company_id: string;
  candidate_id: string;
  reviewer_actor: string;
  created_at: string;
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
