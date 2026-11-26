import { useState, useEffect } from "react";
import { listProducts, createProduct, approveProduct, revokeProduct, getProductGuardrails } from "../api";

export default function ProductIntelligence() {
  const [products, setProducts] = useState<any[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [showForm, setShowForm] = useState(false);
  const [form, setForm] = useState({ name: "", category: "", description: "", version: "1.0", features: "", approved_pricing: "" });
  const [guardrails, setGuardrails] = useState<any>(null);

  const load = async () => {
    setLoading(true);
    setError("");
    try {
      const res = await listProducts({ limit: 100 });
      setProducts(res.items || res || []);
      const g = await getProductGuardrails();
      setGuardrails(g);
    } catch (e: any) {
      setError(e?.message || "Failed to load products");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => { load(); }, []);

  const handleCreate = async () => {
    try {
      await createProduct({
        name: form.name,
        category: form.category || "general",
        description: form.description,
        version: form.version,
        features: form.features ? form.features.split(",").map((s: string) => s.trim()) : [],
        approved_pricing: form.approved_pricing ? parseFloat(form.approved_pricing) : null,
      });
      setShowForm(false);
      setForm({ name: "", category: "", description: "", version: "1.0", features: "", approved_pricing: "" });
      await load();
    } catch (e: any) {
      setError(e?.message || "Create failed");
    }
  };

  const handleApprove = async (id: string) => {
    try {
      await approveProduct(id);
      await load();
    } catch (e: any) {
      setError(e?.message || "Approve failed");
    }
  };

  const handleRevoke = async (id: string) => {
    try {
      await revokeProduct(id);
      await load();
    } catch (e: any) {
      setError(e?.message || "Revoke failed");
    }
  };

  return (
    <div style={{ padding: 16 }}>
      <h2>Product & Service Intelligence</h2>
      <p style={{ color: "#666", fontSize: 13 }}>
        Internal product/service knowledge workspace. All data is synthetic for demonstration.
      </p>
      {error && <div style={{ color: "red", marginBottom: 8 }}>{error}</div>}
      <button onClick={() => setShowForm(!showForm)} style={{ marginBottom: 12 }}>
        {showForm ? "Cancel" : "Create Draft"}
      </button>
      {showForm && (
        <div style={{ border: "1px solid #ddd", padding: 12, marginBottom: 12, borderRadius: 4 }}>
          <input placeholder="Name" value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} style={{ marginRight: 8, marginBottom: 4 }} />
          <input placeholder="Category" value={form.category} onChange={(e) => setForm({ ...form, category: e.target.value })} style={{ marginRight: 8, marginBottom: 4 }} />
          <input placeholder="Description" value={form.description} onChange={(e) => setForm({ ...form, description: e.target.value })} style={{ marginRight: 8, marginBottom: 4, width: 300 }} />
          <input placeholder="Features (comma-separated)" value={form.features} onChange={(e) => setForm({ ...form, features: e.target.value })} style={{ marginRight: 8, marginBottom: 4, width: 300 }} />
          <input placeholder="Approved Pricing (or leave empty for UNKNOWN)" value={form.approved_pricing} onChange={(e) => setForm({ ...form, approved_pricing: e.target.value })} style={{ marginRight: 8, marginBottom: 4 }} />
          <button onClick={handleCreate}>Save Draft</button>
        </div>
      )}
      {loading && <div>Loading...</div>}
      {!loading && products.length === 0 && <div style={{ color: "#999" }}>No products found. Create a draft to get started.</div>}
      {products.map((p: any) => (
        <div key={p.id} style={{ border: "1px solid #eee", padding: 12, marginBottom: 8, borderRadius: 4 }}>
          <strong>{p.name}</strong> — {p.category} (v{p.version})
          <div style={{ fontSize: 13, color: "#555" }}>{p.description}</div>
          <div style={{ fontSize: 12, marginTop: 4 }}>
            Status: <b>{p.approval_status}</b> | Lifecycle: {p.knowledge_lifecycle}
            | Pricing: {p.approved_pricing != null ? `${p.approved_pricing} ${p.currency}` : "UNKNOWN"}
          </div>
          {p.approval_status === "DRAFT" && (
            <button onClick={() => handleApprove(p.id)} style={{ marginTop: 4, marginRight: 4 }}>Approve</button>
          )}
          {p.approval_status === "APPROVED" && (
            <button onClick={() => handleRevoke(p.id)} style={{ marginTop: 4 }}>Revoke</button>
          )}
        </div>
      ))}
      {guardrails && (
        <div style={{ marginTop: 16, padding: 12, background: "#f5f5f5", borderRadius: 4 }}>
          <strong>Guardrails:</strong>
          <div style={{ fontSize: 12 }}>Approved products: {(guardrails.approved_products_services || []).join(", ") || "none"}</div>
          <div style={{ fontSize: 12 }}>Pricing unknown: {guardrails.pricing_unknown ? "Yes" : "No"}</div>
        </div>
      )}
    </div>
  );
}