import { useCallback, useEffect, useRef, useState } from "react";
import { EmptyState } from "../components/EmptyState";
import { ErrorMessage } from "../components/ErrorMessage";
import { Loading } from "../components/Loading";
import { FormInput, FormSelect, Button } from "../components/FormElements";
import {
  listContacts,
  createContact,
  type ContactRead,
  type ContactCreate,
  type ApiError,
} from "../api";

const INITIAL_FORM: ContactCreate = {
  prospect_company_id: "",
  name: "",
  job_title: "",
  email: "",
  phone: "",
  source: "",
  verification_status: "unverified",
  outreach_eligibility: "UNKNOWN",
  is_suppressed: false,
};

const ELIGIBILITY_LABELS: Record<string, { label: string; color: string }> = {
  UNKNOWN: { label: "Unknown", color: "var(--text-muted)" },
  BLOCKED: { label: "Blocked", color: "var(--danger)" },
  SUPPRESSED: { label: "Suppressed", color: "var(--danger)" },
  ELIGIBLE: { label: "Eligible", color: "var(--success)" },
};

export default function Contacts() {
  const [items, setItems] = useState<ContactRead[]>([]);
  const [total, setTotal] = useState(0);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<ApiError | null>(null);
  const [form, setForm] = useState<ContactCreate>({ ...INITIAL_FORM });
  const [submitting, setSubmitting] = useState(false);
  const [showForm, setShowForm] = useState(false);
  const [offset, setOffset] = useState(0);
  const limit = 20;
  const [filterEligibility, setFilterEligibility] = useState<string | undefined>();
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
      const res = await listContacts({
        limit,
        offset,
        outreach_eligibility: filterEligibility,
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
  }, [limit, offset, filterEligibility]);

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
      const created = await createContact(form);
      setItems((prev: ContactRead[]) => [created, ...prev]);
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
    (field: keyof ContactCreate) =>
    (e: React.ChangeEvent<HTMLInputElement | HTMLSelectElement>) => {
      setForm((prev: ContactCreate) => ({
        ...prev,
        [field]: e.target.value,
      }));
    };

  const loadMore = () => {
    if (loading || items.length >= total) return;
    setOffset((p: number) => p + limit);
  };

  return (
    <>
      <section className="module" style={{ marginBottom: "2rem" }}>
        <h2>Contacts</h2>
        <p style={{ color: "var(--text-muted)", marginBottom: "1rem" }}>
          CRM contacts linked to prospect companies. No edit/delete API exists
          for contacts — records are append-only once created.
        </p>

        {loading && <Loading message="Fetching contacts…" />}

        {!loading && error && (
          <ErrorMessage error={error} onRetry={fetchData} />
        )}

        {!loading && !error && items.length === 0 && (
          <EmptyState
            title="No contacts yet."
            description="Create your first contact linked to an existing prospect company."
            actionLabel="Add contact"
            onAction={() => setShowForm(true)}
          />
        )}

        {!loading && !error && items.length > 0 && (
          <>
            <div style={{ display: "flex", gap: "1rem", marginBottom: "1rem", flexWrap: "wrap", alignItems: "center" }}>
              <FormSelect
                id="outreach_eligibility"
                label="Filter by outreach eligibility"
                value={filterEligibility ?? ""}
                onChange={(e) => setFilterEligibility(e.target.value || undefined)}
                options={[
                  { label: "All", value: "" },
                  { label: "Unknown", value: "UNKNOWN" },
                  { label: "Eligible", value: "ELIGIBLE" },
                  { label: "Blocked", value: "BLOCKED" },
                  { label: "Suppressed", value: "SUPPRESSED" },
                ]}
              />
              <Button onClick={() => setShowForm(true)}>Add contact</Button>
            </div>

            <table style={{ width: "100%", borderCollapse: "collapse" }}>
              <thead>
                <tr style={{ textAlign: "left", color: "var(--text-muted)", fontSize: "0.85rem", borderBottom: "1px solid var(--border)" }}>
                  <th style={{ padding: "0.75rem" }}>Name</th>
                  <th style={{ padding: "0.75rem" }}>Company</th>
                  <th style={{ padding: "0.75rem" }}>Title</th>
                  <th style={{ padding: "0.75rem" }}>Email</th>
                  <th style={{ padding: "0.75rem" }}>Outreach</th>
                  <th style={{ padding: "0.75rem" }}>Verification</th>
                </tr>
              </thead>
              <tbody>
                {items.map((item) => {
                  const elig = ELIGIBILITY_LABELS[item.outreach_eligibility] ?? {
                    label: item.outreach_eligibility,
                    color: "var(--text-muted)",
                  };
                  return (
                    <tr key={item.id} style={{ borderBottom: "1px solid var(--border)" }}>
                      <td style={{ padding: "0.75rem", color: "var(--text)", fontWeight: 500 }}>{item.name}</td>
                      <td style={{ padding: "0.75rem", color: "var(--text-muted)" }}>{item.prospect_company_id}</td>
                      <td style={{ padding: "0.75rem", color: "var(--text-muted)" }}>{item.job_title ?? "—"}</td>
                      <td style={{ padding: "0.75rem", color: "var(--text-muted)" }}>{item.email ?? "—"}</td>
                      <td style={{ padding: "0.75rem", color: elig.color, fontWeight: 600 }}>{elig.label}</td>
                      <td style={{ padding: "0.75rem", color: "var(--text-muted)" }}>{item.verification_status}</td>
                    </tr>
                  );
                })}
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
          <h2>Create Contact</h2>
          <p style={{ color: "var(--text-muted)", marginBottom: "1rem", fontSize: "0.875rem" }}>
            A contact must be linked to an existing prospect company ID.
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
              id="name"
              label="Contact name"
              value={form.name}
              onChange={handleChange("name")}
              required
            />
            <FormInput
              id="job_title"
              label="Job title"
              value={form.job_title ?? ""}
              onChange={handleChange("job_title")}
            />
            <FormInput
              id="email"
              label="Email"
              type="email"
              value={form.email ?? ""}
              onChange={handleChange("email")}
            />
            <FormInput
              id="phone"
              label="Phone"
              value={form.phone ?? ""}
              onChange={handleChange("phone")}
            />
            <FormSelect
              id="outreach_eligibility"
              label="Outreach eligibility"
              value={form.outreach_eligibility}
              onChange={handleChange("outreach_eligibility")}
              options={[
                { label: "Unknown", value: "UNKNOWN" },
                { label: "Eligible", value: "ELIGIBLE" },
                { label: "Blocked", value: "BLOCKED" },
                { label: "Suppressed", value: "SUPPRESSED" },
              ]}
            />
            <div style={{ display: "flex", gap: "0.75rem", marginTop: "1rem" }}>
              <Button type="submit" variant="primary" disabled={submitting || !form.name || !form.prospect_company_id}>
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
