import { useCallback, useEffect, useRef, useState } from "react";
import { EmptyState } from "../components/EmptyState";
import { ErrorMessage } from "../components/ErrorMessage";
import { Loading } from "../components/Loading";
import {
  listResearchEvidence,
  type ResearchEvidenceRead,
} from "../api";

export default function ResearchActivities() {
  const [items, setItems] = useState<ResearchEvidenceRead[]>([]);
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
      const res = await listResearchEvidence("sample-lead-id", { limit: 20, offset: 0 });
      setItems(res.items);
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
      <h2>Recent Research Activities</h2>
      <p style={{ color: "var(--text-muted)", marginBottom: "1rem" }}>
        Recent research activity across all candidates.
      </p>

      {loading && <Loading message="Loading activities…" />}

      {!loading && error && (
        <ErrorMessage error={error} />
      )}

      {!loading && !error && items.length === 0 && (
        <EmptyState
          title="No research activities yet."
          description="Run research jobs to generate activity records."
        />
      )}

      {!loading && !error && items.length > 0 && (
        <table style={{ width: "100%", borderCollapse: "collapse" }}>
          <thead>
            <tr style={{ textAlign: "left", color: "var(--text-muted)", fontSize: "0.85rem", borderBottom: "1px solid var(--border)" }}>
              <th style={{ padding: "0.75rem" }}>Entity Type</th>
              <th style={{ padding: "0.75rem" }}>Timestamp</th>
              <th style={{ padding: "0.75rem" }}>Actor</th>
              <th style={{ padding: "0.75rem" }}>Summary</th>
              <th style={{ padding: "0.75rem" }}>Status</th>
            </tr>
          </thead>
          <tbody>
            {items.map((e) => (
              <tr key={e.id} style={{ borderBottom: "1px solid var(--border)", padding: "0.5rem 0" }}>
                <td style={{ fontWeight: 600, margin: 0 }}>{e.fact_supported}</td>
                <td style={{ color: "var(--text-muted)", margin: 0 }}>{e.source_url}</td>
                <td style={{ color: "var(--text-muted)", margin: 0 }}>{e.confidence} confidence · {e.verification_outcome}</td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </section>
  );
}