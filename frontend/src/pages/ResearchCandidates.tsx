import { useCallback, useEffect, useRef, useState } from "react";
import { EmptyState } from "../components/EmptyState";
import { ErrorMessage } from "../components/ErrorMessage";
import { Loading } from "../components/Loading";
import {
  listResearchCandidates,
  type ResearchCandidateRead,
} from "../api";

export default function ResearchCandidates({
  onSelect,
  selectedId,
}: {
  onSelect?: (candidateId: string) => void;
  selectedId?: string | null;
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
      setItems(res);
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
      <h2>Research Candidates</h2>
      <p style={{ color: "var(--text-muted)", marginBottom: "1rem" }}>
        Candidates stored from research jobs. Select a row to view details,
        evidence and qualification.
      </p>

      {loading && <Loading message="Loading candidates…" />}

      {!loading && error && (
        <ErrorMessage error={error} onRetry={fetchData} />
      )}

      {!loading && !error && items.length === 0 && (
        <EmptyState
          title="No research candidates yet."
          description="Candidates appear here after research jobs produce stored records. No live research runs automatically."
        />
      )}

      {!loading && !error && items.length > 0 && (
        <table style={{ width: "100%", borderCollapse: "collapse" }}>
          <thead>
            <tr style={{ textAlign: "left", color: "var(--text-muted)", fontSize: "0.85rem", borderBottom: "1px solid var(--border)" }}>
              <th style={{ padding: "0.75rem" }}>Company</th>
              <th style={{ padding: "0.75rem" }}>Stage</th>
              <th style={{ padding: "0.75rem" }}>Score</th>
              <th style={{ padding: "0.75rem" }}>Duplicate</th>
              <th style={{ padding: "0.75rem" }}>Imported</th>
            </tr>
          </thead>
          <tbody>
            {items.map((c) => {
              const companyName = c.company_name;
              const stage = c.research_status;
              const score = c.qualification_score;
              const isDup = c.is_duplicate;
              const isSelected = selectedId === c.id;
              return (
                <tr
                  key={c.id}
                  onClick={() => onSelect?.(c.id)}
                  onKeyDown={(e) => {
                    if (e.key === "Enter" || e.key === " ") {
                      e.preventDefault();
                      onSelect?.(c.id);
                    }
                  }}
                  tabIndex={onSelect ? 0 : undefined}
                  role={onSelect ? "button" : undefined}
                  aria-label={onSelect ? `View details for ${companyName}` : undefined}
                  style={{
                    borderBottom: "1px solid var(--border)",
                    cursor: onSelect ? "pointer" : "default",
                    background: isSelected ? "var(--surface)" : "transparent",
                  }}
                >
                  <td style={{ padding: "0.75rem", color: "var(--text)", fontWeight: 500 }}>{companyName}</td>
                  <td style={{ padding: "0.75rem", color: "var(--text-muted)" }}>{stage}</td>
                  <td style={{ padding: "0.75rem", color: "var(--text-muted)" }}>{score}</td>
                  <td style={{ padding: "0.75rem", color: "var(--text-muted)" }}>{isDup ? "Yes" : "No"}</td>
                  <td style={{ padding: "0.75rem", color: "var(--text-muted)" }}>{c.is_imported_to_crm ? "Yes" : "No"}</td>
                </tr>
              );
            })}
          </tbody>
        </table>
      )}
    </section>
  );
}