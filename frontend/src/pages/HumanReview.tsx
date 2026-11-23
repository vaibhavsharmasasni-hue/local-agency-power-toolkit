import { useCallback, useEffect, useRef, useState } from "react";
import { EmptyState } from "../components/EmptyState";
import { ErrorMessage } from "../components/ErrorMessage";
import { Loading } from "../components/Loading";
import { Button } from "../components/FormElements";
import {
  listResearchCandidates,
  type ResearchCandidateRead,
} from "../api";

export default function HumanReview({
  onSelect,
}: {
  onSelect?: (candidateId: string) => void;
}) {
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
      if (ac.signal.aborted) return;
      const reviewReady = res.filter(
        (c) => c.research_status === "review_ready" || c.research_status === "qualified"
      );
      setItems(reviewReady);
    } catch (err) {
      if (ac.signal.aborted) return;
      if (err instanceof Error && err.name === "ApiError") {
        setError(err as unknown as Error);
      } else {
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
      <h2>Human Review</h2>
      <p style={{ color: "var(--text-muted)", marginBottom: "1rem" }}>
        Candidates that have reached a review-ready stage. Read-only inspection
        is available. Approval and CRM import require an authenticated authorized
        reviewer and are disabled in this environment.
      </p>

      <div
        style={{
          marginBottom: "1rem",
          padding: "0.75rem",
          background: "var(--surface)",
          border: "1px solid var(--border)",
          borderRadius: "var(--radius)",
        }}
      >
        <p style={{ margin: 0, fontSize: "0.85rem", color: "var(--text-muted)" }}>
          Approval and CRM import require an authenticated authorized reviewer.
          The backend returns HTTP 403 for unauthorized approval/import, so no
          review decision or import can be performed here.
        </p>
      </div>

      {loading && <Loading message="Loading reviews…" />}

      {!loading && error && (
        <ErrorMessage error={error} onRetry={fetchData} />
      )}

      {!loading && !error && items.length === 0 && (
        <EmptyState
          title="No pending reviews."
          description="No candidates are currently in a review-ready stage."
          actionLabel="View Candidates"
          onAction={() => onSelect?.("__list__")}
        />
      )}

      {!loading && !error && items.length > 0 && (
        <table style={{ width: "100%", borderCollapse: "collapse" }}>
          <thead>
            <tr style={{ textAlign: "left", color: "var(--text-muted)", fontSize: "0.85rem", borderBottom: "1px solid var(--border)" }}>
              <th style={{ padding: "0.75rem" }}>Company</th>
              <th style={{ padding: "0.75rem" }}>Industry</th>
              <th style={{ padding: "0.75rem" }}>Stage</th>
              <th style={{ padding: "0.75rem" }}>Score</th>
              <th style={{ padding: "0.75rem" }}>Actions</th>
            </tr>
          </thead>
          <tbody>
            {items.map((c) => {
              const explanation = c.qualification_explanation ?? "No explanation recorded.";
              return (
                <tr key={c.id} style={{ borderBottom: "1px solid var(--border)" }}>
                  <td style={{ padding: "0.75rem", color: "var(--text)", fontWeight: 500 }}>{c.company_name}</td>
                  <td style={{ padding: "0.75rem", color: "var(--text-muted)" }}>{c.industry ?? "—"}</td>
                  <td style={{ padding: "0.75rem", color: "var(--text-muted)" }}>{c.research_status}</td>
                  <td style={{ padding: "0.75rem", color: "var(--text-muted)" }} title={explanation}>
                    {c.qualification_score}
                  </td>
                  <td style={{ padding: "0.75rem" }}>
                    <div style={{ display: "flex", gap: "0.5rem" }}>
                      <Button
                        onClick={() => onSelect?.(c.id)}
                        variant="secondary"
                        style={{ fontSize: "0.8rem", padding: "0.4rem 0.8rem" }}
                      >
                        View details
                      </Button>
                      <Button disabled variant="primary" style={{ fontSize: "0.8rem", padding: "0.4rem 0.8rem" }}>
                        Approve
                      </Button>
                      <Button disabled variant="danger" style={{ fontSize: "0.8rem", padding: "0.4rem 0.8rem" }}>
                        Reject
                      </Button>
                    </div>
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      )}
    </section>
  );
}