import { useCallback, useEffect, useRef, useState } from "react";
import { EmptyState } from "../components/EmptyState";
import { ErrorMessage } from "../components/ErrorMessage";
import { Loading } from "../components/Loading";
import { FormInput, FormTextarea, FormSelect, Button } from "../components/FormElements";
import {
  listCrmActivities,
  listCrmActivitiesForLead,
  createCrmActivity,
  type CrmActivityRead,
  type CrmActivityCreate,
  type ApiError,
} from "../api";

const INITIAL_FORM: CrmActivityCreate = {
  activity_type: "research",
  occurred_at: "",
  actor_type: "system",
  activity_summary: "",
  execution_status: "completed",
};

export default function CrmActivities() {
  const [items, setItems] = useState<CrmActivityRead[]>([]);
  const [total, setTotal] = useState(0);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<ApiError | null>(null);
  const [form, setForm] = useState<CrmActivityCreate>({ ...INITIAL_FORM });
  const [submitting, setSubmitting] = useState(false);
  const [showForm, setShowForm] = useState(false);
  const [offset, setOffset] = useState(0);
  const limit = 20;
  const [leadFilter, setLeadFilter] = useState<string | undefined>();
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
      const res = leadFilter
        ? await listCrmActivitiesForLead(leadFilter, { limit, offset })
        : await listCrmActivities({ limit, offset });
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
  }, [limit, offset, leadFilter]);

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
      const created = await createCrmActivity({
        ...form,
        occurred_at: form.occurred_at ?? null,
      });
      setItems((prev: CrmActivityRead[]) => [created, ...prev]);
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
    (field: keyof CrmActivityCreate) =>
    (e: React.ChangeEvent<HTMLInputElement | HTMLTextAreaElement | HTMLSelectElement>) => {
      setForm((prev: CrmActivityCreate) => ({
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
        <h2>CRM Activities</h2>
        <p style={{ color: "var(--text-muted)", marginBottom: "1rem" }}>
          Historical CRM activity records. Manual activity creation is supported.
          AI-generated activity is a future-stage module.
        </p>

        {loading && <Loading message="Fetching CRM activities…" />}

        {!loading && error && (
          <ErrorMessage error={error} onRetry={fetchData} />
        )}

        {!loading && !error && items.length === 0 && (
          <EmptyState
            title="No CRM activities yet."
            description="Create your first CRM activity record."
            actionLabel="Add activity"
            onAction={() => setShowForm(true)}
          />
        )}

        {!loading && !error && items.length > 0 && (
          <>
            <div style={{ display: "flex", gap: "1rem", marginBottom: "1rem", flexWrap: "wrap", alignItems: "center" }}>
              <FormInput
                id="lead_filter"
                label="Filter by lead ID"
                value={leadFilter ?? ""}
                onChange={(e) => setLeadFilter(e.target.value || undefined)}
                placeholder="Enter lead UUID"
              />
              <Button onClick={() => setShowForm(true)}>Add activity</Button>
            </div>

            <table style={{ width: "100%", borderCollapse: "collapse" }}>
              <thead>
                <tr style={{ textAlign: "left", color: "var(--text-muted)", fontSize: "0.85rem", borderBottom: "1px solid var(--border)" }}>
                  <th style={{ padding: "0.75rem" }}>Type</th>
                  <th style={{ padding: "0.75rem" }}>Timestamp</th>
                  <th style={{ padding: "0.75rem" }}>Actor</th>
                  <th style={{ padding: "0.75rem" }}>Summary</th>
                  <th style={{ padding: "0.75rem" }}>Status</th>
                </tr>
              </thead>
              <tbody>
                {items.map((item) => (
                  <tr key={item.id} style={{ borderBottom: "1px solid var(--border)" }}>
                    <td style={{ padding: "0.75rem", color: "var(--text)", fontWeight: 500 }}>{item.activity_type}</td>
                    <td style={{ padding: "0.75rem", color: "var(--text-muted)" }}>{new Date(item.created_at).toLocaleString()}</td>
                    <td style={{ padding: "0.75rem", color: "var(--text-muted)" }}>{item.actor_type}</td>
                    <td style={{ padding: "0.75rem", color: "var(--text-muted)" }}>{item.activity_summary ?? "—"}</td>
                    <td style={{ padding: "0.75rem", color: "var(--text-muted)" }}>{item.execution_status}</td>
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
          <h2>Create CRM Activity</h2>
          <p style={{ color: "var(--text-muted)", marginBottom: "1rem", fontSize: "0.875rem" }}>
            Manual activity creation. This is distinct from future AI-generated activity.
          </p>
          <form onSubmit={handleCreate} style={{ maxWidth: "500px" }}>
            <FormSelect
              id="activity_type"
              label="Activity type"
              value={form.activity_type}
              onChange={handleChange("activity_type")}
              options={[
                { label: "Research", value: "research" },
                { label: "Outreach", value: "outreach" },
                { label: "Meeting", value: "meeting" },
                { label: "Call", value: "call" },
                { label: "Email", value: "email" },
                { label: "Other", value: "other" },
              ]}
            />
            <FormInput
              id="actor_type"
              label="Actor type"
              value={form.actor_type}
              onChange={handleChange("actor_type")}
              placeholder="system or user"
            />
            <FormTextarea
              id="activity_summary"
              label="Activity summary"
              value={form.activity_summary ?? ""}
              onChange={handleChange("activity_summary")}
            />
            <FormSelect
              id="execution_status"
              label="Execution status"
              value={form.execution_status}
              onChange={handleChange("execution_status")}
              options={[
                { label: "Completed", value: "completed" },
                { label: "Pending", value: "pending" },
                { label: "Failed", value: "failed" },
              ]}
            />
            <div style={{ display: "flex", gap: "0.75rem", marginTop: "1rem" }}>
              <Button type="submit" variant="primary" disabled={submitting || !form.activity_summary}>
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
