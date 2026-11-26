import { useState, useEffect } from "react";
import { listDiscoveries, createDiscovery, generateQuestions } from "../api";
import { useOpportunityContext } from "../hooks/useOpportunityContext";

export default function CustomerDiscovery() {
  const ctx = useOpportunityContext(); void ctx;
  const [discoveries, setDiscoveries] = useState<any[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [questions, setQuestions] = useState<any[]>([]);
  const [form, setForm] = useState({ business_situation: "", pain_points: "", mandatory_requirements: "", budget: "", decision_maker: "" });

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
    try {
      const data = {
        business_situation: { current_operations: form.business_situation },
        business_problems: { pain_points: form.pain_points ? [form.pain_points] : [] },
        requirements: { mandatory_requirements: form.mandatory_requirements ? [form.mandatory_requirements] : [] },
        commercial_context: { budget: form.budget || null, decision_maker: form.decision_maker || null },
      };
      await createDiscovery(data);
      setForm({ business_situation: "", pain_points: "", mandatory_requirements: "", budget: "", decision_maker: "" });
      await load();
    } catch (e: any) {
      setError(e?.message || "Create failed");
    }
  };

  const handleQuestions = async (id: string) => {
    try {
      const res = await generateQuestions(id);
      setQuestions(res.questions || []);
    } catch (e: any) {
      setError(e?.message || "Question generation failed");
    }
  };

  return (
    <div style={{ padding: 16 }}>
      <h2>Customer Discovery</h2>
      <p style={{ color: "#666", fontSize: 13 }}>Internal discovery workspace. Synthetic data only.</p>
      {error && <div style={{ color: "red", marginBottom: 8 }}>{error}</div>}
      <div style={{ border: "1px solid #ddd", padding: 12, marginBottom: 12, borderRadius: 4 }}>
        <input placeholder="Current operations" value={form.business_situation} onChange={(e) => setForm({ ...form, business_situation: e.target.value })} style={{ marginRight: 8, marginBottom: 4 }} />
        <input placeholder="Pain points" value={form.pain_points} onChange={(e) => setForm({ ...form, pain_points: e.target.value })} style={{ marginRight: 8, marginBottom: 4 }} />
        <input placeholder="Mandatory requirements" value={form.mandatory_requirements} onChange={(e) => setForm({ ...form, mandatory_requirements: e.target.value })} style={{ marginRight: 8, marginBottom: 4 }} />
        <input placeholder="Budget (or leave empty = UNKNOWN)" value={form.budget} onChange={(e) => setForm({ ...form, budget: e.target.value })} style={{ marginRight: 8, marginBottom: 4 }} />
        <input placeholder="Decision maker (or leave empty = UNKNOWN)" value={form.decision_maker} onChange={(e) => setForm({ ...form, decision_maker: e.target.value })} style={{ marginRight: 8, marginBottom: 4 }} />
        <button onClick={handleCreate}>Create Discovery</button>
      </div>
      {loading && <div>Loading...</div>}
      {!loading && discoveries.length === 0 && <div style={{ color: "#999" }}>No discoveries found.</div>}
      {discoveries.map((d: any) => (
        <div key={d.id} style={{ border: "1px solid #eee", padding: 12, marginBottom: 8, borderRadius: 4 }}>
          <strong>Discovery {d.id.slice(0, 8)}</strong>
          <div style={{ fontSize: 12 }}>Readiness: <b>{d.discovery_readiness}</b> | Version: {d.version}</div>
          <div style={{ fontSize: 12, marginTop: 4 }}>
            Budget: {d.commercial_context?.budget || "UNKNOWN"} | Decision maker: {d.commercial_context?.decision_maker || "UNKNOWN"}
          </div>
          <button onClick={() => handleQuestions(d.id)} style={{ marginTop: 4, marginRight: 4 }}>Generate Questions</button>
        </div>
      ))}
      {questions.length > 0 && (
        <div style={{ marginTop: 12, padding: 12, background: "#f5f5f5", borderRadius: 4 }}>
          <strong>SPIN/BANT Questions:</strong>
          {questions.map((q: any, i: number) => (
            <div key={i} style={{ fontSize: 12, marginTop: 4 }}>
              [{q.framework}] {q.type}: {q.question}
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
