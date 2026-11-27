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

import { useState, useCallback, useRef } from "react";
import { useVoiceConversation } from "../hooks/useVoiceConversation";

export interface VoiceAudioResponse {
  transcript?: string;
  response?: string;
  audio_base64?: string | null;
  intent?: string;
  detected_language?: string;
  confidence?: number;
  turn_id?: string;
  guardrails_applied?: string[];
  clarification_questions?: string[];
  status?: string;
}

interface VoiceWorkspaceProps {
  onTranscriptFinal?: (text: string, lang?: string) => void | Promise<void>;
  onAudioCaptured?: (blob: Blob, lang: string, filename?: string) => Promise<VoiceAudioResponse | null>;
  onCancelAudio?: () => Promise<void>;
  onEscalate?: () => void;
  className?: string;
}

export function VoiceWorkspace({
  onTranscriptFinal,
  onAudioCaptured,
  onCancelAudio,
  onEscalate,
  className,
}: VoiceWorkspaceProps) {
  const {
    state,
    isSpeaking,
    isInterrupted,
    currentLanguage,
    error,
    startListening,
    stopListening,
    stopSpeaking,
    switchLanguage,
    reset,
    isSupported,
  } = useVoiceConversation();

  const [micPermission, setMicPermission] = useState<"unknown" | "granted" | "denied">(
    "unknown"
  );
  const [muted, setMuted] = useState(false);
  const [textInput, setTextInput] = useState("");
  const [voiceError, setVoiceError] = useState<string | null>(null);
  const [audioBusy, setAudioBusy] = useState(false);
  const [audioPlaying, setAudioPlaying] = useState(false);
  const [selectedLang, setSelectedLang] = useState<string>("auto");
  const [playbackLatencyMs, setPlaybackLatencyMs] = useState<number | null>(null);
  const audioRef = useRef<HTMLAudioElement | null>(null);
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
      onTranscriptFinal?.(textInput, selectedLang === "auto" ? currentLanguage : selectedLang);
      setTextInput("");
    },
    [textInput, addToHistory, onTranscriptFinal, selectedLang, currentLanguage]
  );

  const handleAudioUpload = useCallback(
    async (e: React.ChangeEvent<HTMLInputElement>) => {
      const file = e.target.files?.[0];
      if (!file || !onAudioCaptured) return;
      setVoiceError(null);
      setAudioBusy(true);
      const t0 = performance.now();
      try {
        const res = await onAudioCaptured(file, selectedLang, file.name);
        if (res?.status === "duplicate_transcript") {
          addToHistory("system", `Duplicate skipped: ${res.transcript || ""}`);
          return;
        }
        if (res?.transcript) {
          addToHistory("user", res.transcript);
        }
        if (res?.response) {
          addToHistory("agent", res.response);
        }
        if (res?.audio_base64 && audioRef.current) {
          audioRef.current.src = `data:audio/wav;base64,${res.audio_base64}`;
          setPlaybackLatencyMs(Math.round(performance.now() - t0));
          try {
            setAudioPlaying(true);
            await audioRef.current.play();
          } catch {
            // Autoplay may be blocked in headless mode without gesture; src is still loaded
            setAudioPlaying(false);
          }
        }
      } catch (err: any) {
        setVoiceError(err?.message || "Audio processing failed");
      } finally {
        setAudioBusy(false);
        e.target.value = "";
      }
    },
    [onAudioCaptured, selectedLang, addToHistory]
  );

  const handleStopAudio = useCallback(async () => {
    stopSpeaking();
    if (audioRef.current) {
      audioRef.current.pause();
      audioRef.current.currentTime = 0;
    }
    setAudioPlaying(false);
    await onCancelAudio?.();
  }, [stopSpeaking, onCancelAudio]);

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

        {/* Stop Speaking / Cancel Audio */}
        {(isSpeaking || audioPlaying) && (
          <button
            type="button"
            onClick={handleStopAudio}
            className="btn btn-stop"
          >
            Stop Speaking
          </button>
        )}

        {/* Language Mode Selector */}
        <select
          aria-label="Voice Language"
          data-testid="voice-language-select"
          value={selectedLang}
          onChange={(e) => {
            setSelectedLang(e.target.value);
            if (e.target.value !== "auto") switchLanguage(e.target.value);
          }}
          className="btn"
        >
          <option value="auto">Auto (Hindi/Hinglish/EN)</option>
          <option value="hi-IN">Hindi (hi-IN)</option>
          <option value="en-IN">Hinglish / Indian EN (en-IN)</option>
          <option value="en-US">English (en-US)</option>
        </select>

        {/* Offline Audio File Input (actual-engine STT -> Sales Expert -> TTS) */}
        {onAudioCaptured && (
          <label className="btn btn-secondary" style={{ cursor: "pointer" }}>
            {audioBusy ? "Processing Audio..." : "Upload Audio (WAV)"}
            <input
              type="file"
              accept="audio/*"
              data-testid="voice-audio-upload"
              onChange={handleAudioUpload}
              disabled={audioBusy}
              style={{ display: "none" }}
            />
          </label>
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

      {/* Hidden/Accessible Audio Player for Offline Piper TTS Playback */}
      <audio
        ref={audioRef}
        data-testid="voice-audio-player"
        controls
        onEnded={() => setAudioPlaying(false)}
        onPause={() => setAudioPlaying(false)}
        style={{ width: "100%", marginTop: "0.75rem" }}
      />
      {playbackLatencyMs !== null && (
        <div data-testid="voice-playback-latency" style={{ fontSize: "0.85em", color: "var(--text-muted)" }}>
          Browser-to-playback latency: {playbackLatencyMs} ms
        </div>
      )}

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
