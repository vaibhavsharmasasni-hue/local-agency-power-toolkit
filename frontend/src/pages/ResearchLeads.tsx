import { useCallback, useEffect, useRef, useState } from "react";
import { EmptyState } from "../components/EmptyState";
import { ErrorMessage } from "../components/ErrorMessage";
import { Loading } from "../components/Loading";
import {
  listResearchCandidates,
  type ResearchCandidateRead,
} from "../api";

export default function ResearchLeads() {
  const [items, setItems] = useState<ResearchCandidateRead[]>([]);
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
      const res = await listResearchCandidates({ limit: 50, offset: 0 });
      const qualified = res.items.filter(
        (c) =>
          c.research_status === "qualified" ||
          c.research_status === "approved" ||
          c.research_status === "review_ready"
      );
      setItems(qualified);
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
      <h2>Qualified Leads</h2>
      <p style={{ color: "var(--text-muted)", marginBottom: "1rem" }}>
        Leads that have been qualified and are ready for CRM import.
      </p>

      {loading && <Loading message="Loading leads…" />}

      {!loading && error && (
        <ErrorMessage error={error} onRetry={fetchData} />
      )}

      {!loading && !error && items.length === 0 && (
        <EmptyState
          title="No qualified leads yet."
          description="Run research jobs and qualify candidates to populate the pipeline."
        />
      )}

      {!loading && !error && items.length > 0 && (
        <table style={{ width: "100%", borderCollapse: "collapse" }}>
          <thead>
            <tr style={{ textAlign: "left", color: "var(--text-muted)", fontSize: "0.85rem", borderBottom: "1px solid var(--border)" }}>
              <th style={{ padding: "0.75rem" }}>Company</th>
              <th style={{ padding: "0.75rem" }}>Industry</th>
              <th style={{ padding: "0.75rem" }}>Location</th>
              <th style={{ padding: "0.75rem" }}>Score</th>
              <th style={{ padding: "0.75rem" }}>Stage</th>
              <th style={{ padding: "0.75rem" }}>Status</th>
            </tr>
          </thead>
          <tbody>
            {items.map((c) => {
              const companyName = c.company_name;
              const industry = c.industry ?? "—";
              const location = [c.city, c.region].filter(Boolean).join(", ") || "—";
              const score = c.qualification_score;
              const stage = c.research_status;
              const isDup = c.is_duplicate;
              return (
                <tr key={c.id} style={{ borderBottom: "1px solid var(--border)" }}>
                  <td style={{ padding: "0.75rem", color: "var(--text)", fontWeight: 500 }}>{companyName}</td>
                  <td style={{ padding: "0.75rem", color: "var(--text-muted)" }}>{industry}</td>
                  <td style={{ padding: "0.75rem", color: "var(--text-muted)" }}>{location}</td>
                  <td style={{ padding: "0.75rem", color: "var(--text-muted)" }}>{score}</td>
                  <td style={{ padding: "0.75rem", color: "var(--text-muted)" }}>{stage}</td>
                  <td style={{ padding: "0.75rem", color: "var(--text-muted)" }}>{isDup ? "Yes" : "No"}</td>
                </tr>
              );
            })}
          </tbody>
        </table>
      )}
    </section>
  );
}