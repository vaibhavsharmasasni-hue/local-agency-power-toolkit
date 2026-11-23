import { useCallback, useEffect, useRef, useState } from "react";
import { EmptyState } from "../components/EmptyState";
import { ErrorMessage } from "../components/ErrorMessage";
import { Loading } from "../components/Loading";
import { Button } from "../components/FormElements";
import { getDashboardSummary, type DashboardSummary } from "../api";

export default function ResearchOverview() {
  const [summary, setSummary] = useState<DashboardSummary | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<Error | null>(null);
  const abortRef = useRef<AbortController | null>(null);

  const fetchData = useCallback(async () => {
    if (abortRef.current) abortRef.current.abort();
    const ac = new AbortController();
    abortRef.current = ac;
    setLoading(true);
    setError(null);
    try {
      const res = await getDashboardSummary();
      setSummary(res.summary);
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

  return (
    <section className="module" style={{ marginBottom: "2rem" }}>
      <h2>Research Overview</h2>

      {loading && <Loading message="Loading CRM metrics…" />}

      {!loading && error && (
        <ErrorMessage error={error} onRetry={fetchData} />
      )}

      {!loading && !error && summary && (
        <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(200px, 1fr))", gap: "1rem", marginBottom: "1.5rem" }}>
          <div className="card">
            <h3 style={{ color: "var(--accent)", fontSize: "0.85rem", textTransform: "uppercase", letterSpacing: "0.05em", marginBottom: "0.5rem" }}>Prospects</h3>
            <p style={{ fontSize: "1.75rem", fontWeight: 700, margin: "0.25rem 0" }}>{summary.prospect_total}</p>
            <p style={{ color: "var(--text-muted)", fontSize: "0.875rem" }}>{summary.prospect_verified} verified · {summary.prospect_unverified} unverified</p>
          </div>
          <div className="card">
            <h3 style={{ color: "var(--accent)", fontSize: "0.85rem", textTransform: "uppercase", letterSpacing: "0.05em", marginBottom: "0.5rem" }}>Contacts</h3>
            <p style={{ fontSize: "1.75rem", fontWeight: 700, margin: "0.25rem 0" }}>{summary.contact_total}</p>
            <p style={{ color: "var(--text-muted)", fontSize: "0.875rem" }}>{summary.contact_outreach_unknown} unknown · {summary.contact_outreach_eligible} eligible</p>
          </div>
          <div className="card">
            <h3 style={{ color: "var(--accent)", fontSize: "0.85rem", textTransform: "uppercase", letterSpacing: "0.05em", marginBottom: "0.5rem" }}>Leads</h3>
            <p style={{ fontSize: "1.75rem", fontWeight: 700, margin: "0.25rem 0" }}>{summary.lead_total}</p>
            <p style={{ color: "var(--text-muted)", fontSize: "0.875rem" }}>{summary.lead_stages && Object.entries(summary.lead_stages).length > 0 ? Object.entries(summary.lead_stages).map(([s, c]) => `${s}:${c}`).join(" · ") : "—"}</p>
          </div>
          <div className="card">
            <h3 style={{ color: "var(--accent)", fontSize: "0.85rem", textTransform: "uppercase", letterSpacing: "0.05em", marginBottom: "0.5rem" }}>Deals</h3>
            <p style={{ fontSize: "1.75rem", fontWeight: 700, margin: "0.25rem 0" }}>{summary.deal_total}</p>
            <p style={{ color: "var(--text-muted)", fontSize: "0.875rem" }}>{summary.deal_pipeline_by_currency && Object.entries(summary.deal_pipeline_by_currency).length > 0 ? Object.entries(summary.deal_pipeline_by_currency).map(([c, a]) => `${a.toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 })} ${c}`).join(" · ") : "—"}</p>
          </div>
        </div>
      )}
    </section>
  );
}
