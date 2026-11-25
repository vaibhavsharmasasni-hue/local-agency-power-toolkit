import { useState } from "react";
import ResearchOverview from "./ResearchOverview";
import BusinessDnaIcp from "./BusinessDnaIcp";
import ResearchJobs from "./ResearchJobs";
import MarketOpportunities from "./MarketOpportunities";
import Discovery from "./Discovery";
import Watchtower from "./Watchtower";
import EntityGraphView from "./EntityGraphView";
import ResearchCandidates from "./ResearchCandidates";
import CandidateDetails from "./CandidateDetails";
import HumanReview from "./HumanReview";
import LearningMonitoring from "./LearningMonitoring";
import ResearchActivities from "./ResearchActivities";
import OpportunityPrioritization from "./OpportunityPrioritization";
import OpportunityBrief from "./OpportunityBrief";

type View =
  | "overview"
  | "dna"
  | "jobs"
  | "discovery"
  | "market"
  | "watchtower"
  | "entity-graph"
  | "candidates"
  | "candidate-detail"
  | "review"
  | "activities"
  | "opportunity-prioritization"
  | "opportunity-brief"
  | "learning-monitoring";

const TABS: { id: View; label: string }[] = [
  { id: "overview", label: "Overview" },
  { id: "dna", label: "Business DNA & ICP" },
  { id: "jobs", label: "Research Jobs" },
  { id: "discovery", label: "Discovery" },
  { id: "market", label: "Market Opportunities" },
  { id: "watchtower", label: "Buying Signals" },
  { id: "entity-graph", label: "Entity Graph" },
  { id: "candidates", label: "Candidates" },
  { id: "review", label: "Human Review" },
  { id: "activities", label: "Activities" },
        { id: "opportunity-prioritization", label: "Opportunity Prioritization" },
        { id: "opportunity-brief", label: "AI Opportunity Brief" },
        { id: "learning-monitoring", label: "Learning & Monitoring" },
      ];

export default function LeadHunter() {
  const [view, setView] = useState<View>("overview");
  const [selectedCandidateId, setSelectedCandidateId] = useState<string | null>(null);
  const [jobPrefill, setJobPrefill] = useState<{ industry?: string; geography?: string } | null>(null);

  const openCandidate = (candidateId: string) => {
    if (candidateId === "__list__") {
      setView("candidates");
      setSelectedCandidateId(null);
      return;
    }
    setSelectedCandidateId(candidateId);
    setView("candidate-detail");
  };

  const handleResearchSegment = (prefill: { industry: string; geography: string }) => {
    setJobPrefill({ industry: prefill.industry, geography: prefill.geography });
    setView("jobs");
  };

  const activeTab: View =
    view === "candidate-detail" ? "candidates" : view;

  return (
    <div>
      <div
        role="note"
        style={{
          marginBottom: "1rem",
          padding: "0.6rem 0.85rem",
          background: "var(--surface)",
          border: "1px solid var(--warning, var(--border))",
          borderRadius: "var(--radius)",
          fontSize: "0.85rem",
          color: "var(--text-muted)",
        }}
      >
        <strong style={{ color: "var(--warning, var(--text))" }}>
          OFFLINE FIXTURE
        </strong>{" "}
        · LIVE RESEARCH DISABLED · PUBLIC SOURCE UNVERIFIED ·{" "}
        <em>SYNTHETIC DEMO — NOT REAL BUSINESS LEADS</em>
      </div>
      <div
        role="tablist"
        aria-label="Lead Hunter sections"
        style={{
          display: "flex",
          gap: "0.5rem",
          flexWrap: "wrap",
          marginBottom: "1.25rem",
          borderBottom: "1px solid var(--border)",
          paddingBottom: "0.75rem",
        }}
      >
        {TABS.map((tab) => {
          const isActive = activeTab === tab.id;
          return (
            <button
              key={tab.id}
              type="button"
              role="tab"
              aria-selected={isActive}
              onClick={() => {
                setView(tab.id);
                if (tab.id !== "candidates") setSelectedCandidateId(null);
              }}
              className="btn"
              style={{
                color: isActive ? "var(--accent)" : "var(--text-muted)",
                border: isActive ? "1px solid var(--accent)" : "1px solid var(--border)",
                fontWeight: isActive ? 600 : 400,
              }}
            >
              {tab.label}
            </button>
          );
        })}
      </div>

      {view === "overview" && <ResearchOverview />}

      {view === "dna" && <BusinessDnaIcp />}

      {view === "jobs" && <ResearchJobs prefill={jobPrefill} />}

      {view === "discovery" && <Discovery />}

      {view === "market" && <MarketOpportunities onResearchSegment={handleResearchSegment} />}

      {view === "watchtower" && <Watchtower />}

      {view === "entity-graph" && <EntityGraphView />}

      {view === "candidates" && (
        <ResearchCandidates onSelect={openCandidate} selectedId={selectedCandidateId} />
      )}

      {view === "candidate-detail" && selectedCandidateId && (
        <CandidateDetails
          candidateId={selectedCandidateId}
          onBack={() => {
            setView("candidates");
            setSelectedCandidateId(null);
          }}
        />
      )}

      {view === "review" && <HumanReview onSelect={openCandidate} />}

      {view === "activities" && <ResearchActivities onSelect={openCandidate} />}

      {view === "opportunity-prioritization" && <OpportunityPrioritization />}

      {view === "opportunity-brief" && <OpportunityBrief />}

      {view === "learning-monitoring" && <LearningMonitoring />}
    </div>
  );
}