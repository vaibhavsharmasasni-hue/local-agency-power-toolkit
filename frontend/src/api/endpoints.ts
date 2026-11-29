import { api } from "./client";
import type {
  ProspectCompanyCreate,
  ProspectCompanyRead,
  ContactCreate,
  ContactRead,
  LeadCreate,
  LeadRead,
  DealCreate,
  DealRead,
  CrmActivityCreate,
  CrmActivityRead,
  AuditEventRead,
  DashboardResponse,
  PaginatedResponse,
  ResearchJobRead,
  ResearchJobCreate,
  ResearchJobUpdate,
  ResearchCandidateRead,
  ResearchCandidateUpdate,
  ResearchEvidenceRead,
  ResearchReviewRead,
  ReviewStateResponse,
  ReviewDecisionRequest,
  ApproveForHandoffRequest,
  RevokeApprovalRequest,
  RequireFurtherResearchRequest,
  // Week 6 Telephony Types
  CallState,
  CallRequest,
  CallResult,
  TelephonyProviderHealth,
  ConsentRecordCreate,
  ConsentRecordRead,
  DoNotContactRecordCreate,
  DoNotContactRecordRead,
  AuthorizationRequest,
  AuthorizationResult,
  PreparationAuthResult,
  CampaignCreate,
  CampaignUpdate,
  CampaignRead,
  CampaignScheduleCreate,
  CampaignScheduleRead,
  ScheduleJobRequest,
  ScheduleJobResult,
  ClaimJobsRequest,
  ClaimJobsResult,
  SchedulerStats,
  CampaignPauseRecordRead,
  FollowUpTemplateCreate,
  FollowUpTemplateUpdate,
  FollowUpTemplateRead,
  FollowUpSequenceCreate,
  FollowUpSequenceUpdate,
  FollowUpSequenceRead,
  FollowUpSequenceStepCreate,
  FollowUpSequenceStepRead,
  FollowUpTaskRead,
  TriggerSequenceRequest,
  TriggerSequenceResult,
  // Analytics types
  CampaignAnalyticsRead,
  ConsentAnalyticsRead,
  SchedulerAnalyticsRead,
  FollowUpAnalyticsRead,
  CallSimulationAnalyticsRead,
  // Simulation call types
  SimulationCallCreate,
  SimulationCallRead,
  SimulationEventCreate,
  SimulationEventRead,
  SimulationRecordingRead,
  SimulationState,
  // Settings types
  SystemSettingsRead,
  SystemSettingsUpdate,
  TenantSettingsRead,
  TenantSettingsUpdate,
  WebhookEndpointCreate,
  WebhookEndpointRead,
  WebhookEndpointUpdate,
  AuditLogRead,
} from "./types";

export type {
  ProspectCompanyCreate,
  ProspectCompanyRead,
  ContactCreate,
  ContactRead,
  LeadCreate,
  LeadRead,
  DealCreate,
  DealRead,
  CrmActivityCreate,
  CrmActivityRead,
  AuditEventRead,
  DashboardResponse,
  PaginatedResponse,
  ResearchJobRead,
  ResearchJobCreate,
  ResearchJobUpdate,
  ResearchCandidateRead,
  ResearchCandidateUpdate,
  ResearchEvidenceRead,
  ResearchReviewRead,
  ReviewStateResponse,
  ReviewDecisionRequest,
  ApproveForHandoffRequest,
  RevokeApprovalRequest,
  RequireFurtherResearchRequest,
  CallState,
  CallRequest,
  CallResult,
  TelephonyProviderHealth,
  ConsentRecordCreate,
  ConsentRecordRead,
  DoNotContactRecordCreate,
  DoNotContactRecordRead,
  AuthorizationRequest,
  AuthorizationResult,
  PreparationAuthResult,
  CampaignCreate,
  CampaignUpdate,
  CampaignRead,
  CampaignScheduleCreate,
  CampaignScheduleRead,
  ScheduleJobRequest,
  ScheduleJobResult,
  ClaimJobsRequest,
  ClaimJobsResult,
  SchedulerStats,
  CampaignPauseRecordRead,
  FollowUpTemplateCreate,
  FollowUpTemplateUpdate,
  FollowUpTemplateRead,
  FollowUpSequenceCreate,
  FollowUpSequenceUpdate,
  FollowUpSequenceRead,
  FollowUpSequenceStepCreate,
  FollowUpSequenceStepRead,
  FollowUpTaskRead,
  TriggerSequenceRequest,
  TriggerSequenceResult,
  CampaignAnalyticsRead,
  ConsentAnalyticsRead,
  SchedulerAnalyticsRead,
  FollowUpAnalyticsRead,
  CallSimulationAnalyticsRead,
  SimulationCallCreate,
  SimulationCallRead,
  SimulationEventCreate,
  SimulationEventRead,
  SimulationRecordingRead,
  SimulationState,
  SimulationEventType,
  // Campaign enums
  CampaignStatus,
  CampaignMode,
  CallingPreference,
  PriorityRule,
  EscalationPolicy,
  // Consent enums
  ConsentStatus,
  ConsentProvenance,
  CommunicationChannel,
  CommunicationPurpose,
  // Follow-up enums
  FollowUpChannel,
  FollowUpTemplateType,
  FollowUpStatus,
  FollowUpTaskStatus,
  // Scheduler enums
  JobStatus,
  JobPriority,
  // Scheduler read types
  ScheduledCallJobRead,
  // Settings types
  SystemSettingsRead,
  SystemSettingsUpdate,
  TenantSettingsRead,
  TenantSettingsUpdate,
  WebhookEndpointCreate,
  WebhookEndpointRead,
  WebhookEndpointUpdate,
  AuditLogRead,
} from "./types";

export async function listProspectCompanies(
  params?: { limit?: number; offset?: number; verification_status?: string; search?: string }
): Promise<PaginatedResponse<ProspectCompanyRead>> {
  const qs = new URLSearchParams();
  if (params?.limit !== undefined) qs.set("limit", String(params.limit));
  if (params?.offset !== undefined) qs.set("offset", String(params.offset));
  if (params?.verification_status) qs.set("verification_status", params.verification_status);
  if (params?.search) qs.set("search", params.search);
  const query = qs.toString() ? `?${qs.toString()}` : "";
  return api.get<PaginatedResponse<ProspectCompanyRead>>(`/prospect-companies/${query}`);
}

export async function createProspectCompany(data: ProspectCompanyCreate): Promise<ProspectCompanyRead> {
  return api.post<ProspectCompanyRead>("/prospect-companies/", data);
}

export async function readProspectCompany(id: string): Promise<ProspectCompanyRead> {
  return api.get<ProspectCompanyRead>(`/prospect-companies/${id}`);
}

export async function listContacts(
  params?: { limit?: number; offset?: number; outreach_eligibility?: string }
): Promise<PaginatedResponse<ContactRead>> {
  const qs = new URLSearchParams();
  if (params?.limit !== undefined) qs.set("limit", String(params.limit));
  if (params?.offset !== undefined) qs.set("offset", String(params.offset));
  if (params?.outreach_eligibility) qs.set("outreach_eligibility", params.outreach_eligibility);
  const query = qs.toString() ? `?${qs.toString()}` : "";
  return api.get<PaginatedResponse<ContactRead>>(`/contacts/${query}`);
}

export async function createContact(data: ContactCreate): Promise<ContactRead> {
  return api.post<ContactRead>("/contacts/", data);
}

export async function readContact(id: string): Promise<ContactRead> {
  return api.get<ContactRead>(`/contacts/${id}`);
}

export async function listLeads(
  params?: { limit?: number; offset?: number; lead_stage?: string }
): Promise<PaginatedResponse<LeadRead>> {
  const qs = new URLSearchParams();
  if (params?.limit !== undefined) qs.set("limit", String(params.limit));
  if (params?.offset !== undefined) qs.set("offset", String(params.offset));
  if (params?.lead_stage) qs.set("lead_stage", params.lead_stage);
  const query = qs.toString() ? `?${qs.toString()}` : "";
  return api.get<PaginatedResponse<LeadRead>>(`/leads/${query}`);
}

export async function createLead(data: LeadCreate): Promise<LeadRead> {
  return api.post<LeadRead>("/leads/", data);
}

export async function readLead(id: string): Promise<LeadRead> {
  return api.get<LeadRead>(`/leads/${id}`);
}

export async function updateLeadStage(id: string, leadStage: string): Promise<LeadRead> {
  return api.put<LeadRead>(`/leads/${id}/stage?lead_stage=${encodeURIComponent(leadStage)}`);
}

export async function listDeals(
  params?: { limit?: number; offset?: number; deal_stage?: string }
): Promise<PaginatedResponse<DealRead>> {
  const qs = new URLSearchParams();
  if (params?.limit !== undefined) qs.set("limit", String(params.limit));
  if (params?.offset !== undefined) qs.set("offset", String(params.offset));
  if (params?.deal_stage) qs.set("deal_stage", params.deal_stage);
  const query = qs.toString() ? `?${qs.toString()}` : "";
  return api.get<PaginatedResponse<DealRead>>(`/deals/${query}`);
}

export async function createDeal(data: DealCreate): Promise<DealRead> {
  return api.post<DealRead>("/deals/", data);
}

export async function readDeal(id: string): Promise<DealRead> {
  return api.get<DealRead>(`/deals/${id}`);
}

export async function updateDealStage(id: string, dealStage: string): Promise<DealRead> {
  return api.put<DealRead>(`/deals/${id}/stage?deal_stage=${encodeURIComponent(dealStage)}`);
}

export async function listCrmActivities(
  params?: { limit?: number; offset?: number }
): Promise<PaginatedResponse<CrmActivityRead>> {
  const qs = new URLSearchParams();
  if (params?.limit !== undefined) qs.set("limit", String(params.limit));
  if (params?.offset !== undefined) qs.set("offset", String(params.offset));
  const query = qs.toString() ? `?${qs.toString()}` : "";
  return api.get<PaginatedResponse<CrmActivityRead>>(`/crm-activities/${query}`);
}

export async function listCrmActivitiesForLead(
  leadId: string,
  params?: { limit?: number; offset?: number }
): Promise<PaginatedResponse<ResearchEvidenceRead>> {
  const qs = new URLSearchParams();
  if (params?.limit !== undefined) qs.set("limit", String(params.limit));
  if (params?.offset !== undefined) qs.set("offset", String(params.offset));
  const query = qs.toString() ? `?${qs.toString()}` : "";
  return api.get<PaginatedResponse<ResearchEvidenceRead>>(
    `/crm-activities/leads/${leadId}/${query}`
  );
}

export async function createCrmActivity(data: CrmActivityCreate): Promise<CrmActivityRead> {
  return api.post<CrmActivityRead>("/crm-activities/", data);
}

export async function listAuditEvents(
  params?: { limit?: number; offset?: number; entity_type?: string; entity_id?: string }
): Promise<PaginatedResponse<AuditEventRead>> {
  const qs = new URLSearchParams();
  if (params?.limit !== undefined) qs.set("limit", String(params.limit));
  if (params?.offset !== undefined) qs.set("offset", String(params.offset));
  if (params?.entity_type) qs.set("entity_type", params.entity_type);
  if (params?.entity_id) qs.set("entity_id", params.entity_id);
  const query = qs.toString() ? `?${qs.toString()}` : "";
  return api.get<PaginatedResponse<AuditEventRead>>(`/audit-events/${query}`);
}

export async function getDashboardSummary(): Promise<DashboardResponse> {
  return api.get<DashboardResponse>("/dashboard/summary");
}

export async function listResearchJobs(
  params?: { limit?: number; offset?: number }
): Promise<ResearchJobRead[]> {
  const qs = new URLSearchParams();
  if (params?.limit !== undefined) qs.set("limit", String(params.limit));
  if (params?.offset !== undefined) qs.set("offset", String(params.offset));
  const query = qs.toString() ? `?${qs.toString()}` : "";
  return api.get<ResearchJobRead[]>(`/research-jobs/${query}`);
}

export async function createResearchJob(data: ResearchJobCreate): Promise<ResearchJobRead> {
  return api.post<ResearchJobRead>("/research-jobs/", data);
}

export async function readResearchJob(id: string): Promise<ResearchJobRead> {
  return api.get<ResearchJobRead>(`/research-jobs/${id}`);
}

export async function updateResearchJob(id: string, objIn: ResearchJobUpdate): Promise<ResearchJobRead> {
  return api.put<ResearchJobRead>(`/research-jobs/${id}`, objIn);
}

export async function listResearchCandidates(
  params?: { limit?: number; offset?: number; research_job_id?: string }
): Promise<ResearchCandidateRead[]> {
  const qs = new URLSearchParams();
  if (params?.limit !== undefined) qs.set("limit", String(params.limit));
  if (params?.offset !== undefined) qs.set("offset", String(params.offset));
  if (params?.research_job_id) qs.set("research_job_id", params.research_job_id);
  const query = qs.toString() ? `?${qs.toString()}` : "";
  return api.get<ResearchCandidateRead[]>(`/research-candidates/${query}`);
}

export async function readResearchCandidate(id: string): Promise<ResearchCandidateRead> {
  return api.get<ResearchCandidateRead>(`/research-candidates/${id}`);
}

// Company Intelligence Dossier (Stage 05).
export async function getCandidateDossier(
  candidateId: string
): Promise<import("./types").CompanyDossier> {
  return api.get<import("./types").CompanyDossier>(
    `/research-candidates/${candidateId}/dossier`
  );
}

export async function getCandidateSourceTrust(
  candidateId: string
): Promise<import("./types").SourceTrustAssessment> {
  return api.get<import("./types").SourceTrustAssessment>(
    `/research-candidates/${candidateId}/source-trust`
  );
}

export async function getCandidateSignals(
  candidateId: string
): Promise<import("./types").SignalAssessment> {
  return api.get<import("./types").SignalAssessment>(
    `/research-candidates/${candidateId}/signals`
  );
}

export async function getJobSignals(
  jobId: string,
  params?: { limit?: number; offset?: number }
): Promise<import("./types").JobSignalsResponse> {
  const qs = new URLSearchParams();
  if (params?.limit !== undefined) qs.set("limit", String(params.limit));
  if (params?.offset !== undefined) qs.set("offset", String(params.offset));
  const query = qs.toString() ? `?${qs.toString()}` : "";
  return api.get<import("./types").JobSignalsResponse>(
    `/research-jobs/${jobId}/signals${query}`
  );
}

export async function getCandidateBusinessNeed(
  candidateId: string
): Promise<import("./types").BusinessNeedAssessment> {
  return api.get<import("./types").BusinessNeedAssessment>(
    `/research-candidates/${candidateId}/business-need`
  );
}

export async function getCandidateBuyerRoles(
  candidateId: string
): Promise<import("./types").BuyerRoleAssessment> {
  return api.get<import("./types").BuyerRoleAssessment>(
    `/research-candidates/${candidateId}/buyer-roles`
  );
}

export async function getCandidateQualification(
  candidateId: string
): Promise<import("./types").QualificationAssessment> {
  return api.get<import("./types").QualificationAssessment>(
    `/research-candidates/${candidateId}/qualification`
  );
}

export async function getCandidateScreening(
  candidateId: string
): Promise<import("./types").ScreeningAssessment> {
  return api.get<import("./types").ScreeningAssessment>(
    `/research-candidates/${candidateId}/negative-screening`
  );
}

// ---------------------------------------------------------------------------
// Opportunity Prioritization (Stage 13)
// ---------------------------------------------------------------------------

export async function getCandidateOpportunityPriority(
  candidateId: string
): Promise<import("./types").OpportunityPriorityResult> {
  return api.get<import("./types").OpportunityPriorityResult>(
    `/research-candidates/${candidateId}/opportunity-priority`
  );
}

export async function getJobOpportunityPriorities(
  jobId: string,
  params?: { limit?: number; offset?: number }
): Promise<import("./types").JobOpportunityPrioritiesResponse> {
  const qs = new URLSearchParams();
  if (params?.limit !== undefined) qs.set("limit", String(params.limit));
  if (params?.offset !== undefined) qs.set("offset", String(params.offset));
  const query = qs.toString() ? `?${qs.toString()}` : "";
  return api.get<import("./types").JobOpportunityPrioritiesResponse>(
    `/research-jobs/${jobId}/opportunity-priorities${query}`
  );
}

// ---------------------------------------------------------------------------
// AI Opportunity Brief (Stage 14)
// ---------------------------------------------------------------------------

export async function getCandidateOpportunityBrief(
  candidateId: string
): Promise<import("./types").OpportunityBriefResult> {
  return api.get<import("./types").OpportunityBriefResult>(
    `/research-candidates/${candidateId}/opportunity-brief`
  );
}

// ---------------------------------------------------------------------------
// Entity Graph (Stage 12)
// ---------------------------------------------------------------------------

export async function getJobEntityGraph(
  jobId: string
): Promise<import("./types").EntityGraph> {
  return api.get<import("./types").EntityGraph>(
    `/research-jobs/${jobId}/entity-graph`
  );
}

export async function updateResearchCandidate(id: string, objIn: ResearchCandidateUpdate): Promise<ResearchCandidateRead> {
  return api.put<ResearchCandidateRead>(`/research-candidates/${id}`, objIn);
}

export async function listResearchEvidence(
  candidateId: string,
  params?: { limit?: number; offset?: number }
): Promise<ResearchEvidenceRead[]> {
  const qs = new URLSearchParams();
  if (params?.limit !== undefined) qs.set("limit", String(params.limit));
  if (params?.offset !== undefined) qs.set("offset", String(params.offset));
  const query = qs.toString() ? `?${qs.toString()}` : "";
  return api.get<ResearchEvidenceRead[]>(
    `/research-candidates/${candidateId}/evidence/${query}`
  );
}

export async function listResearchReviews(
  candidateId: string,
  params?: { limit?: number; offset?: number }
): Promise<ResearchReviewRead[]> {
  const qs = new URLSearchParams();
  if (params?.limit !== undefined) qs.set("limit", String(params.limit));
  if (params?.offset !== undefined) qs.set("offset", String(params.offset));
  const query = qs.toString() ? `?${qs.toString()}` : "";
  return api.get<ResearchReviewRead[]>(`/research-candidates/${candidateId}/reviews/${query}`);
}

export async function submitReviewDecision(
  candidateId: string,
  objIn: ReviewDecisionRequest
): Promise<ResearchReviewRead> {
  return api.post<ResearchReviewRead>(
    `/research-candidates/${candidateId}/reviews/`,
    objIn,
    { headers: csrfHeaders() }
  );
}

export async function getReviewState(candidateId: string): Promise<ReviewStateResponse> {
  return api.get<ReviewStateResponse>(
    `/research-candidates/${candidateId}/review-state`
  );
}

export async function approveForHandoff(
  candidateId: string,
  objIn: ApproveForHandoffRequest
): Promise<ReviewStateResponse> {
  return api.post<ReviewStateResponse>(
    `/research-candidates/${candidateId}/approve-for-handoff`,
    objIn,
    { headers: csrfHeaders() }
  );
}

export async function expireApproval(candidateId: string): Promise<ReviewStateResponse> {
  return api.post<ReviewStateResponse>(
    `/research-candidates/${candidateId}/expire-approval`,
    undefined,
    { headers: csrfHeaders() }
  );
}

export async function revokeApproval(
  candidateId: string,
  objIn: RevokeApprovalRequest
): Promise<ReviewStateResponse> {
  return api.post<ReviewStateResponse>(
    `/research-candidates/${candidateId}/revoke-approval`,
    objIn,
    { headers: csrfHeaders() }
  );
}

export async function requireFurtherResearch(
  candidateId: string,
  objIn: RequireFurtherResearchRequest
): Promise<ReviewStateResponse> {
  return api.post<ReviewStateResponse>(
    `/research-candidates/${candidateId}/require-further-research`,
    objIn,
    { headers: csrfHeaders() }
  );
}

export async function importApprovedCandidate(candidateId: string): Promise<{
  prospect_id: string;
  prospect_name: string;
  verification_status: string;
  message: string;
}> {
  return api.post<{
    prospect_id: string;
    prospect_name: string;
    verification_status: string;
    message: string;
  }>(`/research-candidates/${candidateId}/import/`, undefined, {
    headers: csrfHeaders(),
  });
}

// ---------------------------------------------------------------------------
// Reviewer authentication (Command 018-R8, local development only)
// ---------------------------------------------------------------------------

export type ReviewerInfo = {
  username: string;
  role: string;
  permissions: string[];
};

let _csrfToken: string | null = null;

export function setCsrfToken(token: string | null): void {
  _csrfToken = token;
}

function csrfHeaders(): Record<string, string> {
  return _csrfToken ? { "X-CSRF-Token": _csrfToken } : {};
}

export async function loginReviewer(
  username: string,
  password: string
): Promise<ReviewerInfo & { csrf_token: string }> {
  const res = await api.post<ReviewerInfo & { csrf_token: string }>(
    "/auth/login",
    { username, password }
  );
  setCsrfToken(res.csrf_token);
  return res;
}

export async function logoutReviewer(): Promise<void> {
  await api.post<void>("/auth/logout", undefined, { headers: csrfHeaders() });
  setCsrfToken(null);
}

// ========================================================================
// WEEK 6 TELEPHONY INFRASTRUCTURE API ENDPOINTS
// ========================================================================

// Telephony Provider
export async function initializeCall(request: CallRequest): Promise<CallResult> {
  return api.post<CallResult>("/telephony/calls/initialize", request);
}

export async function getCallState(callId: string): Promise<CallState> {
  return api.get<CallState>(`/telephony/calls/${callId}/state`);
}

export async function getCallEvents(callId: string): Promise<{ events: Array<{ event_type: string; timestamp: string; from_state: string; to_state: string; details: Record<string, unknown> }> }> {
  return api.get<{ events: Array<{ event_type: string; timestamp: string; from_state: string; to_state: string; details: Record<string, unknown> }> }>(`/telephony/calls/${callId}/events`);
}

export async function answerCall(callId: string): Promise<CallResult> {
  return api.post<CallResult>(`/telephony/calls/${callId}/answer`, {});
}

export async function endCall(callId: string): Promise<CallResult> {
  return api.post<CallResult>(`/telephony/calls/${callId}/end`, {});
}

export async function cancelCall(callId: string, reason: string = "User cancelled"): Promise<CallResult> {
  return api.post<CallResult>(`/telephony/calls/${callId}/cancel`, { reason });
}

export async function holdCall(callId: string): Promise<CallResult> {
  return api.post<CallResult>(`/telephony/calls/${callId}/hold`, {});
}

export async function resumeCall(callId: string): Promise<CallResult> {
  return api.post<CallResult>(`/telephony/calls/${callId}/resume`, {});
}

export async function escalateCall(callId: string, reason: string): Promise<CallResult> {
  return api.post<CallResult>(`/telephony/calls/${callId}/escalate`, { reason });
}

export async function getProviderHealth(): Promise<TelephonyProviderHealth> {
  return api.get<TelephonyProviderHealth>("/telephony/health");
}

// Consent & Authorization
export async function createConsentRecord(data: ConsentRecordCreate): Promise<ConsentRecordRead> {
  return api.post<ConsentRecordRead>("/consent/records/", data);
}

export async function getConsentRecord(id: string): Promise<ConsentRecordRead> {
  return api.get<ConsentRecordRead>(`/consent/records/${id}`);
}

export async function listConsentRecords(params?: { contact_id?: string; limit?: number; offset?: number }): Promise<PaginatedResponse<ConsentRecordRead>> {
  const qs = new URLSearchParams();
  if (params?.contact_id) qs.set("contact_id", params.contact_id);
  if (params?.limit !== undefined) qs.set("limit", String(params.limit));
  if (params?.offset !== undefined) qs.set("offset", String(params.offset));
  const query = qs.toString() ? `?${qs.toString()}` : "";
  return api.get<PaginatedResponse<ConsentRecordRead>>(`/consent/records/${query}`);
}

export async function authorizeCommunication(request: AuthorizationRequest): Promise<AuthorizationResult> {
  return api.post<AuthorizationResult>("/consent/authorize", request);
}

export async function authorizePreparation(request: AuthorizationRequest): Promise<PreparationAuthResult> {
  return api.post<PreparationAuthResult>("/consent/authorize-preparation", request);
}

export async function revokeConsent(contactId: string, reason: string): Promise<{ success: boolean; message: string }> {
  return api.post<{ success: boolean; message: string }>("/consent/revoke", { contact_id: contactId, reason });
}

export async function optOutContact(identifier: string, identifierType: "EMAIL" | "PHONE" | "DOMAIN" | "COMPANY_NAME", channels: string[], purposes: string[], reason: string): Promise<{ success: boolean; message: string }> {
  return api.post<{ success: boolean; message: string }>("/consent/opt-out", { identifier, identifier_type: identifierType, channels, purposes, reason });
}

export async function createDncRecord(data: DoNotContactRecordCreate): Promise<DoNotContactRecordRead> {
  return api.post<DoNotContactRecordRead>("/consent/dnc/", data);
}

export async function listDncRecords(params?: { limit?: number; offset?: number }): Promise<PaginatedResponse<DoNotContactRecordRead>> {
  const qs = new URLSearchParams();
  if (params?.limit !== undefined) qs.set("limit", String(params.limit));
  if (params?.offset !== undefined) qs.set("offset", String(params.offset));
  const query = qs.toString() ? `?${qs.toString()}` : "";
  return api.get<PaginatedResponse<DoNotContactRecordRead>>(`/consent/dnc/${query}`);
}

// Campaign Configuration
export async function createCampaign(data: CampaignCreate): Promise<CampaignRead> {
  return api.post<CampaignRead>("/campaigns/", data);
}

export async function getCampaign(id: string): Promise<CampaignRead> {
  return api.get<CampaignRead>(`/campaigns/${id}`);
}

export async function listCampaigns(params?: { status?: string; limit?: number; offset?: number }): Promise<PaginatedResponse<CampaignRead>> {
  const qs = new URLSearchParams();
  if (params?.status) qs.set("status", params.status);
  if (params?.limit !== undefined) qs.set("limit", String(params.limit));
  if (params?.offset !== undefined) qs.set("offset", String(params.offset));
  const query = qs.toString() ? `?${qs.toString()}` : "";
  return api.get<PaginatedResponse<CampaignRead>>(`/campaigns/${query}`);
}

export async function updateCampaign(id: string, data: CampaignUpdate): Promise<CampaignRead> {
  return api.put<CampaignRead>(`/campaigns/${id}`, data);
}

export async function submitCampaignForApproval(id: string): Promise<CampaignRead> {
  return api.post<CampaignRead>(`/campaigns/${id}/submit-approval`, {});
}

export async function approveCampaign(id: string, approvedBy: string): Promise<CampaignRead> {
  return api.post<CampaignRead>(`/campaigns/${id}/approve`, { approved_by: approvedBy });
}

export async function pauseCampaign(id: string, reason: string, pausedBy: string): Promise<CampaignRead> {
  return api.post<CampaignRead>(`/campaigns/${id}/pause`, { reason, paused_by: pausedBy });
}

export async function resumeCampaign(id: string, resumedBy: string): Promise<CampaignRead> {
  return api.post<CampaignRead>(`/campaigns/${id}/resume`, { resumed_by: resumedBy });
}

export async function terminateCampaign(id: string, reason: string, terminatedBy: string): Promise<CampaignRead> {
  return api.post<CampaignRead>(`/campaigns/${id}/terminate`, { reason, terminated_by: terminatedBy });
}

export async function emergencyStopCampaign(id: string, reason: string, stoppedBy: string): Promise<CampaignRead> {
  return api.post<CampaignRead>(`/campaigns/${id}/emergency-stop`, { reason, stopped_by: stoppedBy });
}

export async function createCampaignSchedule(data: CampaignScheduleCreate): Promise<CampaignScheduleRead> {
  return api.post<CampaignScheduleRead>("/campaigns/schedules/", data);
}

export async function listCampaignSchedules(campaignId: string): Promise<CampaignScheduleRead[]> {
  return api.get<CampaignScheduleRead[]>(`/campaigns/${campaignId}/schedules`);
}

export async function getCampaignSchedule(id: string): Promise<CampaignScheduleRead> {
  return api.get<CampaignScheduleRead>(`/campaigns/schedules/${id}`);
}

export async function updateCampaignSchedule(id: string, data: Partial<CampaignScheduleCreate>): Promise<CampaignScheduleRead> {
  return api.put<CampaignScheduleRead>(`/campaigns/schedules/${id}`, data);
}

export async function deleteCampaignSchedule(id: string): Promise<{ success: boolean }> {
  return api.delete<{ success: boolean }>(`/campaigns/schedules/${id}`);
}

// Scheduler
export async function scheduleCallJob(request: ScheduleJobRequest): Promise<ScheduleJobResult> {
  return api.post<ScheduleJobResult>("/scheduler/jobs/", request);
}

export async function claimJobs(request?: ClaimJobsRequest): Promise<ClaimJobsResult> {
  return api.post<ClaimJobsResult>("/scheduler/jobs/claim", request || {});
}

export async function checkJobPermissions(jobId: string): Promise<{ authorized: boolean; message: string }> {
  return api.post<{ authorized: boolean; message: string }>(`/scheduler/jobs/${jobId}/check-permissions`, {});
}

export async function markJobCompleted(jobId: string, callId: string): Promise<{ success: boolean }> {
  return api.post<{ success: boolean }>(`/scheduler/jobs/${jobId}/complete`, { call_id: callId });
}

export async function markJobFailed(jobId: string, error: string): Promise<{ success: boolean }> {
  return api.post<{ success: boolean }>(`/scheduler/jobs/${jobId}/fail`, { error });
}

export async function cancelJob(jobId: string, reason: string, cancelledBy: string): Promise<{ success: boolean }> {
  return api.post<{ success: boolean }>(`/scheduler/jobs/${jobId}/cancel`, { reason, cancelled_by: cancelledBy });
}

export async function cancelJobsForCampaign(campaignId: string, reason: string, initiatedBy: string, pauseType: "PAUSE" | "EMERGENCY_STOP" = "PAUSE"): Promise<{ cancelled_count: number }> {
  return api.post<{ cancelled_count: number }>(`/scheduler/campaigns/${campaignId}/cancel-jobs`, { reason, initiated_by: initiatedBy, pause_type: pauseType });
}

export async function revokeConsentCancelsJobs(contactId: string): Promise<{ cancelled_count: number }> {
  return api.post<{ cancelled_count: number }>(`/scheduler/contacts/${contactId}/revoke-consent`, {});
}

export async function recoverStaleJobs(staleThresholdMinutes: number = 30): Promise<{ recovered_count: number }> {
  return api.post<{ recovered_count: number }>("/scheduler/recover-stale", { stale_threshold_minutes: staleThresholdMinutes });
}

export async function getSchedulerStats(): Promise<SchedulerStats> {
  return api.get<SchedulerStats>("/scheduler/stats");
}

export async function listCampaignPauseRecords(campaignId: string): Promise<CampaignPauseRecordRead[]> {
  return api.get<CampaignPauseRecordRead[]>(`/scheduler/campaigns/${campaignId}/pause-records`);
}

// Follow-up Intelligence
export async function createFollowUpTemplate(data: FollowUpTemplateCreate): Promise<FollowUpTemplateRead> {
  return api.post<FollowUpTemplateRead>("/followup/templates/", data);
}

export async function getFollowUpTemplate(id: string): Promise<FollowUpTemplateRead> {
  return api.get<FollowUpTemplateRead>(`/followup/templates/${id}`);
}

export async function listFollowUpTemplates(params?: { campaign_id?: string; template_type?: string; channel?: string; status?: string; limit?: number; offset?: number }): Promise<PaginatedResponse<FollowUpTemplateRead>> {
  const qs = new URLSearchParams();
  if (params?.campaign_id) qs.set("campaign_id", params.campaign_id);
  if (params?.template_type) qs.set("template_type", params.template_type);
  if (params?.channel) qs.set("channel", params.channel);
  if (params?.status) qs.set("status", params.status);
  if (params?.limit !== undefined) qs.set("limit", String(params.limit));
  if (params?.offset !== undefined) qs.set("offset", String(params.offset));
  const query = qs.toString() ? `?${qs.toString()}` : "";
  return api.get<PaginatedResponse<FollowUpTemplateRead>>(`/followup/templates/${query}`);
}

export async function updateFollowUpTemplate(id: string, data: FollowUpTemplateUpdate): Promise<FollowUpTemplateRead> {
  return api.put<FollowUpTemplateRead>(`/followup/templates/${id}`, data);
}

export async function deleteFollowUpTemplate(id: string): Promise<{ success: boolean }> {
  return api.delete<{ success: boolean }>(`/followup/templates/${id}`);
}

export async function createFollowUpSequence(data: FollowUpSequenceCreate): Promise<FollowUpSequenceRead> {
  return api.post<FollowUpSequenceRead>("/followup/sequences/", data);
}

export async function getFollowUpSequence(id: string): Promise<FollowUpSequenceRead> {
  return api.get<FollowUpSequenceRead>(`/followup/sequences/${id}`);
}

export async function listFollowUpSequences(params?: { campaign_id?: string; status?: string; limit?: number; offset?: number }): Promise<PaginatedResponse<FollowUpSequenceRead>> {
  const qs = new URLSearchParams();
  if (params?.campaign_id) qs.set("campaign_id", params.campaign_id);
  if (params?.status) qs.set("status", params.status);
  if (params?.limit !== undefined) qs.set("limit", String(params.limit));
  if (params?.offset !== undefined) qs.set("offset", String(params.offset));
  const query = qs.toString() ? `?${qs.toString()}` : "";
  return api.get<PaginatedResponse<FollowUpSequenceRead>>(`/followup/sequences/${query}`);
}

export async function updateFollowUpSequence(id: string, data: FollowUpSequenceUpdate): Promise<FollowUpSequenceRead> {
  return api.put<FollowUpSequenceRead>(`/followup/sequences/${id}`, data);
}

export async function addFollowUpSequenceStep(sequenceId: string, data: FollowUpSequenceStepCreate): Promise<FollowUpSequenceStepRead> {
  return api.post<FollowUpSequenceStepRead>(`/followup/sequences/${sequenceId}/steps`, data);
}

export async function removeFollowUpSequenceStep(sequenceId: string, stepNumber: number): Promise<{ success: boolean }> {
  return api.delete<{ success: boolean }>(`/followup/sequences/${sequenceId}/steps/${stepNumber}`);
}

export async function activateFollowUpSequence(id: string, approvedBy: string): Promise<FollowUpSequenceRead> {
  return api.post<FollowUpSequenceRead>(`/followup/sequences/${id}/activate`, { approved_by: approvedBy });
}

export async function pauseFollowUpSequence(id: string, pausedBy: string): Promise<FollowUpSequenceRead> {
  return api.post<FollowUpSequenceRead>(`/followup/sequences/${id}/pause`, { paused_by: pausedBy });
}

export async function triggerFollowUpSequence(request: TriggerSequenceRequest): Promise<TriggerSequenceResult> {
  return api.post<TriggerSequenceResult>("/followup/sequences/trigger", request);
}

export async function listFollowUpTasks(params?: { contact_id?: string; campaign_id?: string; status?: string; limit?: number; offset?: number }): Promise<PaginatedResponse<FollowUpTaskRead>> {
  const qs = new URLSearchParams();
  if (params?.contact_id) qs.set("contact_id", params.contact_id);
  if (params?.campaign_id) qs.set("campaign_id", params.campaign_id);
  if (params?.status) qs.set("status", params.status);
  if (params?.limit !== undefined) qs.set("limit", String(params.limit));
  if (params?.offset !== undefined) qs.set("offset", String(params.offset));
  const query = qs.toString() ? `?${qs.toString()}` : "";
  return api.get<PaginatedResponse<FollowUpTaskRead>>(`/followup/tasks/${query}`);
}

export async function getFollowUpTask(id: string): Promise<FollowUpTaskRead> {
  return api.get<FollowUpTaskRead>(`/followup/tasks/${id}`);
}

export async function markFollowUpTaskCompleted(taskId: string, executionResult?: Record<string, unknown>): Promise<FollowUpTaskRead> {
  return api.post<FollowUpTaskRead>(`/followup/tasks/${taskId}/complete`, { execution_result: executionResult });
}

export async function markFollowUpTaskFailed(taskId: string, error: string): Promise<FollowUpTaskRead> {
  return api.post<FollowUpTaskRead>(`/followup/tasks/${taskId}/fail`, { error });
}

export async function cancelFollowUpTask(taskId: string): Promise<{ success: boolean }> {
  return api.post<{ success: boolean }>(`/followup/tasks/${taskId}/cancel`, {});
}

export async function getCurrentReviewer(): Promise<ReviewerInfo | null> {
  try {
    return await api.get<ReviewerInfo>("/auth/me");
  } catch {
    return null;
  }
}

// ---------------------------------------------------------------------------
// Business DNA (Stage 01) + ICP (Stage 02)
// ---------------------------------------------------------------------------
import type {
  BusinessProfile,
  BusinessProfileUpsert,
  IdealCustomerProfile,
  IdealCustomerProfileCreate,
  IdealCustomerProfileUpdate,
} from "./types";

export async function getBusinessProfile(): Promise<BusinessProfile> {
  return api.get<BusinessProfile>("/business-profile");
}

export async function upsertBusinessProfile(
  data: BusinessProfileUpsert
): Promise<BusinessProfile> {
  return api.put<BusinessProfile>("/business-profile", data);
}

export async function listIcps(businessProfileId?: string): Promise<IdealCustomerProfile[]> {
  const qs = businessProfileId ? `?business_profile_id=${businessProfileId}` : "";
  return api.get<IdealCustomerProfile[]>(`/icp${qs}`);
}

export async function createIcp(
  data: IdealCustomerProfileCreate
): Promise<IdealCustomerProfile> {
  return api.post<IdealCustomerProfile>("/icp", data);
}

export async function updateIcp(
  icpId: string,
  data: IdealCustomerProfileUpdate
): Promise<IdealCustomerProfile> {
  return api.put<IdealCustomerProfile>(`/icp/${icpId}`, data);
}

export async function deleteIcp(icpId: string): Promise<void> {
  await api.delete(`/icp/${icpId}`);
}

// ---------------------------------------------------------------------------
// Market Opportunities (Stage 03)
// ---------------------------------------------------------------------------
import type { MarketOpportunitiesResponse } from "./types";

export async function getMarketOpportunities(
  params?: { industry?: string; geography?: string }
): Promise<MarketOpportunitiesResponse> {
  const qs = new URLSearchParams();
  if (params?.industry) qs.set("industry", params.industry);
  if (params?.geography) qs.set("geography", params.geography);
  const query = qs.toString() ? `?${qs.toString()}` : "";
  return api.get<MarketOpportunitiesResponse>(
    `/research-jobs/market-opportunities${query}`
  );
}

export async function getMarketSegmentCandidates(params: {
  industry: string;
  geography: string;
  job_id?: string;
}): Promise<import("./types").MarketSegmentCandidate[]> {
  const qs = new URLSearchParams();
  qs.set("industry", params.industry);
  qs.set("geography", params.geography);
  if (params.job_id) qs.set("job_id", params.job_id);
  return api.get<import("./types").MarketSegmentCandidate[]>(
    `/research-jobs/market-opportunities/candidates?${qs.toString()}`
  );
}

// ---------------------------------------------------------------------------
// Multi-Source Discovery (Stage 04)
// ---------------------------------------------------------------------------
import type {
  DiscoverySource,
  DiscoveryResult,
} from "./types";

export async function listDiscoverySources(): Promise<{
  sources: DiscoverySource[];
  live_fetch_enabled: boolean;
}> {
  return api.get<{ sources: DiscoverySource[]; live_fetch_enabled: boolean }>(
    "/research-jobs/discovery/sources"
  );
}

export async function runDiscovery(
  sourceIds: string[],
  maxRecords = 100
): Promise<DiscoveryResult> {
  const qs = new URLSearchParams();
  qs.set("max_records", String(maxRecords));
  for (const sid of sourceIds) qs.append("source_ids", sid);
  return api.post<DiscoveryResult>(
    `/research-jobs/discovery/execute?${qs.toString()}`
  );
}

// Job-bound discovery (Stage 04, requires authenticated executor + CSRF).
export type JobDiscoverySummary = {
  job_id: string;
  final_status: string;
  transitions: string[];
  source_observations: number;
  distinct_records: number;
  confirmed_duplicates: number;
  candidate_count: number;
  candidate_ids: string[];
};

export async function runJobDiscovery(
  jobId: string,
  sourceIds: string[],
  maxRecords = 100
): Promise<JobDiscoverySummary> {
  const qs = new URLSearchParams();
  qs.set("max_records", String(maxRecords));
  for (const sid of sourceIds) qs.append("source_ids", sid);
  return api.post<JobDiscoverySummary>(
    `/research-jobs/${jobId}/discover?${qs.toString()}`,
    undefined,
    { headers: csrfHeaders() }
  );
}

export { REVIEW_STATE } from "./types";

// ---------------------------------------------------------------------------
// Stage 16: Research Monitoring & Feedback
// ---------------------------------------------------------------------------
import type {
  ResearchMonitoringSummary,
  ResearchQualityMetrics,
  ResearchFeedbackSummary,
  LearningRecommendations,
  ResearchHealthAlerts,
  ResearchFeedbackRead,
  ResearchFeedbackCreate,
  PaginatedResearchFeedback,
  MonitoringQuery,
  FEEDBACK_REASONS,
} from "./types";

export async function getMonitoringSummary(
  params?: MonitoringQuery
): Promise<ResearchMonitoringSummary> {
  const qs = new URLSearchParams();
  if (params?.period_start) qs.set("period_start", params.period_start);
  if (params?.period_end) qs.set("period_end", params.period_end);
  if (params?.job_id) qs.set("job_id", params.job_id);
  const query = qs.toString() ? `?${qs.toString()}` : "";
  return api.get<ResearchMonitoringSummary>(
    `/research/monitoring/summary${query}`
  );
}

export async function getQualityMetrics(
  params?: MonitoringQuery
): Promise<ResearchQualityMetrics> {
  const qs = new URLSearchParams();
  if (params?.period_start) qs.set("period_start", params.period_start);
  if (params?.period_end) qs.set("period_end", params.period_end);
  const query = qs.toString() ? `?${qs.toString()}` : "";
  return api.get<ResearchQualityMetrics>(
    `/research/monitoring/quality-metrics${query}`
  );
}

export async function getFeedbackSummary(
  params?: MonitoringQuery
): Promise<ResearchFeedbackSummary> {
  const qs = new URLSearchParams();
  if (params?.period_start) qs.set("period_start", params.period_start);
  if (params?.period_end) qs.set("period_end", params.period_end);
  const query = qs.toString() ? `?${qs.toString()}` : "";
  return api.get<ResearchFeedbackSummary>(
    `/research/feedback/summary${query}`
  );
}

export async function getLearningRecommendations(
  params?: MonitoringQuery
): Promise<LearningRecommendations> {
  const qs = new URLSearchParams();
  if (params?.period_start) qs.set("period_start", params.period_start);
  if (params?.period_end) qs.set("period_end", params.period_end);
  const query = qs.toString() ? `?${qs.toString()}` : "";
  return api.get<LearningRecommendations>(
    `/research/learning/recommendations${query}`
  );
}

export async function getHealthAlerts(
  params?: MonitoringQuery
): Promise<ResearchHealthAlerts> {
  const qs = new URLSearchParams();
  if (params?.period_start) qs.set("period_start", params.period_start);
  if (params?.period_end) qs.set("period_end", params.period_end);
  const query = qs.toString() ? `?${qs.toString()}` : "";
  return api.get<ResearchHealthAlerts>(
    `/research/monitoring/health-alerts${query}`
  );
}

export async function getFeedbackReasons(): Promise<Record<string, string>> {
  return api.get<Record<string, string>>("/research/feedback/reasons");
}

export async function submitFeedback(
  data: ResearchFeedbackCreate
): Promise<ResearchFeedbackRead> {
  return api.post<ResearchFeedbackRead>("/research/feedback/", data, {
    headers: csrfHeaders(),
  });
}

export async function listFeedback(
  params?: {
    limit?: number;
    offset?: number;
    candidate_id?: string;
    research_job_id?: string;
    feedback_reason?: string;
  }
): Promise<PaginatedResearchFeedback> {
  const qs = new URLSearchParams();
  if (params?.limit !== undefined) qs.set("limit", String(params.limit));
  if (params?.offset !== undefined) qs.set("offset", String(params.offset));
  if (params?.candidate_id) qs.set("candidate_id", params.candidate_id);
  if (params?.research_job_id) qs.set("research_job_id", params.research_job_id);
  if (params?.feedback_reason) qs.set("feedback_reason", params.feedback_reason);
  const query = qs.toString() ? `?${qs.toString()}` : "";
  return api.get<PaginatedResearchFeedback>(
    `/research/feedback/${query}`
  );
}

export async function getPolicyVersion(): Promise<{ policy_version: string }> {
  return api.get<{ policy_version: string }>("/research/monitoring/policy-version");
}

export { FEEDBACK_REASONS };

// ---------------------------------------------------------------------------
// Stage SE-01: AI Sales Expert foundation
// ---------------------------------------------------------------------------

export async function listSalesOpportunities(params?: {
  limit?: number;
  offset?: number;
}): Promise<{ items: import("./types").SalesOpportunityContextRead[]; total: number; limit: number; offset: number }> {
  const qs = new URLSearchParams();
  if (params?.limit) qs.set("limit", String(params.limit));
  if (params?.offset) qs.set("offset", String(params.offset));
  const q = qs.toString();
  return api.get<{ items: import("./types").SalesOpportunityContextRead[]; total: number; limit: number; offset: number }>(
    `/sales-expert/opportunities${q ? "?" + q : ""}`
  );
}

export async function getSalesContext(candidateId: string): Promise<{
  sales_opportunity_context: import("./types").SalesOpportunityContextRead;
  context_snapshot: Record<string, unknown>;
  readiness_state: string;
  authorization_level: string;
}> {
  return api.get<{
    sales_opportunity_context: import("./types").SalesOpportunityContextRead;
    context_snapshot: Record<string, unknown>;
    readiness_state: string;
    authorization_level: string;
  }>(`/sales-expert/opportunities/${candidateId}/context`);
}

export async function getSalesIntake(candidateId: string): Promise<import("./types").SalesOpportunityIntake> {
  return api.get<import("./types").SalesOpportunityIntake>(`/sales-expert/opportunities/${candidateId}/intake`);
}

export async function getSalesReadiness(candidateId: string): Promise<import("./types").SalesReadinessGate> {
  return api.get<import("./types").SalesReadinessGate>(`/sales-expert/opportunities/${candidateId}/readiness`);
}

export async function createSalesSession(objIn: import("./types").SalesPreparationSessionCreate): Promise<import("./types").SalesPreparationSessionRead & { is_duplicate?: boolean }> {
  return api.post<import("./types").SalesPreparationSessionRead & { is_duplicate?: boolean }>(
    `/sales-expert/sessions`,
    objIn,
    { headers: csrfHeaders() }
  );
}

export async function getSalesSession(sessionId: string): Promise<import("./types").SalesPreparationSessionRead> {
  return api.get<import("./types").SalesPreparationSessionRead>(`/sales-expert/sessions/${sessionId}`);
}

export async function revokeSalesSession(sessionId: string): Promise<import("./types").SalesPreparationSessionRead> {
  return api.post<import("./types").SalesPreparationSessionRead>(
    `/sales-expert/sessions/${sessionId}/revoke`,
    {},
    { headers: csrfHeaders() }
  );
}

export async function listSalesSessions(params?: {
  limit?: number;
  offset?: number;
}): Promise<{ items: import("./types").SalesPreparationSessionRead[]; total: number; limit: number; offset: number }> {
  const qs = new URLSearchParams();
  if (params?.limit) qs.set("limit", String(params.limit));
  if (params?.offset) qs.set("offset", String(params.offset));
  const q = qs.toString();
  return api.get<{ items: import("./types").SalesPreparationSessionRead[]; total: number; limit: number; offset: number }>(
    `/sales-expert/sessions${q ? "?" + q : ""}`
  );
}

export async function getSalesGuardrails(): Promise<import("./types").SalesCommercialGuardrails> {
  return api.get<import("./types").SalesCommercialGuardrails>(`/sales-expert/guardrails`);
}


export async function listProducts(params?: { limit?: number; offset?: number; approval_status?: string; knowledge_lifecycle?: string; category?: string }) {
  const qs = new URLSearchParams();
  if (params?.limit) qs.set("limit", String(params.limit));
  if (params?.offset) qs.set("offset", String(params.offset));
  if (params?.approval_status) qs.set("approval_status", params.approval_status);
  if (params?.knowledge_lifecycle) qs.set("knowledge_lifecycle", params.knowledge_lifecycle);
  if (params?.category) qs.set("category", params.category);
  const q = qs.toString();
  return api.get<any>(`/product-service/products${q ? "?" + q : ""}`);
}

export async function getProduct(id: string) {
  return api.get<any>(`/product-service/products/${id}`);
}

export async function createProduct(data: any) {
  return api.post<any>(`/product-service/products`, data, { headers: csrfHeaders() });
}

export async function updateProduct(id: string, data: any) {
  return api.put<any>(`/product-service/products/${id}`, data, { headers: csrfHeaders() });
}

export async function approveProduct(id: string) {
  return api.post<any>(`/product-service/products/${id}/approve`, {}, { headers: csrfHeaders() });
}

export async function revokeProduct(id: string) {
  return api.post<any>(`/product-service/products/${id}/revoke`, {}, { headers: csrfHeaders() });
}

export async function getProductGuardrails() {
  return api.get<any>(`/product-service/guardrails`);
}

export async function listDiscoveries(params?: { limit?: number; offset?: number; readiness?: string }) {
  const qs = new URLSearchParams();
  if (params?.limit) qs.set("limit", String(params.limit));
  if (params?.offset) qs.set("offset", String(params.offset));
  if (params?.readiness) qs.set("readiness", params.readiness);
  const q = qs.toString();
  return api.get<any>(`/customer-discovery/discoveries${q ? "?" + q : ""}`);
}

export async function getDiscovery(id: string) {
  return api.get<any>(`/customer-discovery/discoveries/${id}`);
}

export async function createDiscovery(data: any) {
  return api.post<any>(`/customer-discovery/discoveries`, data, { headers: csrfHeaders() });
}

export async function updateDiscovery(id: string, data: any) {
  return api.put<any>(`/customer-discovery/discoveries/${id}`, data, { headers: csrfHeaders() });
}

export async function generateQuestions(id: string) {
  return api.post<any>(`/customer-discovery/discoveries/${id}/questions`, {}, { headers: csrfHeaders() });
}

export async function listMatches(params?: { limit?: number; offset?: number; disposition?: string }) {
  const qs = new URLSearchParams();
  if (params?.limit) qs.set("limit", String(params.limit));
  if (params?.offset) qs.set("offset", String(params.offset));
  if (params?.disposition) qs.set("disposition", params.disposition);
  const q = qs.toString();
  return api.get<any>(`/solution-matching/matches${q ? "?" + q : ""}`);
}

export async function runMatching(discoveryId: string) {
  return api.post<any>(`/solution-matching/matches/run?customer_discovery_id=${discoveryId}`, {}, { headers: csrfHeaders() });
}

export async function getConversation(id: string) {
  return api.get<any>(`/conversation-intelligence/conversations/${id}`);
}

export async function listTurns(id: string) {
  return api.get<any>(`/conversation-intelligence/conversations/${id}/turns`);
}

export async function addTurn(sessionId: string, data: any) {
  return api.post<any>(`/conversation-intelligence/conversations/${sessionId}/turns`, data, { headers: csrfHeaders() });
}

export async function generateResponse(sessionId: string, message: string) {
  return api.post<any>(`/conversation-intelligence/conversations/${sessionId}/respond?message=${encodeURIComponent(message)}`);
}

export async function listConversations(params?: { limit?: number; offset?: number }) {
  const qs = new URLSearchParams();
  if (params?.limit) qs.set("limit", String(params.limit));
  if (params?.offset) qs.set("offset", String(params.offset));
  const q = qs.toString();
  return api.get<any>(`/conversation-intelligence/conversations${q ? "?" + q : ""}`);
}

export async function createConversation(data: any) {
  return api.post<any>(`/conversation-intelligence/conversations`, data || {}, { headers: csrfHeaders() });
}

export async function listObjections(params?: { limit?: number; offset?: number; category?: string; status?: string; session_id?: string }) {
  const qs = new URLSearchParams();
  if (params?.limit) qs.set("limit", String(params.limit));
  if (params?.offset) qs.set("offset", String(params.offset));
  if (params?.category) qs.set("category", params.category);
  if (params?.status) qs.set("status", params.status);
  if (params?.session_id) qs.set("session_id", params.session_id);
  const q = qs.toString();
  return api.get<any>(`/objection-handling/objections${q ? "?" + q : ""}`);
}

export async function createObjection(data: any) {
  return api.post<any>(`/objection-handling/objections`, data, { headers: csrfHeaders() });
}

export async function resolveObjection(id: string) {
  return api.post<any>(`/objection-handling/objections/${id}/resolve`, {}, { headers: csrfHeaders() });
}

export async function listPolicies() {
  return api.get<any>(`/negotiation-intelligence/policies`);
}

export async function createPolicy(data: any) {
  return api.post<any>(`/negotiation-intelligence/policies`, data, { headers: csrfHeaders() });
}

export async function listNegotiations(params?: { limit?: number; offset?: number }) {
  const qs = new URLSearchParams();
  if (params?.limit) qs.set("limit", String(params.limit));
  if (params?.offset) qs.set("offset", String(params.offset));
  const q = qs.toString();
  return api.get<any>(`/negotiation-intelligence/negotiations${q ? "?" + q : ""}`);
}

export async function evaluateNegotiation(policyId: string, customerRequest: string, requestType?: string, requestedPrice?: number, requestedDiscountPercent?: number) {
  const qs = new URLSearchParams();
  qs.set("policy_id", policyId);
  qs.set("customer_request", customerRequest);
  if (requestType) qs.set("request_type", requestType);
  if (requestedPrice != null) qs.set("requested_price", String(requestedPrice));
  if (requestedDiscountPercent != null) qs.set("requested_discount_percent", String(requestedDiscountPercent));
  return api.post<any>(`/negotiation-intelligence/negotiations/evaluate?${qs.toString()}`, {}, { headers: csrfHeaders() });
}

export async function listProposals(params?: { limit?: number; offset?: number; status?: string }) {
  const qs = new URLSearchParams();
  if (params?.limit) qs.set("limit", String(params.limit));
  if (params?.offset) qs.set("offset", String(params.offset));
  if (params?.status) qs.set("status", params.status);
  const q = qs.toString();
  return api.get<any>(`/proposal-intelligence/proposals${q ? "?" + q : ""}`);
}

export async function createProposal(data: any) {
  return api.post<any>(`/proposal-intelligence/proposals`, data, { headers: csrfHeaders() });
}

export async function getProposal(id: string) {
  return api.get<any>(`/proposal-intelligence/proposals/${id}`);
}

export async function approveProposal(id: string) {
  return api.post<any>(`/proposal-intelligence/proposals/${id}/approve`, {}, { headers: csrfHeaders() });
}

// ---------------------------------------------------------------------------
// Voice API endpoints (Phase 1-4)
// ---------------------------------------------------------------------------

export async function processVoiceTranscript(
  transcript: string,
  language: string = "en-US",
  opportunityContextId?: string
) {
  const qs = new URLSearchParams();
  qs.set("transcript", transcript);
  qs.set("language", language);
  if (opportunityContextId) qs.set("opportunity_context_id", opportunityContextId);
  return api.post<any>(`/voice/process?${qs.toString()}`, {}, { headers: csrfHeaders() });
}

export async function getVoiceGuardrails() {
  return api.get<any>("/voice/guardrails");
}

export async function escalateVoiceConversation(
  opportunityContextId: string,
  reason: string = "Human escalation requested via voice"
) {
  const qs = new URLSearchParams();
  qs.set("opportunity_context_id", opportunityContextId);
  qs.set("reason", reason);
  return api.post<any>(`/voice/escalate?${qs.toString()}`, {}, { headers: csrfHeaders() });
}

export async function processVoiceAudio(
  audioBlob: Blob,
  language: string = "auto",
  opportunityContextId?: string,
  synthesizeResponse: boolean = true,
  filename: string = "recording.wav"
) {
  const qs = new URLSearchParams();
  qs.set("language", language);
  qs.set("synthesize_response", String(synthesizeResponse));
  if (opportunityContextId) qs.set("opportunity_context_id", opportunityContextId);

  const form = new FormData();
  form.append("audio", audioBlob, filename);

  const res = await fetch(`/api/v1/voice/process-audio?${qs.toString()}`, {
    method: "POST",
    credentials: "include",
    headers: csrfHeaders(),
    body: form,
  });
  if (!res.ok) {
    const text = await res.text().catch(() => res.statusText);
    throw new Error(text || `Audio processing failed (${res.status})`);
  }
  return res.json();
}

export async function synthesizeVoiceSpeech(
  text: string,
  language: string = "en-US"
) {
  const qs = new URLSearchParams();
  qs.set("text", text);
  qs.set("language", language);
  return api.post<any>(`/voice/synthesize?${qs.toString()}`, {}, { headers: csrfHeaders() });
}

export async function getVoiceCapabilities() {
  return api.get<any>("/voice/capabilities");
}

export async function getVoiceConversationHistory(
  opportunityContextId: string,
  limit: number = 50,
  offset: number = 0
) {
  const qs = new URLSearchParams();
  qs.set("limit", String(limit));
  qs.set("offset", String(offset));
  return api.get<any>(`/voice/conversation/${opportunityContextId}?${qs.toString()}`);
}

export async function cancelVoiceSpeech() {
  return api.post<any>("/voice/cancel", {}, { headers: csrfHeaders() });
}

// Analytics endpoints
export async function getCampaignAnalytics(params?: {
  campaign_id?: string;
  start_date?: string;
  end_date?: string;
  limit?: number;
  offset?: number;
}): Promise<CampaignAnalyticsRead> {
  const qs = new URLSearchParams();
  if (params?.campaign_id) qs.set("campaign_id", params.campaign_id);
  if (params?.start_date) qs.set("start_date", params.start_date);
  if (params?.end_date) qs.set("end_date", params.end_date);
  if (params?.limit) qs.set("limit", String(params.limit));
  if (params?.offset) qs.set("offset", String(params.offset));
  return api.get<CampaignAnalyticsRead>(`/analytics/campaign?${qs.toString()}`);
}

export async function getConsentAnalytics(params?: {
  start_date?: string;
  end_date?: string;
  limit?: number;
  offset?: number;
}): Promise<ConsentAnalyticsRead> {
  const qs = new URLSearchParams();
  if (params?.start_date) qs.set("start_date", params.start_date);
  if (params?.end_date) qs.set("end_date", params.end_date);
  if (params?.limit) qs.set("limit", String(params.limit));
  if (params?.offset) qs.set("offset", String(params.offset));
  return api.get<ConsentAnalyticsRead>(`/analytics/consent?${qs.toString()}`);
}

export async function getSchedulerAnalytics(params?: {
  start_date?: string;
  end_date?: string;
  limit?: number;
  offset?: number;
}): Promise<SchedulerAnalyticsRead> {
  const qs = new URLSearchParams();
  if (params?.start_date) qs.set("start_date", params.start_date);
  if (params?.end_date) qs.set("end_date", params.end_date);
  if (params?.limit) qs.set("limit", String(params.limit));
  if (params?.offset) qs.set("offset", String(params.offset));
  return api.get<SchedulerAnalyticsRead>(`/analytics/scheduler?${qs.toString()}`);
}

export async function getFollowUpAnalytics(params?: {
  start_date?: string;
  end_date?: string;
  limit?: number;
  offset?: number;
}): Promise<FollowUpAnalyticsRead> {
  const qs = new URLSearchParams();
  if (params?.start_date) qs.set("start_date", params.start_date);
  if (params?.end_date) qs.set("end_date", params.end_date);
  if (params?.limit) qs.set("limit", String(params.limit));
  if (params?.offset) qs.set("offset", String(params.offset));
  return api.get<FollowUpAnalyticsRead>(`/analytics/followup?${qs.toString()}`);
}

export async function getCallSimulationAnalytics(params?: {
  start_date?: string;
  end_date?: string;
  limit?: number;
  offset?: number;
}): Promise<CallSimulationAnalyticsRead> {
  const qs = new URLSearchParams();
  if (params?.start_date) qs.set("start_date", params.start_date);
  if (params?.end_date) qs.set("end_date", params.end_date);
  if (params?.limit) qs.set("limit", String(params.limit));
  if (params?.offset) qs.set("offset", String(params.offset));
  return api.get<CallSimulationAnalyticsRead>(`/analytics/call-simulation?${qs.toString()}`);
}

// Simulation call endpoints
export async function startSimulationCall(data: SimulationCallCreate): Promise<SimulationCallRead> {
  return api.post<SimulationCallRead>("/simulation/calls", data);
}

export async function getSimulationCall(callId: string): Promise<SimulationCallRead> {
  return api.get<SimulationCallRead>(`/simulation/calls/${callId}`);
}

export async function listSimulationCalls(params?: {
  campaign_id?: string;
  status?: string;
  limit?: number;
  offset?: number;
}): Promise<PaginatedResponse<SimulationCallRead>> {
  const qs = new URLSearchParams();
  if (params?.campaign_id) qs.set("campaign_id", params.campaign_id);
  if (params?.status) qs.set("status", params.status);
  if (params?.limit) qs.set("limit", String(params.limit));
  if (params?.offset) qs.set("offset", String(params.offset));
  return api.get<PaginatedResponse<SimulationCallRead>>(`/simulation/calls?${qs.toString()}`);
}

export async function updateSimulationCallState(
  callId: string,
  state: SimulationState
): Promise<SimulationCallRead> {
  return api.put<SimulationCallRead>(`/simulation/calls/${callId}/state`, { state });
}

export async function endSimulationCall(callId: string): Promise<SimulationCallRead> {
  return api.post<SimulationCallRead>(`/simulation/calls/${callId}/end`);
}

export async function submitSimulationEvent(data: SimulationEventCreate): Promise<SimulationEventRead> {
  return api.post<SimulationEventRead>("/simulation/events", data);
}

export async function getSimulationEvents(callId: string): Promise<SimulationEventRead[]> {
  return api.get<SimulationEventRead[]>(`/simulation/calls/${callId}/events`);
}

export async function listSimulationRecordings(params?: {
  call_id?: string;
  limit?: number;
  offset?: number;
}): Promise<PaginatedResponse<SimulationRecordingRead>> {
  const qs = new URLSearchParams();
  if (params?.call_id) qs.set("call_id", params.call_id);
  if (params?.limit) qs.set("limit", String(params.limit));
  if (params?.offset) qs.set("offset", String(params.offset));
  return api.get<PaginatedResponse<SimulationRecordingRead>>(`/simulation/recordings?${qs.toString()}`);
}

// Settings panel endpoints
export async function getSystemSettings(): Promise<SystemSettingsRead> {
  return api.get<SystemSettingsRead>("/settings/system");
}

export async function updateSystemSettings(data: SystemSettingsUpdate): Promise<SystemSettingsRead> {
  return api.put<SystemSettingsRead>("/settings/system", data);
}

export async function getTenantSettings(): Promise<TenantSettingsRead> {
  return api.get<TenantSettingsRead>("/settings/tenant");
}

export async function updateTenantSettings(data: TenantSettingsUpdate): Promise<TenantSettingsRead> {
  return api.put<TenantSettingsRead>("/settings/tenant", data);
}

export async function testWebhookEndpoint(id: string): Promise<{ success: boolean; status_code?: number; response_time_ms?: number; error?: string }> {
  return api.post<{ success: boolean; status_code?: number; response_time_ms?: number; error?: string }>(`/webhooks/${id}/test`);
}

export async function listWebhookEndpoints(params?: {
  limit?: number;
  offset?: number;
}): Promise<PaginatedResponse<WebhookEndpointRead>> {
  const qs = new URLSearchParams();
  if (params?.limit) qs.set("limit", String(params.limit));
  if (params?.offset) qs.set("offset", String(params.offset));
  return api.get<PaginatedResponse<WebhookEndpointRead>>(`/webhooks?${qs.toString()}`);
}

export async function createWebhookEndpoint(data: WebhookEndpointCreate): Promise<WebhookEndpointRead> {
  return api.post<WebhookEndpointRead>("/webhooks", data);
}

export async function updateWebhookEndpoint(id: string, data: WebhookEndpointUpdate): Promise<WebhookEndpointRead> {
  return api.put<WebhookEndpointRead>(`/webhooks/${id}`, data);
}

export async function deleteWebhookEndpoint(id: string): Promise<{ success: boolean }> {
  return api.delete<{ success: boolean }>(`/webhooks/${id}`);
}

export async function getAuditLogs(params?: {
  start_date?: string;
  end_date?: string;
  user_id?: string;
  action?: string;
  resource_type?: string;
  limit?: number;
  offset?: number;
}): Promise<PaginatedResponse<AuditLogRead>> {
  const qs = new URLSearchParams();
  if (params?.start_date) qs.set("start_date", params.start_date);
  if (params?.end_date) qs.set("end_date", params.end_date);
  if (params?.user_id) qs.set("user_id", params.user_id);
  if (params?.action) qs.set("action", params.action);
  if (params?.resource_type) qs.set("resource_type", params.resource_type);
  if (params?.limit) qs.set("limit", String(params.limit));
  if (params?.offset) qs.set("offset", String(params.offset));
  return api.get<PaginatedResponse<AuditLogRead>>(`/audit-logs?${qs.toString()}`);
}
