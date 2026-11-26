import { useState, useCallback } from "react";
import { listResearchCandidates, getSalesIntake, getSalesReadiness, getSalesGuardrails, createSalesSession, revokeSalesSession, getSalesContext } from "../api";
import type { ResearchCandidateRead, SalesOpportunityIntake, SalesReadinessGate, SalesCommercialGuardrails, SalesPreparationSessionRead } from "../api";

function badgeColor(state: string): string {
  switch (state) {
    case "INTERNAL_PREPARATION_ALLOWED":
      return "var(--success)";
    case "RESEARCH_CONTEXT_AVAILABLE":
      return "var(--accent)";
    case "FURTHER_RESEARCH_REQUIRED":
    case "HUMAN_REVIEW_REQUIRED":
      return "var(--warning, var(--text))";
    case "SOURCE_RESTRICTED":
      return "var(--warning, var(--text))";
    case "EXCLUDED":
      return "var(--danger)";
    default:
      return "var(--text)";
  }
}

export default function SalesExpert() {
  const [candidates, setCandidates] = useState<ResearchCandidateRead[]>([]);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [intake, setIntake] = useState<SalesOpportunityIntake | null>(null);
  const [readiness, setReadiness] = useState<SalesReadinessGate | null>(null);
  const [guardrails, setGuardrails] = useState<SalesCommercialGuardrails | null>(null);
  const [session, setSession] = useState<SalesPreparationSessionRead | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [sessionCreating, setSessionCreating] = useState(false);

  const loadCandidates = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await listResearchCandidates({ limit: 100 });
      setCandidates(res);
    } catch (e: any) {
      setError(e?.message ?? "Failed to load candidates");
    } finally {
      setLoading(false);
    }
  }, []);

  const loadIntake = useCallback(async (candidateId: string) => {
    setLoading(true);
    setError(null);
    setIntake(null);
    setReadiness(null);
    setSession(null);
    try {
      const [intakeData, readinessData, guardrailsData] = await Promise.all([
        getSalesIntake(candidateId),
        getSalesReadiness(candidateId),
        getSalesGuardrails(),
      ]);
      setIntake(intakeData);
      setReadiness(readinessData);
      setGuardrails(guardrailsData);
    } catch (e: any) {
      setError(e?.message ?? "Failed to load sales intake");
    } finally {
      setLoading(false);
    }
  }, []);

  const handleSelect = (id: string) => {
    setSelectedId(id);
    loadIntake(id);
  };

  const handleCreateSession = async () => {
    if (!intake) return;
    setSessionCreating(true);
    try {
      const ctx = await getSalesContext(intake.candidate_id);
      const sess = await createSalesSession({ sales_opportunity_context_id: ctx.sales_opportunity_context.id });
      setSession(sess);
    } catch (e: any) {
      setError(e?.message ?? "Failed to create session");
    } finally {
      setSessionCreating(false);
    }
  };

  const handleRevokeSession = async () => {
    if (!session) return;
    try {
      const revoked = await revokeSalesSession(session.id);
      setSession(revoked);
    } catch (e: any) {
      setError(e?.message ?? "Failed to revoke session");
    }
  };

  const reset = () => {
    setSelectedId(null);
    setIntake(null);
    setReadiness(null);
    setGuardrails(null);
    setSession(null);
    setError(null);
  };

  return (
    <div style={{ padding: "1rem" }}>
      <div style={{ background: "var(--surface)", border: "1px solid var(--warning, var(--border))", padding: "0.5rem 1rem", marginBottom: "1rem", borderRadius: "4px" }}>
        <strong style={{ color: "var(--warning, var(--text))" }}>INTERNAL SALES PREPARATION ONLY</strong>
        {" · "}SYNTHETIC DEMO — NOT REAL COMPANY DATA{" · "}
        <em>OUTREACH NOT AUTHORIZED</em>
      </div>

      <h2>AI Sales Expert — Sales Preparation</h2>

      {!selectedId ? (
        <div>
          <button onClick={loadCandidates} disabled={loading} style={{ marginBottom: "1rem" }}>
            {loading ? "Loading..." : "Load Candidates"}
          </button>
          {error && <div style={{ color: "var(--danger)", marginBottom: "1rem" }}>{error}</div>}
          {candidates.length === 0 && !loading && (
            <div style={{ color: "var(--text-muted)" }}>No candidates loaded. Click "Load Candidates" to begin.</div>
          )}
          {candidates.length > 0 && (
            <div style={{ overflowX: "auto" }}>
              <table style={{ width: "100%", borderCollapse: "collapse" }}>
                <thead>
                  <tr>
                    <th style={{ textAlign: "left", padding: "0.5rem", borderBottom: "1px solid var(--border)" }}>Company</th>
                    <th style={{ textAlign: "left", padding: "0.5rem", borderBottom: "1px solid var(--border)" }}>Status</th>
                    <th style={{ textAlign: "left", padding: "0.5rem", borderBottom: "1px solid var(--border)" }}>Action</th>
                  </tr>
                </thead>
                <tbody>
                  {candidates.map((c) => (
                    <tr key={c.id}>
                      <td style={{ padding: "0.5rem", borderBottom: "1px solid var(--border)" }}>{c.company_name}</td>
                      <td style={{ padding: "0.5rem", borderBottom: "1px solid var(--border)" }}>{c.research_status}</td>
                      <td style={{ padding: "0.5rem", borderBottom: "1px solid var(--border)" }}>
                        <button onClick={() => handleSelect(c.id)}>View Sales Context</button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      ) : (
        <div>
          <button onClick={reset} style={{ marginBottom: "1rem" }}>← Back to list</button>
          {loading && <div>Loading sales context...</div>}
          {error && <div style={{ color: "var(--danger)", marginBottom: "1rem" }}>{error}</div>}

          {intake && (
            <div>
              <h3>Sales Opportunity Intake</h3>
              <div style={{ marginBottom: "1rem" }}>
                <strong>Company:</strong> {intake.company_name}<br />
                <strong>Research Priority:</strong> {intake.research_priority ?? "UNKNOWN"}<br />
                <strong>Brief Schema Version:</strong> {intake.brief_schema_version}<br />
                <strong>Human Review Status:</strong> {intake.human_review_status ?? "UNKNOWN"}<br />
                <strong>Authorization Level:</strong> {intake.authorization_level}<br />
                <strong>Readiness State:</strong>{" "}
                <span style={{ color: readiness ? badgeColor(readiness.readiness_state) : "var(--text)", fontWeight: "bold" }}>
                  {readiness?.readiness_state ?? intake.readiness_state}
                </span>
              </div>

              {readiness && (
                <div style={{ marginBottom: "1rem", padding: "0.5rem", border: "1px solid var(--border)", borderRadius: "4px" }}>
                  <strong>Sales Readiness Gate</strong>
                  <div>State: <span style={{ color: badgeColor(readiness.readiness_state), fontWeight: "bold" }}>{readiness.readiness_state}</span></div>
                  <div>Authorization: {readiness.authorization_level}</div>
                  <div>CRM Import Approved: {readiness.crm_import_approved ? "Yes" : "No"}</div>
                  <div>CRM Import Grants Outreach: {readiness.crm_import_grants_outreach ? "Yes" : "No (always false)"}</div>
                  <div>Evidence IDs Preserved: {readiness.evidence_ids_preserved ? "Yes" : "No"}</div>
                  {readiness.blocking_reasons.length > 0 && (
                    <div style={{ marginTop: "0.5rem" }}>
                      <strong>Blocking Reasons:</strong>
                      <ul>{readiness.blocking_reasons.map((r, i) => <li key={i}>{r}</li>)}</ul>
                    </div>
                  )}
                  {readiness.missing_prerequisites.length > 0 && (
                    <div style={{ marginTop: "0.5rem" }}>
                      <strong>Missing Prerequisites:</strong>
                      <ul>{readiness.missing_prerequisites.map((r, i) => <li key={i}>{r}</li>)}</ul>
                    </div>
                  )}
                </div>
              )}

              {intake.business_need_hypotheses.length > 0 && (
                <div style={{ marginBottom: "1rem" }}>
                  <strong>Business Need Hypotheses (research — NOT confirmed):</strong>
                  <ul>
                    {intake.business_need_hypotheses.map((h, i) => (
                      <li key={i}>{String(h.hypothesis ?? h.proposed_need ?? JSON.stringify(h))}</li>
                    ))}
                  </ul>
                </div>
              )}

              {intake.buyer_role_hypotheses.length > 0 && (
                <div style={{ marginBottom: "1rem" }}>
                  <strong>Buyer Role Hypotheses (research — NOT confirmed):</strong>
                  <ul>
                    {intake.buyer_role_hypotheses.map((r, i) => (
                      <li key={i}>{String(r.role ?? r.role_hypothesis ?? JSON.stringify(r))}</li>
                    ))}
                  </ul>
                </div>
              )}

              {intake.suggested_discovery_questions.length > 0 && (
                <div style={{ marginBottom: "1rem" }}>
                  <strong>Suggested Discovery Questions:</strong>
                  <ul>
                    {intake.suggested_discovery_questions.map((q, i) => (
                      <li key={i}>{q}</li>
                    ))}
                  </ul>
                </div>
              )}

              {intake.missing_information.length > 0 && (
                <div style={{ marginBottom: "1rem" }}>
                  <strong>Missing Information (UNKNOWN):</strong>
                  <ul>
                    {intake.missing_information.map((m, i) => (
                      <li key={i}>{m}</li>
                    ))}
                  </ul>
                </div>
              )}

              {intake.identity_limitations.length > 0 && (
                <div style={{ marginBottom: "1rem" }}>
                  <strong>Identity Limitations:</strong>
                  <ul>
                    {intake.identity_limitations.map((l, i) => (
                      <li key={i}>{l}</li>
                    ))}
                  </ul>
                </div>
              )}

              {intake.screening_restrictions.length > 0 && (
                <div style={{ marginBottom: "1rem" }}>
                  <strong>Screening Restrictions:</strong>
                  <ul>
                    {intake.screening_restrictions.map((s, i) => (
                      <li key={i}>{s}</li>
                    ))}
                  </ul>
                </div>
              )}

              <div style={{ marginBottom: "1rem", padding: "0.5rem", border: "1px solid var(--border)", borderRadius: "4px" }}>
                <strong>Supporting Evidence IDs:</strong> {intake.supporting_evidence_ids.length > 0 ? intake.supporting_evidence_ids.join(", ") : "None"}
                <br />
                <strong>Contextual Evidence IDs:</strong> {intake.contextual_evidence_ids.length > 0 ? intake.contextual_evidence_ids.join(", ") : "None"}
              </div>

              <div style={{ marginBottom: "1rem" }}>
                <button onClick={handleCreateSession} disabled={sessionCreating || !!session} style={{ marginRight: "0.5rem" }}>
                  {sessionCreating ? "Creating..." : session ? "Session Created" : "Create Preparation Session"}
                </button>
                {session && (
                  <button onClick={handleRevokeSession} style={{ color: "var(--danger)" }}>
                    Revoke Session
                  </button>
                )}
              </div>

              {session && (
                <div style={{ padding: "0.5rem", border: "1px solid var(--border)", borderRadius: "4px", marginBottom: "1rem" }}>
                  <strong>Session State:</strong> {session.session_state}<br />
                  <strong>Session ID:</strong> {session.id}<br />
                  <strong>Policy Version:</strong> {session.sales_policy_version}<br />
                  <strong>Created:</strong> {new Date(session.created_at).toLocaleString()}
                </div>
              )}

              {guardrails && (
                <div style={{ padding: "0.5rem", border: "1px solid var(--border)", borderRadius: "4px" }}>
                  <strong>Commercial Guardrails (Internal Contract)</strong>
                  <div>Pricing Available: {guardrails.pricing_available ? "Yes" : "No (UNKNOWN)"}</div>
                  <div>Discount Authority: {guardrails.discount_authority}</div>
                  <div>Pricing Unknown: {guardrails.pricing_unknown ? "Yes" : "No"}</div>
                  <div>No Invented Quotations: {guardrails.no_invented_quotations ? "Yes" : "No"}</div>
                  <div>No Payment Execution: {guardrails.no_payment_execution ? "Yes" : "No"}</div>
                  <div>No Contract Execution: {guardrails.no_contract_execution ? "Yes" : "No"}</div>
                  <div style={{ marginTop: "0.5rem", fontSize: "0.85em", color: "var(--text-muted)" }}>{guardrails.note}</div>
                </div>
              )}
            </div>
          )}
        </div>
      )}
    </div>
  );
}