import { useCallback, useEffect, useRef, useState } from "react";
import { EmptyState } from "../components/EmptyState";
import { ErrorMessage } from "../components/ErrorMessage";
import { Loading } from "../components/Loading";
import { Button } from "../components/FormElements";
import {
  listResearchCandidates,
  submitReviewDecision,
  importApprovedCandidate,
  type ResearchCandidateRead,
} from "../api";

export default function HumanReview() {
  const [items, setItems] = useState<ResearchCandidateRead[]>([]);
  const [total, setTotal] = useState(0);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<Error | null>(null);
  const [offset, setOffset] = useState(0);
  const limit = 20;
  const abortRef = useRef<AbortController | null>(null);

  const fetchData = useCallback(async () => {
    if (abortRef.current) abortRef.current.abort();
    const ac = new AbortController();
    abortRef.current = ac;
    setLoading(true);
    setError(null);
    try {
      const res = await listResearchCandidates({
        limit,
        offset,
        research_job_id: "",
      });
      // Filter to review_ready candidates only
      const reviewReady = res.items.filter((c) => c.research_stage === "review_ready");
      setItems(reviewReady);
      setTotal(reviewReady.length);
    } catch (err) {
      if (err instanceof Error && err.name === "ApiError") {
        setError(err as unknown as Error);
      } else if (!ac.signal.aborted) {
        setError(err instanceof Error ? err : new Error(String(err)));
      }
    } finally {
      if (!ac.signal.aborted) setLoading(false);
    }
  }, [limit, offset]);

  useEffect(() => {
    fetchData();
    return () => {
      if (abortRef.current) abortRef.current.abort();
    };
  }, [fetchData]);

  const handleApprove = async (candidateId: string) => {
    setSubmitting(true);
    setError(null);
    try {
      await submitReviewDecision(candidateId, {
        reviewer_actor: "test-reviewer",
        decision: "approved",
        reason: "Approved after review",
      });
      setItems((prev) => prev.filter((c) => c.id !== candidateId));
    } catch (err) {
      setError(err instanceof Error ? err : new Error(String(err)));
    } finally {
      setSubmitting(false);
    }
  };

  const handleReject = async (candidateId: string) => {
    setSubmitting(true);
    setError(null);
    try {
      await submitReviewDecision(candidateId, {
        reviewer_actor: "test-reviewer",
        decision: "rejected",
        reason: "Rejected after review",
      });
      setItems((prev) => prev.filter((c) => c.id !== candidateId));
    } catch (err) {
      setError(err instanceof Error ? err : new Error(String(err)));
    } finally {
      setSubmitting(false);
    }
  };

  const handleImport = async (candidateId: string) => {
    setSubmitting(true);
    setError(null);
    try {
      await importApprovedCandidate(candidateId);
      setItems((prev) => prev.filter((c) => c.id !== candidateId));
    } catch (err) {
      setError(err instanceof Error ? err : new Error(String(err)));
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <section className="module" style={{ marginBottom: "2rem" }}>
      <h2>Human Review</h2>
      <p style={{ color: "var(--text-muted)", marginBottom: "1rem" }}>
        Review candidates that have passed automated qualification. Approve
        candidates to import them as CRM prospects, or reject them if they don't
        meet your criteria.
      </p>

      {loading && <Loading message="Loading reviews…" />}

      {!loading && error && (
        <ErrorMessage error={error} onRetry={fetchData} />
      )}

      {!loading && !error && items.length === 0 && (
        <EmptyState
          title="No pending reviews."
          description="All candidates have been reviewed, or no candidates are ready for review yet."
          actionLabel="View Candidates"
          onAction={() => window.location.hash = "#/research-candidates"}
        />
      )}

      {!loading && !error && items.length > 0 && (
        <table style={{ width: "100%", borderCollapse: "collapse" }}>
          <thead>
            <tr style={{ textAlign: "left", color: "var(--text-muted)", fontSize: "0.85rem", borderBottom: "1px solid var(--border)" }}>
              <th style={{ padding: "0.75rem" }}>Company</th>
              <th style={{ padding: "0.75rem" }}>Industry</th>
              <th style={{ padding: "0.75rem" }}>Stage</th>
              <th style={{ padding: "0.75rem" }}>Qualification</th>
              <th style={{ padding: "0.75rem" }}>Actions</th>
            </tr>
          </thead>
          <tbody>
            {items.map((c) => (
              <tr key={c.id} style={{ borderBottom: "1px solid var(--border)" }}>
                <td style={{ padding: "0.75rem", color: "var(--text)", fontWeight: 500 }}>{c.company_name}</td>
                <td style={{ padding: "0.75rem", color: "var(--text-muted)" }}>{c.industry ?? "—"}</td>
                <td style={{ padding: "0.75rem", color: "var(--text-muted)" }}>{c.research_stage}</td>
                <td style={{ padding: "0.75rem", color: "var(--text-muted)" }}>{c.qualification_score}</td>
                <td style={{ padding: "0.75rem" }}>
                  <div style={{ display: "flex", gap: "0.5rem" }}>
                    <Button
                      onClick={() => handleApprove(c.id)}
                      disabled={submitting}
                      variant="primary"
                      style={{ fontSize: "0.8rem", padding: "0.4rem 0.8rem" }}
                    >
                      Approve
                    </Button>
                    <Button
                      onClick={() => handleReject(c.id)}
                      disabled={submitting}
                      variant="danger"
                      style={{ fontSize: "0.8rem", padding: "0.4rem 0.8rem" }}
                    >
                      Reject
                    </Button>
                  </div>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </section>
  );
}
