import { useState } from "react";

export default function CustomerMemory() {
  const [customerId, setCustomerId] = useState("");
  return (
    <div style={{ padding: 16 }}>
      <h2>Customer Memory</h2>
      <input value={customerId} onChange={e => setCustomerId(e.target.value)} placeholder="Customer ID" />
      <p style={{ fontSize: 12, color: "#888" }}>Memory records load for the entered customer.</p>
    </div>
  );
}
