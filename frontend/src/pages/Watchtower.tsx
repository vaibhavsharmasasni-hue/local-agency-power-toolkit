import { useCallback, useEffect, useRef, useState } from "react";
import { EmptyState } from "../components/EmptyState";
import { ErrorMessage } from "../components/ErrorMessage";
import { Loading } from "../components/Loading";
import { Button } from "../components/FormElements";
import {
  listResearchJobs,
  getJobSignals,
  type ResearchJobRead,
  type JobSignalsResponse,
  type SignalEvent,
} from "../api";

type JobSignalEvent = SignalEvent & { company_name?: string };

export default function Watchtower() {
  const [jobs, setJobs] = useState<ResearchJobRead[]>([]);
  const [selectedJobId, setSelectedJobId] = useState<string>("");
  const [data, setData] = useState<JobSignalsResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [running, setRunning] = useState(false);
  const [error, setError] = useState<Error | null>(null);
  const [expanded, setExpanded] = useState<string | null>(null);
  const abortRef = useRef<AbortController | null>(null);

  const loadJobs = useCallback(async () => {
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
    loadJobs();
    return () => {
      if (abortRef.current) abortRef.current.abort();
    };
  }, [loadJobs]);

  const handleRun = async () => {
    if (!selectedJobId) return;
    setRunning(true);
    setError(null);
    setData(null);
    try {
      const res = await getJobSignals(selectedJobId, { limit: 200, offset: 0 });
      setData(res);
    } catch (err) {
      setError(err instanceof Error ? err : new Error(String(err)));
    } finally {
      setRunning(false);
    }
  };

  const toggle = (eventId: string) => {
    setExpanded((prev) => (prev === eventId ? null : eventId));
  };

  const renderEventDetail = (ev: JobSignalEvent) => {
    const supportingRefs = (ev as { supporting_evidence?: Array<{ evidence_id?: string; source_url?: string }> }).supporting_evidence ?? [];
    const contextualRefs = (ev as { contextual_evidence?: Array<{ evidence_id?: string; source_url?: string }> }).contextual_evidence ?? [];
    const sourceIds = (ev as { evidence_sources?: string[] }).evidence_sources ?? [];
    const freshness = (ev as { freshness?: { status?: string; observation_date?: string | null; age_days?: number | null } }).freshness ?? {};
    return (
      <div style={{ padding: "0.5rem 0 0.5rem 1rem", borderLeft: "2px solid var(--border)", marginTop: "0.4rem" }}>
        <p style={{ margin: 0, fontSize: "0.85rem" }}><strong>Event ID:</strong> {ev.event_id}</p>
        <p style={{ margin: 0, fontSize: "0.85rem" }}><strong>Category:</strong> {ev.event_type}</p>
        <p style={{ margin: 0, fontSize: "0.85rem" }}><strong>Observed claim:</strong> {ev.observed_claim}</p>
        <p style={{ margin: 0, fontSize: "0.8rem", color: "var(--text-muted)" }}>
          <strong>Evidence Record IDs (supporting):</strong> {supportingRefs.length > 0 ? supportingRefs.map((r) => r.evidence_id).filter(Boolean).join(", ") : "—"}
        </p>
        <p style={{ margin: 0, fontSize: "0.8rem", color: "var(--text-muted)" }}>
          <strong>Evidence Record IDs (contextual):</strong> {contextualRefs.length > 0 ? contextualRefs.map((r) => r.evidence_id).filter(Boolean).join(", ") : "—"}
        </p>
        <p style={{ margin: 0, fontSize: "0.8rem", color: "var(--text-muted)" }}>
          <strong>Source IDs:</strong> {sourceIds.length > 0 ? sourceIds.join(", ") : "—"}
        </p>
        <p style={{ margin: 0, fontSize: "0.8rem", color: "var(--text-muted)" }}>
          <strong>Verification:</strong> {ev.verification} · <strong>Evaluated:</strong> {ev.evaluated_at}
        </p>
        <p style={{ margin: 0, fontSize: "0.8rem", color: "var(--text-muted)" }}>
          <strong>Observed at:</strong> {ev.observation_timestamp ?? "—"} · <strong>Freshness:</strong> {freshness.status ?? "—"}{freshness.age_days != null ? ` · ${freshness.age_days} days old` : ""}
        </p>
        {ev.note && <p style={{ margin: 0, fontSize: "0.8rem", color: "var(--text-muted)" }}>{ev.note}</p>}
        <p style={{ margin: "0.3rem 0 0", fontSize: "0.75rem", color: "var(--warning, var(--text))", fontStyle: "italic" }}>
          UNVERIFIED — HUMAN REVIEW REQUIRED · Not proof of purchase intent.
        </p>
      </div>
    );
  };

  return (
    <section className="module" style={{ marginBottom: "2rem" }}>
      <div style={{ display: "flex", alignItems: "baseline", gap: "1rem", marginBottom: "1rem", flexWrap: "wrap" }}>
        <h2>Buying-Signal Watchtower</h2>
        <span className="dev-badge" style={{ color: "var(--warning, var(--text))", border: "1px solid var(--warning, var(--border))", padding: "0.2rem 0.5rem", borderRadius: "var(--radius)", fontSize: "0.8rem" }}>
          SYNTHETIC DEMO — NOT REAL COMPANY DATA
        </span>
      </div>
      <p style={{ color: "var(--text-muted)", marginBottom: "1rem" }}>
        Evidence-backed events detected from stored research, retrieved in a single job-scoped batch.
        An observed event is NOT proof of purchase intent.
      </p>

      {loading && <Loading message="Loading jobs…" />}
      {error && <ErrorMessage error={error} onRetry={loadJobs} />}

      {!loading && !error && (
        <>
          <div style={{ marginBottom: "1rem" }}>
            <label htmlFor="wt-job" style={{ display: "block", marginBottom: "0.35rem", fontSize: "0.875rem", color: "var(--text-muted)", fontWeight: 500 }}>
              Select research job
            </label>
            <select
              id="wt-job"
              value={selectedJobId}
              onChange={(e) => setSelectedJobId(e.target.value)}
              style={{ minWidth: "280px", padding: "0.5rem 0.75rem", background: "var(--bg)", border: "1px solid var(--border)", borderRadius: "var(--radius)", color: "var(--text)", fontSize: "0.95rem", marginBottom: "0.75rem" }}
            >
              <option value="">— Select a job —</option>
              {jobs.map((j) => (
                <option key={j.id} value={j.id}>{j.target_industry ?? "job"} · {j.id.slice(0, 8)}</option>
              ))}
            </select>
            <Button onClick={handleRun} disabled={running || !selectedJobId} variant="primary">
              {running ? "Loading signals…" : "Load signals"}
            </Button>
          </div>

          {data && (
            <div className="card">
              <h3 style={{ marginBottom: "0.5rem" }}>
                {data.event_count} events across {data.candidate_count} candidates
              </h3>
              {data.events.length === 0 ? (
                <EmptyState title="No events detected." description="No signals were found for the selected job's candidates." />
              ) : (
                <table style={{ width: "100%", borderCollapse: "collapse" }}>
                  <thead>
                    <tr style={{ textAlign: "left", color: "var(--text-muted)", fontSize: "0.85rem", borderBottom: "1px solid var(--border)" }}>
                      <th style={{ padding: "0.5rem" }}>Company</th>
                      <th style={{ padding: "0.5rem" }}>Event</th>
                      <th style={{ padding: "0.5rem" }}>Observed claim</th>
                      <th style={{ padding: "0.5rem" }}>Verification</th>
                      <th style={{ padding: "0.5rem" }}>Detail</th>
                    </tr>
                  </thead>
                  <tbody>
                    {data.events.map((ev, i) => (
                      <tr key={`${ev.event_id}-${i}`} style={{ borderBottom: "1px solid var(--border)" }}>
                        <td style={{ padding: "0.5rem" }}>{ev.company_name ?? ev.candidate_id.slice(0, 8)}</td>
                        <td style={{ padding: "0.5rem", color: "var(--accent)" }}>{ev.event_type}</td>
                        <td style={{ padding: "0.5rem", color: "var(--text-muted)", fontSize: "0.85rem" }}>{ev.observed_claim}</td>
                        <td style={{ padding: "0.5rem", color: "var(--text-muted)", fontSize: "0.85rem" }}>{ev.verification}</td>
                        <td style={{ padding: "0.5rem" }}>
                          <Button onClick={() => toggle(ev.event_id)} variant="secondary" style={{ fontSize: "0.75rem", padding: "0.3rem 0.6rem" }}>
                            {expanded === ev.event_id ? "Hide" : "Details"}
                          </Button>
                          {expanded === ev.event_id && renderEventDetail(ev)}
                        </td>
                      </tr>
                    ))}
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