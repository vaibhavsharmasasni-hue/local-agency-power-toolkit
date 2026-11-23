import { useCallback, useEffect, useRef, useState } from "react";
import { EmptyState } from "../components/EmptyState";
import { ErrorMessage } from "../components/ErrorMessage";
import { Loading } from "../components/Loading";
import {
  listResearchCandidates,
  listResearchEvidence,
  type ResearchCandidateRead,
  type ResearchEvidenceRead,
} from "../api";

export default function ResearchActivities({
  onSelect,
}: {
  onSelect?: (candidateId: string) => void;
}) {
  const [candidates, setCandidates] = useState<ResearchCandidateRead[]>([]);
  const [selectedId, setSelectedId] = useState<string>("");
  const [items, setItems] = useState<ResearchEvidenceRead[]>([]);
  const [loadingCandidates, setLoadingCandidates] = useState(true);
  const [loadingEvidence, setLoadingEvidence] = useState(false);
  const [error, setError] = useState<Error | null>(null);
  const abortRef = useRef<AbortController | null>(null);

  const fetchCandidates = useCallback(async () => {
    if (abortRef.current) abortRef.current.abort();
    const ac = new AbortController();
    abortRef.current = ac;
    setLoadingCandidates(true);
    setError(null);
    try {
      const res = await listResearchCandidates({ limit: 50, offset: 0 });
      if (ac.signal.aborted) return;
      setCandidates(res);
    } catch (err) {
      if (ac.signal.aborted) return;
      if (err instanceof Error && err.name === "ApiError") {
        setError(err as unknown as Error);
      } else {
        setError(err instanceof Error ? err : new Error(String(err)));
      }
    } finally {
      if (!ac.signal.aborted) setLoadingCandidates(false);
    }
  }, []);

  useEffect(() => {
    fetchCandidates();
    return () => {
      if (abortRef.current) abortRef.current.abort();
    };
  }, [fetchCandidates]);

  const fetchEvidence = useCallback(async (candidateId: string) => {
    if (!candidateId) {
      setItems([]);
      return;
    }
    const ac = new AbortController();
    abortRef.current = ac;
    setLoadingEvidence(true);
    setError(null);
    try {
      const res = await listResearchEvidence(candidateId, { limit: 50, offset: 0 });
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
      if (!ac.signal.aborted) setLoadingEvidence(false);
    }
  }, []);

  const handleSelect = (e: React.ChangeEvent<HTMLSelectElement>) => {
    const id = e.target.value;
    setSelectedId(id);
    fetchEvidence(id);
  };

  const selectedCandidate = candidates.find((c) => c.id === selectedId);

  return (
    <section className="module" style={{ marginBottom: "2rem" }}>
      <h2>Research Activities</h2>
      <p style={{ color: "var(--text-muted)", marginBottom: "1rem" }}>
        Evidence and activity records for a selected research candidate. Choose
        a candidate to view its stored evidence and provenance.
      </p>

      {loadingCandidates && <Loading message="Loading candidates…" />}

      {!loadingCandidates && error && (
        <ErrorMessage error={error} onRetry={fetchCandidates} />
      )}

      {!loadingCandidates && !error && candidates.length === 0 && (
        <EmptyState
          title="No research candidates yet."
          description="Evidence records appear here once research candidates exist. No live research runs automatically."
        />
      )}

      {!loadingCandidates && !error && candidates.length > 0 && (
        <>
          <div style={{ marginBottom: "1rem" }}>
            <label
              htmlFor="ra-candidate"
              style={{ display: "block", marginBottom: "0.35rem", fontSize: "0.875rem", color: "var(--text-muted)", fontWeight: 500 }}
            >
              Select candidate
            </label>
            <select
              id="ra-candidate"
              value={selectedId}
              onChange={handleSelect}
              style={{
                minWidth: "280px",
                padding: "0.5rem 0.75rem",
                background: "var(--bg)",
                border: "1px solid var(--border)",
                borderRadius: "var(--radius)",
                color: "var(--text)",
                fontSize: "0.95rem",
              }}
            >
              <option value="">— Select a candidate —</option>
              {candidates.map((c) => (
                <option key={c.id} value={c.id}>
                  {c.company_name}
                </option>
              ))}
            </select>
          </div>

          {selectedId && (
            <div style={{ marginBottom: "1rem", display: "flex", gap: "0.75rem" }}>
              {onSelect && (
                <button
                  type="button"
                  onClick={() => onSelect(selectedId)}
                  className="btn"
                  style={{ color: "var(--accent)", border: "1px solid var(--border)" }}
                >
                  Open candidate details
                </button>
              )}
              {selectedCandidate && (
                <span style={{ color: "var(--text-muted)", fontSize: "0.85rem", alignSelf: "center" }}>
                  {selectedCandidate.company_name} · stage {selectedCandidate.research_status}
                </span>
              )}
            </div>
          )}

          {loadingEvidence && <Loading message="Loading evidence…" />}

          {!loadingEvidence && !error && selectedId && items.length === 0 && (
            <EmptyState
              title="No evidence for this candidate."
              description="No evidence records are stored for the selected candidate."
            />
          )}

          {!loadingEvidence && !error && items.length > 0 && (
            <table style={{ width: "100%", borderCollapse: "collapse" }}>
              <thead>
                <tr style={{ textAlign: "left", color: "var(--text-muted)", fontSize: "0.85rem", borderBottom: "1px solid var(--border)" }}>
                  <th style={{ padding: "0.75rem" }}>Fact</th>
                  <th style={{ padding: "0.75rem" }}>Source</th>
                  <th style={{ padding: "0.75rem" }}>Confidence</th>
                  <th style={{ padding: "0.75rem" }}>Observed</th>
                </tr>
              </thead>
              <tbody>
                {items.map((e) => {
                  const observed = e.observation_timestamp
                    ? new Date(e.observation_timestamp).toLocaleString()
                    : "—";
                  return (
                    <tr key={e.id} style={{ borderBottom: "1px solid var(--border)" }}>
                      <td style={{ padding: "0.75rem", color: "var(--text)" }}>{e.fact_supported}</td>
                      <td style={{ padding: "0.75rem", color: "var(--text-muted)", fontSize: "0.8rem" }}>{e.source_url}</td>
                      <td style={{ padding: "0.75rem", color: "var(--text-muted)" }}>
                        {e.confidence ?? "unknown"} · {e.verification_outcome ?? "unverified"}
                      </td>
                      <td style={{ padding: "0.75rem", color: "var(--text-muted)", fontSize: "0.8rem" }}>{observed}</td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          )}
        </>
      )}
    </section>
  );
}