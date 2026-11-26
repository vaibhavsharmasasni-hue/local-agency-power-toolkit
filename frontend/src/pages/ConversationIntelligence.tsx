import { useState, useEffect } from "react";
import { useOpportunityContext } from "../hooks/useOpportunityContext";
import { listConversations, createConversation, listTurns, addTurn, generateResponse } from "../api";

export default function ConversationIntelligence() {
  const ctx = useOpportunityContext(); void ctx;
  const [conversations, setConversations] = useState<any[]>([]);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [turns, setTurns] = useState<any[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [input, setInput] = useState("");
  const [proposal, setProposal] = useState<any>(null);
  const [creating, setCreating] = useState(false);

  const loadConversations = async () => {
    setLoading(true);
    setError("");
    try {
      const res = await listConversations({ limit: 100 });
      setConversations(res.items || res || []);
    } catch (e: any) {
      setError(e?.message || "Failed to load");
    } finally {
      setLoading(false);
    }
  };

  const loadTurns = async (id: string) => {
    try {
      const res = await listTurns(id);
      setTurns(Array.isArray(res) ? res : res.items || []);
    } catch (e: any) {
      setError(e?.message || "Failed to load turns");
    }
  };

  useEffect(() => { loadConversations(); }, []);

  const handleSelect = async (id: string) => {
    setSelectedId(id);
    setProposal(null);
    await loadTurns(id);
  };

  const handleCreate = async () => {
    setCreating(true);
    setError("");
    try {
      const res = await createConversation({});
      await loadConversations();
      await handleSelect(res.id);
    } catch (e: any) {
      setError(e?.message || "Create failed");
    } finally {
      setCreating(false);
    }
  };

  const handleObjection = () => {
    window.location.hash = "#/objection-handling";
  };

  const handleSend = async () => {
    if (!selectedId || !input.trim()) return;
    setLoading(true);
    setError("");
    try {
      // Add customer turn
      await addTurn(selectedId, {
        conversation_session_id: selectedId,
        speaker: "customer",
        role: "customer",
        content: input.trim(),
        provenance: "CUSTOMER_STATED",
      });
      // Generate response
      const resp = await generateResponse(selectedId, input.trim());
      setProposal(resp);
      setInput("");
      await loadTurns(selectedId);
    } catch (e: any) {
      setError(e?.message || "Send failed");
    } finally {
      setLoading(false);
    }
  };

  const selectedConv = conversations.find((c: any) => c.id === selectedId);

  return (
    <div style={{ padding: 16 }}>
      <h2>Conversation Intelligence</h2>
      <p style={{ color: "#666", fontSize: 13 }}>Synthetic conversation workspace. Internal use only. Deterministic response generation.</p>
      {error && <div style={{ color: "red", marginBottom: 8 }}>{error}</div>}

      <div style={{ display: "flex", gap: 8, marginBottom: 12 }}>
        <button onClick={handleCreate} disabled={creating}>
          {creating ? "Creating..." : "New Conversation"}
        </button>
        <button onClick={handleObjection}>Handle Objection</button>
      </div>

      <div style={{ display: "flex", gap: 16 }}>
        <div style={{ width: 250, borderRight: "1px solid #eee", paddingRight: 12 }}>
          <h3 style={{ fontSize: 14 }}>Conversations</h3>
          {loading && <div>Loading...</div>}
          {!loading && conversations.length === 0 && <div style={{ color: "#999", fontSize: 12 }}>No conversations.</div>}
          {conversations.map((c: any) => (
            <div
              key={c.id}
              onClick={() => handleSelect(c.id)}
              style={{
                padding: 8,
                marginBottom: 4,
                borderRadius: 4,
                cursor: "pointer",
                background: selectedId === c.id ? "#e0f0ff" : "transparent",
                border: "1px solid #eee",
              }}
            >
              <div style={{ fontSize: 12, fontWeight: "bold" }}>{c.id.slice(0, 8)}</div>
              <div style={{ fontSize: 11, color: "#666" }}>Status: {c.status}</div>
            </div>
          ))}
        </div>

        <div style={{ flex: 1 }}>
          {selectedId ? (
            <>
              <div style={{ marginBottom: 8, fontSize: 12, color: "#666" }}>
                Session: {selectedId} | Status: {selectedConv?.status || "ACTIVE"}
              </div>
              <div style={{ border: "1px solid #eee", padding: 12, minHeight: 200, maxHeight: 400, overflowY: "auto", marginBottom: 12, borderRadius: 4 }}>
                {turns.length === 0 && <div style={{ color: "#999" }}>No turns yet. Start the conversation.</div>}
                {turns.map((t: any) => (
                  <div key={t.id} style={{ marginBottom: 8, textAlign: t.speaker === "customer" ? "right" : "left" }}>
                    <div style={{ display: "inline-block", maxWidth: "80%", padding: 8, borderRadius: 8, background: t.speaker === "customer" ? "#dcf8c6" : "#f0f0f0" }}>
                      <div style={{ fontSize: 11, color: "#666", marginBottom: 2 }}>{t.speaker} (turn {t.turn_number})</div>
                      <div style={{ fontSize: 13 }}>{t.content}</div>
                      {t.evidence_refs?.length > 0 && (
                        <div style={{ fontSize: 10, color: "#999", marginTop: 2 }}>Evidence: {t.evidence_refs.join(", ")}</div>
                      )}
                    </div>
                  </div>
                ))}
              </div>

              {proposal && (
                <div style={{ border: "1px solid #ddd", padding: 12, marginBottom: 12, borderRadius: 4, background: "#fffbe6" }}>
                  <strong style={{ fontSize: 13 }}>Proposed Response:</strong>
                  <div style={{ fontSize: 13, marginTop: 4, whiteSpace: "pre-wrap" }}>{proposal.proposed_response}</div>
                  {proposal.clarification_questions?.length > 0 && (
                    <div style={{ fontSize: 12, marginTop: 4 }}>
                      <strong>Clarification Questions:</strong>
                      {proposal.clarification_questions.map((q: string, i: number) => (
                        <div key={i} style={{ marginLeft: 8 }}>• {q}</div>
                      ))}
                    </div>
                  )}
                  {proposal.abstention_reason && (
                    <div style={{ fontSize: 12, marginTop: 4, color: "#c00" }}>
                      <strong>Abstention:</strong> {proposal.abstention_reason}
                    </div>
                  )}
                  {proposal.next_step && (
                    <div style={{ fontSize: 12, marginTop: 4, color: "#666" }}>
                      Next Step: {proposal.next_step}
                    </div>
                  )}
                </div>
              )}

              <div style={{ display: "flex", gap: 8 }}>
                <input
                  value={input}
                  onChange={(e) => setInput(e.target.value)}
                  placeholder="Type a customer message..."
                  style={{ flex: 1, padding: 8 }}
                  onKeyDown={(e) => { if (e.key === "Enter") handleSend(); }}
                />
                <button onClick={handleSend} disabled={loading || !input.trim()}>
                  {loading ? "Sending..." : "Send"}
                </button>
              </div>
            </>
          ) : (
            <div style={{ color: "#999" }}>Select or create a conversation to begin.</div>
          )}
        </div>
      </div>
    </div>
  );
}
