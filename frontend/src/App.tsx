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
  { id: "crm", label: "CRM", available: false },
  { id: "live-calls", label: "Live Calls", available: false },
  { id: "sales-pipeline", label: "Sales Pipeline", available: false },
  { id: "payments", label: "Payments & Commissions", available: false },
  { id: "training-lab", label: "AI Training Lab", available: false },
  { id: "settings", label: "Settings & Compliance", available: false },
];

function NavLink({ module }: { module: Module }) {
  return (
    <button
      className={`nav-link${module.available ? "" : " unavailable"}`}
      aria-disabled={!module.available}
      disabled={!module.available}
      title={
        module.available ? module.label : `${module.label} — not implemented yet`
      }
    >
      {module.label}
      {!module.available && <span className="sr-only"> — not implemented yet</span>}
    </button>
  );
}

function ModuleCard({ module }: { module: Module }) {
  return (
    <article className="card">
      <div style={{ display: "flex", alignItems: "baseline", gap: "0.5rem" }}>
        <h3>{module.label}</h3>
        <span className="placeholder-badge">Not implemented yet</span>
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
  return (
    <div className="layout">
      <header>
        <span className="brand">AI Sales Agency — <span>Command Center</span></span>
        <span className="status-chip">Foundation · Week 1</span>
      </header>
      <main>
        <nav aria-label="Main navigation">
          {MODULES.map((m) => (
            <NavLink key={m.id} module={m} />
          ))}
        </nav>
        <section className="module" aria-labelledby="command-center-heading">
          <h2 id="command-center-heading">Command Center</h2>
          <p>
            Welcome to the AI Sales Agency dashboard shell. This is the Week 1
            foundation. No live data, simulated metrics, or real agent status is
            displayed here.
          </p>
          <p>
            Roadmap modules are navigation placeholders. Select a module to
            confirm its implementation status:
          </p>
          {MODULES.map((m) => (
            <ModuleCard key={m.id} module={m} />
          ))}
        </section>
      </main>
      <footer>
        AI Sales Agency · Foundation scaffold · No real calls, outreach, or
        payments
      </footer>
    </div>
  );
}
