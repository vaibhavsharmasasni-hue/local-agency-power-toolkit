import { useCallback, useEffect, useRef, useState } from "react";
import { EmptyState } from "../components/EmptyState";
import { ErrorMessage } from "../components/ErrorMessage";
import { Loading } from "../components/Loading";
import { Button } from "../components/FormElements";
import {
  listResearchJobs,
  getCandidateOpportunityBrief,
  type ResearchJobRead,
  type OpportunityBriefResult,
} from "../api";

const DISPOSITION_COLOR: Record<string, string> = {
  RESEARCH_BRIEF_AVAILABLE: "var(--success)",
  FURTHER_EVIDENCE_REQUIRED: "var(--warning, var(--text))",
  HUMAN_REVIEW_REQUIRED: "var(--warning, var(--text))",
  EXCLUDED: "var(--danger)",
  SOURCE_RESTRICTED: "var(--warning, var(--text))",
};

export default function OpportunityBrief() {
  const [jobs, setJobs] = useState<ResearchJobRead[]>([]);
  const [selectedJobId, setSelectedJobId] = useState<string>("");
  const [candidates, setCandidates] = useState<{ id: string; company_name: string }[]>([]);
  const [selectedCandidateId, setSelectedCandidateId] = useState<string>("");
  const [brief, setBrief] = useState<OpportunityBriefResult | null>(null);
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

  const loadCandidates = useCallback(async (jobId: string) => {
    if (abortRef.current) abortRef.current.abort();
    const ac = new AbortController();
    abortRef.current = ac;
    try {
      // Use the research-candidates list endpoint filtered by job.
      const base = `/api/v1/research-candidates?research_job_id=${encodeURIComponent(jobId)}&limit=200&offset=0`;
      const res = await fetch(base, { signal: ac.signal, headers: { "X-Client-Id": "dev-client-00000000-0000-0000-0000-0000-0000-0000-000000000001" } });
      if (ac.signal.aborted) return;
      if (!res.ok) throw new Error(`Failed to load candidates: ${res.status}`);
      const data = await res.json();
      if (!ac.signal.aborted) setCandidates(data);
    } catch (err) {
      if (!ac.signal.aborted) setError(err instanceof Error ? err : new Error(String(err)));
    }
  }, []);

  const handleRun = async () => {
    if (!selectedCandidateId) return;
    setRunning(true);
    setError(null);
    setBrief(null);
    try {
      const res = await getCandidateOpportunityBrief(selectedCandidateId);
      if ((abortRef.current as AbortController).signal.aborted) return;
      setBrief(res);
    } catch (err) {
      if ((abortRef.current as AbortController).signal.aborted) return;
      setError(err instanceof Error ? err : new Error(String(err)));
    } finally {
      if ((abortRef.current as AbortController).signal.aborted) return;
      setRunning(false);
    }
  };

  return (
    <section>
      <h2>AI Opportunity Brief (Stage 14)</h2>
      <p style={{ color: "var(--text-muted)", fontSize: "0.85rem", marginBottom: "1rem" }}>
        Source-grounded opportunity briefs synthesized from stored evidence + prior Lead Hunter
        stages. Observed facts are evidence-backed; hypotheses are NOT confirmed buying intent.
        Authorization: NOT_GRANTED.
      </p>

      <div style={{ display: "flex", gap: "0.75rem", flexWrap: "wrap", marginBottom: "1rem" }}>
        <div style={{ display: "flex", alignItems: "center", gap: "0.5rem" }}>
          <label style={{ fontSize: "0.85rem", color: "var(--text-muted)" }}>Research job</label>
          <select
            value={selectedJobId}
            onChange={(e) => {
              setSelectedJobId(e.target.value);
              setSelectedCandidateId("");
              setBrief(null);
              if (e.target.value) loadCandidates(e.target.value);
            }}
            disabled={loading}
            style={{ padding: "0.4rem 0.6rem", fontSize: "0.85rem" }}
          >
            <option value="">Select a job</option>
            {jobs.map((j) => (
              <option key={j.id} value={j.id}>{j.target_industry || "Untitled job"} ({j.id.slice(0, 8)})</option>
            ))}
          </select>
        </div>
        <div style={{ display: "flex", alignItems: "center", gap: "0.5rem" }}>
          <label style={{ fontSize: "0.85rem", color: "var(--text-muted)" }}>Candidate</label>
          <select
            value={selectedCandidateId}
            onChange={(e) => setSelectedCandidateId(e.target.value)}
            disabled={!selectedJobId || candidates.length === 0}
            style={{ padding: "0.4rem 0.6rem", fontSize: "0.85rem" }}
          >
            <option value="">Select a candidate</option>
            {candidates.map((c) => (
              <option key={c.id} value={c.id}>{c.company_name} ({c.id.slice(0, 8)})</option>
            ))}
          </select>
        </div>
        <Button onClick={handleRun} disabled={!selectedCandidateId || running}>
          {running ? "Generating brief…" : "Generate opportunity brief"}
        </Button>
      </div>

      {error && <ErrorMessage error={error} onRetry={() => {}} />}

      {running && !brief && <Loading message="Generating opportunity brief…" />}

      {!running && !error && !brief && (
        <EmptyState
          title="No opportunity brief generated yet."
          description="Select a research job and candidate, then click Generate opportunity brief."
        />
      )}

      {brief && (
        <>
          <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(240px, 1fr))", gap: "1rem", marginBottom: "1rem" }}>
          <div className="card">
            <h3 style={{ color: "var(--accent)", fontSize: "0.8rem", textTransform: "uppercase", letterSpacing: "0.05em", marginBottom: "0.5rem" }}>Candidate</h3>
            <p style={{ fontSize: "0.9rem", fontWeight: 700, margin: 0 }}>{brief.company_name}</p>
            <p style={{ color: "var(--text-muted)", fontSize: "0.8rem", margin: "0.25rem 0 0" }}>{brief.candidate_id.slice(0, 8)}…</p>
          </div>
          <div className="card">
            <h3 style={{ color: "var(--accent)", fontSize: "0.8rem", textTransform: "uppercase", letterSpacing: "0.05em", marginBottom: "0.5rem" }}>Disposition</h3>
            <p style={{ fontSize: "0.9rem", fontWeight: 700, color: DISPOSITION_COLOR[brief.brief_disposition], margin: 0 }}>
              {brief.brief_disposition.replace(/_/g, " ")}
            </p>
          </div>
          <div className="card">
            <h3 style={{ color: "var(--accent)", fontSize: "0.8rem", textTransform: "uppercase", letterSpacing: "0.05em", marginBottom: "0.5rem" }}>Authorization</h3>
            <p style={{ fontSize: "0.9rem", fontWeight: 700, color: "var(--danger)", margin: 0 }}>{brief.authorization_level}</p>
          </div>
          <div className="card">
            <h3 style={{ color: "var(--accent)", fontSize: "0.8rem", textTransform: "uppercase", letterSpacing: "0.05em", marginBottom: "0.5rem" }}>Observed facts</h3>
            <p style={{ fontSize: "0.9rem", fontWeight: 700, margin: 0 }}>{brief.observed_facts.length}</p>
          </div>
          <div className="card">
            <h3 style={{ color: "var(--accent)", fontSize: "0.8rem", textTransform: "uppercase", letterSpacing: "0.05em", marginBottom: "0.5rem" }}>Hypotheses</h3>
            <p style={{ fontSize: "0.9rem", fontWeight: 700, margin: 0 }}>
              {brief.business_need_hypotheses.length + brief.role_hypotheses.length}
            </p>
          </div>
        </div>

        <div className="card" style={{ marginBottom: "1.5rem" }}>
          <h3 style={{ color: "var(--accent)", fontSize: "0.85rem", textTransform: "uppercase", letterSpacing: "0.05em", marginBottom: "0.75rem" }}>
            Disposition reasoning
          </h3>
          <p style={{ fontSize: "0.875rem", margin: 0, whiteSpace: "pre-wrap" }}>{brief.disposition_reasoning}</p>
        </div>

        {brief.observed_facts.length > 0 && (
          <div className="card" style={{ marginBottom: "1.5rem" }}>
            <h3 style={{ color: "var(--accent)", fontSize: "0.85rem", textTransform: "uppercase", letterSpacing: "0.05em", marginBottom: "0.75rem" }}>
              Observed facts
            </h3>
            <ul style={{ margin: 0, paddingLeft: "1.2rem", fontSize: "0.85rem" }}>
              {brief.observed_facts.map((f, i) => (
                <li key={i} style={{ marginBottom: "0.2rem" }}>
                  {f.fact}
                  <span style={{ fontSize: "0.75rem", color: "var(--text-muted)" }}>{" · "}evidence {f.evidence_id}{" · "}{f.source_url}</span>
                </li>
              ))}
            </ul>
          </div>
        )}

        {brief.source_claims.length > 0 && (
          <div className="card" style={{ marginBottom: "1.5rem" }}>
            <h3 style={{ color: "var(--accent)", fontSize: "0.85rem", textTransform: "uppercase", letterSpacing: "0.05em", marginBottom: "0.75rem" }}>
              Source claims (unverified)
            </h3>
            <ul style={{ margin: 0, paddingLeft: "1.2rem", fontSize: "0.85rem" }}>
              {brief.source_claims.map((c, i) => (
                <li key={i} style={{ marginBottom: "0.2rem" }}>
                  {c.fact}
                  <span style={{ fontSize: "0.75rem", color: "var(--text-muted)" }}>{" · "}{c.verification_outcome}</span>
                </li>
              ))}
            </ul>
          </div>
        )}

        {brief.business_need_hypotheses.length > 0 && (
          <div className="card" style={{ marginBottom: "1.5rem" }}>
            <h3 style={{ color: "var(--accent)", fontSize: "0.85rem", textTransform: "uppercase", letterSpacing: "0.05em", marginBottom: "0.75rem" }}>
              Business need hypotheses
            </h3>
            {brief.business_need_hypotheses.map((h, i) => (
              <div key={i} style={{ padding: "0.5rem 0", borderBottom: "1px solid var(--border)" }}>
                <p style={{ margin: 0, fontWeight: 600 }}>{h.proposed_need}</p>
                <p style={{ color: "var(--text-muted)", fontSize: "0.8rem", margin: "0.15rem 0" }}>
                  Service: {h.client_service} · Status: {h.status}
                </p>
              </div>
            ))}
          </div>
        )}

        {brief.role_hypotheses.length > 0 && (
          <div className="card" style={{ marginBottom: "1.5rem" }}>
            <h3 style={{ color: "var(--accent)", fontSize: "0.85rem", textTransform: "uppercase", letterSpacing: "0.05em", marginBottom: "0.75rem" }}>
              Buyer role hypotheses
            </h3>
            {brief.role_hypotheses.map((r, i) => (
              <div key={i} style={{ padding: "0.5rem 0", borderBottom: "1px solid var(--border)" }}>
                <p style={{ margin: 0, fontWeight: 600 }}>{r.suggested_role}</p>
                <p style={{ color: "var(--text-muted)", fontSize: "0.8rem", margin: "0.15rem 0" }}>
                  Category: {r.role_category} · Status: {r.verification_status}
                </p>
              </div>
            ))}
          </div>
        )}

        {brief.discovery_questions.length > 0 && (
          <div className="card" style={{ marginBottom: "1.5rem" }}>
            <h3 style={{ color: "var(--accent)", fontSize: "0.85rem", textTransform: "uppercase", letterSpacing: "0.05em", marginBottom: "0.75rem" }}>
              Suggested discovery questions
            </h3>
            <ul style={{ margin: 0, paddingLeft: "1.2rem", fontSize: "0.85rem" }}>
              {brief.discovery_questions.map((q, i) => (
                <li key={i} style={{ marginBottom: "0.15rem" }}>{q.question}</li>
              ))}
            </ul>
          </div>
        )}

        {brief.missing_information.length > 0 && (
          <div className="card" style={{ marginBottom: "1.5rem" }}>
            <h3 style={{ color: "var(--accent)", fontSize: "0.85rem", textTransform: "uppercase", letterSpacing: "0.05em", marginBottom: "0.75rem" }}>
              Missing information
            </h3>
            <ul style={{ margin: 0, paddingLeft: "1.2rem", fontSize: "0.85rem" }}>
              {brief.missing_information.map((m, i) => (
                <li key={i} style={{ marginBottom: "0.15rem" }}>{m}</li>
              ))}
            </ul>
          </div>
        )}

        {brief.blocking_factors.length > 0 && (
          <div className="card" style={{ marginBottom: "1.5rem" }}>
            <h3 style={{ color: "var(--accent)", fontSize: "0.85rem", textTransform: "uppercase", letterSpacing: "0.05em", marginBottom: "0.75rem" }}>
              Blocking factors
            </h3>
            <ul style={{ margin: 0, paddingLeft: "1.2rem", fontSize: "0.85rem" }}>
              {brief.blocking_factors.map((f, i) => (
                <li key={i} style={{ marginBottom: "0.15rem" }}>{f}</li>
              ))}
            </ul>
          </div>
        )}

        <div className="card" style={{ marginBottom: "1.5rem" }}>
          <h3 style={{ color: "var(--accent)", fontSize: "0.85rem", textTransform: "uppercase", letterSpacing: "0.05em", marginBottom: "0.75rem" }}>
            Suggested next action
          </h3>
          <p style={{ margin: 0, fontSize: "0.875rem", whiteSpace: "pre-wrap" }}>{brief.suggested_next_action}</p>
        </div>

        <p style={{ color: "var(--text-muted)", fontSize: "0.75rem", marginTop: "0.5rem", fontStyle: "italic" }}>
          {brief.note}
        </p>
        </>
      )}
    </section>
  );
}
