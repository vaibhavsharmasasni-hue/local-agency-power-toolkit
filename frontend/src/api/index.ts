export {
  listProspectCompanies,
  createProspectCompany,
  readProspectCompany,
  listContacts,
  createContact,
  readContact,
  listLeads,
  createLead,
  readLead,
  updateLeadStage,
  listDeals,
  createDeal,
  readDeal,
  updateDealStage,
  listCrmActivities,
  listCrmActivitiesForLead,
  createCrmActivity,
  listAuditEvents,
  getDashboardSummary,
  listResearchJobs,
  createResearchJob,
  readResearchJob,
  updateResearchJob,
  listResearchCandidates,
  readResearchCandidate,
  updateResearchCandidate,
  listResearchEvidence,
  listResearchReviews,
  submitReviewDecision,
  importApprovedCandidate,
  loginReviewer,
  logoutReviewer,
  getCurrentReviewer,
  getBusinessProfile,
  upsertBusinessProfile,
  listIcps,
  createIcp,
  updateIcp,
  deleteIcp,
  getMarketOpportunities,
  getMarketSegmentCandidates,
  listDiscoverySources,
  runDiscovery,
  runJobDiscovery,
  getCandidateDossier,
  getCandidateSourceTrust,
  getCandidateSignals,
  getJobSignals,
  getCandidateBusinessNeed,
  getCandidateBuyerRoles,
  getCandidateQualification,
  getCandidateScreening,
  getCandidateOpportunityPriority,
  getJobOpportunityPriorities,
  getCandidateOpportunityBrief,
  getJobEntityGraph,
} from "./endpoints";

export type { ReviewerInfo } from "./endpoints";
export type { JobDiscoverySummary } from "./endpoints";

export type { CompanyDossier } from "./types";
export type { SourceTrustAssessment } from "./types";
export type { SignalEvent, SignalAssessment, JobSignalsResponse } from "./types";
export type { BusinessNeedHypothesis, BusinessNeedAssessment } from "./types";
export type { BuyerRoleHypothesis, BuyerRoleAssessment } from "./types";
export type { QualificationDimension, QualificationAssessment } from "./types";
export type { ScreeningRule, ScreeningAssessment } from "./types";
export type { OpportunityPriorityResult, JobOpportunityPrioritiesResponse } from "./types";
export type { OpportunityBriefResult, JobOpportunityBriefsResponse } from "./types";
export type { EntityNode, EntityRelationship, EntityGraph } from "./types";

export { api, ApiError } from "./client";

export type {
  ProspectCompanyRead,
  ContactRead,
  LeadRead,
  DealRead,
  CrmActivityRead,
  AuditEventRead,
  PaginatedResponse,
  ContactCreate,
  LeadCreate,
  DealCreate,
  CrmActivityCreate,
  ProspectCompanyCreate,
  DashboardSummary,
  DashboardResponse,
  ResearchJobRead,
  ResearchJobCreate,
  ResearchJobUpdate,
  ResearchCandidateRead,
  ResearchCandidateCreate,
  ResearchCandidateUpdate,
  ResearchEvidenceRead,
  ResearchEvidenceCreate,
  ResearchReviewRead,
  ResearchReviewCreate,
  BusinessProfile,
  BusinessProfileUpsert,
  IdealCustomerProfile,
  IdealCustomerProfileCreate,
  IdealCustomerProfileUpdate,
  MarketSegment,
  MarketComparison,
  MarketOpportunitiesResponse,
  MarketSegmentCandidate,
  DiscoverySource,
  DiscoveryRecord,
  DiscoveryResult,
  ResearchEvidenceRead as ResearchEvidenceReadType,
} from "./types";

export type { ApiError as ApiErrorType } from "./types";