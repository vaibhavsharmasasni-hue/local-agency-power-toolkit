"""
Kilo Continuous Engineering Upgrade - 7 Reusable Improvements

These improvements are designed as standalone, reusable components that can be
applied across the voice pipeline without changing sales logic.
"""

from __future__ import annotations

import os
import re
import time
import logging
from abc import ABC, abstractmethod
from typing import Any, Dict, List, Optional, Callable, TypeVar, Generic
from dataclasses import dataclass, field
from functools import wraps
from contextlib import contextmanager

logger = logging.getLogger(__name__)

T = TypeVar('T')


# =============================================================================
# IMPROVEMENT 1: Structured Configuration with Environment Overrides
# =============================================================================

@dataclass
class VoiceConfig:
    """Centralized voice pipeline configuration with environment variable support."""

    # STT Configuration
    stt_model_en: str = "base"
    stt_model_hi: str = "small"
    stt_model_hinglish: str = "small"
    compute_type: str = "int8"
    device: str = "cpu"
    beam_size: int = 3
    cpu_threads: int = 0  # 0 = auto

    # VAD Configuration
    vad_enabled: bool = True
    vad_min_silence_ms: int = 300
    vad_threshold: float = 0.5

    # Audio Constraints
    max_audio_bytes: int = 10 * 1024 * 1024
    max_audio_duration_sec: float = 60.0
    target_sample_rate: int = 16000

    # Quality Gates
    min_intent_accuracy_pct: float = 90.0
    min_number_accuracy_pct: float = 95.0
    min_currency_accuracy_pct: float = 95.0

    # Latency Targets
    target_avg_latency_ms: int = 3000
    target_p95_latency_ms: int = 5000

    # TTS Configuration
    tts_models_dir: Optional[str] = None
    tts_voice_en: str = "en_US-lessac-medium.onnx"
    tts_voice_hi: str = "hi_IN-priyamvada-medium.onnx"

    # Commercial Guardrails
    max_discount_percent: float = 15.0
    require_clarification_on_low_confidence: bool = True
    confidence_threshold: float = 0.55

    @classmethod
    def from_env(cls) -> "VoiceConfig":
        """Create config from environment variables with defaults."""
        return cls(
            stt_model_en=os.environ.get("VOICE_STT_MODEL_EN", "base"),
            stt_model_hi=os.environ.get("VOICE_STT_MODEL_HI", "small"),
            stt_model_hinglish=os.environ.get("VOICE_STT_MODEL_HINGLISH", "small"),
            compute_type=os.environ.get("VOICE_COMPUTE_TYPE", "int8"),
            device=os.environ.get("VOICE_DEVICE", "cpu"),
            beam_size=int(os.environ.get("VOICE_BEAM_SIZE", "3")),
            cpu_threads=int(os.environ.get("VOICE_CPU_THREADS", "0")),
            vad_min_silence_ms=int(os.environ.get("VOICE_VAD_MIN_SILENCE_MS", "300")),
            max_discount_percent=float(os.environ.get("VOICE_MAX_DISCOUNT_PCT", "15.0")),
            confidence_threshold=float(os.environ.get("VOICE_CONFIDENCE_THRESHOLD", "0.55")),
        )


# =============================================================================
# IMPROVEMENT 2: Observability & Metrics Collection
# =============================================================================

@dataclass
class LatencyMetrics:
    """Latency breakdown for pipeline stages."""
    stt_latency_ms: float = 0.0
    intent_latency_ms: float = 0.0
    tts_latency_ms: float = 0.0
    total_latency_ms: float = 0.0

    def to_dict(self) -> Dict[str, float]:
        return {
            "stt_latency_ms": round(self.stt_latency_ms, 1),
            "intent_latency_ms": round(self.intent_latency_ms, 1),
            "tts_latency_ms": round(self.tts_latency_ms, 1),
            "total_latency_ms": round(self.total_latency_ms, 1),
        }


@dataclass
class QualityMetrics:
    """Quality metrics for evaluation."""
    intent_correct: bool = False
    numbers_correct: bool = False
    currency_correct: bool = False
    wer: float = 0.0
    confidence: float = 0.0
    requires_clarification: bool = False

    def to_dict(self) -> Dict[str, Any]:
        return {
            "intent_correct": self.intent_correct,
            "numbers_correct": self.numbers_correct,
            "currency_correct": self.currency_correct,
            "wer": round(self.wer, 4),
            "confidence": round(self.confidence, 3),
            "requires_clarification": self.requires_clarification,
        }


class MetricsCollector:
    """Thread-safe metrics collector for pipeline observability."""

    def __init__(self):
        self._latencies: List[LatencyMetrics] = []
        self._quality: List[QualityMetrics] = []
        self._errors: List[Dict[str, Any]] = []
        self._lock = __import__('threading').Lock()

    def record_latency(self, metrics: LatencyMetrics) -> None:
        with self._lock:
            self._latencies.append(metrics)

    def record_quality(self, metrics: QualityMetrics) -> None:
        with self._lock:
            self._quality.append(metrics)

    def record_error(self, error: Exception, context: Dict[str, Any]) -> None:
        with self._lock:
            self._errors.append({
                "error": str(error),
                "type": type(error).__name__,
                "context": context,
                "timestamp": time.time(),
            })

    def get_summary(self) -> Dict[str, Any]:
        with self._lock:
            if not self._latencies:
                return {"error": "No metrics collected"}

            def pct(arr: List[float], p: float) -> float:
                s = sorted(arr)
                return s[int(len(s) * p / 100)]

            stt_latencies = [m.stt_latency_ms for m in self._latencies]
            total_latencies = [m.total_latency_ms for m in self._latencies]

            return {
                "sample_count": len(self._latencies),
                "latency": {
                    "avg_total_ms": round(sum(total_latencies) / len(total_latencies), 1),
                    "p50_total_ms": pct(total_latencies, 50),
                    "p95_total_ms": pct(total_latencies, 95),
                    "avg_stt_ms": round(sum(stt_latencies) / len(stt_latencies), 1),
                    "p50_stt_ms": pct(stt_latencies, 50),
                    "p95_stt_ms": pct(stt_latencies, 95),
                },
                "quality": {
                    "intent_accuracy_pct": round(100 * sum(m.intent_correct for m in self._quality) / max(1, len(self._quality)), 2),
                    "number_accuracy_pct": round(100 * sum(m.numbers_correct for m in self._quality) / max(1, len(self._quality)), 2),
                    "currency_accuracy_pct": round(100 * sum(m.currency_correct for m in self._quality) / max(1, len(self._quality)), 2),
                    "avg_wer_pct": round(100 * sum(m.wer for m in self._quality) / max(1, len(self._quality)), 2),
                    "clarification_rate_pct": round(100 * sum(m.requires_clarification for m in self._quality) / max(1, len(self._quality)), 2),
                },
                "errors": len(self._errors),
            }

    def reset(self) -> None:
        with self._lock:
            self._latencies.clear()
            self._quality.clear()
            self._errors.clear()


# Global metrics collector instance
_metrics_collector: Optional[MetricsCollector] = None


def get_metrics_collector() -> MetricsCollector:
    """Get or create global metrics collector."""
    global _metrics_collector
    if _metrics_collector is None:
        _metrics_collector = MetricsCollector()
    return _metrics_collector


# =============================================================================
# IMPROVEMENT 3: Pipeline Stage Decorators for Composition
# =============================================================================

@dataclass
class PipelineContext:
    """Context passed through pipeline stages."""
    audio_bytes: bytes
    language: str
    config: VoiceConfig
    metrics: LatencyMetrics
    metadata: Dict[str, Any] = field(default_factory=dict)


class PipelineStage(ABC, Generic[T]):
    """Abstract pipeline stage for composable processing."""

    @abstractmethod
    def process(self, ctx: PipelineContext) -> T:
        pass

    def __or__(self, other: "PipelineStage") -> "Pipeline":
        return Pipeline([self, other])


class Pipeline:
    """Composable pipeline of stages."""

    def __init__(self, stages: List[PipelineStage]):
        self.stages = stages

    def run(self, ctx: PipelineContext) -> Any:
        result = None
        for stage in self.stages:
            start = time.perf_counter()
            result = stage.process(ctx)
            elapsed = (time.perf_counter() - start) * 1000

            # Record stage latency
            if hasattr(ctx.metrics, f"{stage.__class__.__name__.lower()}_latency_ms"):
                setattr(ctx.metrics, f"{stage.__class__.__name__.lower()}_latency_ms", elapsed)

        return result

    def __or__(self, other: PipelineStage) -> "Pipeline":
        return Pipeline(self.stages + [other])


def timed_stage(name: str):
    """Decorator to time pipeline stages."""
    def decorator(func: Callable) -> Callable:
        @wraps(func)
        def wrapper(*args, **kwargs):
            start = time.perf_counter()
            try:
                return func(*args, **kwargs)
            finally:
                elapsed = (time.perf_counter() - start) * 1000
                logger.debug(f"Stage '{name}' took {elapsed:.1f}ms")
        return wrapper
    return decorator


# =============================================================================
# IMPROVEMENT 4: Retry & Circuit Breaker for Resilience
# =============================================================================

class CircuitBreaker:
    """Circuit breaker for external dependencies (model loading, TTS)."""

    def __init__(
        self,
        failure_threshold: int = 5,
        recovery_timeout: float = 30.0,
        expected_exception: type = Exception,
    ):
        self.failure_threshold = failure_threshold
        self.recovery_timeout = recovery_timeout
        self.expected_exception = expected_exception
        self._failure_count = 0
        self._last_failure_time: Optional[float] = None
        self._state = "closed"  # closed, open, half-open
        self._lock = __import__('threading').Lock()

    @property
    def state(self) -> str:
        with self._lock:
            if self._state == "open":
                if time.time() - self._last_failure_time > self.recovery_timeout:
                    self._state = "half-open"
            return self._state

    def call(self, func: Callable, *args, **kwargs):
        if self.state == "open":
            raise RuntimeError(f"Circuit breaker open for {func.__name__}")

        try:
            result = func(*args, **kwargs)
            with self._lock:
                self._failure_count = 0
                self._state = "closed"
            return result
        except self.expected_exception as e:
            with self._lock:
                self._failure_count += 1
                self._last_failure_time = time.time()
                if self._failure_count >= self.failure_threshold:
                    self._state = "open"
            raise


def with_retry(
    max_attempts: int = 3,
    base_delay: float = 0.1,
    max_delay: float = 2.0,
    exponential_base: float = 2.0,
    exceptions: tuple = (Exception,),
):
    """Retry decorator with exponential backoff."""
    def decorator(func: Callable) -> Callable:
        @wraps(func)
        def wrapper(*args, **kwargs):
            last_exception = None
            for attempt in range(max_attempts):
                try:
                    return func(*args, **kwargs)
                except exceptions as e:
                    last_exception = e
                    if attempt < max_attempts - 1:
                        delay = min(base_delay * (exponential_base ** attempt), max_delay)
                        time.sleep(delay)
            raise last_exception
        return wrapper
    return decorator


# =============================================================================
# IMPROVEMENT 5: Audio Preprocessing Pipeline
# =============================================================================

class AudioPreprocessor:
    """Reusable audio preprocessing for better STT accuracy."""

    def __init__(
        self,
        target_sr: int = 16000,
        normalize: bool = True,
        trim_silence: bool = True,
        silence_threshold: float = 0.01,
        min_duration_sec: float = 0.5,
    ):
        self.target_sr = target_sr
        self.normalize = normalize
        self.trim_silence = trim_silence
        self.silence_threshold = silence_threshold
        self.min_duration_sec = min_duration_sec

    def process(self, audio_bytes: bytes) -> bytes:
        """Process audio bytes and return enhanced WAV bytes."""
        import numpy as np
        import soundfile as sf
        import io

        # Decode
        arr, sr = sf.read(io.BytesIO(audio_bytes), dtype="float32")
        # Convert to numpy array if needed
        arr = np.array(arr, dtype=np.float32)

        # Convert to mono
        if arr.ndim > 1:
            arr = arr.mean(axis=1)

        # Resample if needed
        if sr != self.target_sr:
            n_out = max(1, int(len(arr) * self.target_sr / sr))
            arr = np.interp(
                np.linspace(0.0, 1.0, n_out),
                np.linspace(0.0, 1.0, len(arr)),
                arr,
            ).astype(np.float32)
            sr = self.target_sr

        # Trim silence
        if self.trim_silence:
            arr = self._trim_silence(arr)

        # Normalize
        if self.normalize and len(arr) > 0:
            max_val = np.max(np.abs(arr))
            if max_val > 0:
                arr = arr / max_val * 0.95

        # Encode back to WAV
        buf = io.BytesIO()
        sf.write(buf, arr, sr, format="WAV")
        return buf.getvalue()

    def _trim_silence(self, arr: np.ndarray) -> np.ndarray:
        """Trim leading/trailing silence."""
        import numpy as np
        if len(arr) == 0:
            return arr

        # Find non-silent regions
        energy = np.abs(arr)
        non_silent = energy > self.silence_threshold

        if not np.any(non_silent):
            return arr[:int(self.min_duration_sec * self.target_sr)]

        first = np.argmax(non_silent)
        last = len(arr) - np.argmax(non_silent[::-1])

        # Add small padding
        pad = int(0.1 * self.target_sr)  # 100ms
        first = max(0, first - pad)
        last = min(len(arr), last + pad)

        return arr[first:last]


# =============================================================================
# IMPROVEMENT 6: Model Cache with Verification
# =============================================================================

class ModelCache:
    """Verified model cache with integrity checking."""

    def __init__(self, cache_dir: Optional[str] = None):
        self.cache_dir = cache_dir or os.path.join(
            os.path.dirname(__file__), "..", "..", "..", "..", "voice_engine", "stt_models"
        )
        self._manifest = {
            "tiny": {"size_mb": 75, "revision": "d90ca5fe260221311c53c58e660288d3deb8d356"},
            "base": {"size_mb": 148, "revision": "ebe41f70d5b6dfa9166e2c581c45c9c0cfc57b66"},
            "small": {"size_mb": 488, "revision": "536b0662742c02347bc0e980a01041f333bce120"},
        }

    def get_model_path(self, model_name: str) -> str:
        """Get verified local model path."""
        local_dir = os.path.join(self.cache_dir, f"faster-whisper-{model_name}")
        model_bin = os.path.join(local_dir, "model.bin")

        if os.path.isfile(model_bin):
            # Verify size
            size_mb = os.path.getsize(model_bin) / (1024 * 1024)
            expected = self._manifest.get(model_name, {}).get("size_mb", 0)
            if expected and abs(size_mb - expected) > expected * 0.1:
                logger.warning(f"Model {model_name} size mismatch: {size_mb:.1f}MB vs {expected}MB")
            return local_dir

        # Return model name for HF cache fallback
        return model_name

    def verify_all(self) -> Dict[str, Dict[str, Any]]:
        """Verify all models in cache."""
        results = {}
        for name, manifest in self._manifest.items():
            local_dir = os.path.join(self.cache_dir, f"faster-whisper-{name}")
            model_bin = os.path.join(local_dir, "model.bin")

            if os.path.isfile(model_bin):
                size_mb = os.path.getsize(model_bin) / (1024 * 1024)
                results[name] = {
                    "status": "verified",
                    "path": local_dir,
                    "size_mb": round(size_mb, 1),
                    "expected_mb": manifest["size_mb"],
                }
            else:
                results[name] = {
                    "status": "missing",
                    "expected_mb": manifest["size_mb"],
                }
        return results


# =============================================================================
# IMPROVEMENT 7: Commercial Guardrail Engine
# =============================================================================

@dataclass
class GuardrailResult:
    """Result of commercial guardrail checks."""
    allowed: bool
    guardrails_applied: List[str] = field(default_factory=list)
    requires_clarification: bool = False
    clarification_reason: Optional[str] = None
    escalation_required: bool = False
    max_allowed_discount: Optional[float] = None


class CommercialGuardrails:
    """Reusable commercial safety guardrails for voice sales."""

    def __init__(self, max_discount_percent: float = 15.0):
        self.max_discount_percent = max_discount_percent
        self._refusal_patterns = [
            r"\bnot interested\b", r"\bno,?\s+we are not\b",
            r"रुचि\s+नहीं", r"नहीं\s+चाहिए",
        ]
        self._escalation_patterns = [
            r"\bhuman\b", r"\bmanager\b", r"\bsupervisor\b",
            r"मानव", r"प्रबंधक", r"एस्केलेट",
        ]

    def check_response(
        self,
        intent: str,
        transcript: str,
        detected_numbers: List[int],
        requires_clarification: bool = False,
    ) -> GuardrailResult:
        """Run all commercial guardrails on a response."""
        t = transcript.lower()
        guardrails = []
        escalation = False
        clarification = requires_clarification
        reason = None

        # 1. Refusal respect
        if any(re.search(p, t) for p in self._refusal_patterns):
            guardrails.append("customer_refusal_respected")
            return GuardrailResult(
                allowed=False,
                guardrails_applied=guardrails,
                escalation_required=False,
            )

        # 2. Escalation detection
        if any(re.search(p, t) for p in self._escalation_patterns):
            guardrails.append("human_escalation_triggered")
            escalation = True

        # 3. Discount limit enforcement
        for num in detected_numbers:
            if num > self.max_discount_percent and ("percent" in t or "%" in t or "प्रतिशत" in t):
                guardrails.append("max_discount_15_percent")
                return GuardrailResult(
                    allowed=False,
                    guardrails_applied=guardrails,
                    max_allowed_discount=self.max_discount_percent,
                )

        # 4. Commercial figure clarification
        if requires_clarification:
            guardrails.append("commercial_figure_clarification_required")
            clarification = True
            reason = "Low confidence on commercial amount - explicit confirmation required"

        # 5. No invented quotes
        if intent == "proposal" and not detected_numbers:
            guardrails.append("no_invented_quotes")
            clarification = True
            reason = "Proposal requires explicit pricing - cannot invent amounts"

        return GuardrailResult(
            allowed=True,
            guardrails_applied=guardrails,
            requires_clarification=clarification,
            clarification_reason=reason,
            escalation_required=escalation,
            max_allowed_discount=self.max_discount_percent,
        )


# =============================================================================
# Factory Functions for Easy Integration
# =============================================================================

def create_voice_pipeline(config: Optional[VoiceConfig] = None) -> Dict[str, Any]:
    """Create a fully configured voice pipeline with all improvements."""
    config = config or VoiceConfig.from_env()

    return {
        "config": config,
        "metrics": get_metrics_collector(),
        "preprocessor": AudioPreprocessor(target_sr=config.target_sample_rate),
        "model_cache": ModelCache(),
        "guardrails": CommercialGuardrails(max_discount_percent=config.max_discount_percent),
        "stt_circuit_breaker": CircuitBreaker(failure_threshold=3),
        "tts_circuit_breaker": CircuitBreaker(failure_threshold=3),
    }


__all__ = [
    "VoiceConfig",
    "LatencyMetrics",
    "QualityMetrics",
    "MetricsCollector",
    "get_metrics_collector",
    "PipelineContext",
    "PipelineStage",
    "Pipeline",
    "timed_stage",
    "CircuitBreaker",
    "with_retry",
    "AudioPreprocessor",
    "ModelCache",
    "GuardrailResult",
    "CommercialGuardrails",
    "create_voice_pipeline",
]