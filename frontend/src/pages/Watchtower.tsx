import { useCallback, useEffect, useRef, useState } from "react";
import { EmptyState } from "../components/EmptyState";
import { ErrorMessage } from "../components/ErrorMessage";
import { Loading } from "../components/Loading";
import { listResearchCandidates, getCandidateSignals, type ResearchCandidateRead } from "../api";

export default function Watchtower({
  onSelect,
}: {
  onSelect?: (candidateId: string) => void;
}) {
  const [items, setItems] = useState<ResearchCandidateRead[]>([]);
  const [signalCounts, setSignalCounts] = useState<Record<string, number>>({});
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<Error | null>(null);
  const abortRef = useRef<AbortController | null>(null);

  const load = useCallback(async () => {
    if (abortRef.current) abortRef.current.abort();
    const ac = new AbortController();
    abortRef.current = ac;
    setLoading(true);
    setError(null);
    try {
      const res = await listResearchCandidates({ limit: 50, offset: 0 });
      if (ac.signal.aborted) return;
      setItems(res);
      // Fetch signal counts per candidate (best-effort).
      const counts: Record<string, number> = {};
      for (const c of res) {
        try {
          const sig = await getCandidateSignals(c.id);
          counts[c.id] = sig.event_count;
        } catch {
          counts[c.id] = 0;
        }
      }
      if (!ac.signal.aborted) setSignalCounts(counts);
    } catch (err) {
      if (!ac.signal.aborted) setError(err instanceof Error ? err : new Error(String(err)));
    } finally {
      if (!ac.signal.aborted) setLoading(false);
    }
  }, []);

  useEffect(() => {
    load();
    return () => {
      if (abortRef.current) abortRef.current.abort();
    };
  }, [load]);

  return (
    <section className="module" style={{ marginBottom: "2rem" }}>
      <div style={{ display: "flex", alignItems: "baseline", gap: "1rem", marginBottom: "1rem", flexWrap: "wrap" }}>
        <h2>Buying-Signal Watchtower</h2>
        <span className="dev-badge" style={{ color: "var(--warning, var(--text))", border: "1px solid var(--warning, var(--border))", padding: "0.2rem 0.5rem", borderRadius: "var(--radius)", fontSize: "0.8rem" }}>
          SYNTHETIC DEMO — NOT REAL COMPANY DATA
        </span>
      </div>
      <p style={{ color: "var(--text-muted)", marginBottom: "1rem" }}>
        Evidence-backed events detected from stored research. An observed event is NOT proof of purchase intent.
        Select a candidate to inspect its signals and business-need hypotheses.
      </p>

      {loading && <Loading message="Loading signals…" />}
      {error && <ErrorMessage error={error} onRetry={load} />}

      {!loading && !error && items.length === 0 && (
        <EmptyState title="No candidates yet." description="Run research to generate candidates before signals can be assessed." />
      )}

      {!loading && !error && items.length > 0 && (
        <table style={{ width: "100%", borderCollapse: "collapse" }}>
          <thead>
            <tr style={{ textAlign: "left", color: "var(--text-muted)", fontSize: "0.85rem", borderBottom: "1px solid var(--border)" }}>
              <th style={{ padding: "0.75rem" }}>Company</th>
              <th style={{ padding: "0.75rem" }}>Industry</th>
              <th style={{ padding: "0.75rem" }}>Signals</th>
              <th style={{ padding: "0.75rem" }}>Actions</th>
            </tr>
          </thead>
          <tbody>
            {items.map((c) => (
              <tr key={c.id} style={{ borderBottom: "1px solid var(--border)" }}>
                <td style={{ padding: "0.75rem", fontWeight: 600, color: "var(--text)" }}>{c.company_name}</td>
                <td style={{ padding: "0.75rem", color: "var(--text-muted)" }}>{c.industry ?? "—"}</td>
                <td style={{ padding: "0.75rem", color: "var(--text-muted)" }}>{signalCounts[c.id] ?? 0}</td>
                <td style={{ padding: "0.75rem" }}>
                  {onSelect && (
                    <button
                      type="button"
                      onClick={() => onSelect(c.id)}
                      className="btn"
                      style={{ color: "var(--accent)", border: "1px solid var(--border)", fontSize: "0.8rem", padding: "0.3rem 0.6rem" }}
                    >
                      View details
                    </button>
                  )}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </section>
  );
}