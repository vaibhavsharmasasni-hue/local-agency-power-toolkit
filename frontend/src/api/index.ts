export {
  listProspectCompanies,
  createProspectCompany,
  readProspectCompany,
} from "./endpoints";
export {
  listContacts,
  createContact,
  readContact,
} from "./endpoints";
export {
  listLeads,
  createLead,
  readLead,
  updateLeadStage,
} from "./endpoints";
export {
  listDeals,
  createDeal,
  readDeal,
  updateDealStage,
} from "./endpoints";
export {
  listCrmActivities,
  listCrmActivitiesForLead,
  createCrmActivity,
} from "./endpoints";
export { listAuditEvents } from "./endpoints";
export { getDashboardSummary } from "./endpoints";
export type {
  ProspectCompanyRead,
  ContactRead,
  LeadRead,
  DealRead,
  CrmActivityRead,
  AuditEventRead,
  PaginatedResponse,
  ApiError,
  ContactCreate,
  LeadCreate,
  DealCreate,
  CrmActivityCreate,
  ProspectCompanyCreate,
  DashboardSummary,
  DashboardResponse,
} from "./types";
