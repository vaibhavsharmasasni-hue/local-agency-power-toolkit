import { useState, useEffect } from "react";
import { listProposals, createProposal } from "../api";

export default function ProposalIntelligence() {
  const [proposals, setProposals] = useState<any[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [title, setTitle] = useState("");
  const [creating, setCreating] = useState(false);

  const load = async () => {
    setLoading(true);
    setError("");
    try {
      const res = await listProposals({ limit: 100 });
      setProposals(res.items || res || []);
    } catch (e: any) {
      setError(e?.message || "Failed to load");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => { load(); }, []);

  const handleCreate = async () => {
    if (!title.trim()) return;
    setCreating(true);
    setError("");
    try {
      await createProposal({ title: title.trim(), line_items: [] });
      setTitle("");
      await load();
    } catch (e: any) {
      setError(e?.message || "Create failed");
    } finally {
      setCreating(false);
    }
  };

  return (
    <div style={{ padding: 16 }}>
      <h2>Proposal Intelligence</h2>
      <p style={{ color: "#666", fontSize: 13 }}>Internal proposal workspace. Synthetic data only. No contract signing or payment controls.</p>
      {error && <div style={{ color: "red", marginBottom: 8 }}>{error}</div>}

      <div style={{ marginBottom: 12, display: "flex", gap: 8 }}>
        <input value={title} onChange={(e) => setTitle(e.target.value)} placeholder="Proposal title..." style={{ flex: 1, padding: 8 }} />
        <button onClick={handleCreate} disabled={creating || !title.trim()}>
          {creating ? "Creating..." : "Create Proposal"}
        </button>
      </div>

      {loading && <div>Loading...</div>}
      {!loading && proposals.length === 0 && <div style={{ color: "#999" }}>No proposals found.</div>}

      {proposals.map((p: any) => (
        <div key={p.id} style={{ border: "1px solid #eee", padding: 12, marginBottom: 8, borderRadius: 4 }}>
          <div style={{ display: "flex", justifyContent: "space-between", marginBottom: 4 }}>
            <strong>{p.title}</strong>
            <span style={{ fontSize: 12, color: "#666" }}>Status: {p.status} | v{p.version}</span>
          </div>
          {p.subtotal_paise != null && (
            <div style={{ fontSize: 12 }}>Subtotal: {(p.subtotal_paise / 100).toFixed(2)} {p.currency}</div>
          )}
          {p.total_paise != null ? (
            <div style={{ fontSize: 12 }}>Total: {(p.total_paise / 100).toFixed(2)} {p.currency}</div>
          ) : (
            <div style={{ fontSize: 12, color: "#888" }}>Total: UNKNOWN / INCOMPLETE</div>
          )}
          {p.scope_of_work && <div style={{ fontSize: 12, marginTop: 4 }}>Scope: {p.scope_of_work}</div>}
        </div>
      ))}
    </div>
  );
}