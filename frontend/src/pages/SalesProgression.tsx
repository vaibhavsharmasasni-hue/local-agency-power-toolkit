import { useState } from "react";

export default function SalesProgression() {
  const [oppId, setOppId] = useState("");
  return (
    <div style={{ padding: 16 }}>
      <h2>Sales Progression</h2>
      <input value={oppId} onChange={e => setOppId(e.target.value)} placeholder="Opportunity ID" />
      <p style={{ fontSize: 12, color: "#888" }}>Stage timeline and readiness display here.</p>
    </div>
  );
}
