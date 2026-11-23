// API endpoint functions for the CRM backend.
// Each function returns typed data matching the FastAPI Pydantic schemas.

import {
  ContactCreate,
  ContactRead,
  CrmActivityCreate,
  CrmActivityRead,
  DealCreate,
  DealRead,
  LeadCreate,
  LeadRead,
  ProspectCompanyCreate,
  ProspectCompanyRead,
  PaginatedResponse,
  AuditEventRead,
  DashboardResponse,
} from "./types";
import { api } from "./client";

// ---------- Prospect companies ----------
export async function listProspectCompanies(
  params?: {
    limit?: number;
    offset?: number;
    verification_status?: string;
    search?: string;
  }
): Promise<PaginatedResponse<ProspectCompanyRead>> {
  const qs = new URLSearchParams();
  if (params?.limit !== undefined) qs.set("limit", String(params.limit));
  if (params?.offset !== undefined) qs.set("offset", String(params.offset));
  if (params?.verification_status) qs.set("verification_status", params.verification_status);
  if (params?.search) qs.set("search", params.search);
  const query = qs.toString() ? `?${qs.toString()}` : "";
  return api.get<PaginatedResponse<ProspectCompanyRead>>(`/prospect-companies/${query}`);
}

export async function createProspectCompany(
  data: ProspectCompanyCreate
): Promise<ProspectCompanyRead> {
  return api.post<ProspectCompanyRead>("/prospect-companies/", data);
}

export async function readProspectCompany(id: string): Promise<ProspectCompanyRead> {
  return api.get<ProspectCompanyRead>(`/prospect-companies/${id}`);
}

// ---------- Contacts ----------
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

// Note: No update/delete API exists for contacts. Do not expose
// edit/delete UI actions for contacts.

// ---------- Leads ----------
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

export async function updateLeadStage(
  id: string,
  leadStage: string
): Promise<LeadRead> {
  return api.put<LeadRead>(`/leads/${id}/stage?lead_stage=${encodeURIComponent(leadStage)}`);
}

// ---------- Deals ----------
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

export async function updateDealStage(
  id: string,
  dealStage: string
): Promise<DealRead> {
  return api.put<DealRead>(`/deals/${id}/stage?deal_stage=${encodeURIComponent(dealStage)}`);
}

// ---------- CRM activities ----------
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
): Promise<PaginatedResponse<CrmActivityRead>> {
  const qs = new URLSearchParams();
  if (params?.limit !== undefined) qs.set("limit", String(params.limit));
  if (params?.offset !== undefined) qs.set("offset", String(params.offset));
  const query = qs.toString() ? `?${qs.toString()}` : "";
  return api.get<PaginatedResponse<CrmActivityRead>>(
    `/crm-activities/leads/${leadId}/${query}`
  );
}

export async function createCrmActivity(data: CrmActivityCreate): Promise<CrmActivityRead> {
  return api.post<CrmActivityRead>("/crm-activities/", data);
}

// ---------- Audit events (read-only) ----------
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

// ---------- Dashboard (read-only) ----------
export async function getDashboardSummary(): Promise<DashboardResponse> {
  return api.get<DashboardResponse>("/dashboard/summary");
}

// ---------- Research Jobs ----------
export async function listResearchJobs(
  params?: { limit?: number; offset?: number }
): Promise<PaginatedResponse<ResearchJobRead>> {
  const qs = new URLSearchParams();
  if (params?.limit !== undefined) qs.set("limit", String(params.limit));
  if (params?.offset !== undefined) qs.set("offset", String(params.offset));
  const query = qs.toString() ? `?${qs.toString()}` : "";
  return api.get<PaginatedResponse<ResearchJobRead>>(`/research-jobs/${query}`);
}

export async function createResearchJob(data: ResearchJobCreate): Promise<ResearchJobRead> {
  return api.post<ResearchJobRead>("/research-jobs/", data);
}

export async function readResearchJob(id: string): Promise<ResearchJobRead> {
  return api.get<ResearchJobRead>(`/research-jobs/${id}`);
}

export async function updateResearchJob(
  id: string,
  obj_in: ResearchJobUpdate
): Promise<ResearchJobRead> {
  return api.put<ResearchJobRead>(`/research-jobs/${id}`, obj_in);
}

// ---------- Research Candidates ----------
export async function listResearchCandidates(
  params?: {
    limit?: number;
    offset?: number;
    research_job_id?: string;
  }
): Promise<PaginatedResponse<ResearchCandidateRead>> {
  const qs = new URLSearchParams();
  if (params?.limit !== undefined) qs.set("limit", String(params.limit));
  if (params?.offset !== undefined) qs.set("offset", String(params.offset));
  if (params?.research_job_id) qs.set("research_job_id", params.research_job_id);
  const query = qs.toString() ? `?${qs.toString()}` : "";
  return api.get<PaginatedResponse<ResearchCandidateRead>>(
    `/research-candidates/${query}`
  );
}

export async function readResearchCandidate(
  id: string
): Promise<ResearchCandidateRead> {
  return api.get<ResearchCandidateRead>(`/research-candidates/${id}`);
}

export async function updateResearchCandidate(
  id: string,
  obj_in: ResearchCandidateUpdate
): Promise<ResearchCandidateRead> {
  return api.put<ResearchCandidateRead>(
    `/research-candidates/${id}`,
    obj_in
  );
}

// ---------- Research Evidence ----------
export async function listResearchEvidence(
  candidateId: string,
  params?: { limit?: number; offset?: number }
): Promise<PaginatedResponse<ResearchEvidenceRead>> {
  const qs = new URLSearchParams();
  if (params?.limit !== undefined) qs.set("limit", String(params.limit));
  if (params?.offset !== undefined) qs.set("offset", String(params.offset));
  const query = qs.toString() ? `?${qs.toString()}` : "";
  return api.get<PaginatedResponse<ResearchEvidenceRead>>(
    `/research-candidates/${candidateId}/evidence/${query}`
  );
}

// ---------- Research Reviews ----------
export async function listResearchReviews(
  candidateId: string,
  params?: { limit?: number; offset?: number }
): Promise<PaginatedResponse<ResearchReviewRead>> {
  const qs = new URLSearchParams();
  if (params?.limit !== undefined) qs.set("limit", String(params.limit));
  if (params?.offset !== undefined) qs.set("offset", String(params.offset));
  const query = qs.toString() ? `?${qs.toString()}` : "";
  return api.get<PaginatedResponse<ResearchReviewRead>>(
    `/research-candidates/${candidateId}/reviews/${query}`
  );
}

export async function submitReviewDecision(
  candidateId: string,
  obj_in: ResearchReviewCreate
): Promise<ResearchReviewRead> {
  return api.post<ResearchReviewRead>(
    `/research-candidates/${candidateId}/reviews/`,
    obj_in
  );
}

// ---------- Research Import ----------
export async function importApprovedCandidate(
  candidateId: string
): Promise<{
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
  }>(`/research-candidates/${candidateId}/import/`);
}
