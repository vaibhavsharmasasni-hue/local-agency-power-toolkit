import { useCallback, useEffect, useRef, useState } from "react";
import { EmptyState } from "../components/EmptyState";
import { ErrorMessage } from "../components/ErrorMessage";
import { Loading } from "../components/Loading";
import { FormInput, Button } from "../components/FormElements";
import {
  listResearchJobs,
  createResearchJob,
  getBusinessProfile,
  listIcps,
  type ResearchJobRead,
  type IdealCustomerProfile,
} from "../api";
import { ApiError } from "../api/client";

const INITIAL_FORM = {
  target_industry: "",
  target_geography: "",
  target_product_service: "",
  max_candidates: "25",
  icp_id: "",
};

export default function ResearchJobs({
  prefill,
}: {
  prefill?: { industry?: string; geography?: string; icpId?: string } | null;
}) {
  const [items, setItems] = useState<ResearchJobRead[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<Error | null>(null);
  const [form, setForm] = useState({ ...INITIAL_FORM });
  const [showForm, setShowForm] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [formError, setFormError] = useState<string | null>(null);
  const [success, setSuccess] = useState<string | null>(null);
  const [icps, setIcps] = useState<IdealCustomerProfile[]>([]);
  const [businessProfileId, setBusinessProfileId] = useState<string | null>(null);
  const abortRef = useRef<AbortController | null>(null);
  const formRef = useRef<HTMLDivElement>(null);

  // Apply handoff prefill when provided (does NOT auto-submit).
  useEffect(() => {
    if (prefill) {
      setForm((prev) => ({
        ...prev,
        target_industry: prefill.industry ?? "",
        target_geography: prefill.geography ?? "",
        icp_id: prefill.icpId ?? "",
      }));
      setShowForm(true);
      setSuccess(null);
    }
  }, [prefill]);

  const loadIcps = useCallback(async () => {
    try {
      const bp = await getBusinessProfile();
      setBusinessProfileId(bp.id);
      const list = await listIcps(bp.id);
      setIcps(list);
    } catch {
      // No business profile configured yet; ICP select stays empty.
    }
  }, []);

  const fetchData = useCallback(async () => {
    if (abortRef.current) abortRef.current.abort();
    const ac = new AbortController();
    abortRef.current = ac;
    setLoading(true);
    setError(null);
    try {
      const res = await listResearchJobs({ limit: 50, offset: 0 });
      if (ac.signal.aborted) return;
      setItems(res);
    } catch (err) {
      if (ac.signal.aborted) return;
      if (err instanceof ApiError) {
        setError(err);
      } else {
        setError(new ApiError(String(err), 0));
      }
    } finally {
      if (!ac.signal.aborted) setLoading(false);
    }
  }, []);

  useEffect(() => {
    fetchData();
    loadIcps();
    return () => {
      if (abortRef.current) abortRef.current.abort();
    };
  }, [fetchData, loadIcps]);

  useEffect(() => {
    if (showForm && formRef.current) {
      formRef.current.scrollIntoView({ behavior: "smooth", block: "start" });
    }
  }, [showForm]);

  const validate = (): string | null => {
    const max = Number(form.max_candidates);
    if (!Number.isInteger(max) || max < 1 || max > 500) {
      return "Max candidates must be a whole number between 1 and 500.";
    }
    return null;
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setSuccess(null);
    const v = validate();
    if (v) {
      setFormError(v);
      return;
    }
    setFormError(null);
    setSubmitting(true);
    try {
      const created = await createResearchJob({
        target_industry: form.target_industry.trim() || null,
        target_geography: form.target_geography.trim() || null,
        target_product_service: form.target_product_service.trim() || null,
        max_candidates: Number(form.max_candidates),
        research_status: "pending",
        error_details: null,
        business_profile_id: form.icp_id ? businessProfileId : null,
        icp_id: form.icp_id || null,
      });
      setItems((prev) => [created, ...prev]);
      setForm({ ...INITIAL_FORM });
      setShowForm(false);
      setSuccess(
        `Research job created (status: ${created.research_status}). No public research runs automatically.`
      );
    } catch (err) {
      if (err instanceof ApiError) {
        setFormError(err.message);
      } else {
        setFormError(String(err));
      }
    } finally {
      setSubmitting(false);
    }
  };

  const handleChange =
    (field: keyof typeof INITIAL_FORM) =>
    (e: React.ChangeEvent<HTMLInputElement>) => {
      setForm((prev) => ({ ...prev, [field]: e.target.value }));
    };

  return (
    <section className="module" style={{ marginBottom: "2rem" }}>
      <div style={{ display: "flex", alignItems: "baseline", gap: "1rem", marginBottom: "1rem" }}>
        <h2>Research Jobs</h2>
        <button
          type="button"
          onClick={() => {
            setShowForm((s) => !s);
            setFormError(null);
            setSuccess(null);
          }}
          className="btn"
          style={{ color: "var(--accent)", border: "1px solid var(--border)", marginLeft: "auto" }}
        >
          {showForm ? "Cancel" : "New research job"}
        </button>
      </div>
      <p style={{ color: "var(--text-muted)", marginBottom: "1rem" }}>
        Research jobs define a target profile. Creating a job persists it in
        pending state — it does NOT perform live public company research.
        No companies are discovered or contacted automatically.
      </p>

      {success && (
        <div className="card" role="status" style={{ marginBottom: "1rem", borderColor: "var(--success)" }}>
          <p style={{ color: "var(--success)", margin: 0 }}>{success}</p>
        </div>
      )}

      {showForm && (
        <div className="card" ref={formRef} style={{ marginBottom: "1.5rem" }}>
          <h3 style={{ marginBottom: "1rem" }}>Create research job</h3>
          <form onSubmit={handleSubmit}>
            <FormInput
              id="rj-industry"
              label="Target industry"
              value={form.target_industry}
              onChange={handleChange("target_industry")}
              placeholder="e.g. software, manufacturing"
            />
            <FormInput
              id="rj-geography"
              label="Target geography"
              value={form.target_geography}
              onChange={handleChange("target_geography")}
              placeholder="e.g. United States, Europe"
            />
            <FormInput
              id="rj-product"
              label="Target product / service"
              value={form.target_product_service}
              onChange={handleChange("target_product_service")}
              placeholder="e.g. CRM platform"
            />
            <FormInput
              id="rj-max"
              label="Max candidates"
              type="number"
              value={form.max_candidates}
              onChange={handleChange("max_candidates")}
              min="1"
              max="500"
            />
            <div style={{ marginBottom: "0.85rem" }}>
              <label htmlFor="rj-icp" style={{ display: "block", marginBottom: "0.35rem", fontSize: "0.875rem", color: "var(--text-muted)", fontWeight: 500 }}>
                Link an ICP (optional)
              </label>
              <select
                id="rj-icp"
                value={form.icp_id}
                onChange={(e) => setForm((prev) => ({ ...prev, icp_id: e.target.value }))}
                style={{ width: "100%", padding: "0.5rem 0.75rem", background: "var(--bg)", border: "1px solid var(--border)", borderRadius: "var(--radius)", color: "var(--text)", fontSize: "0.95rem" }}
              >
                <option value="">— No ICP (generic job) —</option>
                {icps.map((icp) => (
                  <option key={icp.id} value={icp.id}>
                    {icp.name} (v{icp.version})
                  </option>
                ))}
              </select>
              {icps.length === 0 && (
                <p style={{ color: "var(--text-muted)", fontSize: "0.8rem", margin: "0.25rem 0 0" }}>
                  No ICPs configured. Create one in Business DNA &amp; ICP first to enable fit matching.
                </p>
              )}
            </div>
            {formError && (
              <p role="alert" style={{ color: "var(--danger)", fontSize: "0.85rem", marginBottom: "0.75rem" }}>
                {formError}
              </p>
            )}
            <div style={{ display: "flex", gap: "0.75rem" }}>
              <Button type="submit" disabled={submitting} variant="primary">
                {submitting ? "Creating…" : "Create job"}
              </Button>
              <Button
                type="button"
                onClick={() => {
                  setShowForm(false);
                  setFormError(null);
                }}
                variant="secondary"
              >
                Cancel
              </Button>
            </div>
          </form>
        </div>
      )}

      {loading && <Loading message="Loading research jobs…" />}

      {!loading && error && <ErrorMessage error={error} onRetry={fetchData} />}

      {!loading && !error && items.length === 0 && (
        <EmptyState
          title="No research jobs yet."
          description="Create a research job to define a target profile."
          actionLabel="New research job"
          onAction={() => setShowForm(true)}
        />
      )}

      {!loading && !error && items.length > 0 && (
        <table style={{ width: "100%", borderCollapse: "collapse" }}>
          <thead>
            <tr style={{ textAlign: "left", color: "var(--text-muted)", fontSize: "0.85rem", borderBottom: "1px solid var(--border)" }}>
              <th style={{ padding: "0.75rem" }}>Industry</th>
              <th style={{ padding: "0.75rem" }}>Geography</th>
              <th style={{ padding: "0.75rem" }}>Product / Service</th>
              <th style={{ padding: "0.75rem" }}>Max</th>
              <th style={{ padding: "0.75rem" }}>Status</th>
              <th style={{ padding: "0.75rem" }}>Created</th>
            </tr>
          </thead>
          <tbody>
            {items.map((j) => {
              const industry = j.target_industry ?? "—";
              const geography = j.target_geography ?? "—";
              const product = j.target_product_service ?? "—";
              const status = j.research_status ?? "pending";
              const created = new Date(j.created_at).toLocaleString();
              return (
                <tr key={j.id} style={{ borderBottom: "1px solid var(--border)" }}>
                  <td style={{ padding: "0.75rem", color: "var(--text)" }}>{industry}</td>
                  <td style={{ padding: "0.75rem", color: "var(--text-muted)" }}>{geography}</td>
                  <td style={{ padding: "0.75rem", color: "var(--text-muted)" }}>{product}</td>
                  <td style={{ padding: "0.75rem", color: "var(--text-muted)" }}>{j.max_candidates}</td>
                  <td style={{ padding: "0.75rem", color: "var(--text-muted)" }}>{status}</td>
                  <td style={{ padding: "0.75rem", color: "var(--text-muted)", fontSize: "0.8rem" }}>{created}</td>
                </tr>
              );
            })}
          </tbody>
        </table>
      )}
    </section>
  );
}