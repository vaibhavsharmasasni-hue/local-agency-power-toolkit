import { useCallback, useEffect, useRef, useState } from "react";
import { EmptyState } from "../components/EmptyState";
import { ErrorMessage } from "../components/ErrorMessage";
import { Loading } from "../components/Loading";
import { Button } from "../components/FormElements";
import { getDashboardSummary, type DashboardResponse } from "../api";

// Currency display formatter — currencies are never summed across types.
function formatCurrency(amount: number, currency: string): string {
  return new Intl.NumberFormat("en-US", {
    style: "currency",
    currency: currency,
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  }).format(amount);
}

const POLL_INTERVAL_MS = 60000;

export default function Dashboard() {
  const [data, setData] = useState<DashboardResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<Error | null>(null);
  const [lastRefreshed, setLastRefreshed] = useState<Date | null>(null);
  const [polling, setPolling] = useState(false);
  const abortRef = useRef<AbortController | null>(null);
  const pollRef = useRef<ReturnType<typeof setTimeout> | null>(null);

  const fetchData = useCallback(async () => {
    if (abortRef.current) abortRef.current.abort();
    const ac = new AbortController();
    abortRef.current = ac;
    setLoading(true);
    setError(null);
    try {
      const res = await getDashboardSummary();
      setData(res);
      setLastRefreshed(new Date());
    } catch (err) {
      if (err instanceof Error && err.name === "ApiError") {
        setError(err as unknown as Error);
      } else if (!ac.signal.aborted) {
        setError(err instanceof Error ? err : new Error(String(err)));
      }
    } finally {
      if (!ac.signal.aborted) setLoading(false);
    }
  }, []);

  useEffect(() => {
    fetchData();
    // Start polling after initial load.
    setPolling(true);
    return () => {
      if (abortRef.current) abortRef.current.abort();
      if (pollRef.current) clearTimeout(pollRef.current);
      setPolling(false);
    };
  }, [fetchData]);

  // Poll approximately every 60 seconds, stop on unmount.
  useEffect(() => {
    if (!polling) return;
    pollRef.current = setTimeout(() => {
      fetchData();
      pollRef.current = setTimeout(arguments.callee, POLL_INTERVAL_MS);
    }, POLL_INTERVAL_MS);
    return () => {
      if (pollRef.current) clearTimeout(pollRef.current);
    };
  }, [polling, fetchData]);

  const handleRefresh = () => {
    fetchData();
  };

  const summary = data?.summary;

  if (loading) {
    return (
      <section className="module">
        <h2>CRM Dashboard</h2>
        <Loading message="Loading dashboard metrics…" />
      </section>
    );
  }

  if (error) {
    return (
      <section className="module">
        <h2>CRM Dashboard</h2>
        <ErrorMessage error={error} onRetry={handleRefresh} />
      </section>
    );
  }

  if (!summary) {
    return (
      <section className="module">
        <h2>CRM Dashboard</h2>
        <EmptyState
          title="No dashboard data available."
          description="The backend did not return dashboard metrics."
          actionLabel="Refresh"
          onAction={handleRefresh}
        />
      </section>
    );
  }

  return (
    <section className="module">
      <div style={{ display: "flex", alignItems: "baseline", gap: "1rem", marginBottom: "1rem" }}>
        <h2>CRM Dashboard</h2>
        <span className="dev-badge">DEVELOPMENT DATA — synthetic test records</span>
      </div>

      <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(200px, 1fr))", gap: "1rem", marginBottom: "1.5rem" }}>
        <div className="card">
          <h3 style={{ color: "var(--accent)", fontSize: "0.85rem", textTransform: "uppercase", letterSpacing: "0.05em" }}>Prospects</h3>
          <p style={{ fontSize: "1.75rem", fontWeight: 700, margin: "0.25rem 0" }}>{summary.prospect_total}</p>
          <p style={{ color: "var(--text-muted)", fontSize: "0.875rem" }}>
            {summary.prospect_verified} verified · {summary.prospect_unverified} unverified
          </p>
        </div>
        <div className="card">
          <h3 style={{ color: "var(--accent)", fontSize: "0.85rem", textTransform: "uppercase", letterSpacing: "0.05em" }}>Contacts</h3>
          <p style={{ fontSize: "1.75rem", fontWeight: 700, margin: "0.25rem 0" }}>{summary.contact_total}</p>
          <p style={{ color: "var(--text-muted)", fontSize: "0.875rem" }}>
            {summary.contact_outreach_unknown} unknown · {summary.contact_outreach_eligible} eligible
          </p>
        </div>
        <div className="card">
          <h3 style={{ color: "var(--accent)", fontSize: "0.85rem", textTransform: "uppercase", letterSpacing: "0.05em" }}>Leads</h3>
          <p style={{ fontSize: "1.75rem", fontWeight: 700, margin: "0.25rem 0" }}>{summary.lead_total}</p>
          <p style={{ color: "var(--text-muted)", fontSize: "0.875rem" }}>
            Stages: {Object.entries(summary.lead_stages).map(([s, c]) => `${s}:${c}`).join(" · ") || "—"}
          </p>
        </div>
        <div className="card">
          <h3 style={{ color: "var(--accent)", fontSize: "0.85rem", textTransform: "uppercase", letterSpacing: "0.05em" }}>Deals</h3>
          <p style={{ fontSize: "1.75rem", fontWeight: 700, margin: "0.25rem 0" }}>{summary.deal_total}</p>
          <p style={{ color: "var(--text-muted)", fontSize: "0.875rem" }}>
            Pipeline: {Object.entries(summary.deal_pipeline_by_currency).map(([c, a]) => `${formatCurrency(a, c)}`).join(" · ") || "—"}
          </p>
        </div>
      </div>

      <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(280px, 1fr))", gap: "1rem", marginBottom: "1.5rem" }}>
        <div className="card">
          <h3 style={{ color: "var(--accent)", fontSize: "0.85rem", textTransform: "uppercase", letterSpacing: "0.05em", marginBottom: "0.5rem" }}>Lead Stages</h3>
          {Object.entries(summary.lead_stages).length === 0 ? (
            <p style={{ color: "var(--text-muted)", fontSize: "0.875rem" }}>No leads</p>
          ) : (
            <ul style={{ listStyle: "none", padding: 0, margin: 0 }}>
              {Object.entries(summary.lead_stages).map(([stage, count]) => (
                <li key={stage} style={{ display: "flex", justifyContent: "space-between", padding: "0.35rem 0", borderBottom: "1px solid var(--border)", fontSize: "0.9rem" }}>
                  <span>{stage.charAt(0).toUpperCase() + stage.slice(1)}</span>
                  <span style={{ fontWeight: 600 }}>{count}</span>
                </li>
              ))}
            </ul>
          )}
        </div>
        <div className="card">
          <h3 style={{ color: "var(--accent)", fontSize: "0.85rem", textTransform: "uppercase", letterSpacing: "0.05em", marginBottom: "0.5rem" }}>Deal Stages</h3>
          {Object.entries(summary.deal_stages).length === 0 ? (
            <p style={{ color: "var(--text-muted)", fontSize: "0.875rem" }}>No deals</p>
          ) : (
            <ul style={{ listStyle: "none", padding: 0, margin: 0 }}>
              {Object.entries(summary.deal_stages).map(([stage, count]) => (
                <li key={stage} style={{ display: "flex", justifyContent: "space-between", padding: "0.35rem 0", borderBottom: "1px solid var(--border)", fontSize: "0.9rem" }}>
                  <span>{stage.charAt(0).toUpperCase() + stage.slice(1)}</span>
                  <span style={{ fontWeight: 600 }}>{count}</span>
                </li>
              ))}
            </ul>
          )}
        </div>
      </div>

      <div className="card">
        <div style={{ display: "flex", alignItems: "baseline", gap: "0.5rem", marginBottom: "0.75rem" }}>
          <h3 style={{ color: "var(--accent)", fontSize: "0.85rem", textTransform: "uppercase", letterSpacing: "0.05em" }}>Recent Activity</h3>
          <Button type="button" onClick={handleRefresh} variant="secondary" style={{ fontSize: "0.8rem", padding: "0.35rem 0.75rem" }}>
            Refresh
          </Button>
        </div>
        {data.recent_activity.length === 0 ? (
          <p style={{ color: "var(--text-muted)", fontSize: "0.875rem" }}>No recent activities.</p>
        ) : (
          <ul style={{ listStyle: "none", padding: 0, margin: 0 }}>
            {data.recent_activity.map((a) => (
              <li key={a.id} style={{ padding: "0.5rem 0", borderBottom: "1px solid var(--border)", fontSize: "0.875rem" }}>
                <div style={{ display: "flex", justifyContent: "space-between", gap: "0.5rem" }}>
                  <span style={{ fontWeight: 600 }}>{a.activity_type}</span>
                  <span style={{ color: "var(--text-muted)", fontSize: "0.75rem" }}>{new Date(a.created_at ?? 0).toLocaleString()}</span>
                </div>
                <p style={{ margin: "0.25rem 0 0", color: "var(--text-muted)", fontSize: "0.8rem" }}>{a.activity_summary ?? "—"}</p>
                <p style={{ margin: "0.25rem 0 0", color: "var(--text-muted)", fontSize: "0.75rem" }}>
                  Actor: {a.actor_type} · Status: {a.execution_status}
                </p>
              </li>
            ))}
          </ul>
        )}
      </div>

      <div style={{ marginTop: "1rem", padding: "0.75rem", background: "var(--surface)", border: "1px solid var(--border)", borderRadius: "var(--radius)", fontSize: "0.8rem", color: "var(--text-muted)" }}>
        <p style={{ margin: "0 0 0.5rem", fontWeight: 600 }}>Connection Status</p>
        <p style={{ margin: 0 }}>Backend: <span style={{ color: "var(--success)" }}>● Connected</span></p>
        <p style={{ margin: 0 }}>Last refreshed: {lastRefreshed ? lastRefreshed.toLocaleString() : "—"}</p>
        <p style={{ margin: "0.25rem 0 0" }}>Polling: {polling ? "~60s" : "off"}</p>
        <p style={{ margin: "0.25rem 0 0", fontSize: "0.75rem" }}>Data source: FastAPI CRM backend · Tenant-scoped · No payments or calling data</p>
      </div>

      <div style={{ marginTop: "1.5rem", display: "flex", gap: "0.75rem" }}>
        <a href="#/crm" style={{ color: "var(--accent)", textDecoration: "underline" }}>
          View all Prospect Companies
        </a>
        <a href="#/pipeline" style={{ color: "var(--accent)", textDecoration: "underline" }}>
          View Sales Pipeline
        </a>
      </div>
    </section>
  );
}
