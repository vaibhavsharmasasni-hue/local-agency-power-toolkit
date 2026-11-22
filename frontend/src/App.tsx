import { useEffect, useState } from "react";
import ProspectCompanies from "./pages/ProspectCompanies";
import Contacts from "./pages/Contacts";
import Leads from "./pages/Leads";
import CrmActivities from "./pages/CrmActivities";
import SalesPipeline from "./pages/SalesPipeline";

type Module = {
  id: string;
  label: string;
  available: boolean;
  route?: string;
};

const MODULES: Module[] = [
  { id: "overview", label: "Overview", available: false },
  { id: "lead-hunter", label: "Lead Hunter", available: false },
  { id: "sales-expert", label: "Sales Expert", available: false },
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

const PAGE_COMPONENTS: Record<string, React.ComponentType> = {
  crm: ProspectCompanies,
  contacts: Contacts,
  leads: Leads,
  activities: CrmActivities,
  pipeline: SalesPipeline,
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

function ModuleCard({ module }: { module: Module }) {
  return (
    <article className="card">
      <div style={{ display: "flex", alignItems: "baseline", gap: "0.5rem" }}>
        <h3>{module.label}</h3>
        <span className="placeholder-badge">
          {module.available ? "Available" : "Not implemented yet"}
        </span>
      </div>
      <p>
        {module.available
          ? "Module is active."
          : "This module is scheduled for a future roadmap week. No data is displayed."}
      </p>
    </article>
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
          <section className="module" aria-labelledby="command-center-heading">
            <h2 id="command-center-heading">Command Center</h2>
            <p>
              Welcome to the AI Sales Agency dashboard. CRM and Sales Pipeline
              modules are connected to the live FastAPI backend. Other modules
              remain future-stage placeholders.
            </p>
            <p>
              Roadmap modules are navigation placeholders. Select a module to
              confirm its implementation status:
            </p>
            {MODULES.map((m) => (
              <ModuleCard key={m.id} module={m} />
            ))}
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

        {currentRoute !== "overview" &&
          currentRoute !== "crm" &&
          currentRoute !== "pipeline" &&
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

