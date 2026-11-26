import { useState, useEffect } from "react";
import { listPolicies, listNegotiations, evaluateNegotiation } from "../api";

export default function NegotiationIntelligence() {
  const [policies, setPolicies] = useState<any[]>([]);
  const [negotiations, setNegotiations] = useState<any[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [selectedPolicy, setSelectedPolicy] = useState("");
  const [request, setRequest] = useState("");
  const [price, setPrice] = useState("");
  const [creating, setCreating] = useState(false);

  const load = async () => {
    setLoading(true);
    setError("");
    try {
      const p = await listPolicies();
      setPolicies(Array.isArray(p) ? p : p.items || []);
      const n = await listNegotiations({ limit: 100 });
      setNegotiations(n.items || n || []);
    } catch (e: any) {
      setError(e?.message || "Failed to load");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => { load(); }, []);

  const handleEvaluate = async () => {
    if (!selectedPolicy || !request.trim()) return;
    setCreating(true);
    setError("");
    try {
      const pricePaise = price ? Math.round(parseFloat(price) * 100) : undefined;
      await evaluateNegotiation(selectedPolicy, request.trim(), undefined, pricePaise);
      setRequest("");
      setPrice("");
      await load();
    } catch (e: any) {
      setError(e?.message || "Evaluation failed");
    } finally {
      setCreating(false);
    }
  };

  return (
    <div style={{ padding: 16 }}>
      <h2>Negotiation Intelligence</h2>
      <p style={{ color: "#666", fontSize: 13 }}>Governed commercial negotiation. Synthetic data only. No contract signing or payment controls.</p>
      {error && <div style={{ color: "red", marginBottom: 8 }}>{error}</div>}

      {policies.length > 0 && (
        <div style={{ marginBottom: 12, display: "flex", gap: 8, flexWrap: "wrap" }}>
          <select value={selectedPolicy} onChange={(e) => setSelectedPolicy(e.target.value)} style={{ padding: 8 }}>
            <option value="">Select Policy</option>
            {policies.map((p: any) => (
              <option key={p.id} value={p.id}>
                {p.currency} {(p.base_price_paise / 100).toFixed(2)} (max disc: {p.max_discount_percent}%, min: {(p.min_approved_price_paise / 100).toFixed(2)})
              </option>
            ))}
          </select>
          <input value={request} onChange={(e) => setRequest(e.target.value)} placeholder="Customer request..." style={{ flex: 1, padding: 8 }} />
          <input value={price} onChange={(e) => setPrice(e.target.value)} placeholder="Requested price (INR)" style={{ width: 140, padding: 8 }} />
          <button onClick={handleEvaluate} disabled={creating || !selectedPolicy || !request.trim()}>
            {creating ? "Evaluating..." : "Evaluate"}
          </button>
        </div>
      )}

      {policies.length === 0 && (
        <div style={{ color: "#999", marginBottom: 12 }}>No negotiation policies. Create one via API.</div>
      )}

      {loading && <div>Loading...</div>}
      {!loading && negotiations.length === 0 && <div style={{ color: "#999" }}>No negotiations recorded.</div>}

      {negotiations.map((n: any) => (
        <div key={n.id} style={{ border: "1px solid #eee", padding: 12, marginBottom: 8, borderRadius: 4 }}>
          <div style={{ display: "flex", justifyContent: "space-between", marginBottom: 4 }}>
            <strong>{n.request_type}</strong>
            <span style={{ fontSize: 12, color: "#666" }}>Status: {n.status}</span>
          </div>
          <div style={{ fontSize: 13, marginBottom: 4 }}>
            <em>Request:</em> {n.customer_request}
          </div>
          <div style={{ fontSize: 12, marginBottom: 4 }}>
            Disposition: <b>{n.disposition}</b>
            {n.calculated_price_paise != null && ` | Calculated: ${(n.calculated_price_paise / 100).toFixed(2)}`}
            {n.calculated_discount_percent != null && ` (${n.calculated_discount_percent}% discount)`}
          </div>
          {n.suggested_alternative && (
            <div style={{ fontSize: 12, color: "#555", marginBottom: 4 }}>
              Alternative: {n.suggested_alternative}
            </div>
          )}
          {n.missing_information?.length > 0 && (
            <div style={{ fontSize: 11, color: "#999" }}>
              Missing: {n.missing_information.join(", ")}
            </div>
          )}
          {n.required_approvals?.length > 0 && (
            <div style={{ fontSize: 12, color: "#c00" }}>
              Approvals Required: {n.required_approvals.join(", ")}
            </div>
          )}
        </div>
      ))}
    </div>
  );
}