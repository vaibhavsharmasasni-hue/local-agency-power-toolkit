// Phase 1 — Voice Architecture: Provider-Independent Web Speech API
// Hardware: i7-12700F, 16 GB RAM, GT 730 (2 GB VRAM), Realtek audio
// Selected: Web Speech API (browser built-in, zero cost, no external provider)
// STT: window.SpeechRecognition / webkitSpeechRecognition (hi-IN, en-US)
// TTS: window.speechSynthesis (Hindi and English voices)
// No heavy model installation, no external provider, zero cost

// --- TypeScript interfaces for typed contract ---

export interface VoiceLanguage {
  code: string;
  name: string;
}

export interface VoiceConfig {
  sttLanguages: Record<string, VoiceLanguage>;
  ttsVoicePreferences: Record<string, VoiceLanguage>;
  states: Record<string, string>;
  maxSilenceMs: number;
  maxListeningMs: number;
  duplicateTranscriptWindowMs: number;
}

export interface VoiceStateContext {
  state: "IDLE" | "LISTENING" | "PROCESSING" | "SPEAKING";
  transcript: string;
  finalTranscript: string;
  isListening: boolean;
  isSpeaking: boolean;
  error: string | null;
}

export interface VoiceHookReturn {
  state: VoiceStateContext["state"];
  transcript: string;
  finalTranscript: string;
  isListening: boolean;
  isSpeaking: boolean;
  error: string | null;
  startListening: () => Promise<void>;
  stopListening: () => void;
  speak: (text: string, lang?: string) => Promise<void>;
  stopSpeaking: () => void;
  reset: () => void;
  isSupported: boolean;
}

// --- Configuration constants ---

export const VOICE_CONFIG: VoiceConfig = {
  // STT languages
  sttLanguages: {
    hi: { code: "hi-IN", name: "Hindi (India)" },
    en: { code: "en-US", name: "English (US)" },
    enIN: { code: "en-IN", name: "English (India)" },
  },
  // TTS voice preferences
  ttsVoicePreferences: {
    hi: { code: "hi-IN", name: "Hindi" },
    en: { code: "en-US", name: "English" },
  },
  // Conversation state machine
  states: {
    IDLE: "IDLE",
    LISTENING: "LISTENING",
    PROCESSING: "PROCESSING",
    SPEAKING: "SPEAKING",
  },
  // Constraints
  maxSilenceMs: 5000,
  maxListeningMs: 30000,
  duplicateTranscriptWindowMs: 2000,
};

export default VOICE_CONFIG;
