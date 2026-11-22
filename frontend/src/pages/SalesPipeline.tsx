import { useCallback, useEffect, useRef, useState } from "react";
import { EmptyState } from "../components/EmptyState";
import { ErrorMessage } from "../components/ErrorMessage";
import { Loading } from "../components/Loading";
import { FormInput, FormSelect, Button } from "../components/FormElements";
import {
  listDeals,
  createDeal,
  updateDealStage,
  type DealRead,
  type DealCreate,
  type ApiError,
} from "../api";

const INITIAL_FORM: DealCreate = {
  lead_id: "",
  product_service: "",
  quoted_amount: null,
  currency: "USD",
  deal_stage: "open",
  expected_close_date: "",
  actual_close_date: "",
  lost_reason: "",
};

const ALLOWED_DEAL_STAGES = ["open", "qualified", "proposal", "negotiation", "won", "lost"];

export default function SalesPipeline() {
  const [items, setItems] = useState<DealRead[]>([]);
  const [total, setTotal] = useState(0);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<ApiError | null>(null);
  const [form, setForm] = useState<DealCreate>({ ...INITIAL_FORM });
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
      const res = await listDeals({
        limit,
        offset,
        deal_stage: filterStage,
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
      const created = await createDeal({
        ...form,
        quoted_amount: form.quoted_amount,
        expected_close_date: form.expected_close_date ?? null,
        actual_close_date: form.actual_close_date ?? null,
        lost_reason: form.lost_reason ?? null,
      });
      setItems((prev: DealRead[]) => [created, ...prev]);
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
    (field: keyof DealCreate) =>
    (e: React.ChangeEvent<HTMLInputElement | HTMLSelectElement>) => {
      setForm((prev: DealCreate) => ({
        ...prev,
        [field]: e.target.value,
      }));
    };

  const handleAmountChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    setForm((prev: DealCreate) => ({
      ...prev,
      quoted_amount: e.target.value === "" ? null : Number(e.target.value),
    }));
  };

  const handleStageChange = async (dealId: string, currentStage: string) => {
    if (currentStage === "won" || currentStage === "lost") {
      window.alert(`Cannot transition a ${currentStage} deal.`);
      return;
    }
    const nextStage = window.prompt(
      `Change deal stage from "${currentStage}". Allowed: ${ALLOWED_DEAL_STAGES.join(", ")}`,
      currentStage
    );
    if (!nextStage || !ALLOWED_DEAL_STAGES.includes(nextStage)) return;

    setLoading(true);
    setError(null);
    try {
      const updated = await updateDealStage(dealId, nextStage);
      setItems((prev: DealRead[]) =>
        prev.map((item) => (item.id === dealId ? updated : item))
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
        <h2>Sales Pipeline</h2>
        <p style={{ color: "var(--text-muted)", marginBottom: "1rem" }}>
          Database-backed deals linked to leads. Deal WON does not mean payment
          collected — no payment or commission tracking exists yet.
        </p>

        {loading && <Loading message="Fetching deals…" />}

        {!loading && error && (
          <ErrorMessage error={error} onRetry={fetchData} />
        )}

        {!loading && !error && items.length === 0 && (
          <EmptyState
            title="No deals have been created yet."
            description="Create your first deal linked to an existing lead."
            actionLabel="Add deal"
            onAction={() => setShowForm(true)}
          />
        )}

        {!loading && !error && items.length > 0 && (
          <>
            <div style={{ display: "flex", gap: "1rem", marginBottom: "1rem", flexWrap: "wrap", alignItems: "center" }}>
              <FormSelect
                id="deal_stage"
                label="Filter by deal stage"
                value={filterStage ?? ""}
                onChange={(e) => setFilterStage(e.target.value || undefined)}
                options={[
                  { label: "All", value: "" },
                  ...ALLOWED_DEAL_STAGES.map((s) => ({ label: s, value: s })),
                ]}
              />
              <Button onClick={() => setShowForm(true)}>Add deal</Button>
            </div>

            <table style={{ width: "100%", borderCollapse: "collapse" }}>
              <thead>
                <tr style={{ textAlign: "left", color: "var(--text-muted)", fontSize: "0.85rem", borderBottom: "1px solid var(--border)" }}>
                  <th style={{ padding: "0.75rem" }}>Lead ID</th>
                  <th style={{ padding: "0.75rem" }}>Stage</th>
                  <th style={{ padding: "0.75rem" }}>Amount</th>
                  <th style={{ padding: "0.75rem" }}>Currency</th>
                  <th style={{ padding: "0.75rem" }}>Action</th>
                </tr>
              </thead>
              <tbody>
                {items.map((item) => {
                  const isTerminal = item.deal_stage === "won" || item.deal_stage === "lost";
                  return (
                    <tr key={item.id} style={{ borderBottom: "1px solid var(--border)" }}>
                      <td style={{ padding: "0.75rem", color: "var(--text)", fontWeight: 500 }}>{item.lead_id}</td>
                      <td style={{ padding: "0.75rem", color: "var(--text-muted)" }}>{item.deal_stage}</td>
                      <td style={{ padding: "0.75rem", color: "var(--text-muted)" }}>
                        {item.quoted_amount !== null ? item.quoted_amount.toLocaleString(undefined, {
                          minimumFractionDigits: 2,
                          maximumFractionDigits: 2,
                        }) : "—"}
                      </td>
                      <td style={{ padding: "0.75rem", color: "var(--text-muted)" }}>{item.currency}</td>
                      <td style={{ padding: "0.75rem" }}>
                        <Button
                          onClick={() => handleStageChange(item.id, item.deal_stage)}
                          disabled={isTerminal}
                          variant="primary"
                        >
                          Change stage
                        </Button>
                        {isTerminal && (
                          <span style={{ fontSize: "0.75rem", color: "var(--text-muted)" }}>{item.deal_stage.toUpperCase()}</span>
                        )}
                      </td>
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
          <h2>Create Deal</h2>
          <p style={{ color: "var(--text-muted)", marginBottom: "1rem", fontSize: "0.875rem" }}>
            A deal must be linked to an existing lead ID. Deal WON does not mean
            payment collected.
          </p>
          <form onSubmit={handleCreate} style={{ maxWidth: "500px" }}>
            <FormInput
              id="lead_id"
              label="Lead ID"
              value={form.lead_id}
              onChange={handleChange("lead_id")}
              required
              placeholder="Enter lead UUID"
            />
            <FormInput
              id="product_service"
              label="Product / Service"
              value={form.product_service ?? ""}
              onChange={handleChange("product_service")}
            />
            <FormInput
              id="quoted_amount"
              label="Quoted amount"
              type="number"
              min="0"
              step="0.01"
              value={String(form.quoted_amount ?? "")}
              onChange={handleAmountChange}
              placeholder="0.00"
            />
            <FormInput
              id="currency"
              label="Currency"
              value={form.currency}
              onChange={handleChange("currency")}
              placeholder="USD"
            />
            <FormSelect
              id="deal_stage"
              label="Deal stage"
              value={form.deal_stage}
              onChange={handleChange("deal_stage")}
              options={ALLOWED_DEAL_STAGES.map((s) => ({ label: s, value: s }))}
            />
            <div style={{ display: "flex", gap: "0.75rem", marginTop: "1rem" }}>
              <Button type="submit" variant="primary" disabled={submitting || !form.lead_id}>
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
