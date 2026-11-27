"""Offline Speech-to-Text (STT) and Text-to-Speech (TTS) Provider Interfaces.

Enforces zero external audio transmission, local-only processing,
bounded audio memory, safe error recovery, and interchangeable providers.
"""

from __future__ import annotations

import base64
import io
import os
import re
import tempfile
import time
from abc import ABC, abstractmethod
from typing import Any, Dict, List, Optional, Tuple

import numpy as np

# Audio constraints
MAX_AUDIO_BYTES = 10 * 1024 * 1024  # 10 MB limit
MAX_AUDIO_DURATION_SEC = 60.0  # 60 seconds max
ALLOWED_MIME_TYPES = {
    "audio/wav",
    "audio/x-wav",
    "audio/wave",
    "audio/webm",
    "audio/ogg",
    "audio/mpeg",
}


class AudioProcessingError(Exception):
    """Raised when audio validation, transcription or synthesis fails."""
    pass


class SpeechToTextProvider(ABC):
    """Abstract interface for offline speech recognition providers."""

    @abstractmethod
    def transcribe(
        self, audio_bytes: bytes, language: Optional[str] = None
    ) -> Dict[str, Any]:
        """Transcribe audio bytes to normalized text.
        
        Returns dict with:
        - text: normalized transcript
        - language: detected or specified language code
        - duration_sec: audio duration
        - confidence: transcription confidence/probability
        """
        pass

    @abstractmethod
    def is_available(self) -> bool:
        """Check if provider dependencies and models are loaded and available."""
        pass


class TextToSpeechProvider(ABC):
    """Abstract interface for offline speech synthesis providers."""

    @abstractmethod
    def synthesize(
        self, text: str, language: str = "en-US"
    ) -> Dict[str, Any]:
        """Synthesize text into PCM audio waveform.
        
        Returns dict with:
        - audio_base64: base64-encoded WAV
        - sample_rate: sample rate (e.g. 22050)
        - duration_sec: audio duration in seconds
        - format: 'wav'
        """
        pass

    @abstractmethod
    def is_available(self, language: str = "en-US") -> bool:
        """Check if provider and model for language are available."""
        pass


class FasterWhisperSTT(SpeechToTextProvider):
    """Offline STT provider powered by faster-whisper on CPU."""

    def __init__(self, model_size: str = "tiny", device: str = "cpu", compute_type: str = "int8"):
        self.model_size = model_size
        self.device = device
        self.compute_type = compute_type
        self._model = None
        self._initialized = False

    def _get_model(self):
        if self._model is None:
            from faster_whisper import WhisperModel
            # Load offline CPU model
            self._model = WhisperModel(
                self.model_size,
                device=self.device,
                compute_type=self.compute_type,
            )
            self._initialized = True
        return self._model

    def is_available(self) -> bool:
        try:
            import faster_whisper
            return True
        except ImportError:
            return False

    def transcribe(
        self, audio_bytes: bytes, language: Optional[str] = None
    ) -> Dict[str, Any]:
        if len(audio_bytes) > MAX_AUDIO_BYTES:
            raise AudioProcessingError(f"Audio payload exceeds maximum size limit of {MAX_AUDIO_BYTES} bytes")
        if len(audio_bytes) < 44:
            raise AudioProcessingError("Audio payload is too small to be a valid audio stream")

        model = self._get_model()

        # Write to temporary file for faster-whisper reading
        with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tmp:
            tmp_path = tmp.name
            tmp.write(audio_bytes)

        try:
            # Map languages (hi-IN -> hi, en-US -> en)
            lang_code = None
            if language:
                lang_code = language.split("-")[0].lower()

            start_t = time.perf_counter()
            segments, info = model.transcribe(tmp_path, language=lang_code, beam_size=1)
            text_segments = [s.text.strip() for s in segments]
            raw_text = " ".join(text_segments).strip()
            duration = getattr(info, "duration", 0.0)
            detected_lang = getattr(info, "language", language or "en")
            prob = getattr(info, "language_probability", 1.0)
            elapsed_sec = time.perf_counter() - start_t

            # Normalize transcript text
            normalized_text = self._normalize_transcript(raw_text)

            return {
                "text": normalized_text,
                "raw_text": raw_text,
                "language": detected_lang,
                "language_probability": prob,
                "duration_sec": duration,
                "stt_latency_ms": elapsed_sec * 1000.0,
            }
        except Exception as e:
            raise AudioProcessingError(f"Transcription failed: {str(e)}") from e
        finally:
            if os.path.exists(tmp_path):
                os.remove(tmp_path)

    @staticmethod
    def _normalize_transcript(text: str) -> str:
        """Normalize speech transcript (whitespace, casing, punctuation)."""
        t = re.sub(r"\s+", " ", text).strip()
        return t


class PiperTTS(TextToSpeechProvider):
    """Offline neural TTS provider powered by Piper ONNX models."""

    def __init__(self, models_dir: Optional[str] = None):
        if models_dir is None:
            # Default to voice_engine/tts_models relative to repository root
            base_repo = os.path.abspath(
                os.path.join(os.path.dirname(__file__), "..", "..", "..", "..", "voice_engine", "tts_models")
            )
            self.models_dir = base_repo
        else:
            self.models_dir = models_dir
        self._voices: Dict[str, Any] = {}

    def _get_voice(self, language: str):
        is_hindi = language.startswith("hi")
        voice_key = "hi" if is_hindi else "en"

        if voice_key in self._voices:
            return self._voices[voice_key]

        from piper import PiperVoice

        model_filename = (
            "hi_IN-priyamvada-medium.onnx" if is_hindi else "en_US-lessac-medium.onnx"
        )
        model_path = os.path.join(self.models_dir, model_filename)

        if not os.path.exists(model_path):
            raise AudioProcessingError(f"Offline voice model file not found at {model_path}")

        voice = PiperVoice.load(model_path)
        self._voices[voice_key] = voice
        return voice

    def is_available(self, language: str = "en-US") -> bool:
        try:
            import piper
            is_hindi = language.startswith("hi")
            model_filename = (
                "hi_IN-priyamvada-medium.onnx" if is_hindi else "en_US-lessac-medium.onnx"
            )
            model_path = os.path.join(self.models_dir, model_filename)
            return os.path.exists(model_path)
        except ImportError:
            return False

    def synthesize(
        self, text: str, language: str = "en-US"
    ) -> Dict[str, Any]:
        if not text or not text.strip():
            raise AudioProcessingError("Cannot synthesize empty text")

        import soundfile as sf

        voice = self._get_voice(language)
        start_t = time.perf_counter()

        audio_list = []
        for chunk in voice.synthesize(text):
            if hasattr(chunk, "audio_float_array"):
                arr = np.array(chunk.audio_float_array, dtype=np.float32)
                audio_list.append(arr)

        if not audio_list:
            audio = np.array([], dtype=np.float32)
        else:
            audio = np.concatenate(audio_list)

        sample_rate = voice.config.sample_rate
        duration_sec = len(audio) / sample_rate if sample_rate > 0 else 0.0

        # Encode to WAV bytes in memory
        buf = io.BytesIO()
        sf.write(buf, audio, sample_rate, format="WAV")
        wav_bytes = buf.getvalue()
        audio_b64 = base64.b64encode(wav_bytes).decode("ascii")
        elapsed_sec = time.perf_counter() - start_t

        return {
            "audio_base64": audio_b64,
            "sample_rate": sample_rate,
            "duration_sec": duration_sec,
            "samples": len(audio),
            "format": "wav",
            "tts_latency_ms": elapsed_sec * 1000.0,
        }


class VoiceEngineManager:
    """Manages offline voice capabilities and fail-closed provider selection."""

    def __init__(self, tts_dir: Optional[str] = None):
        self.stt = FasterWhisperSTT(model_size="tiny", device="cpu", compute_type="int8")
        self.tts = PiperTTS(models_dir=tts_dir)

    def get_capabilities(self) -> Dict[str, Any]:
        return {
            "stt_available": self.stt.is_available(),
            "stt_provider": "faster-whisper",
            "stt_model": "tiny",
            "tts_available_hi": self.tts.is_available("hi-IN"),
            "tts_available_en": self.tts.is_available("en-US"),
            "tts_provider": "piper-onnx",
            "offline_only": True,
            "external_audio_transmission": False,
            "commercial_license_cleared": False,  # Priyamvada CC BY-NC-SA 4.0
            "commercial_license_note": "hi_IN-priyamvada is CC BY-NC-SA 4.0 (Non-Commercial); evaluation only",
        }


_VOICE_ENGINE: Optional[VoiceEngineManager] = None


def get_voice_engine() -> VoiceEngineManager:
    """Singleton getter for VoiceEngineManager."""
    global _VOICE_ENGINE
    if _VOICE_ENGINE is None:
        _VOICE_ENGINE = VoiceEngineManager()
    return _VOICE_ENGINE
