import { useState, useEffect } from "react";
import { useOpportunityContext } from "../hooks/useOpportunityContext";
import { listMatches, runMatching, listDiscoveries } from "../api";

export default function SolutionMatching() {
  const ctx = useOpportunityContext(); void ctx;
  const [matches, setMatches] = useState<any[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [discoveryId, setDiscoveryId] = useState("");

  const load = async () => {
    setLoading(true);
    setError("");
    try {
      const res = await listMatches({ limit: 100 });
      setMatches(res.items || res || []);
      // auto-select latest discovery if available
      const dRes = await listDiscoveries({ limit: 10 });
      const items = dRes.items || dRes || [];
      if (items.length > 0 && !discoveryId) {
        setDiscoveryId(items[0].id);
      }
    } catch (e: any) {
      setError(e?.message || "Failed to load");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => { load(); }, []);

  const handleRun = async () => {
    if (!discoveryId) return;
    setLoading(true);
    setError("");
    try {
      await runMatching(discoveryId);
      await load();
    } catch (e: any) {
      setError(e?.message || "Matching failed");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div style={{ padding: 16 }}>
      <h2>Solution Matching</h2>
      <p style={{ color: "#666", fontSize: 13 }}>Consultative solution matching. Synthetic data only.</p>
      {error && <div style={{ color: "red", marginBottom: 8 }}>{error}</div>}
      <div style={{ marginBottom: 12 }}>
        <input placeholder="Customer Discovery ID" value={discoveryId} onChange={(e) => setDiscoveryId(e.target.value)} style={{ marginRight: 8 }} />
        <button onClick={handleRun}>Run Matching</button>
      </div>
      {loading && <div>Loading...</div>}
      {!loading && matches.length === 0 && <div style={{ color: "#999" }}>No matches found. Run matching with a discovery ID.</div>}
      {matches.map((m: any) => (
        <div key={m.id} style={{ border: "1px solid #eee", padding: 12, marginBottom: 8, borderRadius: 4 }}>
          <strong>Match {m.id.slice(0, 8)}</strong>
          <div style={{ fontSize: 12 }}>Disposition: <b>{m.disposition}</b> | Score: {m.match_score}</div>
          {m.proposed_benefit && <div style={{ fontSize: 12, marginTop: 4 }}>Benefit: {m.proposed_benefit}</div>}
          {m.matched_requirements?.length > 0 && (
            <div style={{ fontSize: 12, marginTop: 4 }}>Matched: {m.matched_requirements.join(", ")}</div>
          )}
          {m.unmatched_requirements?.length > 0 && (
            <div style={{ fontSize: 12, marginTop: 4, color: "#c00" }}>Unmatched: {m.unmatched_requirements.join(", ")}</div>
          )}
          {m.known_limitations?.length > 0 && (
            <div style={{ fontSize: 12, marginTop: 4, color: "#999" }}>Limitations: {m.known_limitations.join(", ")}</div>
          )}
          {m.is_stale && <div style={{ fontSize: 12, color: "red", marginTop: 4 }}>STALE: {m.stale_reason}</div>}
        </div>
      ))}
      <button onClick={() => { window.location.hash = "#/conversation-intelligence"; }} style={{ marginTop: 12 }}>Start Sales Conversation</button>
    </div>
  );
}
