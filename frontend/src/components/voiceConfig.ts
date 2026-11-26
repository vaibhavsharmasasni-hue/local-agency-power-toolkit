// Phase 1 — Voice Architecture: Provider-Independent Web Speech API
// Hardware: i7-12700F, 16 GB RAM, GT 730 (2 GB VRAM), Realtek audio
// Selected: Web Speech API (browser built-in, zero cost, no external provider)
// STT: window.SpeechRecognition / webkitSpeechRecognition (hi-IN, en-US)
// TTS: window.speechSynthesis (Hindi and English voices)
// No heavy model installation, no external provider, zero cost

export const VOICE_CONFIG = {
  // STT languages
  sttLanguages: {
    hi: { code: "hi-IN", name: "Hindi (India)" },
    en: { code: "en-US", name: "English (US)" },
    enIN: { code: "en-IN", name: "English (India)" },
  },
  // TTS voice preferences
  ttsVoicePreferences: {
    hi: { lang: "hi-IN", name: "Hindi" },
    en: { lang: "en-US", name: "English" },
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
