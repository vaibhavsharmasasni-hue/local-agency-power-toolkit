import { useCallback, useEffect, useRef, useState } from "react";
import { EmptyState } from "../components/EmptyState";
import { ErrorMessage } from "../components/ErrorMessage";
import { Loading } from "../components/Loading";
import { Button } from "../components/FormElements";
import {
  listDiscoverySources,
  runDiscovery,
  type DiscoverySource,
  type DiscoveryResult,
} from "../api";

const DUP_COLOR: Record<string, string> = {
  CONFIRMED_DUPLICATE: "var(--danger)",
  POSSIBLE_DUPLICATE: "var(--warning, var(--text))",
  DISTINCT: "var(--success)",
  INSUFFICIENT_EVIDENCE: "var(--text-muted)",
};

export default function Discovery() {
  const [sources, setSources] = useState<DiscoverySource[]>([]);
  const [selected, setSelected] = useState<string[]>([]);
  const [result, setResult] = useState<DiscoveryResult | null>(null);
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
      const res = await listDiscoverySources();
      if (ac.signal.aborted) return;
      setSources(res.sources);
      // Default-select all available offline sources.
      setSelected(res.sources.map((s) => s.source_id));
    } catch (err) {
      if (ac.signal.aborted) return;
      setError(err instanceof Error ? err : new Error(String(err)));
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

  const toggleSource = (sid: string) => {
    setSelected((prev) =>
      prev.includes(sid) ? prev.filter((s) => s !== sid) : [...prev, sid]
    );
  };

  const handleRun = async () => {
    if (selected.length === 0) return;
    setRunning(true);
    setError(null);
    setResult(null);
    try {
      const res = await runDiscovery(selected);
      setResult(res);
    } catch (err) {
      setError(err instanceof Error ? err : new Error(String(err)));
    } finally {
      setRunning(false);
    }
  };

  return (
    <section className="module" style={{ marginBottom: "2rem" }}>
      <div style={{ display: "flex", alignItems: "baseline", gap: "1rem", marginBottom: "1rem", flexWrap: "wrap" }}>
        <h2>Multi-Source Discovery</h2>
        <span className="dev-badge" style={{ color: "var(--warning, var(--text))", border: "1px solid var(--warning, var(--border))", padding: "0.2rem 0.5rem", borderRadius: "var(--radius)", fontSize: "0.8rem" }}>
          SYNTHETIC DEMO — NOT REAL MARKET DATA
        </span>
      </div>
      <p style={{ color: "var(--text-muted)", marginBottom: "1rem" }}>
        Governed discovery across registered sources. No source is approved for
        live access; only offline synthetic fixtures run. Companies are
        normalized and cautiously deduplicated — synthetic data is never real
        market data.
      </p>

      {loading && <Loading message="Loading sources…" />}
      {error && <ErrorMessage error={error} onRetry={load} />}

      {!loading && !error && (
        <>
          <div className="card" style={{ marginBottom: "1.5rem" }}>
            <h3 style={{ marginBottom: "0.75rem" }}>Registered Sources</h3>
            {sources.map((s) => (
              <div key={s.source_id} style={{ display: "flex", alignItems: "center", gap: "0.5rem", padding: "0.4rem 0", borderBottom: "1px solid var(--border)" }}>
                <input
                  type="checkbox"
                  checked={selected.includes(s.source_id)}
                  onChange={() => toggleSource(s.source_id)}
                  id={`src-${s.source_id}`}
                />
                <label htmlFor={`src-${s.source_id}`} style={{ flex: 1 }}>
                  <strong>{s.publisher}</strong>{" "}
                  <span style={{ color: "var(--text-muted)", fontSize: "0.8rem" }}>
                    ({s.source_id} · {s.retrieval_method} · {s.approval_status} · live: {s.live_access_allowed ? "yes" : "no"})
                  </span>
                </label>
              </div>
            ))}
            <Button onClick={handleRun} disabled={running || selected.length === 0} variant="primary" style={{ marginTop: "1rem" }}>
              {running ? "Running discovery…" : "Run discovery"}
            </Button>
          </div>

          {result && (
            <div className="card">
              <h3 style={{ marginBottom: "0.5rem" }}>
                Results: {result.total} records · {result.distinct} distinct ·{" "}
                {result.confirmed_duplicates} confirmed dup · {result.possible_duplicates} possible dup
              </h3>
              {result.records.length === 0 ? (
                <EmptyState title="No records." description="No sources produced records." />
              ) : (
                <table style={{ width: "100%", borderCollapse: "collapse" }}>
                  <thead>
                    <tr style={{ textAlign: "left", color: "var(--text-muted)", fontSize: "0.85rem", borderBottom: "1px solid var(--border)" }}>
                      <th style={{ padding: "0.5rem" }}>Company</th>
                      <th style={{ padding: "0.5rem" }}>Industry</th>
                      <th style={{ padding: "0.5rem" }}>Location</th>
                      <th style={{ padding: "0.5rem" }}>Reg ID</th>
                      <th style={{ padding: "0.5rem" }}>Source</th>
                      <th style={{ padding: "0.5rem" }}>Dedup</th>
                    </tr>
                  </thead>
                  <tbody>
                    {result.records.map((r, i) => {
                      const loc = [r.city, r.region].filter(Boolean).join(", ") || "—";
                      return (
                        <tr key={`${r.source_id}-${r.source_record_id}-${i}`} style={{ borderBottom: "1px solid var(--border)" }}>
                          <td style={{ padding: "0.5rem", fontWeight: 500 }}>{r.company_name ?? "—"}</td>
                          <td style={{ padding: "0.5rem", color: "var(--text-muted)" }}>{r.industry ?? "UNKNOWN"}</td>
                          <td style={{ padding: "0.5rem", color: "var(--text-muted)" }}>{loc}</td>
                          <td style={{ padding: "0.5rem", color: "var(--text-muted)", fontSize: "0.8rem" }}>{r.registration_id ?? "—"}</td>
                          <td style={{ padding: "0.5rem", color: "var(--text-muted)", fontSize: "0.8rem" }}>{r.source_id}</td>
                          <td style={{ padding: "0.5rem", color: DUP_COLOR[r.duplicate_status] ?? "var(--text-muted)", fontSize: "0.8rem", fontWeight: 600 }}>
                            {r.duplicate_status}
                          </td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              )}
            </div>
          )}
        </>
      )}
    </section>
  );
}