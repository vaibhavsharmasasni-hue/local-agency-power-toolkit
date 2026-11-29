import { useEffect, useState } from "react";
import Dashboard from "./pages/Dashboard";
import ProspectCompanies from "./pages/ProspectCompanies";
import Contacts from "./pages/Contacts";
import Leads from "./pages/Leads";
import CrmActivities from "./pages/CrmActivities";
import SalesPipeline from "./pages/SalesPipeline";
import LeadHunter from "./pages/LeadHunter";

type Module = {
  id: string;
  label: string;
  available: boolean;
  route?: string;
};

const MODULES: Module[] = [
  { id: "overview", label: "Overview", available: true, route: "#/overview" },
  { id: "lead-hunter", label: "Lead Hunter", available: true, route: "#/lead-hunter" },
  { id: "sales-expert", label: "Sales Expert", available: true, route: "#/sales-expert" },
  { id: "consent", label: "Consent Management", available: true, route: "#/consent" },
  { id: "campaigns", label: "Campaign Management", available: true, route: "#/campaigns" },
  { id: "scheduler", label: "Durable Scheduler", available: true, route: "#/scheduler" },
  { id: "telephony", label: "Mock Telephony", available: true, route: "#/telephony" },
  { id: "followup", label: "Follow-Up", available: true, route: "#/followup" },
  { id: "call-history", label: "Call History & Audit", available: true, route: "#/call-history" },
  { id: "product-intelligence", label: "Product Intelligence", available: true, route: "#/product-intelligence" },
  { id: "customer-discovery", label: "Customer Discovery", available: true, route: "#/customer-discovery" },
  { id: "solution-matching", label: "Solution Matching", available: true, route: "#/solution-matching" },
  { id: "conversation-intelligence", label: "Conversation Intelligence", available: true, route: "#/conversation-intelligence" },
  { id: "objection-handling", label: "Objection Handling", available: true, route: "#/objection-handling" },
  { id: "negotiation-intelligence", label: "Negotiation Intelligence", available: true, route: "#/negotiation-intelligence" },
  { id: "proposal-intelligence", label: "Proposal Intelligence", available: true, route: "#/proposal-intelligence" },
  { id: "login", label: "Login", available: true, route: "#/login" },
  { id: "customer-memory", label: "Customer Memory", available: true, route: "#/customer-memory" },
  { id: "sales-progression", label: "Sales Progression", available: true, route: "#/sales-progression" },
  { id: "human-escalation", label: "Human Escalation", available: true, route: "#/human-escalation" },
  { id: "voice-sales", label: "Voice Sales Expert", available: true, route: "#/voice-sales" },
  { id: "crm", label: "CRM", available: true, route: "#/crm" },
  { id: "contacts", label: "Contacts", available: true, route: "#/contacts" },
  { id: "leads", label: "Leads", available: true, route: "#/leads" },
  { id: "activities", label: "CRM Activities", available: true, route: "#/activities" },
  { id: "live-calls", label: "Live Calls", available: false },
  { id: "sales-pipeline", label: "Sales Pipeline", available: true, route: "#/pipeline" },
  { id: "payments", label: "Payments & Commissions", available: false },
  { id: "training-lab", label: "AI Training Lab", available: false },
  { id: "settings", label: "Settings & Compliance", available: false },
];

import {
  ConsentManagerWorkspace,
} from "./components/workspaces/ConsentManagerWorkspace";
import {
  CampaignBuilderWorkspace,
} from "./components/workspaces/CampaignBuilderWorkspace";
import {
  SchedulerDashboardWorkspace,
} from "./components/workspaces/SchedulerDashboardWorkspace";
import {
  CallSimulatorWorkspace,
} from "./components/workspaces/CallSimulatorWorkspace";
import {
  FollowUpDesignerWorkspace,
} from "./components/workspaces/FollowUpDesignerWorkspace";
import SalesExpert from "./pages/SalesExpert";
import VoiceSalesExpert from "./pages/VoiceSalesExpert";
import ProductIntelligence from "./pages/ProductIntelligence";
import CustomerDiscovery from "./pages/CustomerDiscovery";
import SolutionMatching from "./pages/SolutionMatching";
import ConversationIntelligence from "./pages/ConversationIntelligence";
import ObjectionHandling from "./pages/ObjectionHandling";
import NegotiationIntelligence from "./pages/NegotiationIntelligence";
import ProposalIntelligence from "./pages/ProposalIntelligence";
import Login from "./pages/Login";
import CustomerMemory from "./pages/CustomerMemory";
import SalesProgression from "./pages/SalesProgression";
import HumanEscalation from "./pages/HumanEscalation";
import CallHistory from "./pages/CallHistory";

const PAGE_COMPONENTS: Record<string, React.ComponentType> = {
  overview: Dashboard,
  crm: ProspectCompanies,
  contacts: Contacts,
  leads: Leads,
  activities: CrmActivities,
  pipeline: SalesPipeline,
  "lead-hunter": LeadHunter,
  "sales-expert": SalesExpert,
  "consent": ConsentManagerWorkspace,
  "campaigns": CampaignBuilderWorkspace,
  "scheduler": SchedulerDashboardWorkspace,
  "telephony": CallSimulatorWorkspace,
  "followup": FollowUpDesignerWorkspace,
  "call-history": CallHistory,
  "product-intelligence": ProductIntelligence,
  "customer-discovery": CustomerDiscovery,
  "solution-matching": SolutionMatching,
  "conversation-intelligence": ConversationIntelligence,
  "objection-handling": ObjectionHandling,
  "negotiation-intelligence": NegotiationIntelligence,
  "proposal-intelligence": ProposalIntelligence,
  "login": Login,
  "customer-memory": CustomerMemory,
  "sales-progression": SalesProgression,
  "human-escalation": HumanEscalation,
  "voice-sales": VoiceSalesExpert,
};

function NavLink({ module }: { module: Module }) {
  const isAvailable = module.available && !!module.route;
  return (
    <button
      onClick={() => {
        if (module.route) window.location.hash = module.route;
      }}
      className={`nav-link${module.available ? "" : " unavailable"}`}
      aria-disabled={!isAvailable}
      disabled={!isAvailable}
      title={
        isAvailable
          ? module.label
          : `${module.label} — not implemented yet`
      }
    >
      {module.label}
      {!isAvailable && <span className="sr-only"> — not implemented yet</span>}
    </button>
  );
}

export default function App() {
  const [currentRoute, setCurrentRoute] = useState(() => {
    const hash = window.location.hash.replace(/^#\//, "");
    return hash || "overview";
  });

  useEffect(() => {
    const onHashChange = () => {
      const hash = window.location.hash.replace(/^#\//, "");
      setCurrentRoute(hash || "overview");
    };
    window.addEventListener("hashchange", onHashChange);
    return () => window.removeEventListener("hashchange", onHashChange);
  }, []);

  const PageComponent = PAGE_COMPONENTS[currentRoute];

  return (
    <div className="layout">
      <header>
        <span className="brand">AI Sales Agency — <span>Command Center</span></span>
        <span className="status-chip">Week 2 · CRM Integration</span>
      </header>
      <main>
        <nav aria-label="Main navigation">
          {MODULES.map((m) => (
            <NavLink key={m.id} module={m} />
          ))}
        </nav>

        {currentRoute === "overview" && (
          <section className="module" aria-labelledby="dashboard-heading">
            <Dashboard />
          </section>
        )}
        {currentRoute === "crm" && (
          <section className="module" aria-labelledby="crm-heading">
            <h2 id="crm-heading">CRM — Prospect Companies</h2>
            <ProspectCompanies />
          </section>
        )}
        {currentRoute === "pipeline" && (
          <section className="module" aria-labelledby="pipeline-heading">
            <h2 id="pipeline-heading">Sales Pipeline — Deals</h2>
            <SalesPipeline />
          </section>
        )}
        {currentRoute === "lead-hunter" && (
          <section className="module" aria-labelledby="lead-hunter-heading">
            <h2 id="lead-hunter-heading">Lead Hunter — Research Workspace</h2>
            <LeadHunter />
          </section>
        )}
        {currentRoute !== "overview" &&
          currentRoute !== "crm" &&
          currentRoute !== "pipeline" &&
          currentRoute !== "lead-hunter" &&
          PageComponent && (
          <section className="module">
            <h2>{currentRoute}</h2>
            <PageComponent />
          </section>
        )}
      </main>
      <footer>
        AI Sales Agency · CRM integration · No calls, outreach, or payments
      </footer>
    </div>
  );
}