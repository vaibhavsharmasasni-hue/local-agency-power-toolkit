// Phase 1 & 6 — Voice Conversation Hook (State Machine)
// Provider-independent Web Speech API wrapper
// State machine: IDLE → LISTENING → PROCESSING → SPEAKING → LISTENING

import { useState, useCallback, useRef, useEffect } from "react";
import { VOICE_CONFIG } from "../components/voiceConfig";

export type VoiceState =
  | "IDLE"
  | "LISTENING"
  | "PROCESSING"
  | "SPEAKING";

export interface VoiceConversationHook {
  state: VoiceState;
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

  const startListening = useCallback(async (): Promise<void> => {
    if (!isSupported) {
      setError("Speech recognition not supported in this browser");
      return;
    }
    if (state === "LISTENING") return;

    setState("LISTENING");
    setError(null);

    try {
      const recognition = new SpeechRecognition();
      recognitionRef.current = recognition;

      // Configure for Hindi/English continuous recognition
      recognition.lang = "en-US"; // default, will be overridden per session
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
          const transcript = result[0].transcript;
          if (result.isFinal) {
            final += transcript;
          } else {
            interim += transcript;
          }
        }

        setTranscript(interim);

        if (final) {
          // Duplicate prevention: ignore identical final transcript within window
          const now = Date.now();
          const last = finalTranscriptRef.current;
          if (last && last.text === final && now - last.time < VOICE_CONFIG.duplicateTranscriptWindowMs) {
            return;
          }
          finalTranscriptRef.current = { text: final, time: now };

          setFinalTranscript((prev) =>
            prev ? `${prev} ${final}` : final
          );

          // Reset silence timer on final result
          clearSilenceTimer();
          silenceTimerRef.current = setTimeout(() => {
            // Auto-stop after silence
            if (stateRef.current === "LISTENING") {
              stopListening();
            }
          }, VOICE_CONFIG.maxSilenceMs);
        }
      };

      recognition.onerror = (event: any) => {
        console.error("Voice recognition error:", event.error);
        if (event.error === "no-speech") {
          // Not a real error, just silence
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
  }, [state, isSupported]);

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
    async (text: string, lang: string = "en-US"): Promise<void> => {
      if (!SpeechSynthesis) {
        setError("Speech synthesis not supported");
        return;
      }

      return new Promise((resolve) => {
        // Cancel any ongoing speech
        SpeechSynthesis.cancel();

        const utterance = new SpeechSynthesisUtterance(text);
        utterance.lang = lang;
        utterance.rate = 1.0;
        utterance.pitch = 1.0;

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
    []
  );

  const stopSpeaking = useCallback(() => {
    if (SpeechSynthesis) {
      SpeechSynthesis.cancel();
    }
    setState("IDLE");
    setIsSpeaking(false);
    currentUtteranceRef.current = null;
  }, []);

  const reset = useCallback(() => {
    stopListening();
    stopSpeaking();
    setTranscript("");
    setFinalTranscript("");
    setError(null);
    finalTranscriptRef.current = null;
  }, []);

  return {
    state,
    transcript,
    finalTranscript,
    isListening: state === "LISTENING",
    isSpeaking,
    error,
    startListening,
    stopListening,
    speak,
    stopSpeaking,
    reset,
    isSupported,
  };
}
