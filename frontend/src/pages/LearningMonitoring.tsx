import { useCallback, useEffect, useRef, useState } from "react";
import { EmptyState } from "../components/EmptyState";
import { ErrorMessage } from "../components/ErrorMessage";
import { Loading } from "../components/Loading";
import { Button } from "../components/FormElements";
import {
  getMonitoringSummary,
  getQualityMetrics,
  getFeedbackSummary,
  getLearningRecommendations,
  getHealthAlerts,
  submitFeedback,
  getPolicyVersion,
  type ResearchMonitoringSummary,
  type ResearchQualityMetrics,
  type ResearchFeedbackSummary,
  type LearningRecommendations,
  type ResearchHealthAlerts,
  type QualityMetric,
  FEEDBACK_REASONS,
  RESEARCH_MONITORING_POLICY_VERSION,
} from "../api";

const SYNTHETIC_BANNER =
  "SYNTHETIC DEMO — NOT REAL COMPANY DATA · RECOMMENDATIONS REQUIRE REVIEW · OUTREACH NOT AUTHORIZED";

export default function LearningMonitoring() {
  const [monitoring, setMonitoring] = useState<ResearchMonitoringSummary | null>(null);
  const [quality, setQuality] = useState<ResearchQualityMetrics | null>(null);
  const [feedback, setFeedback] = useState<ResearchFeedbackSummary | null>(null);
  const [recommendations, setRecommendations] = useState<LearningRecommendations | null>(null);
  const [alerts, setAlerts] = useState<ResearchHealthAlerts | null>(null);
  const [policyVersion, setPolicyVersion] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<Error | null>(null);
  const [submitting, setSubmitting] = useState(false);
  const [submitSuccess, setSubmitSuccess] = useState<string | null>(null);
  const [submitError, setSubmitError] = useState<string | null>(null);

  // Feedback form state
  const [fbCandidateId, setFbCandidateId] = useState("");
  const [fbJobId, setFbJobId] = useState("");
  const [fbReason, setFbReason] = useState("");
  const [fbReasonOther, setFbReasonOther] = useState("");
  const [fbDecision, setFbDecision] = useState("");

  const abortRef = useRef<AbortController | null>(null);

  const fetchAll = useCallback(async () => {
    if (abortRef.current) abortRef.current.abort();
    const ac = new AbortController();
    abortRef.current = ac;
    setLoading(true);
    setError(null);
    try {
      const [mon, qual, fb, rec, al, pol] = await Promise.all([
        getMonitoringSummary(),
        getQualityMetrics(),
        getFeedbackSummary(),
        getLearningRecommendations(),
        getHealthAlerts(),
        getPolicyVersion(),
      ]);
      if (ac.signal.aborted) return;
      setMonitoring(mon);
      setQuality(qual);
      setFeedback(fb);
      setRecommendations(rec);
      setAlerts(al);
      setPolicyVersion(pol.policy_version);
    } catch (err) {
      if (ac.signal.aborted) return;
      setError(err instanceof Error ? err : new Error(String(err)));
    } finally {
      if (!ac.signal.aborted) setLoading(false);
    }
  }, []);

  useEffect(() => {
    fetchAll();
    return () => {
      if (abortRef.current) abortRef.current.abort();
    };
  }, [fetchAll]);

  const handleSubmitFeedback = async (e: React.FormEvent) => {
    e.preventDefault();
    setSubmitting(true);
    setSubmitError(null);
    setSubmitSuccess(null);
    try {
      await submitFeedback({
        candidate_id: fbCandidateId.trim(),
        research_job_id: fbJobId.trim(),
        feedback_reason: fbReason.trim(),
        feedback_reason_other: fbReasonOther.trim() || undefined,
        review_decision: fbDecision.trim(),
        policy_version: policyVersion || RESEARCH_MONITORING_POLICY_VERSION,
        job_context: {
          submitted_via: "learning_monitoring_page",
          policy_version: policyVersion || RESEARCH_MONITORING_POLICY_VERSION,
        },
      });
      setSubmitSuccess("Feedback recorded. It requires reviewer review before any policy change.");
      setFbCandidateId("");
      setFbJobId("");
      setFbReason("");
      setFbReasonOther("");
      setFbDecision("");
      // Refresh feedback summary
      const updated = await getFeedbackSummary();
      setFeedback(updated);
    } catch (err) {
      setSubmitError(err instanceof Error ? err.message : String(err));
    } finally {
      setSubmitting(false);
    }
  };

  const metricPercent = (m: QualityMetric | null): string => {
    if (!m) return "—";
    if (m.value === null) return "NOT_AVAILABLE";
    return `${m.value.toFixed(1)}%`;
  };

  const rateLabel = (m: QualityMetric | null): string => {
    if (!m) return "—";
    if (m.value === null) return `0/${m.denominator} (no observations)`;
    return `${m.numerator}/${m.denominator}`;
  };

  return (
    <section className="module" style={{ marginBottom: "2rem" }}>
      <div
        style={{
          display: "flex",
          alignItems: "baseline",
          gap: "1rem",
          marginBottom: "1rem",
        }}
      >
        <h2>Learning &amp; Monitoring</h2>
        <span
          style={{
            fontSize: "0.8rem",
            color: "var(--text-muted)",
            background: "var(--surface)",
            padding: "0.25rem 0.5rem",
            borderRadius: "var(--radius)",
          }}
        >
          POLICY v{policyVersion || "—"}
        </span>
      </div>

      <div
        style={{
          background: "var(--warning, var(--surface))",
          color: "var(--text)",
          padding: "0.5rem 0.75rem",
          borderRadius: "var(--radius)",
          fontSize: "0.8rem",
          marginBottom: "1rem",
          border: "1px solid var(--border)",
        }}
      >
        {SYNTHETIC_BANNER}
      </div>

      {loading && <Loading message="Loading monitoring data…" />}
      {error && <ErrorMessage error={error} onRetry={fetchAll} />}

      {!loading && !error && (
        <>
          {/* A. Research Health */}
          <div style={{ marginBottom: "1.5rem" }}>
            <h3 style={{ marginBottom: "0.5rem" }}>A. Research Health</h3>
            {monitoring ? (
              <table style={{ width: "100%", borderCollapse: "collapse" }}>
                <thead>
                  <tr style={{ textAlign: "left", color: "var(--text-muted)", fontSize: "0.8rem", borderBottom: "1px solid var(--border)" }}>
                    <th style={{ padding: "0.5rem" }}>Metric</th>
                    <th style={{ padding: "0.5rem" }}>Count</th>
                  </tr>
                </thead>
                <tbody>
                  <tr style={{ borderBottom: "1px solid var(--border)" }}>
                    <td style={{ padding: "0.5rem" }}>Jobs Created</td>
                    <td style={{ padding: "0.5rem" }}>{monitoring.jobs_created}</td>
                  </tr>
                  <tr style={{ borderBottom: "1px solid var(--border)" }}>
                    <td style={{ padding: "0.5rem" }}>Jobs Completed</td>
                    <td style={{ padding: "0.5rem" }}>{monitoring.jobs_completed}</td>
                  </tr>
                  <tr style={{ borderBottom: "1px solid var(--border)" }}>
                    <td style={{ padding: "0.5rem" }}>Jobs Failed</td>
                    <td style={{ padding: "0.5rem" }}>{monitoring.jobs_failed}</td>
                  </tr>
                  <tr style={{ borderBottom: "1px solid var(--border)" }}>
                    <td style={{ padding: "0.5rem" }}>Source Observations</td>
                    <td style={{ padding: "0.5rem" }}>{monitoring.source_observations}</td>
                  </tr>
                  <tr style={{ borderBottom: "1px solid var(--border)" }}>
                    <td style={{ padding: "0.5rem" }}>Unique Candidates</td>
                    <td style={{ padding: "0.5rem" }}>{monitoring.unique_candidates}</td>
                  </tr>
                  <tr style={{ borderBottom: "1px solid var(--border)" }}>
                    <td style={{ padding: "0.5rem" }}>Duplicate Observations</td>
                    <td style={{ padding: "0.5rem" }}>{monitoring.duplicate_observations}</td>
                  </tr>
                  <tr style={{ borderBottom: "1px solid var(--border)" }}>
                    <td style={{ padding: "0.5rem" }}>Identity Conflicts</td>
                    <td style={{ padding: "0.5rem" }}>{monitoring.identity_conflicts}</td>
                  </tr>
                  <tr style={{ borderBottom: "1px solid var(--border)" }}>
                    <td style={{ padding: "0.5rem" }}>Missing Evidence</td>
                    <td style={{ padding: "0.5rem" }}>{monitoring.missing_evidence}</td>
                  </tr>
                  <tr style={{ borderBottom: "1px solid var(--border)" }}>
                    <td style={{ padding: "0.5rem" }}>Source Restrictions</td>
                    <td style={{ padding: "0.5rem" }}>{monitoring.source_restrictions}</td>
                  </tr>
                </tbody>
              </table>
            ) : (
              <EmptyState title="No monitoring data" description="Unable to load research health metrics." />
            )}
          </div>

          {/* B. Research Quality Metrics */}
          <div style={{ marginBottom: "1.5rem" }}>
            <h3 style={{ marginBottom: "0.5rem" }}>B. Research Quality Metrics</h3>
            {quality ? (
              <>
              <table style={{ width: "100%", borderCollapse: "collapse" }}>
                <thead>
                  <tr style={{ textAlign: "left", color: "var(--text-muted)", fontSize: "0.8rem", borderBottom: "1px solid var(--border)" }}>
                    <th style={{ padding: "0.5rem" }}>Metric</th>
                    <th style={{ padding: "0.5rem" }}>Value</th>
                    <th style={{ padding: "0.5rem" }}>Num/Denom</th>
                    <th style={{ padding: "0.5rem" }}>Limitations</th>
                  </tr>
                </thead>
                <tbody>
                  {[quality.evidence_coverage_rate, quality.missing_information_rate, quality.identity_conflict_rate, quality.duplicate_observation_rate, quality.research_job_failure_rate, quality.human_review_rejection_rate, quality.further_research_requirement_rate, quality.authorized_handoff_failure_rate].map((m, i) => (
                    <>
                      <tr key={i} style={{ borderBottom: "1px solid var(--border)" }}>
                        <td style={{ padding: "0.5rem", fontWeight: 500 }}>{m.name}</td>
                        <td style={{ padding: "0.5rem" }}>{metricPercent(m)}</td>
                        <td style={{ padding: "0.5rem" }}>{rateLabel(m)}</td>
                        <td style={{ padding: "0.5rem", fontSize: "0.75rem", color: "var(--text-muted)" }}>{m.limitations || "—"}</td>
                      </tr>
                    </>
                  ))}
                </tbody>
              </table>
              <p style={{ marginTop: "0.5rem", fontSize: "0.75rem", color: "var(--text-muted)" }}>
                Period: {quality.period_start} → {quality.period_end} · Tenant: {quality.tenant_id}
              </p>
              </>
            ) : (
              <EmptyState title="No quality metrics" description="Unable to load quality metrics." />
            )}
          </div>

          {/* C. Human Feedback Summary */}
          <div style={{ marginBottom: "1.5rem" }}>
            <h3 style={{ marginBottom: "0.5rem" }}>C. Human Feedback Summary</h3>
            {feedback ? (
              <>
                <p style={{ marginBottom: "0.5rem", fontSize: "0.85rem" }}>
                  Total feedback: <strong>{feedback.total_feedback}</strong>
                </p>
                {feedback.feedback_by_reason.length > 0 ? (
                  <table style={{ width: "100%", borderCollapse: "collapse" }}>
                    <thead>
                      <tr style={{ textAlign: "left", color: "var(--text-muted)", fontSize: "0.8rem", borderBottom: "1px solid var(--border)" }}>
                        <th style={{ padding: "0.5rem" }}>Reason</th>
                        <th style={{ padding: "0.5rem" }}>Count</th>
                      </tr>
                    </thead>
                    <tbody>
                      {feedback.feedback_by_reason.map((rc, i) => (
                        <tr key={i} style={{ borderBottom: "1px solid var(--border)" }}>
                          <td style={{ padding: "0.5rem" }}>{rc.reason}</td>
                          <td style={{ padding: "0.5rem" }}>{rc.count}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                ) : (
                  <p style={{ fontSize: "0.85rem", color: "var(--text-muted)" }}>No feedback recorded yet.</p>
                )}
              </>
            ) : (
              <EmptyState title="No feedback data" description="Unable to load feedback summary." />
            )}
          </div>

          {/* D. Recurring Research Problems */}
          <div style={{ marginBottom: "1.5rem" }}>
            <h3 style={{ marginBottom: "0.5rem" }}>D. Recurring Research Problems</h3>
            {feedback ? (
              <table style={{ width: "100%", borderCollapse: "collapse" }}>
                <thead>
                  <tr style={{ textAlign: "left", color: "var(--text-muted)", fontSize: "0.8rem", borderBottom: "1px solid var(--border)" }}>
                    <th style={{ padding: "0.5rem" }}>Feedback Reason</th>
                    <th style={{ padding: "0.5rem" }}>Count</th>
                    <th style={{ padding: "0.5rem" }}>Decision</th>
                  </tr>
                </thead>
                <tbody>
                  {feedback.feedback_by_reason.map((rc, i) => {
                    const decisionCount = feedback.feedback_by_decision[rc.reason] || 0;
                    return (
                      <tr key={i} style={{ borderBottom: "1px solid var(--border)" }}>
                        <td style={{ padding: "0.5rem" }}>{rc.reason}</td>
                        <td style={{ padding: "0.5rem" }}>{rc.count}</td>
                        <td style={{ padding: "0.5rem" }}>{decisionCount} decision(s)</td>
                      </tr>
                    );
                  })}
                  {feedback.feedback_by_reason.length === 0 && (
                    <tr>
                      <td colSpan={3} style={{ padding: "0.5rem", color: "var(--text-muted)" }}>No recurring problems identified.</td>
                    </tr>
                  )}
                </tbody>
              </table>
            ) : (
              <EmptyState title="No problem data" description="Unable to load recurring problems." />
            )}
          </div>

          {/* E. Learning Recommendations */}
          <div style={{ marginBottom: "1.5rem" }}>
            <h3 style={{ marginBottom: "0.5rem" }}>E. Learning Recommendations</h3>
            {recommendations ? (
              recommendations.recommendations.length > 0 ? (
                <table style={{ width: "100%", borderCollapse: "collapse" }}>
                  <thead>
                    <tr style={{ textAlign: "left", color: "var(--text-muted)", fontSize: "0.8rem", borderBottom: "1px solid var(--border)" }}>
                      <th style={{ padding: "0.5rem" }}>Problem</th>
                      <th style={{ padding: "0.5rem" }}>Proposed Improvement</th>
                      <th style={{ padding: "0.5rem" }}>Sample</th>
                      <th style={{ padding: "0.5rem" }}>Status</th>
                      <th style={{ padding: "0.5rem" }}>Limitations</th>
                    </tr>
                  </thead>
                  <tbody>
                    {recommendations.recommendations.map((rec, i) => (
                      <tr key={i} style={{ borderBottom: "1px solid var(--border)" }}>
                        <td style={{ padding: "0.5rem", fontWeight: 500 }}>{rec.problem_category}</td>
                        <td style={{ padding: "0.5rem" }}>{rec.proposed_improvement}</td>
                        <td style={{ padding: "0.5rem" }}>{rec.sample_size} record(s)</td>
                        <td style={{ padding: "0.5rem" }}>
                          <span
                            style={{
                              fontSize: "0.75rem",
                              color: "var(--warning, var(--text))",
                              textTransform: "uppercase",
                            }}
                          >
                            {rec.status}
                          </span>
                        </td>
                        <td style={{ padding: "0.5rem", fontSize: "0.75rem", color: "var(--text-muted)" }}>
                          {rec.limitations_and_uncertainty}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              ) : (
                <EmptyState
                  title="No learning recommendations"
                  description="Insufficient feedback to generate recommendations (minimum sample: 3 per reason)."
                />
              )
            ) : (
              <EmptyState title="No recommendations" description="Unable to load learning recommendations." />
            )}
            <p style={{ marginTop: "0.5rem", fontSize: "0.75rem", color: "var(--text-muted)" }}>
              Status: REVIEW_REQUIRED — recommendations do not modify active research policies.
            </p>
          </div>

          {/* F. Outstanding Review Requirements */}
          <div style={{ marginBottom: "1.5rem" }}>
            <h3 style={{ marginBottom: "0.5rem" }}>F. Outstanding Review Requirements</h3>
            {alerts ? (
              alerts.alerts.length > 0 ? (
                <table style={{ width: "100%", borderCollapse: "collapse" }}>
                  <thead>
                    <tr style={{ textAlign: "left", color: "var(--text-muted)", fontSize: "0.8rem", borderBottom: "1px solid var(--border)" }}>
                      <th style={{ padding: "0.5rem" }}>Alert Type</th>
                      <th style={{ padding: "0.5rem" }}>Severity</th>
                      <th style={{ padding: "0.5rem" }}>Description</th>
                      <th style={{ padding: "0.5rem" }}>Action Required</th>
                    </tr>
                  </thead>
                  <tbody>
                    {alerts.alerts.map((alert, i) => (
                      <tr key={i} style={{ borderBottom: "1px solid var(--border)" }}>
                        <td style={{ padding: "0.5rem", fontWeight: 500 }}>{alert.alert_type}</td>
                        <td style={{ padding: "0.5rem" }}>{alert.severity}</td>
                        <td style={{ padding: "0.5rem" }}>{alert.description}</td>
                        <td style={{ padding: "0.5rem" }}>{alert.requires_action ? "Yes" : "No"}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              ) : (
                <EmptyState title="No outstanding alerts" description="No health alerts detected in the current period." />
              )
            ) : (
              <EmptyState title="No alert data" description="Unable to load health alerts." />
            )}
          </div>

          {/* Submit Feedback Form */}
          <div style={{ marginBottom: "1.5rem", padding: "1rem", background: "var(--surface)", border: "1px solid var(--border)", borderRadius: "var(--radius)" }}>
            <h3 style={{ marginBottom: "0.75rem" }}>Submit Human Feedback</h3>
            {submitSuccess && (
              <div
                style={{
                  marginBottom: "0.75rem",
                  padding: "0.5rem 0.75rem",
                  background: "var(--success-surface, var(--surface))",
                  color: "var(--success, var(--text))",
                  border: "1px solid var(--success, var(--border))",
                  borderRadius: "var(--radius)",
                  fontSize: "0.85rem",
                }}
              >
                {submitSuccess}
              </div>
            )}
            {submitError && (
              <ErrorMessage error={{ detail: submitError } as any} onRetry={() => {}} />
            )}
            <form onSubmit={handleSubmitFeedback} style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(180px, 1fr))", gap: "0.75rem" }}>
              <div style={{ display: "flex", flexDirection: "column", gap: "0.25rem" }}>
                <label style={{ fontSize: "0.8rem", color: "var(--text-muted)" }}>Candidate ID</label>
                <input
                  type="text"
                  value={fbCandidateId}
                  onChange={(e) => setFbCandidateId(e.target.value)}
                  placeholder="e.g. ba57c474-..."
                  style={{
                    padding: "0.5rem",
                    border: "1px solid var(--border)",
                    borderRadius: "var(--radius)",
                    background: "var(--background)",
                    color: "var(--text)",
                    fontSize: "0.85rem",
                  }}
                />
              </div>
              <div style={{ display: "flex", flexDirection: "column", gap: "0.25rem" }}>
                <label style={{ fontSize: "0.8rem", color: "var(--text-muted)" }}>Research Job ID</label>
                <input
                  type="text"
                  value={fbJobId}
                  onChange={(e) => setFbJobId(e.target.value)}
                  placeholder="e.g. 8a378f1a-..."
                  style={{
                    padding: "0.5rem",
                    border: "1px solid var(--border)",
                    borderRadius: "var(--radius)",
                    background: "var(--background)",
                    color: "var(--text)",
                    fontSize: "0.85rem",
                  }}
                />
              </div>
              <div style={{ display: "flex", flexDirection: "column", gap: "0.25rem" }}>
                <label style={{ fontSize: "0.8rem", color: "var(--text-muted)" }}>Feedback Reason</label>
                <select
                  value={fbReason}
                  onChange={(e) => setFbReason(e.target.value)}
                  style={{
                    padding: "0.5rem",
                    border: "1px solid var(--border)",
                    borderRadius: "var(--radius)",
                    background: "var(--background)",
                    color: "var(--text)",
                    fontSize: "0.85rem",
                  }}
                >
                  <option value="">Select a reason</option>
                  {Object.entries(FEEDBACK_REASONS).map(([key, label]) => (
                    <option key={key} value={key}>
                      {label}
                    </option>
                  ))}
                </select>
              </div>
              <div style={{ display: "flex", flexDirection: "column", gap: "0.25rem" }}>
                <label style={{ fontSize: "0.8rem", color: "var(--text-muted)" }}>Reason Detail (if "Other")</label>
                <input
                  type="text"
                  value={fbReasonOther}
                  onChange={(e) => setFbReasonOther(e.target.value)}
                  placeholder="Optional detail"
                  style={{
                    padding: "0.5rem",
                    border: "1px solid var(--border)",
                    borderRadius: "var(--radius)",
                    background: "var(--background)",
                    color: "var(--text)",
                    fontSize: "0.85rem",
                  }}
                />
              </div>
              <div style={{ display: "flex", flexDirection: "column", gap: "0.25rem" }}>
                <label style={{ fontSize: "0.8rem", color: "var(--text-muted)" }}>Review Decision</label>
                <select
                  value={fbDecision}
                  onChange={(e) => setFbDecision(e.target.value)}
                  style={{
                    padding: "0.5rem",
                    border: "1px solid var(--border)",
                    borderRadius: "var(--radius)",
                    background: "var(--background)",
                    color: "var(--text)",
                    fontSize: "0.85rem",
                  }}
                >
                  <option value="">Select decision</option>
                  <option value="approved">Approved</option>
                  <option value="rejected">Rejected</option>
                  <option value="further_research">Further Research</option>
                  <option value="pending">Pending</option>
                  <option value="source_restricted">Source Restricted</option>
                </select>
              </div>
              <Button
                type="submit"
                disabled={submitting || !fbCandidateId || !fbJobId || !fbReason || !fbDecision}
                variant="primary"
                style={{ fontSize: "0.85rem", padding: "0.5rem 1rem" }}
              >
                {submitting ? "Submitting…" : "Submit Feedback"}
              </Button>
            </form>
          </div>
        </>
      )}
    </section>
  );
}
