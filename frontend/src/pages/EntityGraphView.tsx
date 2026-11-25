import { useCallback, useEffect, useRef, useState } from "react";
import { ErrorMessage } from "../components/ErrorMessage";
import { Loading } from "../components/Loading";
import { Button } from "../components/FormElements";
import {
  listResearchJobs,
  getJobEntityGraph,
  type ResearchJobRead,
  type EntityGraph,
} from "../api";

export default function EntityGraphView() {
  const [jobs, setJobs] = useState<ResearchJobRead[]>([]);
  const [selectedJobId, setSelectedJobId] = useState<string>("");
  const [graph, setGraph] = useState<EntityGraph | null>(null);
  const [loading, setLoading] = useState(true);
  const [running, setRunning] = useState(false);
  const [error, setError] = useState<Error | null>(null);
  const abortRef = useRef<AbortController | null>(null);

  const load = useCallback(async () => {
    if (abortRef.current) abortRef.current.abort();
    const ac = new AbortController();
    abortRef.current = ac;
    setLoading(true);
    setError(null);
    try {
      const j = await listResearchJobs({ limit: 50, offset: 0 });
      if (!ac.signal.aborted) setJobs(j);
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

  const handleBuild = async () => {
    if (!selectedJobId) return;
    setRunning(true);
    setError(null);
    setGraph(null);
    try {
      const g = await getJobEntityGraph(selectedJobId);
      setGraph(g);
    } catch (err) {
      setError(err instanceof Error ? err : new Error(String(err)));
    } finally {
      setRunning(false);
    }
  };

  return (
    <section className="module" style={{ marginBottom: "2rem" }}>
      <div style={{ display: "flex", alignItems: "baseline", gap: "1rem", marginBottom: "1rem", flexWrap: "wrap" }}>
        <h2>Entity Graph &amp; Deduplication</h2>
        <span className="dev-badge" style={{ color: "var(--warning, var(--text))", border: "1px solid var(--warning, var(--border))", padding: "0.2rem 0.5rem", borderRadius: "var(--radius)", fontSize: "0.8rem" }}>
          SYNTHETIC DEMO — NOT REAL COMPANY DATA
        </span>
      </div>
      <p style={{ color: "var(--text-muted)", marginBottom: "1rem" }}>
        Evidence-grounded entity resolution and deduplication. Relationships are derived from stored
        candidates + evidence only. No fabricated ownership or subsidiary relationships.
      </p>

      {loading && <Loading message="Loading jobs…" />}
      {error && <ErrorMessage error={error} onRetry={load} />}

      {!loading && !error && (
        <>
          <div style={{ marginBottom: "1rem" }}>
            <label htmlFor="eg-job" style={{ display: "block", marginBottom: "0.35rem", fontSize: "0.875rem", color: "var(--text-muted)", fontWeight: 500 }}>
              Select research job
            </label>
            <select
              id="eg-job"
              value={selectedJobId}
              onChange={(e) => setSelectedJobId(e.target.value)}
              style={{ minWidth: "280px", padding: "0.5rem 0.75rem", background: "var(--bg)", border: "1px solid var(--border)", borderRadius: "var(--radius)", color: "var(--text)", fontSize: "0.95rem", marginBottom: "0.75rem" }}
            >
              <option value="">— Select a job —</option>
              {jobs.map((j) => (
                <option key={j.id} value={j.id}>{j.target_industry ?? "job"} · {j.id.slice(0, 8)}</option>
              ))}
            </select>
            <Button onClick={handleBuild} disabled={running || !selectedJobId} variant="primary">
              {running ? "Building…" : "Build entity graph"}
            </Button>
          </div>

          {graph && (
            <div className="card">
              <h3 style={{ marginBottom: "0.5rem" }}>
                {graph.node_count} entities · {graph.observation_count} observations · {graph.relationship_count} relationships
              </h3>
              {graph.is_truncated && (
                <p style={{ color: "var(--warning, var(--text))", fontWeight: 600, marginBottom: "0.5rem" }}>
                  Showing {graph.processed_candidates} of {graph.total_candidates} candidates.
                  {graph.omitted_candidates} candidates are outside this graph.
                </p>
              )}
              {!graph.is_truncated && graph.total_candidates > 0 && (
                <p style={{ color: "var(--text-muted)", fontSize: "0.85rem", marginBottom: "0.5rem" }}>
                  All {graph.total_candidates} candidates included in this graph.
                </p>
              )}
              {graph.relationships.length === 0 ? (
                <p style={{ color: "var(--text-muted)" }}>No relationships detected among the resolved candidates.</p>
              ) : (
                <table style={{ width: "100%", borderCollapse: "collapse" }}>
                  <thead>
                    <tr style={{ textAlign: "left", color: "var(--text-muted)", fontSize: "0.85rem", borderBottom: "1px solid var(--border)" }}>
                      <th style={{ padding: "0.5rem" }}>Entity A</th>
                      <th style={{ padding: "0.5rem" }}>Entity B</th>
                      <th style={{ padding: "0.5rem" }}>Relationship</th>
                      <th style={{ padding: "0.5rem" }}>Classification</th>
                      <th style={{ padding: "0.5rem" }}>Rule</th>
                    </tr>
                  </thead>
                  <tbody>
                    {graph.relationships.map((r, i) => (
                      <tr key={i} style={{ borderBottom: "1px solid var(--border)" }}>
                        <td style={{ padding: "0.5rem" }}>{r.entity_a.slice(0, 8)}</td>
                        <td style={{ padding: "0.5rem" }}>{r.entity_b.slice(0, 8)}</td>
                        <td style={{ padding: "0.5rem", color: "var(--accent)" }}>{r.relationship}</td>
                        <td style={{ padding: "0.5rem", color: "var(--text-muted)" }}>{r.classification}</td>
                        <td style={{ padding: "0.5rem", color: "var(--text-muted)", fontSize: "0.8rem" }}>{r.rule}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              )}
              <p style={{ color: "var(--text-muted)", fontSize: "0.75rem", marginTop: "0.5rem", fontStyle: "italic" }}>
                {graph.note}
              </p>
            </div>
          )}
        </>
      )}
    </section>
  );
}