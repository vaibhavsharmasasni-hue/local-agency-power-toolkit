// Phase 3 — Real-Time Conversation Engine
// Enhanced state machine with interruption handling, language switching,
// duplicate-response prevention, and echo prevention.
// State machine: IDLE → LISTENING → TRANSCRIBING → PROCESSING → SPEAKING → LISTENING

import { useState, useCallback, useRef, useEffect } from "react";
import { VOICE_CONFIG } from "../components/voiceConfig";

export type VoiceState =
  | "IDLE"
  | "LISTENING"
  | "TRANSCRIBING"
  | "PROCESSING"
  | "SPEAKING";

export interface VoiceConversationHook {
  state: VoiceState;
  transcript: string;
  finalTranscript: string;
  isListening: boolean;
  isSpeaking: boolean;
  isInterrupted: boolean;
  currentLanguage: string;
  error: string | null;
  startListening: (lang?: string) => Promise<void>;
  stopListening: () => void;
  speak: (text: string, lang?: string) => Promise<void>;
  stopSpeaking: () => void;
  switchLanguage: (lang: string) => void;
  reset: () => void;
  isSupported: boolean;
}

const SpeechRecognition =
  (window as any).SpeechRecognition ||
  (window as any).webkitSpeechRecognition;
const SpeechSynthesis = (window as any).speechSynthesis;

export function useVoiceConversation(): VoiceConversationHook {
  const [state, setState] = useState<VoiceState>("IDLE");
  const stateRef = useRef(state);
  stateRef.current = state;
  const [transcript, setTranscript] = useState("");
  const [finalTranscript, setFinalTranscript] = useState("");
  const [currentLanguage, setCurrentLanguage] = useState("en-US");
  const [isInterrupted, setIsInterrupted] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const recognitionRef = useRef<any>(null);
  const synthesisRef = useRef<any>(null);
  const finalTranscriptRef = useRef<{ text: string; time: number } | null>(
    null
  );
  const duplicateTimerRef = useRef<ReturnType<typeof setTimeout> | undefined>(
    undefined
  );
  const silenceTimerRef = useRef<ReturnType<typeof setTimeout> | undefined>(
    undefined
  );
  const listeningTimeoutRef = useRef<ReturnType<typeof setTimeout> | undefined>(
    undefined
  );
  const currentUtteranceRef = useRef<any>(null);
  const lastSpokenTextRef = useRef<string>(""); // Prevent echo of own speech

  const isSupported = Boolean(SpeechRecognition && SpeechSynthesis);

  // Cleanup on unmount
  useEffect(() => {
    return () => {
      if (recognitionRef.current) {
        try {
          recognitionRef.current.abort();
        } catch {
          /* ignore */
        }
      }
      if (synthesisRef.current) {
        try {
          synthesisRef.current.cancel();
        } catch {
          /* ignore */
        }
      }
      clearTimeout(duplicateTimerRef.current);
      clearTimeout(silenceTimerRef.current);
      clearTimeout(listeningTimeoutRef.current);
    };
  }, []);

  const clearSilenceTimer = useCallback(() => {
    if (silenceTimerRef.current) {
      clearTimeout(silenceTimerRef.current);
      silenceTimerRef.current = undefined;
    }
  }, []);

  const clearListeningTimeout = useCallback(() => {
    if (listeningTimeoutRef.current) {
      clearTimeout(listeningTimeoutRef.current);
      listeningTimeoutRef.current = undefined;
    }
  }, []);

  // Switch language mid-conversation
  const switchLanguage = useCallback((lang: string) => {
    setCurrentLanguage(lang);
    setError(null);
  }, []);

  const startListening = useCallback(
    async (lang: string = currentLanguage): Promise<void> => {
      if (!isSupported) {
        setError("Speech recognition not supported in this browser");
        return;
      }
      if (state === "LISTENING" || state === "TRANSCRIBING") return;

      setState("LISTENING");
      setCurrentLanguage(lang);
      setError(null);
      setIsInterrupted(false);

      try {
        const recognition = new SpeechRecognition();
        recognitionRef.current = recognition;

        recognition.lang = lang;
        recognition.continuous = true;
        recognition.interimResults = true;
        recognition.maxAlternatives = 3;

        recognition.onstart = () => {
          console.log("Voice: recognition started");
        };

        recognition.onresult = (event: any) => {
          let interim = "";
          let final = "";

          for (let i = event.resultIndex; i < event.results.length; i++) {
            const result = event.results[i];
            const transcriptText = result[0].transcript;
            if (result.isFinal) {
              final += transcriptText;
            } else {
              interim += transcriptText;
            }
          }

          setTranscript(interim);

          if (final) {
            // Duplicate prevention: ignore identical final transcript within window
            const now = Date.now();
            const last = finalTranscriptRef.current;
            if (
              last &&
              last.text === final &&
              now - last.time < VOICE_CONFIG.duplicateTranscriptWindowMs
            ) {
              return;
            }

            // Echo prevention: ignore if this is what we just spoke
            if (
              lastSpokenTextRef.current &&
              lastSpokenTextRef.current.toLowerCase().trim() ===
                final.toLowerCase().trim()
            ) {
              setTranscript("");
              return;
            }

            finalTranscriptRef.current = { text: final, time: now };

            setFinalTranscript((prev) =>
              prev ? `${prev} ${final}` : final
            );

            // Reset silence timer on final result
            clearSilenceTimer();
            silenceTimerRef.current = setTimeout(() => {
              if (stateRef.current === "LISTENING") {
                stopListening();
              }
            }, VOICE_CONFIG.maxSilenceMs);
          }
        };

        recognition.onerror = (event: any) => {
          console.error("Voice recognition error:", event.error);
          if (event.error === "no-speech") {
            if (stateRef.current === "LISTENING") stopListening();
          } else if (event.error === "audio-capture") {
            setError("Microphone access denied or unavailable");
            stopListening();
          } else if (event.error === "not-allowed") {
            setError("Microphone permission denied");
            stopListening();
          } else {
            setError(`Recognition error: ${event.error}`);
            stopListening();
          }
        };

        recognition.onend = () => {
          if (stateRef.current === "LISTENING") {
            setState("IDLE");
          }
          recognitionRef.current = null;
        };

        recognition.start();

        // Auto-stop listening after max duration
        listeningTimeoutRef.current = setTimeout(() => {
          if (stateRef.current === "LISTENING") {
            stopListening();
          }
        }, VOICE_CONFIG.maxListeningMs);
      } catch (err: any) {
        setError(err?.message || "Failed to start speech recognition");
        setState("IDLE");
      }
    },
    [state, isSupported, currentLanguage]
  );

  const stopListening = useCallback(() => {
    clearListeningTimeout();
    clearSilenceTimer();
    if (recognitionRef.current) {
      try {
        recognitionRef.current.abort();
      } catch {
        /* ignore */
      }
      recognitionRef.current = null;
    }
    setState("IDLE");
  }, []);

  const [isSpeaking, setIsSpeaking] = useState(false);

  const speak = useCallback(
    async (text: string, lang: string = currentLanguage): Promise<void> => {
      if (!SpeechSynthesis) {
        setError("Speech synthesis not supported");
        return;
      }

      return new Promise((resolve) => {
        // Cancel any ongoing speech (interruption support)
        SpeechSynthesis.cancel();

        const utterance = new SpeechSynthesisUtterance(text);
        utterance.lang = lang;
        utterance.rate = 1.0;
        utterance.pitch = 1.0;

        // Track what we're speaking to prevent echo
        lastSpokenTextRef.current = text;

        // Try to find a voice matching the language
        const voices = SpeechSynthesis.getVoices();
        const matchingVoice = voices.find(
          (v: SpeechSynthesisVoice) =>
            v.lang === lang || v.lang.startsWith(lang.split("-")[0])
        );
        if (matchingVoice) {
          utterance.voice = matchingVoice;
        }

        currentUtteranceRef.current = utterance;

        utterance.onstart = () => {
          setState("SPEAKING");
          setIsSpeaking(true);
          setIsInterrupted(false);
        };

        utterance.onend = () => {
          setState("IDLE");
          setIsSpeaking(false);
          currentUtteranceRef.current = null;
          resolve();
        };

        utterance.onerror = (event: any) => {
          console.error("TTS error:", event.error);
          setState("IDLE");
          setIsSpeaking(false);
          currentUtteranceRef.current = null;
          resolve();
        };

        SpeechSynthesis.speak(utterance);
      });
    },
    [currentLanguage]
  );

  const stopSpeaking = useCallback(() => {
    if (SpeechSynthesis) {
      SpeechSynthesis.cancel();
    }
    setState("IDLE");
    setIsSpeaking(false);
    setIsInterrupted(true);
    currentUtteranceRef.current = null;
  }, []);

  const reset = useCallback(() => {
    stopListening();
    stopSpeaking();
    setTranscript("");
    setFinalTranscript("");
    setError(null);
    setIsInterrupted(false);
    finalTranscriptRef.current = null;
    lastSpokenTextRef.current = "";
  }, []);

  return {
    state,
    transcript,
    finalTranscript,
    isListening: state === "LISTENING",
    isSpeaking,
    isInterrupted,
    currentLanguage,
    error,
    startListening,
    stopListening,
    speak,
    stopSpeaking,
    switchLanguage,
    reset,
    isSupported,
  };
}
