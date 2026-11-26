import { useCallback, useEffect, useRef, useState } from "react";
import { Loading } from "../components/Loading";
import { ErrorMessage } from "../components/ErrorMessage";
import { getDashboardSummary, type DashboardResponse, type DashboardSummary } from "../api";

export default function ResearchOverview() {
  const [summary, setSummary] = useState<DashboardSummary | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<Error | null>(null);
  const abortRef = useRef<AbortController | null>(null);
  const lastRefreshed = useRef<Date | null>(null);
  const [polling] = useState(false);

  const fetchData = useCallback(async () => {
    if (abortRef.current) abortRef.current.abort();
    const ac = new AbortController();
    abortRef.current = ac;
    setLoading(true);
    setError(null);
    try {
      const res: DashboardResponse = await getDashboardSummary();
      setSummary(res.summary);
      lastRefreshed.current = new Date();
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
    return () => {
      if (abortRef.current) abortRef.current.abort();
    };
  }, [fetchData]);

  if (loading) return <Loading message="Loading dashboard…" />;
  if (error) return <ErrorMessage error={error} />;
  if (!summary) return null;

  const dealPipelineText = summary.deal_pipeline_by_currency
    ? Object.entries(summary.deal_pipeline_by_currency)
        .map(([c, a]) => `${a.toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 })} ${c}`)
        .join(" · ")
    : "—";

  return (
    <section className="module">
      <div style={{ display: "flex", alignItems: "baseline", gap: "1rem", marginBottom: "1rem" }}>
        <h2>CRM Dashboard</h2>
        <span className="dev-badge">DEVELOPMENT DATA — synthetic test records</span>
      </div>

      <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(200px, 1fr))", gap: "1rem", marginBottom: "1.5rem" }}>
        <div className="card">
          <h3 style={{ color: "var(--accent)", fontSize: "0.85rem", textTransform: "uppercase", letterSpacing: "0.05em", marginBottom: "0.5rem" }}>Prospects</h3>
          <p style={{ fontSize: "1.75rem", fontWeight: 700, margin: "0.25rem 0" }}>{summary.prospect_total}</p>
          <p style={{ color: "var(--text-muted)", fontSize: "0.875rem" }}>
            {summary.prospect_verified} verified · {summary.prospect_unverified} unverified
          </p>
        </div>
        <div className="card">
          <h3 style={{ color: "var(--accent)", fontSize: "0.85rem", textTransform: "uppercase", letterSpacing: "0.05em", marginBottom: "0.5rem" }}>Contacts</h3>
          <p style={{ fontSize: "1.75rem", fontWeight: 700, margin: "0.25rem 0" }}>{summary.contact_total}</p>
          <p style={{ color: "var(--text-muted)", fontSize: "0.875rem" }}>
            {summary.contact_outreach_unknown} unknown · {summary.contact_outreach_eligible} eligible
          </p>
        </div>
        <div className="card">
          <h3 style={{ color: "var(--accent)", fontSize: "0.85rem", textTransform: "uppercase", letterSpacing: "0.05em", marginBottom: "0.5rem" }}>Leads</h3>
          <p style={{ fontSize: "1.75rem", fontWeight: 700, margin: "0.25rem 0" }}>{summary.lead_total}</p>
          <p style={{ color: "var(--text-muted)", fontSize: "0.875rem", margin: "0.25rem 0" }}>
            Stages: {Object.entries(summary.lead_stages).map(([s, c]) => `${s}:${c}`).join(" · ") || "—"}
          </p>
        </div>
        <div className="card">
          <h3 style={{ color: "var(--accent)", fontSize: "0.85rem", textTransform: "uppercase", letterSpacing: "0.05em", marginBottom: "0.5rem" }}>Deals</h3>
          <p style={{ fontSize: "1.75rem", fontWeight: 700, margin: "0.25rem 0" }}>{summary.deal_total}</p>
          <p style={{ color: "var(--text-muted)", fontSize: "0.875rem" }}>
            {dealPipelineText}
          </p>
        </div>
      </div>

      <div style={{ marginTop: "1rem", padding: "0.75rem", background: "var(--surface)", border: "1px solid var(--border)", borderRadius: "var(--radius)", fontSize: "0.8rem", color: "var(--text-muted)" }}>
        <p style={{ margin: "0 0 0.5rem", fontWeight: 600 }}>Connection Status</p>
        <p style={{ margin: 0 }}>Backend: <span style={{ color: "var(--success)" }}>● Connected</span></p>
        <p style={{ margin: "0.25rem 0 0" }}>Last refreshed: {lastRefreshed.current?.toLocaleString() ?? "—"}</p>
        <p style={{ margin: "0.25rem 0 0", fontSize: "0.75rem" }}>Polling: {polling ? "~60s" : "off"}</p>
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