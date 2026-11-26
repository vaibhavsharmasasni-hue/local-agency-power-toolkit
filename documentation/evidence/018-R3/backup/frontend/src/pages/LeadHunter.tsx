import { useState } from "react";
import Dashboard from "./Dashboard";
import ProspectCompanies from "./ProspectCompanies";
import Contacts from "./Contacts";
import Leads from "./Leads";
import CrmActivities from "./CrmActivities";
import SalesPipeline from "./SalesPipeline";
import ResearchOverview from "./ResearchOverview";
import ResearchCandidates from "./ResearchCandidates";
import ResearchLeads from "./ResearchLeads";
import ResearchActivities from "./ResearchActivities";

export default function LeadHunter() {
  const [selectedTab, setSelectedTab] = useState("overview");

  const tabs = [
    { id: "overview", label: "Overview", component: Dashboard },
    { id: "prospect-companies", label: "Prospect Companies", component: ProspectCompanies },
    { id: "contacts", label: "Contacts", component: Contacts },
    { id: "leads", label: "Leads", component: Leads },
    { id: "crm-activities", label: "CRM Activities", component: CrmActivities },
    { id: "sales-pipeline", label: "Sales Pipeline", component: SalesPipeline },
    { id: "research-overview", label: "Research Overview", component: ResearchOverview },
    { id: "research-candidates", label: "Research Candidates", component: ResearchCandidates },
    { id: "research-leads", label: "Research Leads", component: ResearchLeads },
    { id: "research-activities", label: "Research Activities", component: ResearchActivities },
  ];

  const selectedTabData = tabs.find((tab) => tab.id === selectedTab);
  const SelectedComponent = selectedTabData?.component;

  return (
    <section className="module" aria-labelledby="lead-hunter-heading">
      <h2 id="lead-hunter-heading">Lead Hunter — Research Workspace</h2>
      
      <div style={{ marginBottom: "1rem" }}>
        <select
          value={selectedTab}
          onChange={(e) => setSelectedTab(e.target.value)}
          style={{ minWidth: "200px", padding: "0.5rem" }}
        >
          {tabs.map((tab) => (
            <option key={tab.id} value={tab.id}>{tab.label}</option>
          ))}
        </select>
      </div>

      {SelectedComponent && <SelectedComponent />}
    </section>
  );
}