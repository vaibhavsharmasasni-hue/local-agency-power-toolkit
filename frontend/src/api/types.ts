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
  business_profile_id?: string | null;
  icp_id?: string | null;
}

export interface ResearchJobCreate extends ResearchJobBase {}

export interface ResearchJobUpdate extends ResearchJobBase {}

export interface ResearchJobRead extends ResearchJobBase {
  id: string;
  client_company_id: string;
  icp_snapshot?: Record<string, unknown> | null;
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
  icp_assessment?: Record<string, unknown> | null;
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

// ---------- Stage 15: Human Exception Review & CRM Handoff ----------
export interface ReviewStateResponse {
  candidate_id: string;
  company_name: string;
  review_state: string;
  is_imported_to_crm: boolean;
  crm_prospect_id: string | null;
  policy_version: string;
  authorization_level: string;
}

export interface ReviewDecisionRequest {
  decision: string;
  reason?: string | null;
  idempotency_key?: string | null;
}

export interface ApproveForHandoffRequest {
  idempotency_key?: string | null;
  opportunity_brief?: Record<string, unknown> | null;
}

export interface RevokeApprovalRequest {
  reason?: string | null;
  idempotency_key?: string | null;
}

export interface RequireFurtherResearchRequest {
  reason: string;
  idempotency_key?: string | null;
}

// Stage 15 review state constants
export const REVIEW_STATE = {
  PENDING_REVIEW: "PENDING_REVIEW",
  APPROVED_FOR_HANDOFF: "APPROVED_FOR_HANDOFF",
  FURTHER_RESEARCH_REQUIRED: "FURTHER_RESEARCH_REQUIRED",
  REJECTED: "REJECTED",
  SOURCE_RESTRICTED: "SOURCE_RESTRICTED",
  APPROVAL_EXPIRED: "APPROVAL_EXPIRED",
  APPROVAL_REVOKED: "APPROVAL_REVOKED",
  HANDOFF_COMPLETED: "HANDOFF_COMPLETED",
  HANDOFF_FAILED: "HANDOFF_FAILED",
} as const;


// ---------- Pagination ----------
export interface PaginatedResponse<T> {
  items: T[];
  total: number;
  limit: number;
  offset: number;
}

// Settings types
export interface SystemSettingsRead {
  site_name: string;
  site_description: string | null;
  maintenance_mode: boolean;
  registration_enabled: boolean;
  default_timezone: string;
  max_concurrent_calls: number;
  default_call_timeout: number;
  recording_enabled: boolean;
  recording_storage_path: string;
  consent_required: boolean;
  default_consent_expiry_days: number;
  dnc_check_enabled: boolean;
  scheduler_worker_count: number;
  scheduler_poll_interval: number;
  followup_max_retries: number;
  followup_retry_backoff: number;
  webhook_timeout: number;
  webhook_max_retries: number;
  audit_retention_days: number;
}

export interface SystemSettingsUpdate {
  site_name?: string;
  site_description?: string | null;
  maintenance_mode?: boolean;
  registration_enabled?: boolean;
  default_timezone?: string;
  max_concurrent_calls?: number;
  default_call_timeout?: number;
  recording_enabled?: boolean;
  recording_storage_path?: string;
  consent_required?: boolean;
  default_consent_expiry_days?: number;
  dnc_check_enabled?: boolean;
  scheduler_worker_count?: number;
  scheduler_poll_interval?: number;
  followup_max_retries?: number;
  followup_retry_backoff?: number;
  webhook_timeout?: number;
  webhook_max_retries?: number;
  audit_retention_days?: number;
}

export interface TenantSettingsRead {
  tenant_id: string;
  timezone: string;
  currency: string;
  language: string;
  name: string;
  business_hours_start: string;
  business_hours_end: string;
  business_days: string[];
  default_from_number: string;
  caller_id_name: string;
  max_daily_calls: number;
  max_concurrent_calls: number;
  consent_mode: string;
  require_explicit_consent: boolean;
  allowed_channels: string[];
  blocked_countries: string[];
  webhook_url: string;
  webhook_secret: string;
}

export interface TenantSettingsUpdate {
  timezone?: string;
  currency?: string;
  language?: string;
  name?: string;
  business_hours_start?: string;
  business_hours_end?: string;
  business_days?: string[];
  default_from_number?: string;
  caller_id_name?: string;
  max_daily_calls?: number;
  max_concurrent_calls?: number;
  consent_mode?: string;
  require_explicit_consent?: boolean;
  allowed_channels?: string[];
  blocked_countries?: string[];
  webhook_url?: string;
  webhook_secret?: string;
}

export interface WebhookEndpointCreate {
  name: string;
  url: string;
  events: string[];
  secret: string;
  active: boolean;
  retry_policy?: { max_attempts: number; backoff_seconds: number };
}

export interface WebhookEndpointRead {
  id: string;
  tenant_id: string;
  name: string;
  url: string;
  events: string[];
  secret_encrypted: string;
  active: boolean;
  retry_policy?: Record<string, unknown>;
  created_by: string;
  created_at: string;
  updated_at: string | null;
}

export interface WebhookEndpointUpdate {
  name?: string;
  url?: string;
  events?: string[];
  secret?: string;
  active?: boolean;
  retry_policy?: Record<string, unknown>;
}

export interface AuditLogRead {
  id: string;
  user_id: string;
  action: string;
  resource_type: string;
  resource_id: string;
  changes: string | null;
  ip_address: string | null;
  timestamp: string;
}

// Week 6 Telephony — Analytics types
export interface CampaignAnalyticsRead {
  campaign_id: string;
  total_calls: number;
  completed_calls: number;
  failed_calls: number;
  average_duration_seconds: number;
  total_cost_inr: number;
  campaigns_by_status?: Record<string, number>;
  top_campaigns_by_conversion?: Array<{ campaign_id: string; conversion_rate: number }>;
}

export interface ConsentAnalyticsRead {
  total_contacts: number;
  consent_granted: number;
  consent_revoked: number;
  consent_unknown: number;
  dnc_listed: number;
  by_channel?: Record<string, number>;
  by_type?: Record<string, number>;
}

export interface SchedulerAnalyticsRead {
  total_jobs: number;
  completed_jobs: number;
  failed_jobs: number;
  pending_jobs: number;
  average_claim_time_seconds: number;
  by_type?: Record<string, number>;
  by_priority?: Record<string, number>;
}

export interface FollowUpAnalyticsRead {
  total_tasks: number;
  completed_tasks: number;
  failed_tasks: number;
  pending_tasks: number;
  by_channel?: Record<string, number>;
  by_type?: Record<string, number>;
}

export interface CallSimulationAnalyticsRead {
  total_simulations: number;
  completed_simulations: number;
  failed_simulations: number;
  average_duration_seconds: number;
  by_direction?: Record<string, number>;
  by_final_state?: Record<string, number>;
}

// Week 6 Telephony — Simulation call types
export interface SimulationCallCreate {
  campaign_id: string;
  contact_id: string;
  phone_number: string;
  from_number?: string;
  to_number?: string;
  direction: "inbound" | "outbound" | "INBOUND" | "OUTBOUND";
  language?: string;
  simulate_duration_seconds?: number;
  simulate_events?: boolean;
  initial_state?: SimulationState;
}

export interface SimulationCallRead {
  id: string;
  campaign_id: string;
  contact_id: string;
  phone_number: string;
  direction: string;
  status: SimulationState;
  current_state?: SimulationState;
  from_number?: string;
  to_number?: string;
  duration_seconds?: number;
  total_events?: number;
  started_at?: string;
  simulated_events_count?: number;
  ended_at?: string;
  created_at: string;
  updated_at: string;
}

export interface SimulationEventCreate {
  call_id: string;
  event_type: SimulationEventType;
  timestamp_ms?: number;
  data?: Record<string, unknown>;
  details?: Record<string, unknown>;
}

export interface SimulationEventRead {
  id: string;
  call_id: string;
  event_type: string;
  details: Record<string, unknown>;
  timestamp: string;
  timestamp_ms?: number;
  data?: Record<string, unknown>;
  created_at: string;
}

export interface SimulationRecordingRead {
  id: string;
  call_id: string;
  format: string;
  duration_seconds: number;
  size_bytes: number;
  storage_path: string;
  created_at: string;
}

export type SimulationState =
  | "INITIATED"
  | "RINGING"
  | "ANSWERED"
  | "IN_PROGRESS"
  | "HOLD"
  | "TRANSFERRING"
  | "ENDED"
  | "FAILED"
  | "BUSY"
  | "NO_ANSWER";

export type SimulationEventType =
  | "AUDIO_START"
  | "AUDIO_STOP"
  | "DTMF_RECEIVED"
  | "SPEECH_RECOGNIZED"
  | "CALL_STATE_CHANGE"
  | "TRANSFER_INITIATED"
  | "TRANSFER_COMPLETED"
  | "RECORDING_STARTED"
  | "RECORDING_STOPPED"
  | "ERROR_OCCURRED"
  | "CUSTOM";

// ---------- Error ----------
export interface ApiError {
  detail: string;
  status?: number;
}

// ---------- Market Opportunities (Stage 03) ----------
export interface MarketSegment {
  industry: string;
  geography: string;
  research_job_id?: string | null;
  evidence_tier: string;
  status: string;
  limitation: string;
  total_records: number;
  unique_companies: number;
  duplicates_excluded: number;
  fit: Record<string, number>;
  exclusion: Record<string, number>;
  decisions: Record<string, number>;
  evidence_coverage: number;
  companies_with_source: number;
}

export interface MarketComparison {
  evidence_tier: string;
  comparable_segments: string[];
  insufficient_segments: string[];
  incomparable_jobs?: string[];
  hypotheses: string[];
  disclaimer: string;
}

export interface MarketOpportunitiesResponse {
  segments: MarketSegment[];
  comparison: MarketComparison;
}

export interface MarketSegmentCandidate {
  id: string;
  company_name: string;
  industry: string | null;
  region: string | null;
  city: string | null;
  research_status: string;
  icp_assessment?: Record<string, unknown> | null;
  source_url: string | null;
  observation_timestamp: string | null;
}

// ---------- Multi-Source Discovery (Stage 04) ----------
export interface DiscoverySource {
  source_id: string;
  publisher: string;
  source_category: string;
  retrieval_method: string;
  permitted_fields: string[];
  approval_status: string;
  live_access_allowed: boolean;
}

export interface DiscoveryRecord {
  company_name: string | null;
  industry: string | null;
  city: string | null;
  region: string | null;
  registration_id: string | null;
  source_id: string;
  source_record_id: string | null;
  provenance: string;
  duplicate_status: string;
  duplicate_of: string | null;
}

export interface DiscoveryResult {
  records: DiscoveryRecord[];
  total: number;
  confirmed_duplicates: number;
  possible_duplicates: number;
  distinct: number;
  sources: string[];
}

// ---------- Company Intelligence Dossier (Stage 05) ----------
export interface CompanyDossier {
  candidate_id: string;
  research_job_id: string;
  identity: {
    canonical_name: string;
    observed_names: { source_id: string; source_record_id: string; fact: string; observation_timestamp?: string | null }[];
    name_variant_count: number;
    registration_identifiers: string[];
    source_ids: string[];
    entity_resolution: string;
  };
  characteristics: {
    industry: string | null;
    city: string | null;
    region: string | null;
    business_description: string | null;
    published_services: string | null;
  };
  source_evidence: {
    source_id: string;
    source_record_id: string;
    source_url: string;
    source_title: string | null;
    fact_supported: string;
    confidence: string;
    verification_outcome: string;
    provenance: string;
    observation_timestamp?: string | null;
  }[];
  conflicts: { name_variants: string[]; note: string; unresolved_fields: string[] };
  coverage: { required_attributes: string[]; known: string[]; unknown: string[]; coverage_ratio: number };
  freshness: { status: string; observation_date?: string | null; import_date?: string | null; age_days?: number };
  icp_context?: Record<string, unknown> | null;
  further_verification_needs: string[];
  provenance: string[];
  generated_at: string;
}

// ---------- Source Trust & Freshness (Stage 06) ----------
export interface SourceTrustAssessment {
  candidate_id: string;
  governance: {
    source_ids: string[];
    fixture_sources: string[];
    live_sources: string[];
    status: string;
    note: string;
  };
  evidence_quality: {
    status: string;
    observations: number;
    corroborating_sources: number;
    note?: string;
  };
  freshness: {
    status: string;
    observation_date?: string | null;
    import_date?: string | null;
    age_days?: number;
    policy_ttl_days?: number;
    note: string;
  };
  relationships: {
    duplicate_observations: boolean;
    conflicting_observations: boolean;
    note: string;
  };
  evaluated_at: string;
  note: string;
}

// ---------- Buying Signals (Stage 07) ----------
export interface SignalEvent {
  event_id: string;
  event_type: string;
  verification: string;
  observed_claim: string;
  candidate_id: string;
  research_job_id: string;
  evidence_sources: string[];
  supporting_evidence: { evidence_id: string; candidate_id: string | null; source_url: string; source_record_id: string; source_title: string | null; fact_supported: string | null; observation_timestamp: string | null }[];
  contextual_evidence: { evidence_id: string; candidate_id: string | null; source_url: string; source_record_id: string; source_title: string | null; fact_supported: string | null; observation_timestamp: string | null }[];
  observation_timestamp: string | null;
  freshness: { status: string; observation_date: string | null; age_days: number | null };
  note: string;
  evaluated_at: string;
}

export interface SignalAssessment {
  candidate_id: string;
  company_name: string;
  events: SignalEvent[];
  event_count: number;
  note: string;
  distinctions: Record<string, string>;
}

export interface JobSignalsResponse {
  job_id: string;
  candidate_count: number;
  event_count: number;
  limit: number;
  offset: number;
  events: (SignalEvent & { company_name?: string })[];
  note: string;
}

// ---------- Business Need Hypothesis (Stage 08) ----------
export interface BusinessNeedHypothesis {
  hypothesis_id: string;
  candidate_id: string;
  research_job_id: string;
  client_service: string;
  proposed_need: string;
  supporting_evidence: string[];
  evidence_refs: { evidence_id: string; candidate_id: string | null; source_url: string; source_record_id: string; source_title: string | null; fact_supported: string | null; observation_timestamp: string | null }[];
  status: string;
  reasoning: string;
  counter_evidence: string;
  missing_information: string[];
  verification_questions: string[];
  note: string;
}

export interface BusinessNeedAssessment {
  candidate_id: string;
  company_name: string;
  client_services: string[];
  matched_services: string[];
  hypotheses: BusinessNeedHypothesis[];
  hypothesis_count: number;
  status: string;
  assessed_at: string;
  distinctions: Record<string, string>;
  note: string;
}

// ---------- Buyer Role Mapping (Stage 09) ----------
export interface BuyerRoleHypothesis {
  role_id: string;
  candidate_id: string;
  research_job_id: string;
  role_category: string;
  suggested_role: string;
  rationale: string;
  supporting_evidence: string[];
  evidence_refs: { evidence_id: string; candidate_id: string | null; source_url: string; source_record_id: string; source_title: string | null; fact_supported: string | null; observation_timestamp: string | null }[];
  verification_status: string;
  missing_information: string[];
  note: string;
}

export interface BuyerRoleAssessment {
  candidate_id: string;
  company_name: string;
  client_services: string[];
  matched_services: string[];
  roles: BuyerRoleHypothesis[];
  role_count: number;
  status: string;
  assessed_at: string;
  distinctions: Record<string, string>;
  note: string;
}

// ---------- Entity Graph (Stage 12) ----------
export interface EntityNode {
  candidate_id: string;
  company_name: string;
  normalized_name: string;
  research_job_id: string;
  is_duplicate: boolean;
  duplicate_of: string | null;
}

export interface EntityRelationship {
  entity_a: string;
  entity_b: string;
  relationship: string;
  classification: string;
  rule: string;
  evidence: string[];
}

export interface EntityGraph {
  nodes: EntityNode[];
  observations: { candidate_id: string; evidence_id: string; source_url: string; source_record_id: string; fact_supported: string; observation_timestamp?: string | null }[];
  relationships: EntityRelationship[];
  node_count: number;
  observation_count: number;
  relationship_count: number;
  total_candidates: number;
  processed_candidates: number;
  omitted_candidates: number;
  is_truncated: boolean;
  candidate_limit: number;
  note: string;
}

// ---------- Opportunity Prioritization (Stage 13) ----------
export interface PriorityDimension {
  level: string;
  [key: string]: unknown;
}

export interface OpportunityPriorityResult {
  candidate_id: string;
  research_job_id: string;
  company_name: string;
  priority_disposition: string;
  priority_policy_version: string;
  dimensions: Record<string, PriorityDimension>;
  positive_contributing_factors: string[];
  blocking_factors: string[];
  missing_information: string[];
  triggered_screening_rules: string[];
  supporting_evidence_record_ids: string[];
  contextual_evidence_references: {
    evidence_id: string;
    candidate_id: string | null;
    source_url: string;
    source_record_id: string;
    fact_supported: string;
  }[];
  identity_limitations: string[];
  human_review_requirements: {
    requirement: string;
    reason: string;
    severity: string;
    basis: string;
  }[];
  suggested_next_research_action: string;
  immutable_job_context: Record<string, unknown>;
  evaluation_timestamp: string;
  note: string;
}

export interface JobOpportunityPrioritiesResponse {
  job_id: string;
  client_company_id: string;
  priority_policy_version: string;
  cohort_scope: string;
  total_candidates: number;
  processed_candidates: number;
  omitted_candidates: number;
  is_truncated: boolean;
  candidate_limit: number;
  offset: number;
  priority_distribution: Record<string, number>;
  results: OpportunityPriorityResult[];
  evaluated_at: string;
  note: string;
}

// ---------- AI Opportunity Brief (Stage 14) ----------
export interface ObservedFact {
  fact_type: string;
  fact: string;
  evidence_id: string;
  source_id: string;
  source_record_id: string;
  source_url: string;
  source_title?: string | null;
  observation_timestamp?: string | null;
  verification_outcome?: string | null;
  provenance?: string | null;
}

export interface SourceClaim {
  fact_type: string;
  fact: string;
  evidence_id: string;
  source_id: string;
  source_record_id: string;
  source_url: string;
  source_title?: string | null;
  observation_timestamp?: string | null;
  verification_outcome?: string | null;
  note?: string;
}

export interface BusinessNeedHypothesisBrief {
  fact_type: string;
  hypothesis_id: string;
  client_service: string;
  proposed_need: string;
  reasoning: string;
  status: string;
  supporting_evidence: string[];
  evidence_refs: { evidence_id: string; candidate_id: string | null; source_url: string; source_record_id: string; source_title: string | null; fact_supported: string | null; observation_timestamp: string | null }[];
  counter_evidence: string;
  missing_information: string[];
  verification_questions: string[];
  note: string;
}

export interface RoleHypothesisBrief {
  fact_type: string;
  role_id: string;
  role_category: string;
  suggested_role: string;
  rationale: string;
  verification_status: string;
  supporting_evidence: string[];
  evidence_refs: { evidence_id: string; candidate_id: string | null; source_url: string; source_record_id: string; source_title: string | null; fact_supported: string | null; observation_timestamp: string | null }[];
  missing_information: string[];
  note: string;
}

export interface DiscoveryQuestion {
  question: string;
  type: string;
  basis: string;
}

export interface EvidenceLineageEntry {
  evidence_id: string;
  candidate_id: string;
  source_url: string;
  source_record_id: string;
  source_title: string | null;
  fact_supported: string;
  observation_timestamp: string | null;
  verification_outcome: string | null;
}

export interface OpportunityBriefResult {
  candidate_id: string;
  research_job_id: string;
  company_name: string;
  brief_disposition: string;
  brief_policy_version: string;
  authorization_level: string;
  observed_facts: ObservedFact[];
  source_claims: SourceClaim[];
  business_need_hypotheses: BusinessNeedHypothesisBrief[];
  role_hypotheses: RoleHypothesisBrief[];
  derived_assessments: Record<string, unknown>;
  discovery_questions: DiscoveryQuestion[];
  disposition_reasoning: string;
  missing_information: string[];
  blocking_factors: string[];
  suggested_next_action: string;
  evidence_lineage: EvidenceLineageEntry[];
  signal_events: any[];
  signal_event_count: number;
  service_context: string;
  immutable_job_context: Record<string, unknown>;
  evaluation_timestamp: string;
  note: string;
}

export interface JobOpportunityBriefsResponse {
  job_id: string;
  client_company_id: string;
  brief_policy_version: string;
  cohort_scope: string;
  total_candidates: number;
  processed_candidates: number;
  omitted_candidates: number;
  is_truncated: boolean;
  candidate_limit: number;
  offset: number;
  brief_distribution: Record<string, number>;
  results: OpportunityBriefResult[];
  evaluated_at: string;
  note: string;
}

// ---------- Negative Screening (Stage 11) ----------
export interface ScreeningRule {
  rule_id: string;
  category: string;
  severity: string;
  fact: string;
  status: string;
}

export interface ScreeningAssessment {
  candidate_id: string;
  research_job_id: string;
  company_name: string;
  evaluated_at: string;
  disposition: string;
  rules: ScreeningRule[];
  rule_count: number;
  service_context?: string;
  note: string;
}

// ---------- Qualification (Stage 10) ----------
export interface QualificationDimension {
  status: string;
  reasons?: string[];
  sources?: number;
  hypothesis_count?: number;
  role_count?: number;
  factors?: string[];
}

export interface QualificationAssessment {
  candidate_id: string;
  research_job_id: string;
  company_name: string;
  evaluated_at: string;
  dimensions: Record<string, QualificationDimension>;
  disposition: string;
  outreach_eligibility: string;
  service_context?: string;
  note: string;
}

// ---------- Business DNA (Stage 01) ----------
export interface BusinessProfile {
  id: string;
  client_company_id: string;
  business_name?: string | null;
  product_categories: string[];
  offerings: string[];
  problems_solved: string[];
  target_markets: string[];
  target_geography: string[];
  positioning?: string | null;
  value_propositions: string[];
  exclusions: string[];
  delivery_constraints: string[];
  differentiators: string[];
  required_qualifications: string[];
  missing_fields: string[];
  version: number;
  created_at: string;
  updated_at?: string | null;
}

export type BusinessProfileUpsert = Partial<Omit<BusinessProfile, "id" | "client_company_id" | "version" | "created_at" | "updated_at">>;

// ---------- ICP (Stage 02) ----------
export interface IdealCustomerProfile {
  id: string;
  client_company_id: string;
  business_profile_id: string;
  name: string;
  target_industries: string[];
  target_geography: string[];
  size_bands: string[];
  business_activities: string[];
  legal_status: string[];
  company_types: string[];
  buyer_roles: string[];
  positive_fit: string[];
  negative_fit: string[];
  required_criteria: string[];
  min_evidence?: string | null;
  version: number;
  created_at: string;
  updated_at?: string | null;
}

export type IdealCustomerProfileCreate = Omit<IdealCustomerProfile, "id" | "client_company_id" | "version" | "created_at" | "updated_at">;
export type IdealCustomerProfileUpdate = Partial<IdealCustomerProfileCreate>;

// ---------- Stage 16: Continuous Learning & Research Monitoring ----------

export interface ResearchFeedbackRead {
  id: string;
  client_company_id: string;
  candidate_id: string;
  research_job_id: string;
  reviewer_id: string;
  reviewer_actor: string;
  feedback_reason: string;
  feedback_reason_other: string | null;
  evidence_references: string[] | null;
  review_decision: string;
  policy_version: string;
  job_context: Record<string, unknown> | null;
  created_at: string;
}

export interface ResearchFeedbackCreate {
  candidate_id: string;
  research_job_id: string;
  feedback_reason: string;
  feedback_reason_other?: string | null;
  evidence_references?: string[] | null;
  review_decision: string;
  policy_version?: string | null;
  job_context?: Record<string, unknown> | null;
}

export interface PaginatedResearchFeedback {
  items: ResearchFeedbackRead[];
  total: number;
  limit: number;
  offset: number;
}

export interface MetricResult {
  metric_name: string;
  metric_value: number;
  numerator: number;
  denominator: number;
  sample_size: number;
  period_start: string;
  period_end: string;
  limitations: string | null;
}

export interface ResearchMonitoringSummary {
  tenant_id: string;
  period_start: string;
  period_end: string;
  jobs_created: number;
  jobs_completed: number;
  jobs_failed: number;
  source_observations: number;
  unique_candidates: number;
  duplicate_observations: number;
  identity_conflicts: number;
  missing_evidence: number;
  stale_evidence: number;
  source_restrictions: number;
  qualification_dispositions: Record<string, number>;
  priority_distributions: Record<string, number>;
  brief_generation_outcomes: Record<string, number>;
  human_review_decisions: Record<string, number>;
  authorized_handoff_outcomes: Record<string, number>;
  metrics: MetricResult[];
  generated_at: string;
}

export interface QualityMetric {
  name: string;
  value: number | null;
  numerator: number;
  denominator: number;
  sample_size: number;
  period_start: string;
  period_end: string;
  limitations: string | null;
}

export interface ResearchQualityMetrics {
  tenant_id: string;
  period_start: string;
  period_end: string;
  evidence_coverage_rate: QualityMetric;
  missing_information_rate: QualityMetric;
  identity_conflict_rate: QualityMetric;
  duplicate_observation_rate: QualityMetric;
  research_job_failure_rate: QualityMetric;
  human_review_rejection_rate: QualityMetric;
  further_research_requirement_rate: QualityMetric;
  authorized_handoff_failure_rate: QualityMetric;
}

export interface FeedbackReasonCount {
  reason: string;
  count: number;
}

export interface ResearchFeedbackSummary {
  tenant_id: string;
  period_start: string;
  period_end: string;
  total_feedback: number;
  feedback_by_reason: FeedbackReasonCount[];
  feedback_by_decision: Record<string, number>;
  recent_feedback: ResearchFeedbackRead[];
  generated_at: string;
}

export interface LearningRecommendation {
  recommendation_id: string;
  problem_category: string;
  supporting_feedback_records: string[];
  relevant_evidence_ids: string[];
  sample_size: number;
  affected_research_scope: string;
  current_policy_version: string;
  proposed_improvement: string;
  expected_validation_method: string;
  limitations_and_uncertainty: string;
  status: string;
  generated_at: string;
}

export interface LearningRecommendations {
  tenant_id: string;
  period_start: string;
  period_end: string;
  recommendations: LearningRecommendation[];
  generated_at: string;
}

export interface HealthAlert {
  alert_id: string;
  alert_type: string;
  severity: string;
  description: string;
  affected_resources: string[];
  detected_at: string;
  requires_action: boolean;
}

export interface ResearchHealthAlerts {
  tenant_id: string;
  period_start: string;
  period_end: string;
  alerts: HealthAlert[];
  generated_at: string;
}

export interface MonitoringQuery {
  period_start?: string | null;
  period_end?: string | null;
  job_id?: string | null;
}

export const RESEARCH_MONITORING_POLICY_VERSION = "1.0";

// Valid feedback reasons (must match backend FEEDBACK_REASONS)
export const FEEDBACK_REASONS: Record<string, string> = {
  incorrect_identity: "Incorrect company identity",
  incorrect_industry: "Incorrect industry classification",
  weak_icp_relevance: "Weak ICP relevance",
  insufficient_evidence: "Insufficient evidence",
  stale_source: "Stale source information",
  duplicate_candidate: "Duplicate candidate",
  incorrect_business_need: "Incorrect business need hypothesis",
  inappropriate_buyer_role: "Inappropriate buyer role hypothesis",
  explicit_exclusion: "Explicit exclusion",
  source_governance_restriction: "Source governance restriction",
  other: "Other documented review reason",
};
// ---------------------------------------------------------------------------
// Stage SE-01: AI Sales Expert foundation
// ---------------------------------------------------------------------------

export interface SalesOpportunityContextRead {
  id: string;
  client_company_id: string;
  candidate_id: string;
  research_job_id: string;
  crm_opportunity_reference: string | null;
  brief_schema_version: string;
  research_priority: string | null;
  company_name: string;
  readiness_state: string;
  authorization_level: string;
  context_snapshot: Record<string, unknown> | null;
  created_at: string;
  updated_at: string;
}

export interface SalesOpportunityContextCreate {
  candidate_id: string;
  research_job_id: string;
  crm_opportunity_reference?: string | null;
  brief_schema_version?: string;
  research_priority?: string | null;
  company_name: string;
}

export interface SalesOpportunityContextReadWithBrief extends SalesOpportunityContextRead {
  opportunity_brief_disposition?: string | null;
  observed_facts_count: number;
  hypotheses_count: number;
  missing_information_count: number;
  blocking_factors: string[];
}

export interface SalesPreparationSessionRead {
  id: string;
  client_company_id: string;
  candidate_id: string;
  research_job_id: string;
  sales_opportunity_context_id: string;
  session_state: string;
  sales_policy_version: string;
  created_at: string;
  updated_at: string;
}

export interface SalesPreparationSessionCreate {
  sales_opportunity_context_id: string;
}

export interface SalesReadinessGate {
  candidate_id: string;
  research_job_id: string;
  readiness_state: string;
  authorization_level: string;
  blocking_reasons: string[];
  missing_prerequisites: string[];
  evidence_ids_preserved: boolean;
  human_review_completed: boolean;
  identity_conflict_unresolved: boolean;
  source_restricted: boolean;
  explicitly_excluded: boolean;
  crm_import_approved: boolean;
  crm_import_grants_outreach: boolean;
  evaluated_at: string;
}

export interface SalesOpportunityIntake {
  candidate_id: string;
  research_job_id: string;
  tenant_id: string;
  crm_opportunity_reference: string | null;
  opportunity_brief_reference: string | null;
  brief_schema_version: string;
  research_priority: string | null;
  company_name: string;
  company_intelligence: Record<string, unknown>[] | null;
  business_need_hypotheses: Record<string, unknown>[];
  buyer_role_hypotheses: Record<string, unknown>[];
  supporting_evidence_ids: string[];
  contextual_evidence_ids: string[];
  suggested_discovery_questions: string[];
  missing_information: string[];
  identity_limitations: string[];
  screening_restrictions: string[];
  human_review_status: string | null;
  authorization_level: string;
  readiness_state: string;
  sales_policy_version: string;
  created_at: string;
}

export interface SalesCommercialGuardrails {
  approved_products_services: string[];
  approved_claims: string[];
  pricing_available: boolean;
  discount_authority: string;
  commercial_exclusions: string[];
  required_human_approvals: string[];
  pricing_unknown: boolean;
  no_invented_quotations: boolean;
  no_invented_discounts: boolean;
  no_payment_execution: boolean;
  no_contract_execution: boolean;
  policy_version: string;
  note: string;
}

export interface PaginatedSalesOpportunityContext {
  items: SalesOpportunityContextRead[];
  total: number;
  limit: number;
  offset: number;
}

export interface PaginatedSalesPreparationSession {
  items: SalesPreparationSessionRead[];
  total: number;
  limit: number;
  offset: number;
}

// ========================================================================
// WEEK 6 TELEPHONY INFRASTRUCTURE TYPES
// ========================================================================

// Telephony Provider
export interface CallState {
  state: "IDLE" | "INITIALIZING" | "RINGING" | "CONNECTED" | "ON_HOLD" | "TRANSFERRING" | "ESCALATED" | "ENDED" | "FAILED" | "CANCELLED" | "TIMED_OUT";
  call_id: string;
  tenant_id: string;
  direction: "inbound" | "outbound";
  from_number: string;
  to_number: string;
  started_at: string | null;
  ended_at: string | null;
  duration_seconds: number;
  audio_stream_url: string | null;
  metadata: Record<string, unknown>;
}

export interface CallEvent {
  event_type: string;
  timestamp: string;
  from_state: string;
  to_state: string;
  details: Record<string, unknown>;
}

export interface CallRequest {
  call_id?: string;
  direction: "inbound" | "outbound";
  from_number: string;
  to_number: string;
  tenant_id: string;
  metadata?: Record<string, unknown>;
}

export interface CallResult {
  success: boolean;
  call_id: string;
  message: string;
  error_code?: string;
}

export interface AudioStreamConfig {
  sample_rate: number;
  channels: number;
  format: string;
}

export interface TelephonyProviderHealth {
  healthy: boolean;
  provider_type: string;
  latency_ms: number;
  last_check: string;
  details: Record<string, unknown>;
}

// Consent & Authorization
export type ConsentStatus = "UNKNOWN" | "GRANTED" | "REVOKED" | "EXPIRED" | "OPTED_OUT" | "PENDING_VERIFICATION";
export type ConsentProvenance = "EXPLICIT_OPT_IN" | "IMPLIED_BUSINESS_RELATIONSHIP" | "LEGITIMATE_INTEREST" | "CONTRACTUAL_NECESSITY" | "LEGAL_OBLIGATION" | "MANUAL_VERIFICATION";
export type CommunicationChannel = "VOICE" | "EMAIL" | "SMS" | "WHATSAPP" | "LINKEDIN" | "IN_APP";
export type CommunicationPurpose = "SALES_OUTREACH" | "MARKETING" | "TRANSACTIONAL" | "SUPPORT" | "SURVEY" | "COMPLIANCE";

export interface ConsentRecordBase {
  contact_id: string;
  status: ConsentStatus;
  provenance: ConsentProvenance;
  purpose: CommunicationPurpose;
  channel: CommunicationChannel;
  granted_at?: string | null;
  expires_at?: string | null;
  revoked_at?: string | null;
  revocation_reason?: string | null;
  verification_token?: string | null;
  verified_at?: string | null;
  verified_by?: string | null;
  requires_human_approval: boolean;
  approved_by?: string | null;
  approved_at?: string | null;
  metadata?: Record<string, unknown>;
}

export interface ConsentRecordCreate extends ConsentRecordBase {}

export interface ConsentRecordRead extends ConsentRecordBase {
  id: string;
  tenant_id: string;
  created_at: string;
  updated_at: string;
}

export interface DoNotContactRecordBase {
  identifier: string;
  identifier_type: "EMAIL" | "PHONE" | "DOMAIN" | "COMPANY_NAME";
  channels: CommunicationChannel[];
  purposes: CommunicationPurpose[];
  reason: string;
  source: string;
  expires_at: string | null;
}

export interface DoNotContactRecordCreate extends DoNotContactRecordBase {}

export interface DoNotContactRecordRead extends DoNotContactRecordBase {
  id: string;
  created_at: string;
  updated_at: string;
}

export interface AuthorizationRequest {
  contact_id: string;
  purpose: CommunicationPurpose;
  channel: CommunicationChannel;
  opportunity_id?: string;
  campaign_id?: string;
}

export interface AuthorizationResult {
  authorized: boolean;
  reason: string;
  consent_record?: ConsentRecordRead;
  dnc_match?: DoNotContactRecordRead;
}

export interface PreparationAuthResult {
  authorized: boolean;
  reason: string;
  consent_record?: ConsentRecordRead;
  dnc_match?: DoNotContactRecordRead;
  blocked_states: ConsentStatus[];
}

// Campaign Configuration
export type CampaignMode = "SIMULATION_ONLY" | "LIVE"; // SIMULATION_ONLY enforced
export type CampaignStatus = "DRAFT" | "PENDING_APPROVAL" | "ACTIVE" | "PAUSED" | "COMPLETED" | "TERMINATED" | "EMERGENCY_STOPPED";
export type CallingPreference = "BUSINESS_HOURS" | "EXTENDED_HOURS" | "WEEKEND_ALLOWED" | "FOLLOW_LOCAL_TIMEZONE";
export type PriorityRule = "FIFO" | "PRIORITY_WEIGHTED" | "SCORE_BASED" | "TIMEZONE_OPTIMIZED";
export type EscalationPolicy = "IMMEDIATE" | "AFTER_3_ATTEMPTS" | "AFTER_OBJECTION" | "HUMAN_REVIEW_REQUIRED";

export interface CampaignBase {
  name: string;
  description: string | null;
  mode: CampaignMode;
  calling_preferences: CallingPreference[];
  languages: string[];
  priority_rule: PriorityRule;
  max_attempts_per_contact: number;
  cooldown_hours: number;
  escalation_policy: EscalationPolicy;
  daily_budget_limit: number | null;
  monthly_budget_limit: number | null;
  requires_approval: boolean;
  approval_required_roles: string[];
}

export interface CampaignCreate extends CampaignBase {}

export interface CampaignUpdate {
  name?: string;
  description?: string | null;
  calling_preferences?: CallingPreference[];
  languages?: string[];
  priority_rule?: PriorityRule;
  max_attempts_per_contact?: number;
  cooldown_hours?: number;
  escalation_policy?: EscalationPolicy;
  daily_budget_limit?: number | null;
  monthly_budget_limit?: number | null;
  requires_approval?: boolean;
  approval_required_roles?: string[];
}

export interface CampaignRead extends CampaignBase {
  id: string;
  tenant_id: string;
  status: CampaignStatus;
  created_by: string;
  updated_by: string | null;
  approved_by: string | null;
  approved_at: string | null;
  created_at: string;
  updated_at: string;
}

export interface CampaignScheduleBase {
  campaign_id: string;
  cron_expression: string;
  timezone: string;
  active_window_start: string; // HH:MM
  active_window_end: string;   // HH:MM
  max_calls_per_window: number;
  is_active: boolean;
}

export interface CampaignScheduleCreate extends CampaignScheduleBase {}

export interface CampaignScheduleRead extends CampaignScheduleBase {
  id: string;
  tenant_id: string;
  created_at: string;
  updated_at: string;
}

// Scheduler
export type JobStatus = "SCHEDULED" | "PENDING_PERMISSION" | "AUTHORIZED" | "QUEUED" | "IN_PROGRESS" | "COMPLETED" | "FAILED" | "CANCELLED" | "EXPIRED" | "RETRY_SCHEDULED";
export type JobPriority = "LOW" | "NORMAL" | "HIGH" | "URGENT" | "EMERGENCY";

export interface ScheduledCallJobBase {
  campaign_id: string;
  contact_id: string;
  opportunity_id?: string | null;
  scheduled_at: string;
  timezone: string;
  priority: number; // 0=LOW, 50=NORMAL, 100=HIGH, 200=URGENT, 500=EMERGENCY
  sequence_number: number;
  direction: "inbound" | "outbound";
  phone_number: string;
  language: string;
  max_attempts: number;
  cooldown_duration_hours: number;
  idempotency_key: string;
  metadata?: Record<string, unknown>;
}

export interface ScheduledCallJobCreate extends ScheduledCallJobBase {}

export interface ScheduledCallJobRead extends ScheduledCallJobBase {
  id: string;
  tenant_id: string;
  status: JobStatus;
  attempt_count: number;
  last_attempt_at: string | null;
  last_error: string | null;
  permission_checked_at: string | null;
  permission_result: string | null;
  consent_record_id: string | null;
  started_at: string | null;
  completed_at: string | null;
  call_id: string | null;
  cancelled_at: string | null;
  cancellation_reason: string | null;
  cancelled_by: string | null;
  created_by: string;
  updated_by: string | null;
  created_at: string;
  updated_at: string;
}

export interface ScheduleJobRequest {
  campaign_id: string;
  contact_id: string;
  opportunity_id?: string;
  scheduled_at?: string;
  timezone?: string;
  priority?: number;
  sequence_number?: number;
  direction?: "inbound" | "outbound";
  phone_number?: string;
  language?: string;
  max_attempts?: number;
  cooldown_duration_hours?: number;
  idempotency_key?: string;
  metadata?: Record<string, unknown>;
}

export interface ScheduleJobResult {
  success: boolean;
  job?: ScheduledCallJobRead;
  message: string;
  errors?: string[];
}

export interface ClaimJobsRequest {
  limit?: number;
  max_priority?: number;
}

export interface ClaimJobsResult {
  success: boolean;
  jobs: ScheduledCallJobRead[];
  message: string;
}

export interface SchedulerStats {
  tenant_id: string;
  worker_id: string;
  job_counts: Record<string, number>;
  total: number;
  timestamp: string;
}

export interface CampaignPauseRecordRead {
  id: string;
  tenant_id: string;
  campaign_id: string;
  pause_type: "PAUSE" | "EMERGENCY_STOP";
  reason: string | null;
  affected_job_count: number;
  cancelled_job_ids: string[];
  initiated_by: string;
  resolved: boolean;
  resolved_at: string | null;
  resolved_by: string | null;
  created_at: string;
  updated_at: string;
}

// Follow-up Intelligence
export type FollowUpChannel = "EMAIL" | "VOICE" | "SMS" | "LINKEDIN" | "WHATSAPP" | "MANUAL";
export type FollowUpTemplateType = "INITIAL" | "NURTURE" | "OBJECTION" | "PROPOSAL" | "CLOSING" | "REENGAGEMENT" | "CUSTOM";
export type FollowUpStatus = "DRAFT" | "PENDING_APPROVAL" | "ACTIVE" | "PAUSED" | "COMPLETED" | "CANCELLED";
export type FollowUpTaskStatus = "PENDING" | "READY" | "IN_PROGRESS" | "COMPLETED" | "FAILED" | "SKIPPED" | "CANCELLED";

export interface FollowUpTemplateBase {
  name: string;
  template_type: FollowUpTemplateType;
  channel: FollowUpChannel;
  subject_template: string | null;
  body_template: string;
  variables?: Record<string, unknown>;
  delay_hours: number;
  priority: number;
  conditions?: Record<string, unknown>;
  campaign_id?: string;
}

export interface FollowUpTemplateCreate extends FollowUpTemplateBase {}

export interface FollowUpTemplateUpdate {
  name?: string;
  template_type?: FollowUpTemplateType;
  channel?: FollowUpChannel;
  subject_template?: string | null;
  body_template?: string;
  variables?: Record<string, unknown>;
  delay_hours?: number;
  priority?: number;
  conditions?: Record<string, unknown>;
  status?: FollowUpStatus;
}

export interface FollowUpTemplateRead extends FollowUpTemplateBase {
  id: string;
  tenant_id: string;
  campaign_id: string | undefined;
  status: FollowUpStatus;
  version: number;
  created_by: string;
  updated_by: string | null;
  created_at: string;
  updated_at: string;
}

export interface FollowUpSequenceBase {
  name: string;
  campaign_id: string;
  description?: string | null;
  trigger_type: string; // "CALL_COMPLETED", "NO_ANSWER", "OBJECTION", "MANUAL"
  trigger_conditions?: Record<string, unknown>;
  max_steps: number;
  stop_on_reply: boolean;
  stop_on_meeting_booked: boolean;
}

export interface FollowUpSequenceCreate extends FollowUpSequenceBase {}

export interface FollowUpSequenceUpdate {
  name?: string;
  description?: string | null;
  trigger_type?: string;
  trigger_conditions?: Record<string, unknown>;
  max_steps?: number;
  stop_on_reply?: boolean;
  stop_on_meeting_booked?: boolean;
  status?: FollowUpStatus;
}

export interface FollowUpSequenceRead extends FollowUpSequenceBase {
  id: string;
  tenant_id: string;
  status: FollowUpStatus;
  created_by: string;
  updated_by: string | null;
  created_at: string;
  updated_at: string;
  steps?: FollowUpSequenceStepRead[];
}

export interface FollowUpSequenceStepBase {
  sequence_id: string;
  template_id: string;
  step_number: number;
  delay_hours_override?: number;
  conditions?: Record<string, unknown>;
}

export interface FollowUpSequenceStepCreate extends FollowUpSequenceStepBase {}

export interface FollowUpSequenceStepRead extends FollowUpSequenceStepBase {
  id: string;
  tenant_id: string;
  template?: FollowUpTemplateRead;
}

export interface FollowUpTaskBase {
  campaign_id?: string;
  sequence_id?: string;
  template_id?: string;
  contact_id: string;
  opportunity_id?: string;
  channel: FollowUpChannel;
  subject?: string;
  body: string;
  variables_used?: Record<string, unknown>;
  scheduled_at: string;
  timezone: string;
}

export interface FollowUpTaskCreate extends FollowUpTaskBase {}

export interface FollowUpTaskRead extends FollowUpTaskBase {
  id: string;
  tenant_id: string;
  status: FollowUpTaskStatus;
  executed_at: string | null;
  execution_result?: Record<string, unknown>;
  error_message: string | null;
  retry_count: number;
  max_retries: number;
  created_by: string;
  updated_by: string | null;
  created_at: string;
  updated_at: string;
}

export interface TriggerSequenceRequest {
  sequence_id: string;
  contact_id: string;
  opportunity_id?: string;
  trigger_data?: Record<string, unknown>;
  timezone?: string;
}

export interface TriggerSequenceResult {
  success: boolean;
  tasks_created: number;
  task_ids: string[];
  message: string;
  errors?: string[];
}

export interface PaginatedResponse<T> {
  items: T[];
  total: number;
  limit: number;
  offset: number;
}