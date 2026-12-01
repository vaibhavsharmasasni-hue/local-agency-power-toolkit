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
from typing import Any

import numpy as np

# Kilo improvements integration
from app.services.voice.kilo_improvements import (
    AudioPreprocessor,
    CircuitBreaker,
    CommercialGuardrails,
    ModelCache,
    VoiceConfig,
    get_metrics_collector,
)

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


class SpeechToTextProvider(ABC):
    """Abstract interface for offline speech recognition providers."""

    @abstractmethod
    def transcribe(
        self, audio_bytes: bytes, language: str | None = None
    ) -> dict[str, Any]:
        """Transcribe audio bytes to normalized text.
        
        Returns dict with:
        - text: normalized transcript
        - language: detected or specified language code
        - duration_sec: audio duration
        - confidence: transcription confidence/probability
        """

    @abstractmethod
    def is_available(self) -> bool:
        """Check if provider dependencies and models are loaded and available."""


class TextToSpeechProvider(ABC):
    """Abstract interface for offline speech synthesis providers."""

    @abstractmethod
    def synthesize(
        self, text: str, language: str = "en-US"
    ) -> dict[str, Any]:
        """Synthesize text into PCM audio waveform.
        
        Returns dict with:
        - audio_base64: base64-encoded WAV
        - sample_rate: sample rate (e.g. 22050)
        - duration_sec: audio duration in seconds
        - format: 'wav'
        """

    @abstractmethod
    def is_available(self, language: str = "en-US") -> bool:
        """Check if provider and model for language are available."""


class FasterWhisperSTT(SpeechToTextProvider):
    """Offline STT provider powered by faster-whisper on CPU."""

    def __init__(
        self,
        model_size: str = "base",  # Default to base for English/Hinglish speed
        device: str = "cpu",
        compute_type: str = "int8",
        models_root: str | None = None,
        beam_size: int = 5,
        cpu_threads: int = 0,  # 0 = auto-detect
    ):
        self.model_size = model_size
        self.device = device
        self.compute_type = compute_type
        self.beam_size = beam_size
        self.cpu_threads = cpu_threads
        if models_root is None:
            models_root = os.path.abspath(
                os.path.join(os.path.dirname(__file__), "..", "..", "..", "..", "voice_engine", "stt_models")
            )
        self.models_root = models_root
        self._model = None
        self._initialized = False

    def _resolve_model_source(self) -> tuple[str, bool]:
        """Prefer verified D-drive local model directory; fall back to HF cache."""
        local_dir = os.path.join(self.models_root, f"faster-whisper-{self.model_size}")
        if os.path.isdir(local_dir) and os.path.isfile(os.path.join(local_dir, "model.bin")):
            return local_dir, True
        return self.model_size, True

    def _get_model(self):
        if self._model is None:
            from faster_whisper import WhisperModel
            source, local_only = self._resolve_model_source()
            # Use CPU threads for parallel inference (Phase 3 - Latency Optimization)
            cpu_threads = self.cpu_threads if self.cpu_threads > 0 else os.cpu_count() or 4
            self._model = WhisperModel(
                source,
                device=self.device,
                compute_type=self.compute_type,
                local_files_only=local_only,
                cpu_threads=cpu_threads,
                num_workers=1,
            )
            self._initialized = True
        return self._model

    def is_available(self) -> bool:
        try:
            import faster_whisper
            source, _ = self._resolve_model_source()
            if os.path.isdir(source):
                return os.path.isfile(os.path.join(source, "model.bin"))
            return True
        except ImportError:
            return False

    @staticmethod
    def _decode_wav_to_16k(audio_bytes: bytes) -> tuple[np.ndarray, float] | None:
        """Decode WAV bytes in memory and resample to 16 kHz mono float32."""
        try:
            import soundfile as sf
            arr, sr = sf.read(io.BytesIO(audio_bytes), dtype="float32")
            if arr.ndim > 1:
                arr = arr.mean(axis=1)
            duration = len(arr) / sr if sr > 0 else 0.0
            if sr != 16000 and len(arr) > 0:
                n_out = max(1, int(len(arr) * 16000 / sr))
                arr = np.interp(
                    np.linspace(0.0, 1.0, n_out),
                    np.linspace(0.0, 1.0, len(arr)),
                    arr,
                ).astype(np.float32)
            return arr, duration
        except Exception:
            return None

    def transcribe(
        self, audio_bytes: bytes, language: str | None = None, intent: str | None = None
    ) -> dict[str, Any]:
        if len(audio_bytes) > MAX_AUDIO_BYTES:
            raise AudioProcessingError(f"Audio payload exceeds maximum size limit of {MAX_AUDIO_BYTES} bytes")
        if len(audio_bytes) < 44:
            raise AudioProcessingError("Audio payload is too small to be a valid audio stream")

        from app.services.voice.multilingual import (
            DOMAIN_INITIAL_PROMPTS,
            assess_stt_confidence,
            detect_spoken_language,
            detect_indian_accent_markers,
            get_context_aware_prompt,
            normalize_multilingual_text,
            validate_no_invented_info,
        )

        model = self._get_model()

        # Determine language & safe domain initial_prompt
        lang_code: str | None = None
        prompt_key = "auto"
        if language and language.lower() != "auto":
            lang_code = language.split("-")[0].lower()
            if language.lower() in ("en-in", "hi-en"):
                prompt_key = "hi-en"
            elif lang_code == "hi":
                prompt_key = "hi"
            else:
                prompt_key = "en"

        # CPE-24: Context-aware prompt - combine domain prompt with conversation context
        domain_prompt = DOMAIN_INITIAL_PROMPTS.get(prompt_key, "")
        context_prompt = get_context_aware_prompt(intent, lang_code or "en") if intent else ""
        combined_prompt = domain_prompt
        if context_prompt:
            combined_prompt = f"{domain_prompt} {context_prompt}".strip()

        decoded = self._decode_wav_to_16k(audio_bytes)
        tmp_path: str | None = None
        audio_input: Any
        wav_duration = 0.0
        if decoded is not None:
            audio_input, wav_duration = decoded
        else:
            with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tmp:
                tmp_path = tmp.name
                tmp.write(audio_bytes)
            audio_input = tmp_path

        try:
            start_t = time.perf_counter()
            segments, info = model.transcribe(
                audio_input,
                language=lang_code,
                beam_size=self.beam_size,
                vad_filter=True,
                vad_parameters={"min_silence_duration_ms": 300},
                initial_prompt=combined_prompt,
                condition_on_previous_text=False,
                word_timestamps=False,  # Disable for speed
            )
            seg_list = list(segments)
            raw_text = " ".join(s.text.strip() for s in seg_list).strip()
            duration = getattr(info, "duration", wav_duration) or wav_duration
            detected_lang = getattr(info, "language", lang_code or "en")
            prob = getattr(info, "language_probability", 1.0)
            elapsed_sec = time.perf_counter() - start_t

            # Skip segment-level stats if no segments for speed
            if seg_list:
                avg_logprob = sum(getattr(s, "avg_logprob", -0.2) for s in seg_list) / len(seg_list)
                no_speech_prob = sum(getattr(s, "no_speech_prob", 0.0) for s in seg_list) / len(seg_list)
            else:
                avg_logprob = -1.0
                no_speech_prob = 1.0

            normalized_text = normalize_multilingual_text(raw_text)
            lang_meta = detect_spoken_language(normalized_text, stt_hint=detected_lang)
            conf_meta = assess_stt_confidence(
                normalized_text,
                avg_logprob=avg_logprob,
                no_speech_prob=no_speech_prob,
                language_probability=prob,
            )

            # CPE-22: Indian Accent Recognition markers
            accent_markers = detect_indian_accent_markers(normalized_text)

            # CPE-24: Validate no invented commercial information
            context_for_validation = {"intent": intent} if intent else {}
            invented_warnings = validate_no_invented_info(normalized_text, context_for_validation)

            return {
                "text": normalized_text,
                "raw_text": raw_text,
                "language": lang_meta["spoken_language"],
                "stt_language": detected_lang,
                "script": lang_meta["script"],
                "is_mixed": lang_meta["is_mixed"],
                "language_probability": prob,
                "confidence": conf_meta["confidence"],
                "requires_clarification": conf_meta["requires_clarification"],
                "uncertain_phrases": conf_meta["uncertain_phrases"],
                "duration_sec": duration,
                "stt_latency_ms": elapsed_sec * 1000.0,
                "segments": [
                    {
                        "start": round(s.start, 2),
                        "end": round(s.end, 2),
                        "text": s.text.strip(),
                        "avg_logprob": round(getattr(s, "avg_logprob", 0.0), 3),
                        "no_speech_prob": round(getattr(s, "no_speech_prob", 0.0), 3),
                    }
                    for s in seg_list
                ],
                # CPE-22: Indian accent markers
                "indian_accent_markers": accent_markers,
                # CPE-24: Invented information warnings
                "invented_info_warnings": invented_warnings,
            }
        except Exception as e:
            raise AudioProcessingError(f"Transcription failed: {e!s}") from e
        finally:
            if tmp_path and os.path.exists(tmp_path):
                os.remove(tmp_path)

    @staticmethod
    def _normalize_transcript(text: str) -> str:
        """Normalize speech transcript (whitespace, casing, punctuation)."""
        t = re.sub(r"\s+", " ", text).strip()
        return t


class PiperTTS(TextToSpeechProvider):
    """Offline neural TTS provider powered by Piper ONNX models."""

    def __init__(self, models_dir: str | None = None):
        if models_dir is None:
            # Default to voice_engine/tts_models relative to repository root
            base_repo = os.path.abspath(
                os.path.join(os.path.dirname(__file__), "..", "..", "..", "..", "voice_engine", "tts_models")
            )
            self.models_dir = base_repo
        else:
            self.models_dir = models_dir
        self._voices: dict[str, Any] = {}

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
    ) -> dict[str, Any]:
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
    """Manages offline voice capabilities and fail-closed provider selection.

    Supports configurable model selection (Phase 7 - Kilo Architecture Improvement).
    Default: base model for English/Hinglish, small model for Hindi (better Devanagari).

    Integrates Kilo Seven-Area Engineering Improvements:
    1. Structured Configuration (VoiceConfig)
    2. Observability & Metrics (MetricsCollector)
    3. Pipeline Stage Composition
    4. Resilience Patterns (CircuitBreaker, with_retry)
    5. Audio Preprocessing (AudioPreprocessor)
    6. Model Cache with Verification (ModelCache)
    7. Commercial Guardrail Engine (CommercialGuardrails)
    """

    # Model manifest with verified checksums (Phase 7 - Git & Resource Safety)
    MODEL_MANIFEST = {
        "tiny": {
            "repo_id": "Systran/faster-whisper-tiny",
            "revision": "d90ca5fe260221311c53c58e660288d3deb8d356",
            "size_mb": 75,
            "languages": ["en", "hi"],
            "quality": "low",
        },
        "base": {
            "repo_id": "Systran/faster-whisper-base",
            "revision": "ebe41f70d5b6dfa9166e2c581c45c9c0cfc57b66",
            "size_mb": 148,
            "languages": ["en", "hi-en"],
            "quality": "medium",
        },
        "small": {
            "repo_id": "Systran/faster-whisper-small",
            "revision": "536b0662742c02347bc0e980a01041f333bce120",
            "size_mb": 488,
            "languages": ["en", "hi", "hi-en"],
            "quality": "high",
        },
    }

    def __init__(
        self,
        tts_dir: str | None = None,
        stt_model: str | None = None,
        stt_model_hi: str | None = None,
        device: str = "cpu",
        compute_type: str = "int8",
        beam_size: int = 3,  # Phase 3 - Latency Optimization: 3 maintains quality while improving speed
        warmup: bool = True,  # Phase 3 - Latency Optimization: warm up models at startup
        config: VoiceConfig | None = None,  # Kilo: Structured Configuration
    ):
        # Kilo: Structured Configuration (Improvement 1)
        self.config = config or VoiceConfig.from_env()

        # Configurable model selection without changing sales logic (Phase 7 - Architecture)
        default_model = os.environ.get("VOICE_STT_MODEL", "small")
        self.stt_model_name = stt_model or self.config.stt_model_en
        self.stt_model_hi_name = stt_model_hi or self.config.stt_model_hi
        self.device = device
        self.compute_type = compute_type

        # Kilo: Observability & Metrics (Improvement 2)
        self.metrics = get_metrics_collector()

        # Kilo: Resilience Patterns - Circuit Breakers (Improvement 4)
        self._stt_circuit_breaker = CircuitBreaker(failure_threshold=3, recovery_timeout=30.0)
        self._tts_circuit_breaker = CircuitBreaker(failure_threshold=3, recovery_timeout=30.0)

        # Kilo: Audio Preprocessing (Improvement 5)
        self.audio_preprocessor = AudioPreprocessor(target_sr=self.config.target_sample_rate)

        # Kilo: Model Cache with Verification (Improvement 6)
        self.model_cache = ModelCache()

        # Kilo: Commercial Guardrail Engine (Improvement 7)
        self.commercial_guardrails = CommercialGuardrails(max_discount_percent=self.config.max_discount_percent)

        # Initialize primary STT model (single model in RAM when stt_model == stt_model_hi)
        # Use configurable beam_size for latency/quality tradeoff
        self.stt = FasterWhisperSTT(
            model_size=self.stt_model_name, device=device, compute_type=compute_type, beam_size=beam_size
        )
        self._stt_hi: FasterWhisperSTT | None = None
        self.tts = PiperTTS(models_dir=tts_dir or self.config.tts_models_dir)

        # Warm up models at startup to avoid cold-start latency on first request
        if warmup:
            self._warmup()

    def _get_stt_hi(self) -> FasterWhisperSTT:
        """Lazy-load Hindi-optimized STT model (reuses primary if identical)."""
        if self.stt_model_hi_name == self.stt_model_name:
            return self.stt
        if self._stt_hi is None:
            self._stt_hi = FasterWhisperSTT(
                model_size=self.stt_model_hi_name,
                device=self.device,
                compute_type=self.compute_type,
                beam_size=3,  # Use quality-preserving beam size for Hindi
            )
        return self._stt_hi

    def _warmup(self) -> None:
        """Warm up STT and TTS models to avoid cold-start latency on first request (Phase 3)."""
        import numpy as np
        try:
            # Generate 1 second of silence at 16kHz for warmup
            dummy_audio = np.zeros(16000, dtype=np.float32)
            import soundfile as sf
            buf = io.BytesIO()
            sf.write(buf, dummy_audio, 16000, format="WAV")
            dummy_wav = buf.getvalue()

            # Warmup primary STT model
            _ = self.stt.transcribe(dummy_wav, language="en-US")

            # Warmup Hindi STT model if different
            if self.stt_model_hi_name != self.stt_model_name:
                _ = self._get_stt_hi().transcribe(dummy_wav, language="hi-IN")

            # Warmup TTS
            _ = self.tts.synthesize("Test", language="en-US")
            _ = self.tts.synthesize("टेस्ट", language="hi-IN")
        except Exception:
            # Warmup failure is non-fatal
            pass

    def transcribe_multilingual(
        self, audio_bytes: bytes, language: str | None = None, intent: str | None = None
    ) -> dict[str, Any]:
        """
        Language-aware transcription with automatic model selection (Phase 3/7).

        For Hindi (hi-IN) and Hinglish (en-IN/hi-en), uses small model for better quality.
        For English (en-US), uses base model for speed.

        Integrates Kilo improvements:
        - Audio preprocessing (Improvement 5)
        - Circuit breaker resilience (Improvement 4)
        - Metrics collection (Improvement 2)
        - Context-aware STT prompts (CPE-24)
        - Indian accent markers (CPE-22)
        - Invented information validation (CPE-24)
        """
        import time
        start_total = time.perf_counter()

        # Kilo: Audio Preprocessing (Improvement 5) - optional, disabled by default to preserve quality
        # processed_audio = self.audio_preprocessor.process(audio_bytes)
        # Use original audio for maximum quality - preprocessor can be enabled in production with careful tuning
        processed_audio = audio_bytes

        # Determine which model to use
        lang_code = None
        if language:
            lang_code = language.split("-")[0].lower()

        # Route Hindi and Hinglish to small model for better transcription quality
        if lang_code == "hi" or language in ("en-IN", "hi-en"):
            stt = self._get_stt_hi()
            model_used = self.stt_model_hi_name
        else:
            stt = self.stt
            model_used = self.stt_model_name

        # Kilo: Circuit Breaker for STT resilience (Improvement 4)
        try:
            result = self._stt_circuit_breaker.call(stt.transcribe, processed_audio, language=language, intent=intent)
        except Exception as e:
            # Fail-closed: return error structure
            self.metrics.record_error(e, {"stage": "stt", "language": language, "model": model_used})
            raise

        # Kilo: Metrics Collection (Improvement 2)
        total_latency = (time.perf_counter() - start_total) * 1000
        from app.services.voice.kilo_improvements import LatencyMetrics
        latency_metrics = LatencyMetrics(
            stt_latency_ms=result.get("stt_latency_ms", 0),
            total_latency_ms=total_latency,
        )
        self.metrics.record_latency(latency_metrics)

        return result

    def get_capabilities(self) -> dict[str, Any]:
        return {
            "stt_available": self.stt.is_available(),
            "stt_provider": "faster-whisper",
            "stt_model": self.stt_model_name,
            "stt_model_hi": self.stt_model_hi_name,
            "stt_model_manifest": self.MODEL_MANIFEST,
            "tts_available_hi": self.tts.is_available("hi-IN"),
            "tts_available_en": self.tts.is_available("en-US"),
            "tts_provider": "piper-onnx",
            "offline_only": True,
            "external_audio_transmission": False,
            "commercial_license_cleared": False,  # Priyamvada CC BY-NC-SA 4.0
            "commercial_license_note": "hi_IN-priyamvada is CC BY-NC-SA 4.0 (Non-Commercial); evaluation only",
            "multilingual_routing": True,
        }

    def verify_model_integrity(self) -> dict[str, Any]:
        """
        Verify model files against manifest (Phase 7 - Git & Resource Safety).
        Returns verification results for each configured model.
        Uses Kilo ModelCache (Improvement 6).
        """
        # Kilo: Model Cache with Verification (Improvement 6)
        cache_results = self.model_cache.verify_all()
        return cache_results


_VOICE_ENGINE: VoiceEngineManager | None = None


def get_voice_engine() -> VoiceEngineManager:
    """Singleton getter for VoiceEngineManager."""
    global _VOICE_ENGINE
    if _VOICE_ENGINE is None:
        _VOICE_ENGINE = VoiceEngineManager()
    return _VOICE_ENGINE
