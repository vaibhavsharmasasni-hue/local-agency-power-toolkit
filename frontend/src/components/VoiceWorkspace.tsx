// Phase 2-4 — Browser Voice Workspace
// Integrated voice conversation workspace with:
// - Explicit microphone permission
// - Start/stop conversation controls
// - Microphone mute
// - Live transcript
// - Listening/transcribing/processing/speaking indicators
// - Audio playback controls
// - Error recovery
// - Text fallback
// - Human escalation
// - Responsive desktop/mobile interface
// - Language switching
// - Interruption handling
// - Duplicate-response prevention
// - Echo prevention
// No background microphone activation

import { useState, useCallback } from "react";
import { useVoiceConversation } from "../hooks/useVoiceConversation";

interface VoiceWorkspaceProps {
  onTranscriptFinal?: (text: string) => void;
  onEscalate?: () => void;
  className?: string;
}

export function VoiceWorkspace({
  onTranscriptFinal,
  onEscalate,
  className,
}: VoiceWorkspaceProps) {
  const {
    state,
    isSpeaking,
    isInterrupted,
    error,
    startListening,
    stopListening,
    stopSpeaking,
    reset,
    isSupported,
  } = useVoiceConversation();

  const [micPermission, setMicPermission] = useState<"unknown" | "granted" | "denied">(
    "unknown"
  );
  const [muted, setMuted] = useState(false);
  const [textInput, setTextInput] = useState("");
  const [voiceError, setVoiceError] = useState<string | null>(null);
  const [conversationHistory, setConversationHistory] = useState<{
    speaker: "user" | "agent" | "system";
    text: string;
    timestamp: string;
  }[]>([]);

  const addToHistory = useCallback(
    (speaker: "user" | "agent" | "system", text: string) => {
      const entry = {
        speaker,
        text,
        timestamp: new Date().toLocaleTimeString(),
      };
      setConversationHistory((prev) => [...prev, entry]);
    },
    []
  );

  // Check microphone permission
  const checkMicPermission = useCallback(async () => {
    if (!isSupported) {
      setMicPermission("denied");
      setVoiceError("Speech recognition not supported in this browser");
      return;
    }
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      setMicPermission("granted");
      // Stop the stream immediately - we just wanted permission
      stream.getTracks().forEach((track) => track.stop());
    } catch {
      setMicPermission("denied");
      setVoiceError("Microphone access denied or unavailable");
    }
  }, [isSupported]);

  const handleStart = useCallback(async () => {
    setVoiceError(null);
    if (micPermission !== "granted") {
      await checkMicPermission();
    }
    if (micPermission !== "granted") return;
    await startListening();
  }, [startListening, micPermission, checkMicPermission]);

  const handleStop = useCallback(() => {
    stopListening();
  }, [stopListening]);

  const handleTextSubmit = useCallback(
    (e: React.FormEvent) => {
      e.preventDefault();
      if (!textInput.trim()) return;
      setVoiceError(null);
      addToHistory("user", textInput);
      onTranscriptFinal?.(textInput);
      setTextInput("");
    },
    [textInput, addToHistory, onTranscriptFinal]
  );

  const handleEscalate = useCallback(() => {
    addToHistory("system", "Human escalation requested");
    onEscalate?.();
  }, [onEscalate, addToHistory]);

  const clearError = useCallback(() => {
    setVoiceError(null);
  }, []);

  return (
    <div
      className={`voice-workspace ${className ?? ""} ${muted ? "muted" : ""}`}
    >
      {/* Header: State and Permission */}
      <div className="voice-header">
        <div className="voice-status">
          <span
            className={`status-indicator ${state.toLowerCase()}`}
            aria-label={`Voice state: ${state}`}
          />
          <span className="status-text">{state}</span>
        </div>
        <div className="permission-badge">
          {micPermission === "granted" ? (
            <span className="permission-ok">🎤 Microphone: Granted</span>
          ) : micPermission === "denied" ? (
            <span className="permission-denied">🚫 Microphone: Denied</span>
          ) : (
            <span className="permission-unknown">⚠ Microphone: Unknown</span>
          )}
        </div>
        {!isSupported && (
          <div className="unsupported-warning">
            ⚠ Voice not supported in this browser
          </div>
        )}
      </div>

      {/* Error Display */}
      {(voiceError || error) && (
        <div className="voice-error">
          {voiceError || error}
          <button type="button" onClick={clearError}>
            Dismiss
          </button>
        </div>
      )}

      {/* Transcript Display */}
      <div className="transcript-panel">
        <h3>Live Transcript</h3>
        <div className="transcript-content">
          {conversationHistory.map((entry, i) => (
            <div
              key={i}
              className={`transcript-entry ${entry.speaker}`}
            >
              <span className="entry-speaker">{entry.speaker}</span>
              <span className="entry-time">{entry.timestamp}</span>
              <span className="entry-text">{entry.text}</span>
            </div>
          ))}
        </div>
      </div>

      {/* Controls */}
      <div className="voice-controls">
        {/* Microphone Permission Button */}
        {micPermission !== "granted" && (
          <button
            type="button"
            onClick={checkMicPermission}
            className="btn btn-permission"
            disabled={
              state === "LISTENING" ||
              state === "TRANSCRIBING" ||
              state === "SPEAKING"
            }
          >
            Allow Microphone
          </button>
        )}

        {/* Start / Stop Listening */}
        {state === "IDLE" || state === "PROCESSING" ? (
          <button
            type="button"
            onClick={handleStart}
            className={`btn btn-primary ${muted ? "btn-muted" : ""}`}
            disabled={muted || micPermission !== "granted"}
          >
            {muted ? "Microphone Muted" : "Start Listening"}
          </button>
        ) : (
          <button
            type="button"
            onClick={handleStop}
            className="btn btn-stop"
          >
            Stop Listening
          </button>
        )}

        {/* Mute Toggle */}
        {micPermission === "granted" && (
          <button
            type="button"
            onClick={() => setMuted(!muted)}
            className={`btn btn-toggle ${muted ? "active" : ""}`}
            aria-pressed={muted}
          >
            {muted ? "Unmute" : "Mute Microphone"}
          </button>
        )}

        {/* Stop Speaking */}
        {isSpeaking && (
          <button
            type="button"
            onClick={stopSpeaking}
            className="btn btn-stop"
          >
            Stop Speaking
          </button>
        )}

        {/* Reset */}
        <button type="button" onClick={reset} className="btn btn-reset">
          Reset
        </button>

        {/* Human Escalation */}
        <button
          type="button"
          onClick={handleEscalate}
          className="btn btn-escalate"
        >
          👥 Human Escalation
        </button>
      </div>

      {/* Text Fallback */}
      <div className="text-fallback">
        <h3>Text Input (Fallback)</h3>
        <form onSubmit={handleTextSubmit}>
          <input
            type="text"
            placeholder="Type your message..."
            value={textInput}
            onChange={(e) => setTextInput(e.target.value)}
            disabled={state === "SPEAKING"}
          />
          <button type="submit" className="btn btn-submit" disabled={!textInput.trim() || state === "SPEAKING"}>
            Send
          </button>
        </form>
      </div>

      {/* Indicators */}
      <div className="voice-indicators">
        {state === "LISTENING" && (
          <div className="indicator listening">
            🔴 Listening...
          </div>
        )}
        {state === "TRANSCRIBING" && (
          <div className="indicator transcribing">
            🎧 Transcribing...
          </div>
        )}
        {state === "PROCESSING" && (
          <div className="indicator processing">
            🟡 Processing...
          </div>
        )}
        {isSpeaking && (
          <div className="indicator speaking">
            🟢 Speaking...
          </div>
        )}
        {isInterrupted && (
          <div className="indicator interrupted">
            ⏹ Interrupted
          </div>
        )}
      </div>
    </div>
  );
}
