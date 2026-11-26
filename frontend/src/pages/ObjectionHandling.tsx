import { useState, useEffect } from "react";
import { listObjections, createObjection } from "../api";
import { useOpportunityContext } from "../hooks/useOpportunityContext";

export default function ObjectionHandling() {
  const ctx = useOpportunityContext(); void ctx;
  const [objections, setObjections] = useState<any[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [statement, setStatement] = useState("");
  const [creating, setCreating] = useState(false);

  const load = async () => {
    setLoading(true);
    setError("");
    try {
      const res = await listObjections({ limit: 100 });
      setObjections(res.items || res || []);
    } catch (e: any) {
      setError(e?.message || "Failed to load");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => { load(); }, []);

  const handleNegotiation = () => {
    window.location.hash = "#/negotiation-intelligence";
  };

  const handleCreate = async () => {
    if (!statement.trim()) return;
    setCreating(true);
    setError("");
    try {
      await createObjection({ customer_statement: statement.trim(), category: "UNKNOWN" });
      setStatement("");
      await load();
    } catch (e: any) {
      setError(e?.message || "Create failed");
    } finally {
      setCreating(false);
    }
  };

  return (
    <div style={{ padding: 16 }}>
      <h2>Objection Handling</h2>
      <p style={{ color: "#666", fontSize: 13 }}>Synthetic objection intelligence. Internal use only.</p>
      {error && <div style={{ color: "red", marginBottom: 8 }}>{error}</div>}

      <div style={{ marginBottom: 12, display: "flex", gap: 8 }}>
        <input
          value={statement}
          onChange={(e) => setStatement(e.target.value)}
          placeholder="Enter customer objection (e.g., 'This is too expensive')"
          style={{ flex: 1, padding: 8 }}
          onKeyDown={(e) => { if (e.key === "Enter") handleCreate(); }}
        />
        <button onClick={handleCreate} disabled={creating || !statement.trim()}>
          {creating ? "Analyzing..." : "Analyze Objection"}
        </button>
        <button onClick={handleNegotiation}>Start Negotiation</button>
      </div>

      {loading && <div>Loading...</div>}
      {!loading && objections.length === 0 && <div style={{ color: "#999" }}>No objections recorded.</div>}

      {objections.map((o: any) => (
        <div key={o.id} style={{ border: "1px solid #eee", padding: 12, marginBottom: 8, borderRadius: 4 }}>
          <div style={{ display: "flex", justifyContent: "space-between", marginBottom: 4 }}>
            <strong>{o.category}</strong>
            <span style={{ fontSize: 12, color: "#666" }}>Status: {o.status}</span>
          </div>
          <div style={{ fontSize: 13, marginBottom: 4 }}>
            <em>Customer:</em> "{o.customer_statement}"
          </div>
          {o.response_proposal && (
            <div style={{ fontSize: 13, marginTop: 4, padding: 8, background: "#f5f5f5", borderRadius: 4 }}>
              <strong>Response Proposal:</strong> {o.response_proposal}
            </div>
          )}
          {o.clarification_question && (
            <div style={{ fontSize: 12, marginTop: 4, color: "#555" }}>
              <strong>Clarification:</strong> {o.clarification_question}
            </div>
          )}
          {o.known_limitations?.length > 0 && (
            <div style={{ fontSize: 11, marginTop: 4, color: "#999" }}>
              Limitations: {o.known_limitations.join(", ")}
            </div>
          )}
          {o.recommended_action && (
            <div style={{ fontSize: 12, marginTop: 4, color: "#666" }}>
              Recommended Action: {o.recommended_action}
            </div>
          )}
        </div>
      ))}
    </div>
  );
}
