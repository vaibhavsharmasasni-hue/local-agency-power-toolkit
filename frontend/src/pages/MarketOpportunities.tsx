import { useCallback, useEffect, useRef, useState } from "react";
import { EmptyState } from "../components/EmptyState";
import { ErrorMessage } from "../components/ErrorMessage";
import { Loading } from "../components/Loading";
import { FormInput, Button } from "../components/FormElements";
import {
  getMarketOpportunities,
  type MarketSegment,
  type MarketComparison,
} from "../api";

export default function MarketOpportunities() {
  const [segments, setSegments] = useState<MarketSegment[]>([]);
  const [comparison, setComparison] = useState<MarketComparison | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<Error | null>(null);
  const [industry, setIndustry] = useState("");
  const [geography, setGeography] = useState("");
  const abortRef = useRef<AbortController | null>(null);

  const load = useCallback(async () => {
    if (abortRef.current) abortRef.current.abort();
    const ac = new AbortController();
    abortRef.current = ac;
    setLoading(true);
    setError(null);
    try {
      const res = await getMarketOpportunities({
        industry: industry.trim() || undefined,
        geography: geography.trim() || undefined,
      });
      if (ac.signal.aborted) return;
      setSegments(res.segments);
      setComparison(res.comparison);
    } catch (err) {
      if (ac.signal.aborted) return;
      setError(err instanceof Error ? err : new Error(String(err)));
    } finally {
      if (!ac.signal.aborted) setLoading(false);
    }
  }, [industry, geography]);

  useEffect(() => {
    load();
    return () => {
      if (abortRef.current) abortRef.current.abort();
    };
  }, [load]);

  return (
    <section className="module" style={{ marginBottom: "2rem" }}>
      <div style={{ display: "flex", alignItems: "baseline", gap: "1rem", marginBottom: "1rem", flexWrap: "wrap" }}>
        <h2>Market Opportunities</h2>
        <span className="dev-badge" style={{ color: "var(--warning, var(--text))", border: "1px solid var(--warning, var(--border))", padding: "0.2rem 0.5rem", borderRadius: "var(--radius)", fontSize: "0.8rem" }}>
          SYNTHETIC DEMO — NOT REAL MARKET DATA
        </span>
      </div>
      <p style={{ color: "var(--text-muted)", marginBottom: "1rem" }}>
        Evidence-grounded segments computed from stored research candidates
        only. These are observed samples, NOT verified market-size estimates.
        No buying intent is inferred.
      </p>

      <div style={{ display: "flex", gap: "0.75rem", marginBottom: "1rem", flexWrap: "wrap" }}>
        <FormInput id="mo-industry" label="Filter by industry" value={industry} onChange={(e) => setIndustry(e.target.value)} placeholder="e.g. software" />
        <FormInput id="mo-geo" label="Filter by geography" value={geography} onChange={(e) => setGeography(e.target.value)} placeholder="e.g. Delhi" />
        <Button onClick={load} variant="secondary">Apply filters</Button>
      </div>

      {loading && <Loading message="Computing segments…" />}
      {!loading && error && <ErrorMessage error={error} onRetry={load} />}

      {!loading && !error && segments.length === 0 && (
        <EmptyState
          title="No research data yet."
          description="Run research jobs to generate candidates before market segments can be computed."
        />
      )}

      {!loading && !error && segments.length > 0 && (
        <>
          {comparison && (
            <div className="card" style={{ marginBottom: "1.5rem" }}>
              <h3 style={{ marginBottom: "0.5rem" }}>Comparison &amp; Hypotheses</h3>
              {comparison.hypotheses.map((h, i) => (
                <p key={i} style={{ color: "var(--text-muted)", fontSize: "0.85rem", margin: "0.2rem 0" }}>• {h}</p>
              ))}
              <p style={{ color: "var(--text-muted)", fontSize: "0.75rem", marginTop: "0.5rem", fontStyle: "italic" }}>
                {comparison.disclaimer}
              </p>
            </div>
          )}

          <table style={{ width: "100%", borderCollapse: "collapse" }}>
            <thead>
              <tr style={{ textAlign: "left", color: "var(--text-muted)", fontSize: "0.85rem", borderBottom: "1px solid var(--border)" }}>
                <th style={{ padding: "0.75rem" }}>Segment</th>
                <th style={{ padding: "0.75rem" }}>Unique</th>
                <th style={{ padding: "0.75rem" }}>ICP Match</th>
                <th style={{ padding: "0.75rem" }}>Exclusions</th>
                <th style={{ padding: "0.75rem" }}>Coverage</th>
                <th style={{ padding: "0.75rem" }}>Status</th>
              </tr>
            </thead>
            <tbody>
              {segments.map((s) => {
                const segLabel = `${s.industry} / ${s.geography}`;
                return (
                  <tr key={segLabel} style={{ borderBottom: "1px solid var(--border)" }}>
                    <td style={{ padding: "0.75rem", fontWeight: 600, color: "var(--text)" }}>{segLabel}</td>
                    <td style={{ padding: "0.75rem", color: "var(--text-muted)" }}>{s.unique_companies}</td>
                    <td style={{ padding: "0.75rem", color: "var(--text-muted)" }}>
                      M:{s.fit.MATCH ?? 0} · X:{s.fit.MISMATCH ?? 0} · U:{s.fit.UNKNOWN ?? 0}
                    </td>
                    <td style={{ padding: "0.75rem", color: "var(--text-muted)" }}>
                      Blocked:{s.exclusion.BLOCKED ?? 0} · Unverified:{s.exclusion.UNVERIFIED ?? 0}
                    </td>
                    <td style={{ padding: "0.75rem", color: "var(--text-muted)" }}>
                      {Math.round(s.evidence_coverage * 100)}%
                    </td>
                    <td style={{ padding: "0.75rem", color: s.status === "INSUFFICIENT_EVIDENCE" ? "var(--warning, var(--text))" : "var(--text-muted)", fontSize: "0.85rem" }}>
                      {s.status}
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </>
      )}
    </section>
  );
}