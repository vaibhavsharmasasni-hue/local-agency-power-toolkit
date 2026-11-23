import os
import os

pages_dir = r"D:\vam ai agency\frontend\src\pages"

# Remove all existing page files except App.tsx-related ones
for f in os.listdir(pages_dir):
    if f.endswith(".tsx") and f != "App.tsx":
        try:
            os.remove(os.path.join(pages_dir, f))
            print(f"Deleted: {f}")
        except Exception as e:
            print(f"Failed to delete {f}: {e}")

# Write CandidateDetails.tsx
candidate_details = r'''import { useCallback, useEffect, useRef, useState } from "react";
import { EmptyState } from "../components/EmptyState";
import { ErrorMessage } from "../components/ErrorMessage";
import { Loading } from "../components/Loading";
import { Button } from "../components/FormElements";
import {
  readResearchCandidate,
  listResearchEvidence,
  listResearchReviews,
  submitReviewDecision,
  importApprovedCandidate,
  type ResearchCandidateRead,
  type ResearchEvidenceRead,
  type ResearchReviewRead,
  type ResearchReviewCreate,
} from "../api";

export default function CandidateDetails({
  candidateId,
}: {
  candidateId: string;
}) {
  const [candidate, setCandidate] = useState<ResearchCandidateRead | null>(null);
  const [evidence, setEvidence] = useState<ResearchEvidenceRead[]>([]);
  const [reviews, setReviews] = useState<ResearchReviewRead[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<Error | null>(null);
  const [submitting, setSubmitting] = useState(false);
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
      setCandidate(c);
      setEvidence(ev.items);
      setReviews(rv.items);
    } catch (err) {
      if (err instanceof Error && err.name === "ApiError") {
        setError(err as unknown as Error);
      } else if (!ac.signal.aborted) {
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
  }, [candidateId]);

  const handleReviewDecision = async (decision: "approved" | "rejected", reason: string) => {
    setSubmitting(true);
    setError(null);
    try {
      await submitReviewDecision(candidateId, {
        reviewer_actor: "test-reviewer",
        decision,
        reason,
      });
      fetchData();
    } catch (err) {
      setError(err instanceof Error ? err : new Error(String(err)));
    } finally {
      setSubmitting(false);
    }
  };

  const handleImport = async () => {
    setSubmitting(true);
    setError(null);
    try {
      const result = await importApprovedCandidate(candidateId);
      setSubmitting(false);
      setError(null);
      alert(`Imported as CRM prospect: ${result.prospect_name} (${result.prospect_id})`);
      fetchData();
    } catch (err) {
      setError(err instanceof Error ? err : new Error(String(err)));
      setSubmitting(false);
    }
  };

  if (loading) {
    return (
      <section className="module">
        <h2>Candidate Details</h2>
        <Loading message="Loading candidate…" />
      </section>
    </section>
  );

  if (error) {
    return (
      <section className="module">
        <h2>Candidate Details</h2>
        <ErrorMessage error={error} onRetry={fetchData} />
      </section>
    </section>
  );

  if (!candidate) {
    return (
      <section className="module">
        <h2>Candidate Details</h2>
        <EmptyState
          title="Candidate not found."
          description="The candidate may have been deleted."
        />
      </section>
    );
  }

  const companyName = candidate.company_name;
  const companyWebsite = candidate.website ?? "—";
  const companyDomain = candidate.domain ?? "—";
  const companyIndustry = candidate.industry ?? "—";
  const companyLocation = [candidate.city, candidate.region].filter(Boolean).join(", ") || "—";
  const companyDataSource = candidate.data_source ?? "—";
  const companyVerificationStatus = candidate.verification_status;
  const companyConfidence = candidate.confidence ?? "—";
  const companyQualificationScore = candidate.qualification_score;
  const companyQualificationConfidence = candidate.qualification_confidence ?? "—";
  const companyBusinessDescription = candidate.business_description ?? "—";
  const companyPublishedServices = candidate.published_services ?? "—";

  return (
    <section className="module" style={{ marginBottom: "2rem" }}>
      <div style={{ display: "flex", alignItems: "baseline", gap: "0.5rem", marginBottom: "1rem" }}>
        <h2>Candidate: {companyName}</h2>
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
          <p style={{ color: "var(--text-muted)", fontSize: "0.875rem", margin: 0 }}>{companyDataSource}</p>
        </div>
        <div className="card">
          <h3 style={{ color: "var(--accent)", fontSize: "0.85rem", textTransform: "uppercase", letterSpacing: "0.05em", marginBottom: "0.5rem" }}>Verification</h3>
          <p style={{ color: "var(--text-muted)", fontSize: "0.875rem", fontWeight: 600, margin: 0 }}>{companyVerificationStatus}</p>
          <p style={{ color: "var(--text-muted)", fontSize: "0.875rem", margin: 0 }}>{companyConfidence}</p>
        </div>
        <div className="card">
          <h3 style={{ color: "var(--accent)", fontSize: "0.85rem", textTransform: "uppercase", letterSpacing: "0.05em", marginBottom: "0.5rem" }}>Qualification</h3>
          <p style={{ color: "var(--text-muted)", fontSize: "0.875rem", fontWeight: 600, margin: 0 }}>{companyQualificationScore}</p>
          <p style={{ color: "var(--text-muted)", fontSize: "0.875rem", margin: 0 }}>{companyQualificationConfidence}</p>
        </div>
      </div>

      <div className="card" style={{ marginBottom: "1.5rem" }}>
        <h3 style={{ color: "var(--accent)", fontSize: "0.85rem", textTransform: "uppercase", letterSpacing: "0.05em", marginBottom: "0.5rem" }}>Business Description</h3>
        <p style={{ color: "var(--text-muted)", fontSize: "0.875rem" }}>{companyBusinessDescription}</p>
        <h3 style={{ color: "var(--accent)", fontSize: "0.85rem", textTransform: "uppercase", letterSpacing: "0.05em", marginBottom: "0.5rem", marginTop: "1rem" }}>Published Services</h3>
        <p style={{ color: "var(--text-muted)", fontSize: "0.875rem" }}>{companyPublishedServices}</p>
      </div>

      <div className="card">
        <div style={{ display: "flex", alignItems: "baseline", gap: "0.5rem", marginBottom: "0.75rem" }}>
          <h3 style={{ color: "var(--accent)", fontSize: "0.85rem", textTransform: "uppercase", letterSpacing: "0.05em" }}>Evidence</h3>
        </div>
        {evidence.length === 0 ? (
          <p style={{ color: "var(--text-muted)", fontSize: "0.875rem" }}>{candidate.business_description ?? "No evidence records."}</p>
        ) : (
          <ul style={{ listStyle: "none", padding: 0, margin: 0 }}>
            {evidence.map((e) => (
              <li key={e.id} style={{ padding: "0.5rem 0", borderBottom: "1px solid var(--border)", fontSize: "0.875rem" }}>
                <p style={{ fontWeight: 600, margin: 0 }}>{e.fact_supported}</p>
                <p style={{ color: "var(--text-muted)", fontSize: "0.75rem", margin: 0 }}>{e.source_url}</p>
                <p style={{ color: "var(--text-muted)", fontSize: "0.75rem", margin: 0 }}">{e.confidence} confidence · {e.verification_outcome}</p>
              </li>
            ))}
          </ul>
        )}
      </div>

      <div className="card">
        <div style={{ display: "flex", alignItems: "baseline", gap: "0.5rem", marginBottom: "0.75rem" }}>
          <h3 style={{ color: "var(--accent)", fontSize: "0.85rem", textTransform: "uppercase", letterSpacing: "0.05em" }}>Human Review</h3>
        </div>
        {reviews.length === 0 ? (
          <p style={{ color: "var(--text-muted)", fontSize: "0.875rem" }}>{candidate.research_stage ?? "No reviews yet."}</p>
        ) : (
          <ul style={{ listStyle: "none", padding: 0, margin: 0 }}>
            {reviews.map((r) => (
              <li key={r.id} style={{ padding: "0.5rem 0", borderBottom: "1px solid var(--border)", fontSize: "0.875rem" }}>
                <p style={{ fontWeight: 600, margin: 0 }}>{r.decision}</p>
                <p style={{ color: "var(--text-muted)", fontSize: "0.75rem", margin: 0 }}">{r.reviewer_actor} · {r.reason}</p>
              </li>
            ))}
          </ul>
        )}
        <div style={{ marginTop: "1rem" }}>
          {candidate.research_stage !== "approved" && (
            <>
              <Button
                onClick={() => handleReviewDecision("approved", "Approved after review")}
                disabled={submitting}
                variant="primary"
              >
                Approve
              </Button>
              <Button
                onClick={() => handleReviewDecision("rejected", "Rejected after review")}
                disabled={submitting}
                variant="danger"
              >
                Reject
              </Button>
              <p style={{ color: "var(--text-muted)", fontSize: "0.8rem", marginTop: "0.5rem" }}>
                Approving imports this candidate as a CRM prospect company.
              </p>
            </>
          )}
          {candidate.research_stage === "approved" && (
            <>
              <p style={{ color: "var(--success)", fontSize: "0.875rem", fontWeight: 600, marginBottom: "0.5rem" }}>
                Approved — ready for CRM import
              </p>
              <Button
                onClick={handleImport}
                disabled={submitting || candidate.is_imported_to_crm}
                variant="primary"
                disabled={candidate.is_imported_to_crm}
              >
                {candidate.is_imported_to_crm ? "Already Imported" : "Import to CRM"}
              </Button>
            </>
          )}
        </div>
      </div>
    </section>
  );
}
'''

with open('D:\\vam ai agency\\frontend\\src\\pages\\CandidateDetails.tsx', 'w', encoding='utf-8') as f:
    f.write(content)
print("CandidateDetails.tsx written successfully")