import { useCallback, useEffect, useRef, useState } from "react";
import { EmptyState } from "../components/EmptyState";
import { ErrorMessage } from "../components/ErrorMessage";
import { Loading } from "../components/Loading";
import { FormInput, FormSelect, Button } from "../components/FormElements";
import {
  listProspectCompanies,
  createProspectCompany,
  type ProspectCompanyRead,
  type ProspectCompanyCreate,
} from "../api";
import { ApiError } from "../api/client";

const INITIAL_FORM: ProspectCompanyCreate = {
  name: "",
  website: "",
  domain: "",
  industry: "",
  city: "",
  state: "",
  business_size: "",
  data_source: "",
  verification_status: "unverified",
};

export default function ProspectCompanies() {
  const [items, setItems] = useState<ProspectCompanyRead[]>([]);
  const [total, setTotal] = useState(0);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<ApiError | null>(null);
  const [form, setForm] = useState<ProspectCompanyCreate>({ ...INITIAL_FORM });
  const [submitting, setSubmitting] = useState(false);
  const [showForm, setShowForm] = useState(false);
  const [offset, setOffset] = useState(0);
  const limit = 20;
  const [search, setSearch] = useState("");
  const abortRef = useRef<AbortController | null>(null);
  const formRef = useRef<HTMLDivElement>(null);
  const searchDebounceRef = useRef<ReturnType<typeof setTimeout> | null>(null);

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
      const res = await listProspectCompanies({
        limit,
        offset,
        search: search.trim() ? search.trim() : undefined,
      });
      if (ac.signal.aborted) return;
      setItems(res.items);
      setTotal(res.total);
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
  }, [limit, offset, search]);

  useEffect(() => {
    fetchData();
    return () => {
      if (abortRef.current) abortRef.current.abort();
      if (searchDebounceRef.current) clearTimeout(searchDebounceRef.current);
    };
  }, [fetchData]);

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault();
    setSubmitting(true);
    setError(null);
    try {
      const created = await createProspectCompany(form);
      setItems((prev: ProspectCompanyRead[]) => [created, ...prev]);
      setTotal((t: number) => t + 1);
      setForm({ ...INITIAL_FORM });
      setShowForm(false);
    } catch (err) {
      if (err instanceof ApiError) {
        setError(err);
      } else {
        setError(new ApiError(String(err), 0));
      }
    } finally {
      setSubmitting(false);
    }
  };

  const handleChange =
    (field: keyof ProspectCompanyCreate) =>
    (e: React.ChangeEvent<HTMLInputElement | HTMLSelectElement>) => {
      setForm((prev: ProspectCompanyCreate) => ({
        ...prev,
        [field]: e.target.value,
      }));
    };

  const handleSearchChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    setSearch(e.target.value);
    setOffset(0);
    if (searchDebounceRef.current) clearTimeout(searchDebounceRef.current);
    searchDebounceRef.current = setTimeout(() => {
      fetchData();
    }, 300);
  };

  const loadMore = () => {
    if (loading || items.length >= total) return;
    setOffset((p: number) => p + limit);
  };

  return (
    <>
      <section className="module" style={{ marginBottom: "2rem" }}>
        <h2>Prospect Companies</h2>
        <p style={{ color: "var(--text-muted)", marginBottom: "1rem" }}>
          Database-backed prospect companies. Create new prospects below.
        </p>

        {loading && <Loading message="Fetching prospect companies…" />}

        {!loading && error && (
          <ErrorMessage error={error} onRetry={fetchData} />
        )}

        {!loading && !error && items.length === 0 && (
          <EmptyState
            title="No prospect companies yet."
            description="Create your first prospect company to get started."
            actionLabel="Add prospect company"
            onAction={() => setShowForm(true)}
          />
        )}

        {!loading && !error && items.length > 0 && (
          <>
            <div style={{ display: "flex", gap: "1rem", marginBottom: "1rem", flexWrap: "wrap" }}>
              <input
                type="text"
                placeholder="Search by name…"
                value={search}
                onChange={handleSearchChange}
                style={{
                  padding: "0.5rem 0.75rem",
                  background: "var(--bg)",
                  border: "1px solid var(--border)",
                  borderRadius: "var(--radius)",
                  color: "var(--text)",
                  fontSize: "0.9rem",
                }}
              />
              <Button onClick={() => setShowForm(true)}>Add prospect company</Button>
            </div>

            <table style={{ width: "100%", borderCollapse: "collapse" }}>
              <thead>
                <tr style={{ textAlign: "left", color: "var(--text-muted)", fontSize: "0.85rem", borderBottom: "1px solid var(--border)" }}>
                  <th style={{ padding: "0.75rem" }}>Name</th>
                  <th style={{ padding: "0.75rem" }}>Industry</th>
                  <th style={{ padding: "0.75rem" }}>Verification</th>
                  <th style={{ padding: "0.75rem" }}>Source</th>
                </tr>
              </thead>
              <tbody>
                {items.map((item) => (
                  <tr key={item.id} style={{ borderBottom: "1px solid var(--border)" }}>
                    <td style={{ padding: "0.75rem", color: "var(--text)", fontWeight: 500 }}>{item.name}</td>
                    <td style={{ padding: "0.75rem", color: "var(--text-muted)" }}>{item.industry ?? "—"}</td>
                    <td style={{ padding: "0.75rem", color: "var(--text-muted)" }}>{item.verification_status}</td>
                    <td style={{ padding: "0.75rem", color: "var(--text-muted)" }}>{item.data_source ?? "—"}</td>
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
          <h2>Create Prospect Company</h2>
          <form onSubmit={handleCreate} style={{ maxWidth: "500px" }}>
            <FormInput
              id="name"
              label="Company name"
              value={form.name}
              onChange={handleChange("name")}
              required
            />
            <FormInput
              id="website"
              label="Website"
              value={form.website ?? ""}
              onChange={handleChange("website")}
              placeholder="https://example.com"
            />
            <FormInput
              id="industry"
              label="Industry"
              value={form.industry ?? ""}
              onChange={handleChange("industry")}
            />
            <FormSelect
              id="verification_status"
              label="Verification status"
              value={form.verification_status}
              onChange={handleChange("verification_status")}
              options={[
                { label: "Unverified", value: "unverified" },
                { label: "Verified", value: "verified" },
              ]}
            />
            <div style={{ display: "flex", gap: "0.75rem", marginTop: "1rem" }}>
              <Button type="submit" variant="primary" disabled={submitting || !form.name}>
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
