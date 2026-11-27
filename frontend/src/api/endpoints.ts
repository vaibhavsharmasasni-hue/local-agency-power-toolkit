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
