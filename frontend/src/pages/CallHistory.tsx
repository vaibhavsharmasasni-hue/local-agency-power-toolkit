import { useState, useEffect } from "react";
import { api } from "../api/client";
import { AuditEventRead } from "../api/types";

export default function CallHistoryPage() {
  const [events, setEvents] = useState<AuditEventRead[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api
      .get<AuditEventRead[]>("/api/v1/call-history")
      .then((data) => {
        setEvents(data);
        setLoading(false);
      })
      .catch((err) => {
        setError(err.message);
        setLoading(false);
      });
  }, []);

  if (loading) return <div>Loading call history...</div>;
  if (error) return <div>Error loading call history: {error}</div>;

  return (
    <section className="module">
      <h2 id="call-history-heading">Call History &amp; Audit</h2>
      <table>
        <thead>
          <tr>
            <th>Entity Type</th>
            <th>Entity ID</th>
            <th>Event Type</th>
            <th>Actor</th>
            <th>Correlation ID</th>
          </tr>
        </thead>
        <tbody>
          {events.map((event) => (
            <tr key={event.id}>
              <td>{event.entity_type}</td>
              <td>{event.entity_id}</td>
              <td>{event.event_type}</td>
              <td>{event.actor}</td>
              <td>{event.correlation_id || "—"}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </section>
  );
}
