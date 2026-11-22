import { useCallback, useEffect, useRef, useState } from "react";
import { EmptyState } from "../components/EmptyState";
import { ErrorMessage } from "../components/ErrorMessage";
import { Loading } from "../components/Loading";
import { FormInput, FormSelect, Button } from "../components/FormElements";
import {
  listLeads,
  createLead,
  updateLeadStage,
  type LeadRead,
  type LeadCreate,
  type ApiError,
} from "../api";

const INITIAL_FORM: LeadCreate = {
  prospect_company_id: "",
  contact_id: "",
  source: "manual",
  qualification_score: 0,
  qualification_reasoning: "",
  lead_stage: "new",
  verification_status: "unverified",
  contact_eligibility: "UNKNOWN",
  assigned_agent: "",
};

const ALLOWED_LEAD_STAGES = ["new", "qualified", "contacted", "converted", "lost"];

export default function Leads() {
  const [items, setItems] = useState<LeadRead[]>([]);
  const [total, setTotal] = useState(0);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<ApiError | null>(null);
  const [form, setForm] = useState<LeadCreate>({ ...INITIAL_FORM });
  const [submitting, setSubmitting] = useState(false);
  const [showForm, setShowForm] = useState(false);
  const [offset, setOffset] = useState(0);
  const limit = 20;
  const [filterStage, setFilterStage] = useState<string | undefined>();
  const abortRef = useRef<AbortController | null>(null);
  const formRef = useRef<HTMLDivElement>(null);

  // Scroll the create form into view when it opens so it is visible
  // on small screens where it may render below the fold.
  useEffect(() => {
    if (showForm && formRef.current) {
      formRef.current.scrollIntoView({ behavior: "smooth", block: "start" });
    }
  }, [showForm]);

  const fetchData = useCallback(async () => {
    if (abortRef.current) abortRef.current.abort();
    const ac = new AbortController();
    abortRef.current = ac;
    setLoading(true);
    setError(null);
    try {
      const res = await listLeads({
        limit,
        offset,
        lead_stage: filterStage,
      });
      setItems(res.items);
      setTotal(res.total);
    } catch (err) {
      if (err instanceof Error && err.name === "ApiError") {
        setError(err as unknown as ApiError);
      } else if (!ac.signal.aborted) {
        setError({ detail: String(err), status: 0 } as ApiError);
      }
    } finally {
      if (!ac.signal.aborted) setLoading(false);
    }
  }, [limit, offset, filterStage]);

  useEffect(() => {
    fetchData();
    return () => {
      if (abortRef.current) abortRef.current.abort();
    };
  }, [fetchData]);

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault();
    setSubmitting(true);
    setError(null);
    try {
      const created = await createLead({
        ...form,
        qualification_score: Number(form.qualification_score) || 0,
        contact_id: form.contact_id ?? null,
      });
      setItems((prev: LeadRead[]) => [created, ...prev]);
      setTotal((t: number) => t + 1);
      setForm({ ...INITIAL_FORM });
      setShowForm(false);
    } catch (err) {
      if (err instanceof Error && err.name === "ApiError") {
        setError(err as unknown as ApiError);
      } else {
        setError({ detail: String(err), status: 0 } as ApiError);
      }
    } finally {
      setSubmitting(false);
    }
  };

  const handleChange =
    (field: keyof LeadCreate) =>
    (e: React.ChangeEvent<HTMLInputElement | HTMLSelectElement>) => {
      setForm((prev: LeadCreate) => ({
        ...prev,
        [field]: e.target.value,
      }));
    };

  const handleScoreChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    setForm((prev: LeadCreate) => ({
      ...prev,
      qualification_score: Number(e.target.value) || 0,
    }));
  };

  const handleStageChange = async (leadId: string, currentStage: string) => {
    const nextStage = window.prompt(
      `Change lead stage from "${currentStage}". Allowed: ${ALLOWED_LEAD_STAGES.join(", ")}`,
      currentStage
    );
    if (!nextStage || !ALLOWED_LEAD_STAGES.includes(nextStage)) return;

    setLoading(true);
    setError(null);
    try {
      const updated = await updateLeadStage(leadId, nextStage);
      setItems((prev: LeadRead[]) =>
        prev.map((item) => (item.id === leadId ? updated : item))
      );
    } catch (err) {
      if (err instanceof Error && err.name === "ApiError") {
        setError(err as unknown as ApiError);
      } else {
        setError({ detail: String(err), status: 0 } as ApiError);
      }
    } finally {
      setLoading(false);
    }
  };

  const loadMore = () => {
    if (loading || items.length >= total) return;
    setOffset((p: number) => p + limit);
  };

  return (
    <>
      <section className="module" style={{ marginBottom: "2rem" }}>
        <h2>Leads</h2>
        <p style={{ color: "var(--text-muted)", marginBottom: "1rem" }}>
          Leads linked to prospect companies and contacts. Update lead stages
          through validated API operations.
        </p>

        {loading && <Loading message="Fetching leads…" />}

        {!loading && error && (
          <ErrorMessage error={error} onRetry={fetchData} />
        )}

        {!loading && !error && items.length === 0 && (
          <EmptyState
            title="No leads have been created yet."
            description="Create your first lead linked to an existing prospect company and contact."
            actionLabel="Add lead"
            onAction={() => setShowForm(true)}
          />
        )}

        {!loading && !error && items.length > 0 && (
          <>
            <div style={{ display: "flex", gap: "1rem", marginBottom: "1rem", flexWrap: "wrap", alignItems: "center" }}>
              <FormSelect
                id="lead_stage"
                label="Filter by lead stage"
                value={filterStage ?? ""}
                onChange={(e) => setFilterStage(e.target.value || undefined)}
                options={[
                  { label: "All", value: "" },
                  ...ALLOWED_LEAD_STAGES.map((s) => ({ label: s, value: s })),
                ]}
              />
              <Button onClick={() => setShowForm(true)}>Add lead</Button>
            </div>

            <table style={{ width: "100%", borderCollapse: "collapse" }}>
              <thead>
                <tr style={{ textAlign: "left", color: "var(--text-muted)", fontSize: "0.85rem", borderBottom: "1px solid var(--border)" }}>
                  <th style={{ padding: "0.75rem" }}>Prospect ID</th>
                  <th style={{ padding: "0.75rem" }}>Stage</th>
                  <th style={{ padding: "0.75rem" }}>Score</th>
                  <th style={{ padding: "0.75rem" }}>Source</th>
                  <th style={{ padding: "0.75rem" }}>Action</th>
                </tr>
              </thead>
              <tbody>
                {items.map((item) => (
                  <tr key={item.id} style={{ borderBottom: "1px solid var(--border)" }}>
                    <td style={{ padding: "0.75rem", color: "var(--text)", fontWeight: 500 }}>
                      {item.prospect_company_id}
                    </td>
                    <td style={{ padding: "0.75rem", color: "var(--text-muted)" }}>
                      {item.lead_stage}
                    </td>
                    <td style={{ padding: "0.75rem", color: "var(--text-muted)" }}>{item.qualification_score}</td>
                    <td style={{ padding: "0.75rem", color: "var(--text-muted)" }}>{item.source}</td>
                    <td style={{ padding: "0.75rem" }}>
                      <Button
                        onClick={() => handleStageChange(item.id, item.lead_stage)}
                        disabled={item.lead_stage === "converted"}
                        variant="primary"
                      >
                        Change stage
                      </Button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>

            {items.length < total && (
              <Button onClick={loadMore} disabled={loading} style={{ marginTop: "1rem" }}>
                Load more
              </Button>
            )}
          </>
        )}
      </section>

      {showForm && (
        <section className="module" ref={formRef}>
          <h2>Create Lead</h2>
          <p style={{ color: "var(--text-muted)", marginBottom: "1rem", fontSize: "0.875rem" }}>
            A lead must be linked to an existing prospect company ID and optionally a contact ID.
          </p>
          <form onSubmit={handleCreate} style={{ maxWidth: "500px" }}>
            <FormInput
              id="prospect_company_id"
              label="Prospect company ID"
              value={form.prospect_company_id}
              onChange={handleChange("prospect_company_id")}
              required
              placeholder="Enter prospect company UUID"
            />
            <FormInput
              id="contact_id"
              label="Contact ID (optional)"
              value={form.contact_id ?? ""}
              onChange={handleChange("contact_id")}
              placeholder="Enter contact UUID"
            />
            <FormInput
              id="source"
              label="Source"
              value={form.source}
              onChange={handleChange("source")}
            />
            <FormInput
              id="qualification_score"
              label="Qualification score (0-100)"
              type="number"
              min="0"
              max="100"
              value={String(form.qualification_score)}
              onChange={handleScoreChange}
            />
            <FormSelect
              id="lead_stage"
              label="Lead stage"
              value={form.lead_stage}
              onChange={handleChange("lead_stage")}
              options={ALLOWED_LEAD_STAGES.map((s) => ({ label: s, value: s }))}
            />
            <div style={{ display: "flex", gap: "0.75rem", marginTop: "1rem" }}>
              <Button type="submit" variant="primary" disabled={submitting || !form.prospect_company_id}>
                Create
              </Button>
              <Button type="button" onClick={() => setShowForm(false)} variant="secondary">
                Cancel
              </Button>
            </div>
          </form>
        </section>
      )}
    </>
  );
}
