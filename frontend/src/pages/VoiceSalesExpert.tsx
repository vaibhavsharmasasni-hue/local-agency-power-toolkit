// Phase 2-4 — Voice Sales Expert Page
// Connects voice conversation workspace to Sales Expert intelligence.
// Preserves tenant context, opportunity context, commercial permissions,
// and authoritative product information.
// No third-party AI agent — uses deterministic Sales Expert responses.

import { useState, useCallback, useEffect } from "react";
import { VoiceWorkspace, type VoiceAudioResponse } from "../components/VoiceWorkspace";
import {
  processVoiceTranscript,
  processVoiceAudio,
  cancelVoiceSpeech,
  getVoiceGuardrails,
  escalateVoiceConversation,
  listSalesOpportunities,
  getSalesContext,
  getSalesReadiness,
  getSalesGuardrails as getSalesExpertGuardrails,
  createSalesSession,
} from "../api";
import type { SalesReadinessGate, SalesCommercialGuardrails } from "../api";

interface VoiceSalesExpertProps {
  className?: string;
}

export default function VoiceSalesExpert({ className }: VoiceSalesExpertProps) {
  const [opportunities, setOpportunities] = useState<any[]>([]);
  const [selectedCandidateId, setSelectedCandidateId] = useState<string>("");
  const [selectedContext, setSelectedContext] = useState<any>(null);
  const [contextDetail, setContextDetail] = useState<any>(null);
  const [readiness, setReadiness] = useState<SalesReadinessGate | null>(null);
  const [guardrails, setGuardrails] = useState<SalesCommercialGuardrails | null>(null);
  const [session, setSession] = useState<any>(null);
  const [voiceGuardrails, setVoiceGuardrails] = useState<any>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  // Voice conversation handlers
  const handleTranscriptFinal = useCallback(
    async (text: string, lang: string = "en-US") => {
      if (!selectedContext) {
        setError("No opportunity context selected. Please select one first.");
        return;
      }
      setLoading(true);
      setError(null);
      try {
        const result = await processVoiceTranscript(
          text,
          lang,
          selectedContext.id
        );
        setLastAiResponse(result.response);
      } catch (e: any) {
        setError(e?.message ?? "Failed to process voice transcript");
      } finally {
        setLoading(false);
      }
    },
    [selectedContext]
  );

  const handleAudioCaptured = useCallback(
    async (blob: Blob, lang: string, filename?: string): Promise<VoiceAudioResponse | null> => {
      if (!selectedContext) {
        setError("No opportunity context selected. Please select one first.");
        return null;
      }
      setLoading(true);
      setError(null);
      try {
        const res = await processVoiceAudio(
          blob,
          lang,
          selectedContext.id,
          true,
          filename || "recording.wav"
        );
        if (res?.response) {
          setLastAiResponse(res.response);
        }
        return res;
      } catch (e: any) {
        setError(e?.message ?? "Failed to process audio");
        return null;
      } finally {
        setLoading(false);
      }
    },
    [selectedContext]
  );

  const handleCancelAudio = useCallback(async () => {
    try {
      await cancelVoiceSpeech();
    } catch {
      /* ignore */
    }
  }, []);

  // Note: lastAiResponse not used directly; VoiceWorkspace handles TTS
  // via its own state. We track it for display purposes.
  const [lastAiResponse, setLastAiResponse] = useState<string | null>(null);

  const loadOpportunities = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await listSalesOpportunities({ limit: 50 });
      setOpportunities(res.items || []);
    } catch (e: any) {
      setError(e?.message ?? "Failed to load opportunities");
    } finally {
      setLoading(false);
    }
  }, []);

  const loadContext = useCallback(async (id: string) => {
    setSelectedCandidateId(id);
    if (!id) return;
    setLoading(true);
    setError(null);
    setContextDetail(null);
    setReadiness(null);
    setSession(null);
    try {
      const [ctx, readinessData, guardrailsData] = await Promise.all([
        getSalesContext(id),
        getSalesReadiness(id),
        getSalesExpertGuardrails(),
      ]);
      setContextDetail(ctx);
      setReadiness(readinessData);
      setGuardrails(guardrailsData);

      // Create a sales session for voice conversation
      const oppCtx = ctx.sales_opportunity_context || ctx;
      const sess = await createSalesSession({
        sales_opportunity_context_id: oppCtx.id,
      });
      setSession(sess);
      setSelectedContext(oppCtx);
    } catch (e: any) {
      setError(e?.message ?? "Failed to load context");
    } finally {
      setLoading(false);
    }
  }, []);

  const loadVoiceGuardrails = useCallback(async () => {
    try {
      const g = await getVoiceGuardrails();
      setVoiceGuardrails(g);
    } catch (e: any) {
      // Non-fatal — voice guardrails are informational
      console.warn("Voice guardrails load failed:", e);
    }
  }, []);

  const handleEscalate = useCallback(async () => {
    if (!selectedContext) return;
    setLoading(true);
    setError(null);
    try {
      const result = await escalateVoiceConversation(
        selectedContext.id,
        "Human escalation requested via voice conversation"
      );
      setError(`Escalation created: ${result.escalation_id} (${result.status})`);
    } catch (e: any) {
      setError(e?.message ?? "Escalation failed");
    } finally {
      setLoading(false);
    }
  }, [selectedContext]);

  useEffect(() => {
    loadOpportunities();
    loadVoiceGuardrails();
  }, [loadOpportunities, loadVoiceGuardrails]);

  return (
    <div className={className}>
      <div style={{ background: "var(--surface)", border: "1px solid var(--warning, var(--border))", padding: "0.5rem 1rem", marginBottom: "1rem", borderRadius: "4px" }}>
        <strong style={{ color: "var(--warning, var(--text))" }}>INTERNAL SALES PREPARATION ONLY — VOICE ENABLED</strong>
        {" · "}SYNTHETIC DEMO — NOT REAL COMPANY DATA{" · "}
        <em>OUTREACH NOT AUTHORIZED · NO LIVE CALLS · NO PAYMENTS</em>
      </div>

      <h2>AI Sales Expert — Voice Conversation</h2>

      {error && <div style={{ color: "var(--danger)", marginBottom: "1rem" }}>{error}</div>}

      {/* Opportunity Selection */}
      <div style={{ marginBottom: "1rem" }}>
        <h3>Select Opportunity Context</h3>
        {loading && <div>Loading opportunities...</div>}
        {!loading && opportunities.length === 0 && (
          <div style={{ color: "var(--text-muted)" }}>No opportunities found.</div>
        )}
        {!loading && opportunities.length > 0 && (
          <select
            style={{ marginLeft: "0.5rem", padding: "0.4rem" }}
            onChange={(e) => loadContext(e.target.value)}
            value={selectedCandidateId}
          >
            <option value="">-- Select an opportunity --</option>
            {opportunities.map((o: any) => (
              <option key={o.id} value={o.candidate_id || o.id}>
                {o.company_name || o.id} ({o.readiness_state || "unknown"})
              </option>
            ))}
          </select>
        )}
      </div>

      {/* Context Detail */}
      {contextDetail && (
        <div style={{ marginBottom: "1rem", padding: "0.5rem", border: "1px solid var(--border)", borderRadius: "4px" }}>
          <h3>Opportunity Context</h3>
          <div><strong>Company:</strong> {contextDetail.company_name || "N/A"}</div>
          <div><strong>Candidate ID:</strong> {contextDetail.candidate_id}</div>
          <div><strong>Readiness:</strong> {contextDetail.readiness_state || "unknown"}</div>
          <div><strong>Authorization:</strong> {contextDetail.authorization_level}</div>
          <div><strong>Context ID:</strong> {selectedContext?.id}</div>
        </div>
      )}

      {/* Readiness & Guardrails */}
      {readiness && (
        <div style={{ marginBottom: "1rem", padding: "0.5rem", border: "1px solid var(--border)", borderRadius: "4px" }}>
          <h3>Sales Readiness</h3>
          <div>State: <span style={{ color: readiness.readiness_state === "INTERNAL_PREPARATION_ALLOWED" ? "var(--success)" : "var(--text)", fontWeight: "bold" }}>{readiness.readiness_state}</span></div>
          <div>Authorization: {readiness.authorization_level}</div>
          <div>CRM Import Approved: {readiness.crm_import_approved ? "Yes" : "No"}</div>
          {readiness.blocking_reasons && readiness.blocking_reasons.length > 0 && (
            <div style={{ marginTop: "0.5rem", fontSize: "0.85em", color: "var(--danger)" }}>
              <strong>Blocking:</strong> {readiness.blocking_reasons.join(", ")}
            </div>
          )}
        </div>
      )}

      {guardrails && (
        <div style={{ marginBottom: "1rem", padding: "0.5rem", border: "1px solid var(--border)", borderRadius: "4px" }}>
          <h3>Commercial Guardrails</h3>
          <div>Pricing Available: {guardrails.pricing_available ? "Yes" : "No (UNKNOWN)"}</div>
          <div>Discount Authority: {guardrails.discount_authority}</div>
          <div>No Invented Quotations: {guardrails.no_invented_quotations ? "Yes" : "No"}</div>
          <div>No Payment Execution: {guardrails.no_payment_execution ? "Yes" : "No"}</div>
          <div>No Contract Execution: {guardrails.no_contract_execution ? "Yes" : "No"}</div>
        </div>
      )}

      {voiceGuardrails && (
        <div style={{ marginBottom: "1rem", padding: "0.5rem", border: "1px solid var(--border)", borderRadius: "4px", background: "#fff8e1" }}>
          <h3>Voice Commercial Guardrails</h3>
          <div>Max Discount: {voiceGuardrails.max_discount_percent}%</div>
          <div>Currency: {voiceGuardrails.currency}</div>
          <div>Supported Languages: {voiceGuardrails.supported_languages?.join(", ")}</div>
          <div style={{ fontSize: "0.85em", color: "var(--text-muted)" }}>{voiceGuardrails.note}</div>
        </div>
      )}

      {/* Session */}
      {session && (
        <div style={{ marginBottom: "1rem", padding: "0.5rem", border: "1px solid var(--border)", borderRadius: "4px" }}>
          <h3>Voice Session</h3>
          <div>Session State: {session.session_state}</div>
          <div>Session ID: {session.id}</div>
          <div>Policy Version: {session.sales_policy_version}</div>
        </div>
      )}

      {/* Voice Workspace */}
      <VoiceWorkspace
        onTranscriptFinal={handleTranscriptFinal}
        onAudioCaptured={handleAudioCaptured}
        onCancelAudio={handleCancelAudio}
        onEscalate={handleEscalate}
      />

      {/* Last AI Response */}
      {lastAiResponse && (
        <div style={{ marginTop: "1rem", padding: "0.5rem", background: "#e8f5e9", borderRadius: "4px" }}>
          <strong>Last AI Response:</strong> {lastAiResponse}
        </div>
      )}
    </div>
  );
}
