import { useCallback, useEffect, useRef, useState } from "react";
import { EmptyState } from "../components/EmptyState";
import { ErrorMessage } from "../components/ErrorMessage";
import { Loading } from "../components/Loading";
import { Button } from "../components/FormElements";
import {
  listResearchJobs,
  getJobOpportunityPriorities,
  type ResearchJobRead,
  type JobOpportunityPrioritiesResponse,
} from "../api";

const DISPOSITIONS: { id: string; label: string }[] = [
  { id: "HIGH_RESEARCH_PRIORITY", label: "High research priority" },
  { id: "STANDARD_RESEARCH_PRIORITY", label: "Standard research priority" },
  { id: "FURTHER_EVIDENCE_REQUIRED", label: "Further evidence required" },
  { id: "HUMAN_REVIEW_REQUIRED", label: "Human review required" },
  { id: "EXCLUDED_BY_EXPLICIT_RULE", label: "Excluded" },
  { id: "SOURCE_RESTRICTED", label: "Source restricted" },
];

const DISPOSITION_COLOR: Record<string, string> = {
  HIGH_RESEARCH_PRIORITY: "var(--success)",
  STANDARD_RESEARCH_PRIORITY: "var(--accent)",
  FURTHER_EVIDENCE_REQUIRED: "var(--warning, var(--text))",
  HUMAN_REVIEW_REQUIRED: "var(--warning, var(--text))",
  EXCLUDED_BY_EXPLICIT_RULE: "var(--danger)",
  SOURCE_RESTRICTED: "var(--warning, var(--text))",
};

export default function OpportunityPrioritization() {
  const [jobs, setJobs] = useState<ResearchJobRead[]>([]);
  const [selectedJobId, setSelectedJobId] = useState<string>("");
  const [data, setData] = useState<JobOpportunityPrioritiesResponse | null>(null);
  const [filter, setFilter] = useState<string>("all");
  const [loading, setLoading] = useState(true);
  const [running, setRunning] = useState(false);
  const [error, setError] = useState<Error | null>(null);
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
      const res = await getJobOpportunityPriorities(selectedJobId, { limit: 200, offset: 0 });
      if ((abortRef.current as AbortController).signal.aborted) return;
      setData(res);
    } catch (err) {
      if ((abortRef.current as AbortController).signal.aborted) return;
      setError(err instanceof Error ? err : new Error(String(err)));
    } finally {
      if ((abortRef.current as AbortController).signal.aborted) return;
      setRunning(false);
    }
  };

  const filtered = (data?.results ?? []).filter(
    (r) => filter === "all" || r.priority_disposition === filter
  );

  return (
    <section className="module" style={{ marginBottom: "2rem" }}>
      <div style={{ display: "flex", alignItems: "baseline", gap: "1rem", marginBottom: "1rem", flexWrap: "wrap" }}>
        <h2>Opportunity Prioritization</h2>
        <span className="dev-badge" style={{ color: "var(--warning, var(--text))", border: "1px solid var(--warning, var(--border))", padding: "0.2rem 0.5rem", borderRadius: "var(--radius)", fontSize: "0.8rem" }}>
          SYNTHETIC DEMO — NOT REAL COMPANY DATA
        </span>
      </div>
      <p style={{ color: "var(--text-muted)", marginBottom: "1rem", fontSize: "0.9rem" }}>
        Explainable research priority for each candidate in a research job. Derived from stored evidence +
        prior Lead Hunter stages only. Research priority — NOT confirmed buying intent.{" "}
        <strong>OUTREACH NOT AUTHORIZED.</strong> No CRM writes.
      </p>

      {loading && <Loading message="Loading jobs…" />}
      {error && <ErrorMessage error={error} onRetry={loadJobs} />}

      {!loading && !error && (
        <>
          <div style={{ marginBottom: "1rem", display: "flex", gap: "0.75rem", alignItems: "start", flexWrap: "wrap" }}>
            <div style={{ minWidth: "260px" }}>
              <label htmlFor="op-job" style={{ display: "block", marginBottom: "0.35rem", fontSize: "0.875rem", color: "var(--text-muted)", fontWeight: 500 }}>
                Select research job
              </label>
              <select
                id="op-job"
                value={selectedJobId}
                onChange={(e) => setSelectedJobId(e.target.value)}
                style={{ width: "100%", padding: "0.5rem 0.75rem", background: "var(--bg)", border: "1px solid var(--border)", borderRadius: "var(--radius)", color: "var(--text)", fontSize: "0.95rem", marginBottom: "0.75rem" }}
              >
                <option value="">— Select a job —</option>
                {jobs.map((j) => (
                  <option key={j.id} value={j.id}>{j.target_industry ?? "job"} · {j.id.slice(0, 8)}</option>
                ))}
              </select>
            </div>
            <Button onClick={handleRun} disabled={running || !selectedJobId} variant="primary">
              {running ? "Computing priorities…" : "Compute priorities"}
            </Button>
          </div>

          {data && (
            <>
              <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(150px, 1fr))", gap: "0.75rem", marginBottom: "1rem" }}>
                {DISPOSITIONS.map((d) => {
                  const count = data.priority_distribution[d.id] ?? 0;
                  return (
                    <div key={d.id} className="card" style={{ padding: "0.6rem", fontSize: "0.85rem" }}>
                      <p style={{ margin: 0, fontSize: "0.75rem", color: "var(--text-muted)", textTransform: "uppercase", letterSpacing: "0.05em" }}>{d.label}</p>
                      <p style={{ margin: "0.25rem 0 0", fontSize: "1.1rem", fontWeight: 700, color: DISPOSITION_COLOR[d.id] }}>{count}</p>
                    </div>
                  );
                })}
              </div>

              {data.is_truncated && (
                <p style={{ color: "var(--warning, var(--text))", fontWeight: 600, marginBottom: "0.75rem", fontSize: "0.9rem" }}>
                  Showing {data.processed_candidates} of {data.total_candidates} candidates.
                  {data.omitted_candidates} candidates are outside this ranked cohort (truncated at {data.candidate_limit}).
                  Ranking is cohort-local, not complete job-wide ranking.
                </p>
              )}
              {!data.is_truncated && data.total_candidates > 0 && (
                <p style={{ color: "var(--text-muted)", fontSize: "0.85rem", marginBottom: "0.75rem" }}>
                  All {data.total_candidates} candidates included in this ranked cohort.
                </p>
              )}

              <div style={{ marginBottom: "0.75rem", display: "flex", gap: "0.4rem", flexWrap: "wrap" }}>
                <Button
                  onClick={() => setFilter("all")}
                  variant={filter === "all" ? "primary" : "secondary"}
                  style={{ fontSize: "0.8rem", padding: "0.35rem 0.7rem" }}
                >
                  All
                </Button>
                {DISPOSITIONS.map((d) => (
                  <Button
                    key={d.id}
                    onClick={() => setFilter(d.id)}
                    variant={filter === d.id ? "primary" : "secondary"}
                    style={{ fontSize: "0.8rem", padding: "0.35rem 0.7rem" }}
                  >
                    {d.label}
                  </Button>
                ))}
              </div>

              {filtered.length === 0 ? (
                <EmptyState
                  title="No opportunities match this filter."
                  description={filter === "all"
                    ? "No candidates were found for the selected job."
                    : `No candidates with disposition "${DISPOSITIONS.find((d) => d.id === filter)?.label}"`}
                />
              ) : (
                <table style={{ width: "100%", borderCollapse: "collapse" }}>
                  <thead>
                    <tr style={{ textAlign: "left", color: "var(--text-muted)", fontSize: "0.8rem", borderBottom: "2px solid var(--border)" }}>
                      <th style={{ padding: "0.5rem", width: "34px" }}>#</th>
                      <th style={{ padding: "0.5rem" }}>Company</th>
                      <th style={{ padding: "0.5rem", width: "200px" }}>Priority disposition</th>
                      <th style={{ padding: "0.5rem", width: "170px" }}>Evidence refs</th>
                      <th style={{ padding: "0.5rem", width: "130px" }}>Identity</th>
                      <th style={{ padding: "0.5rem", width: "140px" }}>Next action</th>
                      <th style={{ padding: "0.5rem", width: "110px" }}>Details</th>
                    </tr>
                  </thead>
                  <tbody>
                    {filtered.map((r, i) => (
                      <tr key={r.candidate_id} style={{ borderBottom: "1px solid var(--border)" }}>
                        <td style={{ padding: "0.5rem", fontSize: "0.8rem", color: "var(--text-muted)" }}>{i + 1}</td>
                        <td style={{ padding: "0.5rem", fontWeight: 600, fontSize: "0.875rem" }}>{r.company_name}</td>
                        <td style={{ padding: "0.5rem" }}>
                          <span style={{
                            fontWeight: 700,
                            fontSize: "0.8rem",
                            color: DISPOSITION_COLOR[r.priority_disposition],
                            padding: "0.15rem 0.45rem",
                            border: `1px solid ${DISPOSITION_COLOR[r.priority_disposition]}`,
                            borderRadius: "var(--radius)",
                            textTransform: "uppercase",
                            letterSpacing: "0.03em",
                          }}>{r.priority_disposition.replace(/_/g, " ")}</span>
                        </td>
                        <td style={{ padding: "0.5rem", fontSize: "0.75rem", color: "var(--text-muted)" }}>
                          {r.supporting_evidence_record_ids.length > 0
                            ? r.supporting_evidence_record_ids.map((id) => id.slice(0, 8)).join(" · ")
                            : "—"}
                        </td>
                        <td style={{ padding: "0.5rem", fontSize: "0.75rem", color: "var(--text-muted)" }}>
                          {r.identity_limitations.length > 0 ? (
                            <span style={{ color: "var(--warning, var(--text))", fontWeight: 600 }} title={r.identity_limitations.join("; ")}>
                              ⚠ {r.identity_limitations[0].split(".")[0]}
                            </span>
                          ) : (
                            <span style={{ color: "var(--success)" }}>Resolved</span>
                          )}
                        </td>
                        <td style={{ padding: "0.5rem", fontSize: "0.75rem", color: "var(--text-muted)" }}>
                          {r.suggested_next_research_action}
                        </td>
                        <td style={{ padding: "0.5rem" }}>
                          <Button variant="secondary" style={{ fontSize: "0.75rem", padding: "0.25rem 0.5rem" }} disabled>
                            Candidate details
                          </Button>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              )}

              <p style={{ color: "var(--text-muted)", fontSize: "0.75rem", marginTop: "1rem", fontStyle: "italic" }}>
                Policy version: {data.priority_policy_version} · Evaluated: {data.evaluated_at} ·{" "}
                Research priority only — NOT confirmed buying intent, expected revenue, or conversion rate.
                No outreach permission is granted. Synthetic fixtures are NOT real market data.
              </p>
            </>
          )}
        </>
      )}
    </section>
  );
}
