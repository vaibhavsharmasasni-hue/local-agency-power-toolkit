import { useState, useEffect } from "react";
import { listDiscoveries, createDiscovery } from "../api";
import { useOpportunityContext } from "../hooks/useOpportunityContext";

export default function CustomerDiscovery() {
  const ctx = useOpportunityContext();
  void ctx;
  const [discoveries, setDiscoveries] = useState<any[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [saving, setSaving] = useState(false);
  const [form, setForm] = useState({
    business_situation: "",
    pain_points: "",
    mandatory_requirements: "",
    budget: "",
    decision_maker: "",
  });

  const load = async () => {
    setLoading(true);
    setError("");
    try {
      const res = await listDiscoveries({ limit: 100 });
      setDiscoveries(res.items || res || []);
    } catch (e: any) {
      setError(e?.message || "Failed to load");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => { load(); }, []);

  const handleCreate = async () => {
    setSaving(true);
    setError("");
    try {
      const data = {
        business_situation: { current_operations: form.business_situation },
        business_problems: { pain_points: form.pain_points ? [form.pain_points] : [] },
        requirements: { mandatory_requirements: form.mandatory_requirements ? [form.mandatory_requirements] : [] },
        commercial_context: { budget_range: form.budget || null, decision_maker_context: form.decision_maker || null },
      };
      await createDiscovery(data);
      setForm({ business_situation: "", pain_points: "", mandatory_requirements: "", budget: "", decision_maker: "" });
      await load();
    } catch (e: any) {
      setError(e?.message || "Failed to save");
    } finally {
      setSaving(false);
    }
  };

  return (
    <div style={{ padding: 16 }}>
      <h2>Customer Discovery</h2>
      {ctx.oppId && <div style={{ fontSize: 12, color: "#555", marginBottom: 8 }}>Opportunity: {ctx.oppId}</div>}
      {error && <div style={{ color: "red", fontSize: 12, marginBottom: 8 }}>{error}</div>}
      <div style={{ marginBottom: 12 }}>
        <input placeholder="Business situation" value={form.business_situation} onChange={e => setForm({ ...form, business_situation: e.target.value })} style={{ width: "100%", marginBottom: 4 }} />
        <input placeholder="Pain points" value={form.pain_points} onChange={e => setForm({ ...form, pain_points: e.target.value })} style={{ width: "100%", marginBottom: 4 }} />
        <input placeholder="Mandatory requirements" value={form.mandatory_requirements} onChange={e => setForm({ ...form, mandatory_requirements: e.target.value })} style={{ width: "100%", marginBottom: 4 }} />
        <input placeholder="Budget" value={form.budget} onChange={e => setForm({ ...form, budget: e.target.value })} style={{ width: "100%", marginBottom: 4 }} />
        <input placeholder="Decision maker" value={form.decision_maker} onChange={e => setForm({ ...form, decision_maker: e.target.value })} style={{ width: "100%", marginBottom: 4 }} />
        <button onClick={handleCreate} disabled={saving}>{saving ? "Saving..." : "Save Discovery"}</button>
      </div>
      {loading ? <div>Loading...</div> : (
        <div>
          {discoveries.map((d, i) => (
            <div key={i} style={{ border: "1px solid #ddd", padding: 8, marginBottom: 4, fontSize: 12 }}>
              <strong>{d.id || i}</strong>
              <div>{JSON.stringify(d.business_situation)}</div>
            </div>
          ))}
          {discoveries.length === 0 && <div style={{ color: "#888", fontSize: 12 }}>No discoveries yet.</div>}
        </div>
      )}
    </div>
  );
}
