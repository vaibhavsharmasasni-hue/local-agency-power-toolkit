import { useState } from "react";
import Dashboard from "./Dashboard";
import ResearchCandidates from "./ResearchCandidates";
import ResearchLeads from "./ResearchLeads";
import ResearchActivities from "./ResearchActivities";

const TABS = [
  { id: "overview", label: "Overview" },
  { id: "prospects", label: "Prospects" },
  { id: "leads", label: "Leads" },
  { id: "activities", label: "Activities" },
];

export default function LeadHunter() {
  const [activeTab, setActiveTab] = useState("overview");

  return (
    <section className="module" style={{ marginBottom: "2rem" }}>
      <div style={{ display: "flex", alignItems: "baseline", gap: "1rem", marginBottom: "1rem" }}>
        <h2>Lead Hunter</h2>
        <div style={{ display: "flex", gap: "0.25rem" }}>
          {TABS.map((tab) => (
            <button
              key={tab.id}
              onClick={() => setActiveTab(tab.id)}
              className={`tab-button${activeTab === tab.id ? " active" : ""}`}
            >
              {tab.label}
            </button>
          ))}
        </div>
      </div>

      {activeTab === "overview" && <Dashboard />}
      {activeTab === "prospects" && <ResearchCandidates />}
      {activeTab === "leads" && <ResearchLeads />}
      {activeTab === "activities" && <ResearchActivities />}
    </section>
  );
}
