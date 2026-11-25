import { useCallback, useEffect, useRef, useState } from "react";
import { EmptyState } from "../components/EmptyState";
import { ErrorMessage } from "../components/ErrorMessage";
import { Loading } from "../components/Loading";
import { Button, FormInput, FormTextarea } from "../components/FormElements";
import {
  listResearchCandidates,
  submitReviewDecision,
  getReviewState,
  approveForHandoff,
  expireApproval,
  revokeApproval,
  loginReviewer,
  logoutReviewer,
  getCurrentReviewer,
  importApprovedCandidate,
  type ReviewerInfo,
  type ResearchCandidateRead,
  type ReviewStateResponse,
  type ReviewDecisionRequest,
  type ApproveForHandoffRequest,
  type RevokeApprovalRequest,
  REVIEW_STATE,
} from "../api";

export default function HumanReview({
  onSelect,
}: {
  onSelect?: (candidateId: string) => void;
}) {
  const [items, setItems] = useState<ResearchCandidateRead[]>([]);
  const [reviewStates, setReviewStates] = useState<Map<string, ReviewStateResponse>>(new Map());
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<Error | null>(null);
  const [submitting, setSubmitting] = useState<Set<string>>(new Set());

  const [reviewer, setReviewer] = useState<ReviewerInfo | null>(null);
  const [authChecked, setAuthChecked] = useState(false);
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [authError, setAuthError] = useState<string | null>(null);
  const [authBusy, setAuthBusy] = useState(false);

  const [note, setNote] = useState("");
  const [success, setSuccess] = useState<string | null>(null);

  const abortRef = useRef<AbortController | null>(null);

  const isSubmitting = (id: string) => submitting.has(id);

  const fetchData = useCallback(async () => {
    if (abortRef.current) abortRef.current.abort();
    const ac = new AbortController();
    abortRef.current = ac;
    setLoading(true);
    setError(null);
    try {
      const res = await listResearchCandidates({ limit: 50, offset: 0 });
      if (ac.signal.aborted) return;
      const reviewReady = res.filter(
        (c) => c.research_status === "review_ready" || c.research_status === "qualified"
      );
      setItems(reviewReady);

      // Fetch review state for each candidate.
      const states = new Map<string, ReviewStateResponse>();
      for (const c of reviewReady) {
        if (ac.signal.aborted) break;
        try {
          const state = await getReviewState(c.id);
          if (!ac.signal.aborted) states.set(c.id, state);
        } catch {
          // State fetch is non-fatal; continue with other candidates.
        }
      }
      if (!ac.signal.aborted) setReviewStates(states);
    } catch (err) {
      if (ac.signal.aborted) return;
      setError(err instanceof Error ? err : new Error(String(err)));
    } finally {
      if (!ac.signal.aborted) setLoading(false);
    }
  }, []);

  const checkAuth = useCallback(async () => {
    const current = await getCurrentReviewer();
    setReviewer(current);
    setAuthChecked(true);
    if (current) fetchData();
  }, [fetchData]);

  useEffect(() => {
    checkAuth();
    return () => {
      if (abortRef.current) abortRef.current.abort();
    };
  }, [checkAuth]);

  const handleLogin = async (e: React.FormEvent) => {
    e.preventDefault();
    setAuthBusy(true);
    setAuthError(null);
    setSuccess(null);
    try {
      const info = await loginReviewer(username.trim(), password);
      setReviewer({
        username: info.username,
        role: info.role,
        permissions: info.permissions,
      });
      setPassword("");
      fetchData();
    } catch (err) {
      setAuthError(err instanceof Error ? err.message : String(err));
    } finally {
      setAuthBusy(false);
    }
  };

  const handleLogout = async () => {
    setAuthBusy(true);
    try {
      await logoutReviewer();
      setReviewer(null);
      setItems([]);
      setReviewStates(new Map());
    } catch {
      // ignore
    } finally {
      setAuthBusy(false);
    }
  };

  const canReview = !!reviewer?.permissions.includes("REVIEW_CANDIDATE");

  const handleDecision = async (
    candidateId: string,
    decision: "approved" | "rejected" | "pending" | "further_research" | "source_restricted"
  ) => {
    if (!canReview) return;
    setSubmitting((prev) => new Set(prev).add(candidateId));
    setError(null);
    setSuccess(null);
    try {
      const req: ReviewDecisionRequest = {
        decision,
        reason: note.trim() || undefined,
      };
      await submitReviewDecision(candidateId, req);
      setItems((prev) => prev.filter((c) => c.id !== candidateId));
      setReviewStates((prev) => {
        const next = new Map(prev);
        next.delete(candidateId);
        return next;
      });
      setNote("");
      setSuccess(`Decision recorded: ${decision}.`);
    } catch (err) {
      setError(err instanceof Error ? err : new Error(String(err)));
    } finally {
      setSubmitting((prev) => {
        const next = new Set(prev);
        next.delete(candidateId);
        return next;
      });
    }
  };

  const handleApproveForHandoff = async (candidateId: string) => {
    if (!canReview) return;
    setSubmitting((prev) => new Set(prev).add(candidateId));
    setError(null);
    setSuccess(null);
    try {
      const req: ApproveForHandoffRequest = {
        idempotency_key: `handoff-${candidateId}-${Date.now()}`,
      };
      const result = await approveForHandoff(candidateId, req);
      setReviewStates((prev) => {
        const next = new Map(prev);
        next.set(candidateId, result);
        return next;
      });
      setSuccess(`Approved for CRM handoff. State: ${result.review_state}.`);
    } catch (err) {
      setError(err instanceof Error ? err : new Error(String(err)));
    } finally {
      setSubmitting((prev) => {
        const next = new Set(prev);
        next.delete(candidateId);
        return next;
      });
    }
  };

  const handleExpireApproval = async (candidateId: string) => {
    if (!canReview) return;
    setSubmitting((prev) => new Set(prev).add(candidateId));
    setError(null);
    setSuccess(null);
    try {
      const result = await expireApproval(candidateId);
      setReviewStates((prev) => {
        const next = new Map(prev);
        next.set(candidateId, result);
        return next;
      });
      setSuccess(`Approval expired. State: ${result.review_state}.`);
    } catch (err) {
      setError(err instanceof Error ? err : new Error(String(err)));
    } finally {
      setSubmitting((prev) => {
        const next = new Set(prev);
        next.delete(candidateId);
        return next;
      });
    }
  };

  const handleRevokeApproval = async (candidateId: string) => {
    if (!canReview) return;
    setSubmitting((prev) => new Set(prev).add(candidateId));
    setError(null);
    setSuccess(null);
    try {
      const req: RevokeApprovalRequest = {
        reason: note.trim() || "Approval revoked by reviewer.",
      };
      const result = await revokeApproval(candidateId, req);
      setReviewStates((prev) => {
        const next = new Map(prev);
        next.set(candidateId, result);
        return next;
      });
      setNote("");
      setSuccess(`Approval revoked. State: ${result.review_state}.`);
    } catch (err) {
      setError(err instanceof Error ? err : new Error(String(err)));
    } finally {
      setSubmitting((prev) => {
        const next = new Set(prev);
        next.delete(candidateId);
        return next;
      });
    }
  };

  const handleImportToCrm = async (candidateId: string) => {
    if (!canReview) return;
    setSubmitting((prev) => new Set(prev).add(candidateId));
    setError(null);
    setSuccess(null);
    try {
      const result = await importApprovedCandidate(candidateId);
      setReviewStates((prev) => {
        const next = new Map(prev);
        next.set(candidateId, {
          ...next.get(candidateId)!,
          review_state: "HANDOFF_COMPLETED",
          is_imported_to_crm: true,
          crm_prospect_id: result.prospect_id,
        });
        return next;
      });
      setSuccess(`Imported to CRM: ${result.prospect_name} (verification: ${result.verification_status}).`);
    } catch (err) {
      setError(err instanceof Error ? err : new Error(String(err)));
    } finally {
      setSubmitting((prev) => {
        const next = new Set(prev);
        next.delete(candidateId);
        return next;
      });
    }
  };

  const stateFor = (candidateId: string): ReviewStateResponse | undefined =>
    reviewStates.get(candidateId);

  const stateColor = (state: string): string => {
    switch (state) {
      case REVIEW_STATE.APPROVED_FOR_HANDOFF:
        return "var(--accent)";
      case REVIEW_STATE.HANDOFF_COMPLETED:
        return "var(--success)";
      case REVIEW_STATE.HANDOFF_FAILED:
        return "var(--danger)";
      case REVIEW_STATE.APPROVAL_EXPIRED:
      case REVIEW_STATE.APPROVAL_REVOKED:
        return "var(--warning, var(--text))";
      case REVIEW_STATE.FURTHER_RESEARCH_REQUIRED:
        return "var(--warning, var(--text))";
      case REVIEW_STATE.REJECTED:
        return "var(--danger)";
      case REVIEW_STATE.SOURCE_RESTRICTED:
        return "var(--warning, var(--text))";
      default:
        return "var(--text-muted)";
    }
  };

  const signInCard = (
    <div className="card" style={{ marginBottom: "1.25rem" }}>
      <h3 style={{ marginBottom: "0.75rem" }}>Reviewer sign-in</h3>
      <form onSubmit={handleLogin}>
        <FormInput
          id="reviewer-username"
          label="Username"
          value={username}
          onChange={(e) => setUsername(e.target.value)}
        />
        <FormInput
          id="reviewer-password"
          label="Password"
          type="password"
          value={password}
          onChange={(e) => setPassword(e.target.value)}
        />
        {authError && (
          <p role="alert" style={{ color: "var(--danger)", fontSize: "0.85rem", marginBottom: "0.75rem" }}>
            {authError}
          </p>
        )}
        <Button type="submit" disabled={authBusy} variant="primary">
          {authBusy ? "Signing in…" : "Sign in"}
        </Button>
      </form>
    </div>
  );

  return (
    <section className="module" style={{ marginBottom: "2rem" }}>
      <div style={{ display: "flex", alignItems: "baseline", gap: "1rem", marginBottom: "1rem" }}>
        <h2>Human Review</h2>
        {reviewer && (
          <span style={{ marginLeft: "auto", fontSize: "0.85rem", color: "var(--text-muted)" }}>
            {reviewer.username} ({reviewer.role}) ·{" "}
            <button
              type="button"
              onClick={handleLogout}
              className="btn"
              style={{ color: "var(--accent)", border: "none", cursor: "pointer" }}
            >
              Logout
            </button>
          </span>
        )}
      </div>

      {!authChecked && <Loading message="Checking session…" />}

      {authChecked && !reviewer && signInCard}

      {authChecked && reviewer && (
        <>
          <p style={{ color: "var(--text-muted)", marginBottom: "1rem" }}>
            Candidates at a review-ready stage. Approval and CRM import require
            the appropriate reviewer permissions. Decisions are persisted with
            your reviewer identity and a timestamp. All transitions are audited.
          </p>

          {success && (
            <div role="status" style={{ marginBottom: "1rem", padding: "0.6rem 0.85rem", border: "1px solid var(--success)", borderRadius: "var(--radius)" }}>
              <span style={{ color: "var(--success)" }}>{success}</span>
            </div>
          )}

          <FormTextarea
            id="review-note"
            label="Review note (optional)"
            value={note}
            onChange={(e) => setNote(e.target.value)}
            rows={2}
          />

          {loading && <Loading message="Loading reviews…" />}
          {error && <ErrorMessage error={error} onRetry={fetchData} />}

          {!loading && !error && items.length === 0 && (
            <EmptyState
              title="No pending reviews."
              description="No candidates are currently at a review-ready stage."
              actionLabel="View Candidates"
              onAction={() => onSelect?.("__list__")}
            />
          )}

          {!loading && !error && items.length > 0 && (
            <table style={{ width: "100%", borderCollapse: "collapse" }}>
              <thead>
                <tr style={{ textAlign: "left", color: "var(--text-muted)", fontSize: "0.85rem", borderBottom: "1px solid var(--border)" }}>
                  <th style={{ padding: "0.75rem" }}>Company</th>
                  <th style={{ padding: "0.75rem" }}>Review State</th>
                  <th style={{ padding: "0.75rem" }}>Stage</th>
                  <th style={{ padding: "0.75rem" }}>Score</th>
                  <th style={{ padding: "0.75rem" }}>Actions</th>
                </tr>
              </thead>
              <tbody>
                {items.map((c) => {
                  const state = stateFor(c.id);
                  const reviewState = state?.review_state ?? c.research_status;
                  const isTerminal =
                    reviewState === REVIEW_STATE.REJECTED ||
                    reviewState === REVIEW_STATE.HANDOFF_COMPLETED ||
                    reviewState === REVIEW_STATE.HANDOFF_FAILED;
                  const isImported = state?.is_imported_to_crm ?? c.is_imported_to_crm;
                  const explanation = c.qualification_explanation ?? "No explanation recorded.";
                  return (
                    <tr key={c.id} style={{ borderBottom: "1px solid var(--border)" }}>
                      <td style={{ padding: "0.75rem", color: "var(--text)", fontWeight: 500 }}>{c.company_name}</td>
                      <td style={{ padding: "0.75rem", color: stateColor(reviewState), fontWeight: 600, fontSize: "0.85rem" }}>
                        {reviewState.replace(/_/g, " ")}
                      </td>
                      <td style={{ padding: "0.75rem", color: "var(--text-muted)" }}>{c.research_status}</td>
                      <td style={{ padding: "0.75rem", color: "var(--text-muted)" }} title={explanation}>
                        {c.qualification_score}
                      </td>
                      <td style={{ padding: "0.75rem" }}>
                        <div style={{ display: "flex", gap: "0.5rem", flexWrap: "wrap" }}>
                          <Button
                            onClick={() => onSelect?.(c.id)}
                            variant="secondary"
                            style={{ fontSize: "0.8rem", padding: "0.4rem 0.8rem" }}
                          >
                            View details
                          </Button>
                          {canReview && !isSubmitting(c.id) && (
                            <>
                              {!isTerminal && reviewState !== REVIEW_STATE.SOURCE_RESTRICTED && (
                                <Button
                                  disabled={reviewState === REVIEW_STATE.HANDOFF_COMPLETED || isImported}
                                  onClick={() => handleDecision(c.id, "approved")}
                                  variant="primary"
                                  style={{ fontSize: "0.8rem", padding: "0.4rem 0.8rem" }}
                                >
                                  Approve
                                </Button>
                              )}
                              {!isTerminal && (
                                <Button
                                  disabled={reviewState === REVIEW_STATE.HANDOFF_COMPLETED || isImported}
                                  onClick={() => handleDecision(c.id, "rejected")}
                                  variant="danger"
                                  style={{ fontSize: "0.8rem", padding: "0.4rem 0.8rem" }}
                                >
                                  Reject
                                </Button>
                              )}
                              {!isTerminal && reviewState !== REVIEW_STATE.SOURCE_RESTRICTED && (
                                <Button
                                  onClick={() => handleDecision(c.id, "further_research")}
                                  variant="secondary"
                                  style={{ fontSize: "0.8rem", padding: "0.4rem 0.8rem" }}
                                >
                                  Further Research
                                </Button>
                              )}
                              {reviewState === REVIEW_STATE.APPROVED_FOR_HANDOFF && !isImported && (
                                <Button
                                  onClick={() => handleApproveForHandoff(c.id)}
                                  variant="primary"
                                  style={{ fontSize: "0.8rem", padding: "0.4rem 0.8rem", background: "var(--success)" }}
                                >
                                  Approve for Handoff
                                </Button>
                              )}
                              {reviewState === REVIEW_STATE.APPROVED_FOR_HANDOFF && !isImported && (
                                <Button
                                  onClick={() => handleExpireApproval(c.id)}
                                  variant="danger"
                                  style={{ fontSize: "0.8rem", padding: "0.4rem 0.8rem" }}
                                >
                                  Expire Approval
                                </Button>
                              )}
                              {(reviewState === REVIEW_STATE.APPROVED_FOR_HANDOFF ||
                                reviewState === REVIEW_STATE.APPROVAL_EXPIRED ||
                                reviewState === REVIEW_STATE.APPROVAL_REVOKED) && (
                                <Button
                                  onClick={() => handleRevokeApproval(c.id)}
                                  variant="secondary"
                                  style={{ fontSize: "0.8rem", padding: "0.4rem 0.8rem" }}
                                >
                                  Revoke Approval
                                </Button>
                              )}
                              {reviewState === REVIEW_STATE.HANDOFF_COMPLETED && !isImported && (
                                <Button
                                  onClick={() => handleImportToCrm(c.id)}
                                  variant="secondary"
                                  style={{ fontSize: "0.8rem", padding: "0.4rem 0.8rem" }}
                                >
                                  Import to CRM
                                </Button>
                              )}
                            </>
                          )}
                        </div>
                      </td>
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
