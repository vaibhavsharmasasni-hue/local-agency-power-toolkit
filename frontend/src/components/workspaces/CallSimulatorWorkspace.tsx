import { useState, useEffect, useRef } from "react";
import {
  startSimulationCall,
  getSimulationCall,
  listSimulationCalls,
  updateSimulationCallState,
  endSimulationCall,
  submitSimulationEvent,
  getSimulationEvents,
  listSimulationRecordings,
  SimulationCallCreate,
  SimulationCallRead,
  SimulationEventCreate,
  SimulationEventRead,
  SimulationRecordingRead,
  SimulationState,
  SimulationEventType,
} from "../../api/endpoints";

interface CallFormData {
  campaign_id: string;
  from_number: string;
  to_number: string;
  contact_id: string;
  direction: "INBOUND" | "OUTBOUND";
  simulate_duration_seconds: number;
  simulate_events: boolean;
  initial_state: SimulationState;
}

interface EventFormData {
  event_type: SimulationEventType;
  timestamp_ms: number;
  data: Record<string, unknown>;
}

const DEFAULT_CALL_FORM: CallFormData = {
  campaign_id: "",
  from_number: "+15551234567",
  to_number: "+15559876543",
  contact_id: "",
  direction: "OUTBOUND",
  simulate_duration_seconds: 120,
  simulate_events: true,
  initial_state: "INITIATED",
};

const DEFAULT_EVENT_FORM: EventFormData = {
  event_type: "AUDIO_START",
  timestamp_ms: 0,
  data: {},
};

const STATES: SimulationState[] = [
  "INITIATED",
  "RINGING",
  "ANSWERED",
  "IN_PROGRESS",
  "HOLD",
  "TRANSFERRING",
  "ENDED",
  "FAILED",
  "BUSY",
  "NO_ANSWER",
];

const EVENT_TYPES: SimulationEventType[] = [
  "AUDIO_START",
  "AUDIO_STOP",
  "DTMF_RECEIVED",
  "SPEECH_RECOGNIZED",
  "CALL_STATE_CHANGE",
  "TRANSFER_INITIATED",
  "TRANSFER_COMPLETED",
  "RECORDING_STARTED",
  "RECORDING_STOPPED",
  "ERROR_OCCURRED",
  "CUSTOM",
];

const STATE_COLORS: Record<SimulationState, string> = {
  INITIATED: "bg-gray-100 text-gray-800",
  RINGING: "bg-blue-100 text-blue-800",
  ANSWERED: "bg-yellow-100 text-yellow-800",
  IN_PROGRESS: "bg-green-100 text-green-800",
  HOLD: "bg-orange-100 text-orange-800",
  TRANSFERRING: "bg-purple-100 text-purple-800",
  ENDED: "bg-gray-200 text-gray-600",
  FAILED: "bg-red-100 text-red-800",
  BUSY: "bg-red-100 text-red-800",
  NO_ANSWER: "bg-orange-100 text-orange-800",
};

const DIRECTION_COLORS = {
  INBOUND: "bg-blue-100 text-blue-800",
  OUTBOUND: "bg-green-100 text-green-800",
};

export function CallSimulatorWorkspace() {
  const [activeTab, setActiveTab] = useState<"calls" | "events" | "recordings">("calls");
  const [calls, setCalls] = useState<SimulationCallRead[]>([]);
  const [selectedCall, setSelectedCall] = useState<SimulationCallRead | null>(null);
  const [callEvents, setCallEvents] = useState<SimulationEventRead[]>([]);
  const [recordings, setRecordings] = useState<SimulationRecordingRead[]>([]);
  const [callForm, setCallForm] = useState<CallFormData>(DEFAULT_CALL_FORM);
  const [eventForm, setEventForm] = useState<EventFormData>(DEFAULT_EVENT_FORM);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [success, setSuccess] = useState<string | null>(null);
  const [, setAutoRefresh] = useState(false);
  const [simulating, setSimulating] = useState(false);
  const eventSourceRef = useRef<EventSource | null>(null);
  const refreshIntervalRef = useRef<number | null>(null);

  useEffect(() => {
    loadCalls();
    loadRecordings();
    return () => {
      stopAutoRefresh();
      if (eventSourceRef.current) {
        eventSourceRef.current.close();
      }
    };
  }, []);

  const loadCalls = async () => {
    try {
      const response = await listSimulationCalls({ limit: 50 });
      setCalls(response.items);
    } catch (err) {
      console.error("Failed to load calls:", err);
    }
  };

  const loadRecordings = async () => {
    try {
      const response = await listSimulationRecordings({ limit: 50 });
      setRecordings(response.items);
    } catch (err) {
      console.error("Failed to load recordings:", err);
    }
  };

  const loadCallDetails = async (callId: string) => {
    try {
      const call = await getSimulationCall(callId);
      setSelectedCall(call);
      if (call.id) {
        const events = await getSimulationEvents(call.id);
        setCallEvents(events);
      }
    } catch (err) {
      console.error("Failed to load call details:", err);
    }
  };

  const handleCallSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setLoading(true);
    setError(null);
    setSuccess(null);
    try {
      const createData: SimulationCallCreate = {
        campaign_id: callForm.campaign_id,
        from_number: callForm.from_number,
        to_number: callForm.to_number,
        phone_number: callForm.from_number,
        contact_id: callForm.contact_id,
        direction: callForm.direction,
        simulate_duration_seconds: callForm.simulate_duration_seconds,
        simulate_events: callForm.simulate_events,
        initial_state: callForm.initial_state,
      };
      const call = await startSimulationCall(createData);
      setSuccess("Simulation call started");
      setCallForm(DEFAULT_CALL_FORM);
      await loadCalls();
      loadCallDetails(call.id);
    } catch (err: any) {
      setError(err.response?.data?.detail || "Failed to start simulation call");
    } finally {
      setLoading(false);
    }
  };

  const handleEventSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selectedCall) return;
    setLoading(true);
    setError(null);
    setSuccess(null);
    try {
      const eventData: SimulationEventCreate = {
        call_id: selectedCall.id,
        event_type: eventForm.event_type,
        timestamp_ms: eventForm.timestamp_ms,
        data: Object.keys(eventForm.data).length > 0 ? eventForm.data : undefined,
      };
      await submitSimulationEvent(eventData);
      setSuccess("Event submitted");
      setEventForm(DEFAULT_EVENT_FORM);
      await loadCallDetails(selectedCall.id);
    } catch (err: any) {
      setError(err.response?.data?.detail || "Failed to submit event");
    } finally {
      setLoading(false);
    }
  };

  const handleStateChange = async (newState: SimulationState) => {
    if (!selectedCall) return;
    setLoading(true);
    try {
      await updateSimulationCallState(selectedCall.id, newState);
      setSuccess(`Call state changed to ${newState}`);
      await loadCallDetails(selectedCall.id);
      await loadCalls();
    } catch (err: any) {
      setError(err.response?.data?.detail || "Failed to change state");
    } finally {
      setLoading(false);
    }
  };

  const handleEndCall = async () => {
    if (!selectedCall) return;
    if (!confirm("End this simulation call?")) return;
    setLoading(true);
    try {
      await endSimulationCall(selectedCall.id);
      setSuccess("Call ended");
      await loadCalls();
      setSelectedCall(null);
      setCallEvents([]);
    } catch (err: any) {
      setError(err.response?.data?.detail || "Failed to end call");
    } finally {
      setLoading(false);
    }
  };

  const stopAutoRefresh = () => {
    setAutoRefresh(false);
    if (refreshIntervalRef.current) {
      clearInterval(refreshIntervalRef.current);
      refreshIntervalRef.current = null;
    }
  };

  const simulateFullCall = async () => {
    if (!selectedCall) return;
    setSimulating(true);
    setLoading(true);
    try {
      const states: SimulationState[] = ["RINGING", "ANSWERED", "IN_PROGRESS", "ENDED"];
      const events: SimulationEventType[] = ["AUDIO_START", "SPEECH_RECOGNIZED", "DTMF_RECEIVED", "AUDIO_STOP"];

      for (let i = 0; i < states.length; i++) {
        await updateSimulationCallState(selectedCall.id, states[i]);
        if (events[i]) {
          await submitSimulationEvent({
            call_id: selectedCall.id,
            event_type: events[i],
            timestamp_ms: i * 30000,
            data: { simulated: true },
          });
        }
        await new Promise(r => setTimeout(r, 500));
      }
      setSuccess("Full call simulation completed");
      await loadCallDetails(selectedCall.id);
    } catch (err: any) {
      setError(err.response?.data?.detail || "Simulation failed");
    } finally {
      setLoading(false);
      setSimulating(false);
    }
  };

  const formatDuration = (seconds: number | null) => {
    if (!seconds) return "-";
    const mins = Math.floor(seconds / 60);
    const secs = seconds % 60;
    return `${mins}:${secs.toString().padStart(2, "0")}`;
  };

  const formatDate = (dateStr: string | null) => {
    if (!dateStr) return "-";
    return new Date(dateStr).toLocaleString();
  };

  return (
    <div className="workspace call-simulator">
      <div className="workspace-header">
        <h1>Call Simulator</h1>
        <p className="workspace-description">
          Simulate telephony calls with realistic state transitions and events. All calls are SIMULATION_ONLY - no live calls are made.
        </p>
      </div>

      <div className="workspace-tabs">
        <button className={activeTab === "calls" ? "active" : ""} onClick={() => { setActiveTab("calls"); setSelectedCall(null); }}>
          Calls
        </button>
        <button className={activeTab === "events" ? "active" : ""} onClick={() => setActiveTab("events")}>
          Events
        </button>
        <button className={activeTab === "recordings" ? "active" : ""} onClick={() => setActiveTab("recordings")}>
          Recordings
        </button>
      </div>

      {error && <div className="alert alert-error">{error}</div>}
      {success && <div className="alert alert-success">{success}</div>}

      {activeTab === "calls" && (
        <div className="calls-tab">
          <div className="section-header">
            <h2>Simulation Calls</h2>
            <button className="btn btn-primary" onClick={() => { setSelectedCall(null); }}>
              New Call
            </button>
          </div>

          <div className="calls-layout">
            <div className="calls-list-panel">
              {calls.length === 0 ? (
                <p className="empty-state">No simulation calls yet</p>
              ) : (
                <table className="data-table">
                  <thead>
                    <tr>
                      <th>ID</th>
                      <th>Direction</th>
                      <th>From</th>
                      <th>To</th>
                      <th>State</th>
                      <th>Duration</th>
                      <th>Events</th>
                      <th>Started</th>
                    </tr>
                  </thead>
                  <tbody>
                    {calls.map((call) => (
                      <tr key={call.id} onClick={() => loadCallDetails(call.id)} style={{ cursor: "pointer" }} className={selectedCall?.id === call.id ? "selected" : ""}>
                        <td><code>{call.id.substring(0, 8)}...</code></td>
                        <td><span className={`status-badge ${DIRECTION_COLORS[call.direction as "INBOUND" | "OUTBOUND"]}`}>{call.direction}</span></td>
                        <td>{call.from_number}</td>
                        <td>{call.to_number}</td>
                        <td><span className={`status-badge ${STATE_COLORS[call.current_state as SimulationState]}`}>{call.current_state}</span></td>
                        <td>{formatDuration(call.duration_seconds ?? 0)}</td>
                        <td>{call.total_events}</td>
                        <td>{formatDate(call.started_at ?? "")}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              )}
            </div>

            {selectedCall && (
              <div className="call-detail-panel">
                <div className="call-header">
                  <h3>Call Details</h3>
                  <span className={`status-badge ${STATE_COLORS[selectedCall.current_state as SimulationState]}`}>{selectedCall.current_state}</span>
                </div>

                <div className="call-info-grid">
                  <div className="info-item">
                    <label>Call ID</label>
                    <span><code>{selectedCall.id}</code></span>
                  </div>
                  <div className="info-item">
                    <label>Direction</label>
                    <span><span className={`status-badge ${DIRECTION_COLORS[selectedCall.direction as "INBOUND" | "OUTBOUND"]}`}>{selectedCall.direction}</span></span>
                  </div>
                  <div className="info-item">
                    <label>From</label>
                    <span>{selectedCall.from_number}</span>
                  </div>
                  <div className="info-item">
                    <label>To</label>
                    <span>{selectedCall.to_number}</span>
                  </div>
                  <div className="info-item">
                    <label>Contact ID</label>
                    <span><code>{selectedCall.contact_id || "-"}</code></span>
                  </div>
                  <div className="info-item">
                    <label>Campaign ID</label>
                    <span><code>{selectedCall.campaign_id || "-"}</code></span>
                  </div>
                  <div className="info-item">
                    <label>Duration</label>
                    <span>{formatDuration(selectedCall.duration_seconds ?? 0)}</span>
                  </div>
                  <div className="info-item">
                    <label>Total Events</label>
                    <span>{selectedCall.total_events}</span>
                  </div>
                  <div className="info-item">
                    <label>Simulated Events</label>
                    <span>{selectedCall.simulated_events_count}</span>
                  </div>
                  <div className="info-item">
                    <label>Started</label>
                    <span>{formatDate(selectedCall.started_at ?? "")}</span>
                  </div>
                  <div className="info-item">
                    <label>Ended</label>
                    <span>{formatDate(selectedCall.ended_at ?? "")}</span>
                  </div>
                </div>

                <div className="call-actions">
                  <div className="state-controls">
                    <label>Change State:</label>
                    <div className="state-buttons">
                      {STATES.filter(s => s !== selectedCall.current_state).map((state) => (
                        <button
                          key={state}
                          className="btn btn-sm"
                          onClick={() => handleStateChange(state)}
                          disabled={loading}
                        >
                          {state}
                        </button>
                      ))}
                    </div>
                  </div>
                  <div className="simulation-controls">
                    <button className="btn btn-primary" onClick={simulateFullCall} disabled={loading || simulating}>
                      {simulating ? "Simulating..." : "Run Full Simulation"}
                    </button>
                    <button className="btn btn-danger" onClick={handleEndCall} disabled={loading || selectedCall.current_state === "ENDED" || selectedCall.current_state === "FAILED"}>
                      End Call
                    </button>
                  </div>
                </div>

                <div className="call-events-preview">
                  <h4>Recent Events</h4>
                  {callEvents.length === 0 ? (
                    <p className="empty-state">No events yet</p>
                  ) : (
                    <table className="data-table compact">
                      <thead>
                        <tr>
                          <th>Type</th>
                          <th>Time (ms)</th>
                          <th>Data</th>
                        </tr>
                      </thead>
                      <tbody>
                        {callEvents.slice(-10).map((event) => (
                          <tr key={event.id}>
                            <td>{event.event_type}</td>
                            <td>{event.timestamp_ms}</td>
                            <td><code>{JSON.stringify(event.data)}</code></td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  )}
                </div>
              </div>
            )}
          </div>

          {!selectedCall && (
            <form onSubmit={handleCallSubmit} className="form-panel">
              <h3>Create New Simulation Call</h3>
              <div className="form-row">
                <div className="form-group">
                  <label>Campaign ID *</label>
                  <input
                    type="text"
                    value={callForm.campaign_id}
                    onChange={(e) => setCallForm({ ...callForm, campaign_id: e.target.value })}
                    required
                    placeholder="campaign-uuid"
                  />
                </div>
                <div className="form-group">
                  <label>Direction</label>
                  <select
                    value={callForm.direction}
                    onChange={(e) => setCallForm({ ...callForm, direction: e.target.value as "INBOUND" | "OUTBOUND" })}
                  >
                    <option value="OUTBOUND">Outbound</option>
                    <option value="INBOUND">Inbound</option>
                  </select>
                </div>
              </div>
              <div className="form-row">
                <div className="form-group">
                  <label>From Number *</label>
                  <input
                    type="tel"
                    value={callForm.from_number}
                    onChange={(e) => setCallForm({ ...callForm, from_number: e.target.value })}
                    required
                    placeholder="+15551234567"
                  />
                </div>
                <div className="form-group">
                  <label>To Number *</label>
                  <input
                    type="tel"
                    value={callForm.to_number}
                    onChange={(e) => setCallForm({ ...callForm, to_number: e.target.value })}
                    required
                    placeholder="+15559876543"
                  />
                </div>
              </div>
              <div className="form-row">
                <div className="form-group">
                  <label>Contact ID (optional)</label>
                  <input
                    type="text"
                    value={callForm.contact_id}
                    onChange={(e) => setCallForm({ ...callForm, contact_id: e.target.value })}
                    placeholder="contact-uuid"
                  />
                </div>
                <div className="form-group">
                  <label>Initial State</label>
                  <select
                    value={callForm.initial_state}
                    onChange={(e) => setCallForm({ ...callForm, initial_state: e.target.value as SimulationState })}
                  >
                    {STATES.map((s) => <option key={s} value={s}>{s}</option>)}
                  </select>
                </div>
              </div>
              <div className="form-row">
                <div className="form-group">
                  <label>Simulate Duration (seconds)</label>
                  <input
                    type="number"
                    value={callForm.simulate_duration_seconds}
                    onChange={(e) => setCallForm({ ...callForm, simulate_duration_seconds: parseInt(e.target.value) })}
                    min={10}
                    max={3600}
                  />
                </div>
                <div className="form-group checkbox-label">
                  <input
                    type="checkbox"
                    checked={callForm.simulate_events}
                    onChange={(e) => setCallForm({ ...callForm, simulate_events: e.target.checked })}
                  />
                  Auto-generate events
                </div>
              </div>
              <div className="form-actions">
                <button type="submit" className="btn btn-primary" disabled={loading}>
                  {loading ? "Starting..." : "Start Simulation Call"}
                </button>
              </div>
            </form>
          )}
        </div>
      )}

      {activeTab === "events" && (
        <div className="events-tab">
          <div className="section-header">
            <h2>Call Events</h2>
          </div>

          {selectedCall ? (
            <div className="events-layout">
              <div className="call-selector">
                <h4>Selected Call: {selectedCall.from_number} → {selectedCall.to_number} ({selectedCall.current_state})</h4>
              </div>

              <form onSubmit={handleEventSubmit} className="form-panel">
                <h3>Submit Event</h3>
                <div className="form-row">
                  <div className="form-group">
                    <label>Event Type *</label>
                    <select
                      value={eventForm.event_type}
                      onChange={(e) => setEventForm({ ...eventForm, event_type: e.target.value as SimulationEventType })}
                      required
                    >
                      {EVENT_TYPES.map((t) => <option key={t} value={t}>{t.replace(/_/g, " ")}</option>)}
                    </select>
                  </div>
                  <div className="form-group">
                    <label>Timestamp (ms from call start) *</label>
                    <input
                      type="number"
                      value={eventForm.timestamp_ms}
                      onChange={(e) => setEventForm({ ...eventForm, timestamp_ms: parseInt(e.target.value) })}
                      min={0}
                      required
                    />
                  </div>
                </div>
                <div className="form-group">
                  <label>Data (JSON)</label>
                  <textarea
                    value={JSON.stringify(eventForm.data, null, 2)}
                    onChange={(e) => {
                      try {
                        setEventForm({ ...eventForm, data: JSON.parse(e.target.value) });
                      } catch {}
                    }}
                    rows={4}
                    placeholder='{"confidence": 0.95, "transcript": "Hello", "digits": "1"}'
                  />
                </div>
                <div className="form-actions">
                  <button type="submit" className="btn btn-primary" disabled={loading}>
                    {loading ? "Submitting..." : "Submit Event"}
                  </button>
                </div>
              </form>

              <div className="events-list">
                {callEvents.length === 0 ? (
                  <p className="empty-state">No events for this call</p>
                ) : (
                  <table className="data-table">
                    <thead>
                      <tr>
                        <th>ID</th>
                        <th>Type</th>
                        <th>Timestamp (ms)</th>
                        <th>Data</th>
                        <th>Created</th>
                      </tr>
                    </thead>
                    <tbody>
                      {callEvents.map((event) => (
                        <tr key={event.id}>
                          <td><code>{event.id.substring(0, 8)}...</code></td>
                          <td>{event.event_type}</td>
                          <td>{event.timestamp_ms}</td>
                          <td><code>{JSON.stringify(event.data)}</code></td>
                          <td>{formatDate(event.created_at)}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                )}
              </div>
            </div>
          ) : (
            <div className="empty-state-large">
              <p>Select a call from the Calls tab to view and submit events</p>
            </div>
          )}
        </div>
      )}

      {activeTab === "recordings" && (
        <div className="recordings-tab">
          <div className="section-header">
            <h2>Simulation Recordings</h2>
          </div>

          <div className="recordings-list">
            {recordings.length === 0 ? (
              <p className="empty-state">No recordings yet</p>
            ) : (
              <table className="data-table">
                <thead>
                  <tr>
                    <th>ID</th>
                    <th>Call ID</th>
                    <th>Format</th>
                    <th>Duration</th>
                    <th>Size (KB)</th>
                    <th>Storage Path</th>
                    <th>Created</th>
                  </tr>
                </thead>
                <tbody>
                  {recordings.map((recording) => (
                    <tr key={recording.id}>
                      <td><code>{recording.id.substring(0, 8)}...</code></td>
                      <td><code>{recording.call_id.substring(0, 8)}...</code></td>
                      <td>{recording.format}</td>
                      <td>{formatDuration(recording.duration_seconds)}</td>
                      <td>{recording.size_bytes ? Math.round(recording.size_bytes / 1024) : "-"}</td>
                      <td><code>{recording.storage_path}</code></td>
                      <td>{formatDate(recording.created_at)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            )}
          </div>
        </div>
      )}
    </div>
  );
}