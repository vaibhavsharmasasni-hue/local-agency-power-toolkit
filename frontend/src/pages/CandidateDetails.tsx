import { useCallback, useEffect, useRef, useState } from "react";
import { EmptyState } from "../components/EmptyState";
import { ErrorMessage } from "../components/ErrorMessage";
import { Loading } from "../components/Loading";
import { Button } from "../components/FormElements";
import {
  readResearchCandidate,
  listResearchEvidence,
  listResearchReviews,
  getCandidateDossier,
  getCandidateSourceTrust,
  getCandidateBusinessNeed,
  getCandidateBuyerRoles,
  getCandidateQualification,
  getCandidateScreening,
  getCandidateOpportunityPriority,
  getCandidateOpportunityBrief,
  type ResearchCandidateRead,
  type ResearchEvidenceRead,
  type ResearchReviewRead,
  type CompanyDossier,
  type SourceTrustAssessment,
  type BusinessNeedAssessment,
  type BuyerRoleAssessment,
  type QualificationAssessment,
  type ScreeningAssessment,
  type OpportunityPriorityResult,
  type OpportunityBriefResult,
} from "../api";

const DISPOSITION_COLOR: Record<string, string> = {
  HIGH_RESEARCH_PRIORITY: "var(--success)",
  STANDARD_RESEARCH_PRIORITY: "var(--accent)",
  FURTHER_EVIDENCE_REQUIRED: "var(--warning, var(--text))",
  HUMAN_REVIEW_REQUIRED: "var(--warning, var(--text))",
  EXCLUDED_BY_EXPLICIT_RULE: "var(--danger)",
  SOURCE_RESTRICTED: "var(--warning, var(--text))",
};

export default function CandidateDetails({
  candidateId,
  onBack,
}: {
  candidateId: string;
  onBack?: () => void;
}) {
  const [candidate, setCandidate] = useState<ResearchCandidateRead | null>(null);
  const [evidence, setEvidence] = useState<ResearchEvidenceRead[]>([]);
  const [reviews, setReviews] = useState<ResearchReviewRead[]>([]);
  const [dossier, setDossier] = useState<CompanyDossier | null>(null);
  const [sourceTrust, setSourceTrust] = useState<SourceTrustAssessment | null>(null);
  const [businessNeed, setBusinessNeed] = useState<BusinessNeedAssessment | null>(null);
  const [buyerRoles, setBuyerRoles] = useState<BuyerRoleAssessment | null>(null);
  const [qualification, setQualification] = useState<QualificationAssessment | null>(null);
  const [screening, setScreening] = useState<ScreeningAssessment | null>(null);
  const [priority, setPriority] = useState<OpportunityPriorityResult | null>(null);
  const [brief, setBrief] = useState<OpportunityBriefResult | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<Error | null>(null);
  const abortRef = useRef<AbortController | null>(null);

  const fetchData = useCallback(async () => {
    if (abortRef.current) abortRef.current.abort();
    const ac = new AbortController();
    abortRef.current = ac;
    setLoading(true);
    setError(null);
    try {
      const [c, ev, rv] = await Promise.all([
        readResearchCandidate(candidateId),
        listResearchEvidence(candidateId),
        listResearchReviews(candidateId),
      ]);
      if (ac.signal.aborted) return;
      setCandidate(c);
      setEvidence(ev);
      setReviews(rv);
      // Fetch dossier (optional; failure must not block the page).
      try {
        const d = await getCandidateDossier(candidateId);
        if (!ac.signal.aborted) setDossier(d);
      } catch {
        // dossier optional
      }
      // Fetch source-trust assessment (optional).
      try {
        const st = await getCandidateSourceTrust(candidateId);
        if (!ac.signal.aborted) setSourceTrust(st);
      } catch {
        // source-trust optional
      }
      // Fetch business-need hypotheses (optional).
      try {
        const bn = await getCandidateBusinessNeed(candidateId);
        if (!ac.signal.aborted) setBusinessNeed(bn);
      } catch {
        // business-need optional
      }
      // Fetch buyer-role mapping (optional).
      try {
        const br = await getCandidateBuyerRoles(candidateId);
        if (!ac.signal.aborted) setBuyerRoles(br);
      } catch {
        // buyer-roles optional
      }
      // Fetch multi-dimensional qualification (optional).
      try {
        const q = await getCandidateQualification(candidateId);
        if (!ac.signal.aborted) setQualification(q);
      } catch {
        // qualification optional
      }
      // Fetch negative screening (optional).
      try {
        const sc = await getCandidateScreening(candidateId);
        if (!ac.signal.aborted) setScreening(sc);
      } catch {
        // screening optional
      }
      // Fetch opportunity priority (optional).
      try {
        const p = await getCandidateOpportunityPriority(candidateId);
        if (!ac.signal.aborted) setPriority(p);
      } catch {
        // priority optional
      }
      // Fetch AI Opportunity Brief (optional).
      try {
        const b = await getCandidateOpportunityBrief(candidateId);
        if (!ac.signal.aborted) setBrief(b);
      } catch {
        // brief optional
      }
    } catch (err) {
      if (ac.signal.aborted) return;
      if (err instanceof Error && err.name === "ApiError") {
        setError(err as unknown as Error);
      } else {
        setError(err instanceof Error ? err : new Error(String(err)));
      }
    } finally {
      if (!ac.signal.aborted) setLoading(false);
    }
  }, [candidateId]);

  useEffect(() => {
    fetchData();
    return () => {
      if (abortRef.current) abortRef.current.abort();
    };
  }, [fetchData]);

  const header = (
    <div style={{ display: "flex", alignItems: "baseline", gap: "0.75rem", marginBottom: "1rem" }}>
      <h2>Candidate Details</h2>
      {onBack && (
        <Button onClick={onBack} variant="secondary" style={{ marginLeft: "auto" }}>
          Back to candidates
        </Button>
      )}
    </div>
  );

  if (loading) {
    return (
      <section className="module">
        {header}
        <Loading message="Loading candidate…" />
      </section>
    );
  }

  if (error) {
    return (
      <section className="module">
        {header}
        <ErrorMessage error={error} onRetry={fetchData} />
      </section>
    );
  }

  if (!candidate) {
    return (
      <section className="module">
        {header}
        <EmptyState
          title="Candidate not found."
          description="The candidate may have been deleted or is outside the current tenant scope."
        />
      </section>
    );
  }

  const companyName = candidate.company_name;
  const companyWebsite = candidate.website ?? "—";
  const companyDomain = candidate.domain ?? "—";
  const companyIndustry = candidate.industry ?? "—";
  const companyLocation = [candidate.city, candidate.region].filter(Boolean).join(", ") || "—";
  const companyVerificationStatus = candidate.verification_status;
  const companyQualificationScore = candidate.qualification_score;
  const companyQualificationExplanation = candidate.qualification_explanation ?? "No explanation recorded.";
  const researchStatus = candidate.research_status;

  const icp = candidate.icp_assessment as
    | { fit?: string; reasons?: string[]; exclusions?: string[]; missing_evidence?: string[]; exclusion?: string; decision?: string }
    | null
    | undefined;
  const icpFit = icp?.fit ?? null;
  const icpReasons = icp?.reasons ?? [];
  const icpExclusions = icp?.exclusions ?? [];
  const icpMissing = icp?.missing_evidence ?? [];
  const icpExclusion = icp?.exclusion ?? null;
  const icpDecision = icp?.decision ?? null;
  const fitColor =
    icpFit === "MATCH" ? "var(--success)" : icpFit === "MISMATCH" ? "var(--danger)" : "var(--text-muted)";

  return (
    <section className="module" style={{ marginBottom: "2rem" }}>
      {header}

      <div style={{ display: "flex", alignItems: "baseline", gap: "0.5rem", marginBottom: "1rem", flexWrap: "wrap" }}>
        <h3 style={{ margin: 0 }}>{companyName}</h3>
        {candidate.data_source === "SYNTHETIC_FIXTURE" && (
          <span style={{ color: "var(--warning, var(--text))", fontSize: "0.8rem", fontWeight: 700, padding: "0.2rem 0.5rem", border: "1px solid var(--warning, var(--border))", borderRadius: "var(--radius)" }}>
            SYNTHETIC DEMO — NOT REAL BUSINESS LEADS
          </span>
        )}
        {candidate.is_duplicate && (
          <span style={{ color: "var(--danger)", fontSize: "0.85rem", fontWeight: 600, padding: "0.2rem 0.5rem", border: "1px solid var(--danger)", borderRadius: "var(--radius)" }}>
            Duplicate of {candidate.duplicate_of}
          </span>
        )}
      </div>

      <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(200px, 1fr))", gap: "1rem", marginBottom: "1.5rem" }}>
        <div className="card">
          <h3 style={{ color: "var(--accent)", fontSize: "0.85rem", textTransform: "uppercase", letterSpacing: "0.05em", marginBottom: "0.5rem" }}>Identity</h3>
          <p style={{ color: "var(--text-muted)", fontSize: "0.875rem", margin: 0 }}>{companyName}</p>
          <p style={{ color: "var(--text-muted)", fontSize: "0.875rem", margin: 0 }}>{companyWebsite}</p>
          <p style={{ color: "var(--text-muted)", fontSize: "0.875rem", margin: 0 }}>{companyDomain}</p>
        </div>
        <div className="card">
          <h3 style={{ color: "var(--accent)", fontSize: "0.85rem", textTransform: "uppercase", letterSpacing: "0.05em", marginBottom: "0.5rem" }}>Classification</h3>
          <p style={{ color: "var(--text-muted)", fontSize: "0.875rem", margin: 0 }}>{companyIndustry}</p>
          <p style={{ color: "var(--text-muted)", fontSize: "0.875rem", margin: 0 }}>{companyLocation}</p>
          <p style={{ color: "var(--text-muted)", fontSize: "0.875rem", margin: 0 }}>Source: {candidate.data_source ?? "—"}</p>
        </div>
        <div className="card">
          <h3 style={{ color: "var(--accent)", fontSize: "0.85rem", textTransform: "uppercase", letterSpacing: "0.05em", marginBottom: "0.5rem" }}>Verification</h3>
          <p style={{ color: "var(--text-muted)", fontSize: "0.875rem", fontWeight: 600, margin: 0 }}>{companyVerificationStatus}</p>
          <p style={{ color: "var(--text-muted)", fontSize: "0.875rem", margin: 0 }}>Research stage: {researchStatus}</p>
        </div>
        <div className="card">
          <h3 style={{ color: "var(--accent)", fontSize: "0.85rem", textTransform: "uppercase", letterSpacing: "0.05em", marginBottom: "0.5rem" }}>Qualification</h3>
          <p style={{ color: "var(--text-muted)", fontSize: "0.875rem", fontWeight: 600, margin: 0 }}>Score: {companyQualificationScore} / 100</p>
        </div>
      </div>

      <div className="card" style={{ marginBottom: "1.5rem" }}>
        <h3 style={{ color: "var(--accent)", fontSize: "0.85rem", textTransform: "uppercase", letterSpacing: "0.05em", marginBottom: "0.75rem" }}>Qualification Explanation</h3>
        <p style={{ color: "var(--text-muted)", fontSize: "0.875rem", margin: 0, whiteSpace: "pre-wrap" }}>{companyQualificationExplanation}</p>
      </div>

      {icpFit && (
        <div className="card" style={{ marginBottom: "1.5rem" }}>
          <h3 style={{ color: "var(--accent)", fontSize: "0.85rem", textTransform: "uppercase", letterSpacing: "0.05em", marginBottom: "0.75rem" }}>
            ICP Fit Assessment
          </h3>
          <p style={{ color: fitColor, fontSize: "0.95rem", fontWeight: 700, margin: "0 0 0.5rem" }}>
            {icpFit}
          </p>
          {icpExclusion && (
            <p style={{ fontSize: "0.85rem", margin: "0 0 0.5rem" }}>
              Exclusion clearance:{" "}
              <span style={{
                fontWeight: 700,
                color: icpExclusion === "BLOCKED" ? "var(--danger)" : icpExclusion === "CLEAR" ? "var(--success)" : "var(--text-muted)",
              }}>{icpExclusion}</span>
            </p>
          )}
          {icpDecision && (
            <p style={{ fontSize: "0.85rem", margin: "0 0 0.5rem" }}>
              Research decision:{" "}
              <span style={{ fontWeight: 700, color: "var(--accent)" }}>{icpDecision}</span>
            </p>
          )}
          {icpReasons.map((r, i) => (
            <p key={i} style={{ color: "var(--text-muted)", fontSize: "0.8rem", margin: "0.15rem 0" }}>{r}</p>
          ))}
          {icpExclusions.length > 0 && (
            <p style={{ color: "var(--danger)", fontSize: "0.8rem", marginTop: "0.4rem" }}>
              Excluded by: {icpExclusions.join(", ")}
            </p>
          )}
          {icpMissing.length > 0 && (
            <p style={{ color: "var(--text-muted)", fontSize: "0.8rem", marginTop: "0.4rem" }}>
              UNKNOWN (insufficient evidence): {icpMissing.join(", ")}
            </p>
          )}
          <p style={{ color: "var(--text-muted)", fontSize: "0.75rem", marginTop: "0.5rem", fontStyle: "italic" }}>
            ICP fit is distinct from buying intent, source confidence, and outreach eligibility.
          </p>
        </div>
      )}

      {dossier && (
        <div className="card" style={{ marginBottom: "1.5rem" }}>
          <h3 style={{ color: "var(--accent)", fontSize: "0.85rem", textTransform: "uppercase", letterSpacing: "0.05em", marginBottom: "0.75rem" }}>
            Company Intelligence Dossier
          </h3>
          <p style={{ color: "var(--warning, var(--text))", fontSize: "0.8rem", fontWeight: 700, margin: "0 0 0.75rem" }}>
            SYNTHETIC DEMO — NOT REAL COMPANY DATA
          </p>
          <p style={{ fontSize: "0.85rem", margin: "0 0 0.5rem" }}>
            <strong>Observed names:</strong>{" "}
            {dossier.identity.observed_names.map((n) => n.fact).join(" · ") || "—"}
          </p>
          <p style={{ fontSize: "0.85rem", margin: "0 0 0.5rem" }}>
            <strong>Registration IDs:</strong>{" "}
            {dossier.identity.registration_identifiers.join(", ") || "—"} ·{" "}
            <strong>Sources:</strong> {dossier.identity.source_ids.join(", ") || "—"}
          </p>
          <p style={{ fontSize: "0.85rem", margin: "0 0 0.5rem" }}>
            <strong>Coverage:</strong> {Math.round(dossier.coverage.coverage_ratio * 100)}% ·{" "}
            <strong>Freshness:</strong> {dossier.freshness.status}
            {dossier.freshness.observation_date ? ` (${dossier.freshness.observation_date})` : " (observation date unknown)"}
          </p>
          {dossier.further_verification_needs.length > 0 && (
            <p style={{ fontSize: "0.8rem", color: "var(--text-muted)", margin: "0.25rem 0 0" }}>
              <strong>Further verification:</strong> {dossier.further_verification_needs.join("; ")}
            </p>
          )}
          <p style={{ color: "var(--text-muted)", fontSize: "0.75rem", marginTop: "0.5rem", fontStyle: "italic" }}>
            Dossier facts are derived from stored evidence only; no buying intent, revenue, or contact data is inferred.
          </p>
        </div>
      )}

      {sourceTrust && (
        <div className="card" style={{ marginBottom: "1.5rem" }}>
          <h3 style={{ color: "var(--accent)", fontSize: "0.85rem", textTransform: "uppercase", letterSpacing: "0.05em", marginBottom: "0.75rem" }}>
            Source Trust &amp; Freshness
          </h3>
          <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(200px, 1fr))", gap: "0.75rem" }}>
            <div>
              <p style={{ fontSize: "0.8rem", color: "var(--text-muted)", margin: 0 }}>Source governance</p>
              <p style={{ fontSize: "0.85rem", fontWeight: 600, margin: 0 }}>{sourceTrust.governance.status}</p>
              <p style={{ fontSize: "0.75rem", color: "var(--text-muted)", margin: 0 }}>
                Sources: {sourceTrust.governance.source_ids.join(", ") || "—"}
              </p>
              <p style={{ fontSize: "0.75rem", color: "var(--text-muted)", margin: 0 }}>
                Live access: {sourceTrust.governance.live_sources.length > 0 ? "present" : "BLOCKED"}
              </p>
            </div>
            <div>
              <p style={{ fontSize: "0.8rem", color: "var(--text-muted)", margin: 0 }}>Evidence quality</p>
              <p style={{ fontSize: "0.85rem", fontWeight: 600, margin: 0 }}>{sourceTrust.evidence_quality.status}</p>
              <p style={{ fontSize: "0.75rem", color: "var(--text-muted)", margin: 0 }}>
                {sourceTrust.evidence_quality.corroborating_sources} corroborating source(s)
              </p>
            </div>
            <div>
              <p style={{ fontSize: "0.8rem", color: "var(--text-muted)", margin: 0 }}>Freshness</p>
              <p style={{ fontSize: "0.85rem", fontWeight: 600, margin: 0 }}>{sourceTrust.freshness.status}</p>
              <p style={{ fontSize: "0.75rem", color: "var(--text-muted)", margin: 0 }}>
                Observed: {sourceTrust.freshness.observation_date ?? "UNKNOWN"}
              </p>
              <p style={{ fontSize: "0.75rem", color: "var(--text-muted)", margin: 0 }}>
                Imported: {sourceTrust.freshness.import_date ?? "—"}
              </p>
            </div>
            <div>
              <p style={{ fontSize: "0.8rem", color: "var(--text-muted)", margin: 0 }}>Relationships</p>
              <p style={{ fontSize: "0.85rem", fontWeight: 600, margin: 0 }}>
                {sourceTrust.relationships.conflicting_observations ? "CONFLICTED" : sourceTrust.relationships.duplicate_observations ? "DUPLICATE" : "OK"}
              </p>
              <p style={{ fontSize: "0.75rem", color: "var(--text-muted)", margin: 0 }}>
                {sourceTrust.relationships.note}
              </p>
            </div>
          </div>
          {sourceTrust.evidence_quality.corroborating_sources >= 2 && (
            <p style={{ color: "var(--warning, var(--text))", fontSize: "0.8rem", marginTop: "0.75rem", fontStyle: "italic" }}>
              SYNTHETIC CROSS-SOURCE AGREEMENT — fixtures agree, but real-world independence is NOT established.
            </p>
          )}
          <p style={{ color: "var(--text-muted)", fontSize: "0.75rem", marginTop: "0.5rem", fontStyle: "italic" }}>
            Source trust is distinct from ICP fit, evidence confidence, and buying intent. No outreach permission is granted.
          </p>
        </div>
      )}

      {businessNeed && businessNeed.hypotheses.length > 0 && (
        <div className="card" style={{ marginBottom: "1.5rem" }}>
          <h3 style={{ color: "var(--accent)", fontSize: "0.85rem", textTransform: "uppercase", letterSpacing: "0.05em", marginBottom: "0.75rem" }}>
            Possible Business Need Hypotheses
          </h3>
          <p style={{ color: "var(--warning, var(--text))", fontSize: "0.8rem", fontWeight: 700, margin: "0 0 0.75rem" }}>
            SYNTHETIC DEMO — NOT REAL COMPANY DATA
          </p>
          {businessNeed.hypotheses.map((h) => (
            <div key={h.hypothesis_id} style={{ padding: "0.5rem 0", borderBottom: "1px solid var(--border)" }}>
              <p style={{ fontWeight: 600, margin: 0 }}>
                {h.client_service} · <span style={{ color: "var(--accent)" }}>{h.status}</span>
              </p>
              <p style={{ color: "var(--text-muted)", fontSize: "0.85rem", margin: "0.2rem 0" }}>{h.proposed_need}</p>
              <p style={{ color: "var(--text-muted)", fontSize: "0.75rem", margin: "0.2rem 0" }}>
                Reasoning: {h.reasoning}
              </p>
              <p style={{ color: "var(--text-muted)", fontSize: "0.75rem", margin: "0.2rem 0" }}>
                Missing: {h.missing_information.join(", ")}
              </p>
              <p style={{ color: "var(--text-muted)", fontSize: "0.75rem", margin: "0.2rem 0", fontStyle: "italic" }}>
                {h.note}
              </p>
            </div>
          ))}
          <p style={{ color: "var(--text-muted)", fontSize: "0.75rem", marginTop: "0.5rem", fontStyle: "italic" }}>
            Hypotheses are grounded in evidence matched to your approved services. They are NOT confirmed demand, buying intent, or outreach permission.
          </p>
        </div>
      )}

      {buyerRoles && buyerRoles.roles.length > 0 && (
        <div className="card" style={{ marginBottom: "1.5rem" }}>
          <h3 style={{ color: "var(--accent)", fontSize: "0.85rem", textTransform: "uppercase", letterSpacing: "0.05em", marginBottom: "0.75rem" }}>
            Buyer Role Mapping
          </h3>
          <p style={{ color: "var(--warning, var(--text))", fontSize: "0.8rem", fontWeight: 700, margin: "0 0 0.75rem" }}>
            SYNTHETIC DEMO — ROLE HYPOTHESIS
          </p>
          {buyerRoles.roles.map((r) => (
            <div key={r.role_id} style={{ padding: "0.5rem 0", borderBottom: "1px solid var(--border)" }}>
              <p style={{ fontWeight: 600, margin: 0 }}>
                {r.suggested_role} · <span style={{ color: "var(--accent)" }}>{r.verification_status}</span>
              </p>
              <p style={{ color: "var(--text-muted)", fontSize: "0.8rem", margin: "0.2rem 0" }}>{r.rationale}</p>
              <p style={{ color: "var(--text-muted)", fontSize: "0.75rem", margin: "0.2rem 0" }}>
                Missing: {r.missing_information.join(", ")}
              </p>
            </div>
          ))}
          <p style={{ color: "var(--text-muted)", fontSize: "0.75rem", marginTop: "0.5rem", fontStyle: "italic" }}>
            Roles are hypotheses to investigate — NOT verified people, contacts, or buying authority. No outreach permission.
          </p>
        </div>
      )}

      {qualification && (
        <div className="card" style={{ marginBottom: "1.5rem" }}>
          <h3 style={{ color: "var(--accent)", fontSize: "0.85rem", textTransform: "uppercase", letterSpacing: "0.05em", marginBottom: "0.75rem" }}>
            Multi-Dimensional Qualification
          </h3>
          <p style={{ color: "var(--warning, var(--text))", fontSize: "0.8rem", fontWeight: 700, margin: "0 0 0.75rem" }}>
            RESEARCH QUALIFICATION ONLY — NOT VERIFIED BUYING INTENT
          </p>
          <p style={{ fontSize: "0.9rem", margin: "0 0 0.75rem" }}>
            Disposition: <span style={{ fontWeight: 700, color: "var(--accent)" }}>{qualification.disposition}</span>
          </p>
          {Object.entries(qualification.dimensions).map(([key, dim]) => (
            <div key={key} style={{ padding: "0.4rem 0", borderBottom: "1px solid var(--border)" }}>
              <p style={{ margin: 0, fontSize: "0.85rem" }}>
                <strong>{key}</strong>: <span style={{ color: "var(--accent)" }}>{(dim as { status?: string }).status ?? "—"}</span>
              </p>
            </div>
          ))}
          <p style={{ color: "var(--text-muted)", fontSize: "0.75rem", marginTop: "0.5rem", fontStyle: "italic" }}>
            Outreach eligibility: NOT GRANTED. Qualification is not buying intent. Synthetic fixtures are NOT real market data.
          </p>
        </div>
      )}

      {screening && (
        <div className="card" style={{ marginBottom: "1.5rem" }}>
          <h3 style={{ color: "var(--accent)", fontSize: "0.85rem", textTransform: "uppercase", letterSpacing: "0.05em", marginBottom: "0.75rem" }}>
            Negative Screening &amp; Exclusions
          </h3>
          <p style={{ fontSize: "0.9rem", margin: "0 0 0.5rem" }}>
            Disposition:{" "}
            <span style={{
              fontWeight: 700,
              color: screening.disposition === "EXCLUDED_BY_EXPLICIT_RULE" ? "var(--danger)"
                : screening.disposition === "REQUIRES_HUMAN_REVIEW" ? "var(--warning, var(--text))"
                : "var(--accent)",
            }}>{screening.disposition}</span>
          </p>
          {screening.rules.length === 0 ? (
            <p style={{ color: "var(--text-muted)", fontSize: "0.85rem" }}>No screening rules triggered.</p>
          ) : (
            screening.rules.map((r) => (
              <div key={r.rule_id} style={{ padding: "0.4rem 0", borderBottom: "1px solid var(--border)" }}>
                <p style={{ margin: 0, fontSize: "0.85rem" }}>
                  <strong>{r.category}</strong> · {r.severity} · {r.status}
                </p>
                <p style={{ color: "var(--text-muted)", fontSize: "0.8rem", margin: "0.15rem 0" }}>{r.fact}</p>
              </div>
            ))
          )}
          <p style={{ color: "var(--text-muted)", fontSize: "0.75rem", marginTop: "0.5rem", fontStyle: "italic" }}>
            RESEARCH SCREENING ONLY — UNKNOWN is not a rejection. Outreach NOT AUTHORIZED. Synthetic fixtures are NOT real market data.
          </p>
        </div>
      )}

      {priority && (
        <div className="card" style={{ marginBottom: "1.5rem" }}>
          <h3 style={{ color: "var(--accent)", fontSize: "0.85rem", textTransform: "uppercase", letterSpacing: "0.05em", marginBottom: "0.75rem" }}>
            Research Priority (Stage 13)
          </h3>
          <p style={{ color: "var(--warning, var(--text))", fontSize: "0.8rem", fontWeight: 700, margin: "0 0 0.75rem" }}>
            RESEARCH PRIORITY ONLY — OUTREACH NOT AUTHORIZED
          </p>
          <p style={{ fontSize: "0.9rem", margin: "0 0 0.5rem" }}>
            Disposition:{" "}
            <span style={{ fontWeight: 700, color: DISPOSITION_COLOR[priority.priority_disposition] }}>
              {priority.priority_disposition.replace(/_/g, " ")}
            </span>
          </p>
          {priority.priority_policy_version && (
            <p style={{ fontSize: "0.8rem", color: "var(--text-muted)", margin: "0 0 0.5rem" }}>
              Policy version: {priority.priority_policy_version}
            </p>
          )}
          {priority.positive_contributing_factors.length > 0 && (
            <>
              <p style={{ fontSize: "0.85rem", margin: "0.5rem 0 0.25rem", color: "var(--text-muted)", fontWeight: 600 }}>Positive factors</p>
              <ul style={{ margin: 0, paddingLeft: "1.2rem", fontSize: "0.85rem" }}>
                {priority.positive_contributing_factors.map((f, i) => (
                  <li key={i} style={{ marginBottom: "0.15rem" }}>{f}</li>
                ))}
              </ul>
            </>
          )}
          {priority.blocking_factors.length > 0 && (
            <>
              <p style={{ fontSize: "0.85rem", margin: "0.5rem 0 0.25rem", color: "var(--text-muted)", fontWeight: 600 }}>Blocking factors</p>
              <ul style={{ margin: 0, paddingLeft: "1.2rem", fontSize: "0.85rem" }}>
                {priority.blocking_factors.map((f, i) => (
                  <li key={i} style={{ marginBottom: "0.15rem" }}>{f}</li>
                ))}
              </ul>
            </>
          )}
          {priority.missing_information.length > 0 && (
            <>
              <p style={{ fontSize: "0.85rem", margin: "0.5rem 0 0.25rem", color: "var(--text-muted)", fontWeight: 600 }}>Missing information</p>
              <ul style={{ margin: 0, paddingLeft: "1.2rem", fontSize: "0.85rem" }}>
                {priority.missing_information.map((m, i) => (
                  <li key={i} style={{ marginBottom: "0.15rem" }}>{m}</li>
                ))}
              </ul>
            </>
          )}
          {priority.identity_limitations.length > 0 && (
            <>
              <p style={{ fontSize: "0.85rem", margin: "0.5rem 0 0.25rem", color: "var(--text-muted)", fontWeight: 600 }}>Identity limitations</p>
              <ul style={{ margin: 0, paddingLeft: "1.2rem", fontSize: "0.85rem" }}>
                {priority.identity_limitations.map((l, i) => (
                  <li key={i} style={{ marginBottom: "0.15rem" }}>{l}</li>
                ))}
              </ul>
            </>
          )}
          <p style={{ fontSize: "0.85rem", margin: "0.5rem 0 0.25rem", color: "var(--text-muted)", fontWeight: 600 }}>
            Suggested next research action
          </p>
          <p style={{ margin: 0, fontSize: "0.85rem", whiteSpace: "pre-wrap" }}>{priority.suggested_next_research_action}</p>
          {priority.supporting_evidence_record_ids.length > 0 && (
            <p style={{ fontSize: "0.8rem", color: "var(--text-muted)", margin: "0.4rem 0 0" }}>
              <strong>Supporting evidence record IDs:</strong> {priority.supporting_evidence_record_ids.join(", ")}
            </p>
          )}
          <p style={{ color: "var(--text-muted)", fontSize: "0.75rem", marginTop: "0.5rem", fontStyle: "italic" }}>
            {priority.note}
          </p>
        </div>
      )}

      {brief && (
        <div className="card" style={{ marginBottom: "1.5rem" }}>
          <h3 style={{ color: "var(--accent)", fontSize: "0.85rem", textTransform: "uppercase", letterSpacing: "0.05em", marginBottom: "0.75rem" }}>
            AI Opportunity Brief (Stage 14)
          </h3>
          <p style={{ color: "var(--warning, var(--text))", fontSize: "0.8rem", fontWeight: 700, margin: "0 0 0.75rem" }}>
            AI OPPORTUNITY BRIEF — OUTREACH NOT AUTHORIZED ({brief.authorization_level})
          </p>
          <p style={{ fontSize: "0.9rem", margin: "0 0 0.5rem" }}>
            Disposition:{" "}
            <span style={{
              fontWeight: 700,
              color: brief.brief_disposition === "EXCLUDED" ? "var(--danger)"
                : brief.brief_disposition === "SOURCE_RESTRICTED" || brief.brief_disposition === "HUMAN_REVIEW_REQUIRED" || brief.brief_disposition === "FURTHER_EVIDENCE_REQUIRED" ? "var(--warning, var(--text))"
                : "var(--success)",
            }}>{brief.brief_disposition.replace(/_/g, " ")}</span>
          </p>
          {brief.brief_policy_version && (
            <p style={{ fontSize: "0.8rem", color: "var(--text-muted)", margin: "0 0 0.5rem" }}>
              Policy version: {brief.brief_policy_version}
            </p>
          )}
          <p style={{ fontSize: "0.85rem", margin: "0 0 0.75rem", whiteSpace: "pre-wrap" }}>
            <strong>Reasoning:</strong> {brief.disposition_reasoning}
          </p>
          {brief.observed_facts.length > 0 && (
            <>
              <p style={{ fontSize: "0.85rem", margin: "0.5rem 0 0.25rem", color: "var(--text-muted)", fontWeight: 600 }}>Observed facts ({brief.observed_facts.length})</p>
              <ul style={{ margin: 0, paddingLeft: "1.2rem", fontSize: "0.85rem" }}>
                {brief.observed_facts.map((f, i) => (
                  <li key={i} style={{ marginBottom: "0.15rem" }}>
                    {f.fact}{" "}
                    <span style={{ fontSize: "0.75rem", color: "var(--text-muted)" }}>(evidence {f.evidence_id}, {f.source_url})</span>
                  </li>
                ))}
              </ul>
            </>
          )}
          {brief.source_claims.length > 0 && (
            <>
              <p style={{ fontSize: "0.85rem", margin: "0.5rem 0 0.25rem", color: "var(--text-muted)", fontWeight: 600 }}>Source claims (unverified) ({brief.source_claims.length})</p>
              <ul style={{ margin: 0, paddingLeft: "1.2rem", fontSize: "0.85rem" }}>
                {brief.source_claims.map((c, i) => (
                  <li key={i} style={{ marginBottom: "0.15rem" }}>
                    {c.fact}{" "}
                    <span style={{ fontSize: "0.75rem", color: "var(--text-muted)" }}>(evidence {c.evidence_id}, {c.verification_outcome})</span>
                  </li>
                ))}
              </ul>
            </>
          )}
          {brief.business_need_hypotheses.length > 0 && (
            <>
              <p style={{ fontSize: "0.85rem", margin: "0.5rem 0 0.25rem", color: "var(--text-muted)", fontWeight: 600 }}>Business need hypotheses</p>
              <ul style={{ margin: 0, paddingLeft: "1.2rem", fontSize: "0.85rem" }}>
                {brief.business_need_hypotheses.map((h, i) => (
                  <li key={i} style={{ marginBottom: "0.15rem" }}>
                    {h.proposed_need}{" "}
                    <span style={{ fontSize: "0.75rem", color: "var(--text-muted)" }}>(service: {h.client_service}, status: {h.status})</span>
                  </li>
                ))}
              </ul>
            </>
          )}
          {brief.role_hypotheses.length > 0 && (
            <>
              <p style={{ fontSize: "0.85rem", margin: "0.5rem 0 0.25rem", color: "var(--text-muted)", fontWeight: 600 }}>Buyer role hypotheses</p>
              <ul style={{ margin: 0, paddingLeft: "1.2rem", fontSize: "0.85rem" }}>
                {brief.role_hypotheses.map((r, i) => (
                  <li key={i} style={{ marginBottom: "0.15rem" }}>
                    {r.suggested_role}{" "}
                    <span style={{ fontSize: "0.75rem", color: "var(--text-muted)" }}>(category: {r.role_category}, status: {r.verification_status})</span>
                  </li>
                ))}
              </ul>
            </>
          )}
          {brief.discovery_questions.length > 0 && (
            <>
              <p style={{ fontSize: "0.85rem", margin: "0.5rem 0 0.25rem", color: "var(--text-muted)", fontWeight: 600 }}>Suggested discovery questions</p>
              <ul style={{ margin: 0, paddingLeft: "1.2rem", fontSize: "0.85rem" }}>
                {brief.discovery_questions.map((q, i) => (
                  <li key={i} style={{ marginBottom: "0.15rem" }}>{q.question}</li>
                ))}
              </ul>
            </>
          )}
          {brief.missing_information.length > 0 && (
            <>
              <p style={{ fontSize: "0.85rem", margin: "0.5rem 0 0.25rem", color: "var(--text-muted)", fontWeight: 600 }}>Missing information</p>
              <ul style={{ margin: 0, paddingLeft: "1.2rem", fontSize: "0.85rem" }}>
                {brief.missing_information.map((m, i) => (
                  <li key={i} style={{ marginBottom: "0.15rem" }}>{m}</li>
                ))}
              </ul>
            </>
          )}
          {brief.blocking_factors.length > 0 && (
            <>
              <p style={{ fontSize: "0.85rem", margin: "0.5rem 0 0.25rem", color: "var(--text-muted)", fontWeight: 600 }}>Blocking factors</p>
              <ul style={{ margin: 0, paddingLeft: "1.2rem", fontSize: "0.85rem" }}>
                {brief.blocking_factors.map((f, i) => (
                  <li key={i} style={{ marginBottom: "0.15rem" }}>{f}</li>
                ))}
              </ul>
            </>
          )}
          <p style={{ fontSize: "0.85rem", margin: "0.5rem 0 0.25rem", color: "var(--text-muted)", fontWeight: 600 }}>
            Suggested next action
          </p>
          <p style={{ margin: 0, fontSize: "0.85rem", whiteSpace: "pre-wrap" }}>{brief.suggested_next_action}</p>
          {brief.evidence_lineage.length > 0 && (
            <p style={{ fontSize: "0.8rem", color: "var(--text-muted)", margin: "0.4rem 0 0" }}>
              <strong>Evidence lineage:</strong> {brief.evidence_lineage.length} record(s) traceable to ResearchEvidence PKs.
            </p>
          )}
          <p style={{ color: "var(--text-muted)", fontSize: "0.75rem", marginTop: "0.5rem", fontStyle: "italic" }}>
            {brief.note}
          </p>
        </div>
      )}

      <div className="card" style={{ marginBottom: "1.5rem" }}>
        <h3 style={{ color: "var(--accent)", fontSize: "0.85rem", textTransform: "uppercase", letterSpacing: "0.05em", marginBottom: "0.75rem" }}>Evidence</h3>
        {evidence.length === 0 ? (
          <p style={{ color: "var(--text-muted)", fontSize: "0.875rem" }}>
            {candidate.business_description ?? "No evidence records stored for this candidate."}
          </p>
        ) : (
          <ul style={{ listStyle: "none", padding: 0, margin: 0 }}>
            {evidence.map((e) => {
              const observed = e.observation_timestamp
                ? new Date(e.observation_timestamp).toLocaleString()
                : "—";
              return (
                <li key={e.id} style={{ padding: "0.5rem 0", borderBottom: "1px solid var(--border)", fontSize: "0.875rem" }}>
                  <p style={{ fontWeight: 600, margin: 0 }}>{e.fact_supported}</p>
                  <p style={{ color: "var(--text-muted)", fontSize: "0.75rem", margin: 0 }}>{e.source_url}</p>
                  <p style={{ color: "var(--text-muted)", fontSize: "0.75rem", margin: 0 }}>
                    {e.confidence ?? "unknown"} confidence · {e.verification_outcome ?? "unverified"} · observed {observed}
                  </p>
                </li>
              );
            })}
          </ul>
        )}
      </div>

      <div className="card" style={{ marginBottom: "1.5rem" }}>
        <h3 style={{ color: "var(--accent)", fontSize: "0.85rem", textTransform: "uppercase", letterSpacing: "0.05em", marginBottom: "0.75rem" }}>Human Review</h3>
        {reviews.length === 0 ? (
          <p style={{ color: "var(--text-muted)", fontSize: "0.875rem" }}>
            No review decisions recorded yet. Current research stage: {researchStatus}.
          </p>
        ) : (
          <ul style={{ listStyle: "none", padding: 0, margin: 0 }}>
            {reviews.map((r) => {
              const when = r.created_at ? new Date(r.created_at).toLocaleString() : "—";
              return (
                <li key={r.id} style={{ padding: "0.5rem 0", borderBottom: "1px solid var(--border)", fontSize: "0.875rem" }}>
                  <p style={{ fontWeight: 600, margin: 0 }}>{r.decision}</p>
                  <p style={{ color: "var(--text-muted)", fontSize: "0.75rem", margin: 0 }}>
                    {r.reviewer_actor} · {r.reason ?? "no reason"} · {when}
                  </p>
                </li>
              );
            })}
          </ul>
        )}
        <div style={{ marginTop: "1rem", padding: "0.75rem", background: "var(--surface)", border: "1px solid var(--border)", borderRadius: "var(--radius)" }}>
          <p style={{ margin: 0, fontSize: "0.85rem", color: "var(--text-muted)" }}>
            Approval and CRM import require an authenticated authorized reviewer.
            These actions are disabled because trusted reviewer authentication is
            not configured in this environment.
          </p>
          <div style={{ marginTop: "0.5rem", display: "flex", gap: "0.5rem" }}>
            <Button disabled variant="primary">Approve</Button>
            <Button disabled variant="danger">Reject</Button>
            <Button disabled variant="secondary">
              {candidate.is_imported_to_crm ? "Already imported" : "Import to CRM"}
            </Button>
          </div>
        </div>
      </div>
    </section>
  );
}