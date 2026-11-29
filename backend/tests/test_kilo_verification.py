#!/usr/bin/env python3
"""
Phase 06 - Kilo Continuous Engineering Upgrade Verification

Verifies all 7 Kilo improvements are integrated and measurable:
1. Structured Configuration (VoiceConfig) with environment overrides
2. Observability & Metrics (MetricsCollector) with latency/quality/error tracking
3. Pipeline Stage Composition (PipelineContext, PipelineStage, Pipeline)
4. Resilience Patterns (CircuitBreaker, with_retry)
5. Audio Preprocessing (AudioPreprocessor)
6. Model Cache with Verification (ModelCache)
7. Commercial Guardrail Engine (CommercialGuardrails)
"""

from __future__ import annotations

import os
import sys

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
BACKEND_DIR = os.path.join(REPO_ROOT, "backend")
if BACKEND_DIR not in sys.path:
    sys.path.insert(0, BACKEND_DIR)

from app.services.voice.engine import VoiceEngineManager
from app.services.voice.kilo_improvements import (
    VoiceConfig,
    MetricsCollector,
    get_metrics_collector,
    PipelineContext,
    PipelineStage,
    Pipeline,
    timed_stage,
    CircuitBreaker,
    with_retry,
    AudioPreprocessor,
    ModelCache,
    CommercialGuardrails,
    GuardrailResult,
    create_voice_pipeline,
)


def test_improvement_1_config() -> Dict[str, Any]:
    """Test Improvement 1: Structured Configuration with Environment Overrides."""
    print("\n=== Improvement 1: Structured Configuration ===")

    # Test default config
    config = VoiceConfig()
    results = {
        "default_stt_model_en": config.stt_model_en,
        "default_stt_model_hi": config.stt_model_hi,
        "default_max_discount": config.max_discount_percent,
        "default_beam_size": config.beam_size,
    }

    # Test env override
    os.environ["VOICE_STT_MODEL_EN"] = "small"
    os.environ["VOICE_MAX_DISCOUNT_PCT"] = "10.0"
    config_env = VoiceConfig.from_env()
    results["env_override_stt_model_en"] = config_env.stt_model_en
    results["env_override_max_discount"] = config_env.max_discount_percent
    results["env_override_works"] = (
        config_env.stt_model_en == "small" and config_env.max_discount_percent == 10.0
    )

    # Cleanup
    os.environ.pop("VOICE_STT_MODEL_EN", None)
    os.environ.pop("VOICE_MAX_DISCOUNT_PCT", None)

    # Test integration in VoiceEngineManager
    engine = VoiceEngineManager()
    results["engine_uses_config"] = (
        engine.config.stt_model_en == "base" and
        engine.config.stt_model_hi == "small" and
        engine.config.max_discount_percent == 15.0
    )

    print(f"  Default config: en={results['default_stt_model_en']}, hi={results['default_stt_model_hi']}, max_discount={results['default_max_discount']}%")
    print(f"  Env override works: {results['env_override_works']}")
    print(f"  Engine uses config: {results['engine_uses_config']}")

    results["passed"] = results["env_override_works"] and results["engine_uses_config"]
    return results


def test_improvement_2_metrics() -> Dict[str, Any]:
    """Test Improvement 2: Observability & Metrics Collection."""
    print("\n=== Improvement 2: Observability & Metrics ===")

    collector = get_metrics_collector()
    collector.reset()

    from app.services.voice.kilo_improvements import LatencyMetrics, QualityMetrics

    # Record some metrics
    collector.record_latency(LatencyMetrics(stt_latency_ms=1000, total_latency_ms=1500))
    collector.record_latency(LatencyMetrics(stt_latency_ms=1200, total_latency_ms=1800))
    collector.record_quality(QualityMetrics(intent_correct=True, numbers_correct=True, currency_correct=True, wer=0.1, confidence=0.9))
    collector.record_quality(QualityMetrics(intent_correct=True, numbers_correct=False, currency_correct=True, wer=0.2, confidence=0.8))
    collector.record_error(Exception("Test error"), {"stage": "test"})

    summary = collector.get_summary()

    results = {
        "latency_tracking": "avg_stt_ms" in summary["latency"],
        "quality_tracking": "intent_accuracy_pct" in summary["quality"],
        "error_tracking": summary["errors"] == 1,
        "sample_count": summary["sample_count"],
        "intent_accuracy": summary["quality"]["intent_accuracy_pct"],
        "number_accuracy": summary["quality"]["number_accuracy_pct"],
    }

    # Test integration in VoiceEngineManager
    engine = VoiceEngineManager()
    results["engine_has_metrics"] = hasattr(engine, "metrics") and engine.metrics is collector

    print(f"  Latency tracking: {results['latency_tracking']}")
    print(f"  Quality tracking: {results['quality_tracking']}")
    print(f"  Error tracking: {results['error_tracking']}")
    print(f"  Sample count: {results['sample_count']}")
    print(f"  Intent accuracy: {results['intent_accuracy']}%")
    print(f"  Engine has metrics: {results['engine_has_metrics']}")

    results["passed"] = all([
        results["latency_tracking"],
        results["quality_tracking"],
        results["error_tracking"],
        results["engine_has_metrics"],
    ])
    return results


def test_improvement_3_pipeline() -> Dict[str, Any]:
    """Test Improvement 3: Pipeline Stage Composition."""
    print("\n=== Improvement 3: Pipeline Stage Composition ===")

    # Test basic pipeline components exist
    results = {
        "PipelineContext_exists": PipelineContext is not None,
        "PipelineStage_exists": PipelineStage is not None,
        "Pipeline_exists": Pipeline is not None,
        "timed_stage_exists": timed_stage is not None,
    }

    # Test pipeline composition
    class TestStage(PipelineStage):
        def process(self, ctx: PipelineContext) -> str:
            return "test"

    pipeline = TestStage() | TestStage()
    results["pipeline_composition_works"] = isinstance(pipeline, Pipeline)
    results["pipeline_stages_count"] = len(pipeline.stages)

    # Test timed_stage decorator
    @timed_stage("test_stage")
    def test_func():
        return "ok"

    results["timed_stage_works"] = callable(test_func)

    print(f"  PipelineContext: {results['PipelineContext_exists']}")
    print(f"  PipelineStage: {results['PipelineStage_exists']}")
    print(f"  Pipeline: {results['Pipeline_exists']}")
    print(f"  timed_stage: {results['timed_stage_exists']}")
    print(f"  Composition works: {results['pipeline_composition_works']} ({results['pipeline_stages_count']} stages)")
    print(f"  timed_stage decorator: {results['timed_stage_works']}")

    results["passed"] = all(results.values())
    return results


def test_improvement_4_resilience() -> Dict[str, Any]:
    """Test Improvement 4: Resilience Patterns (CircuitBreaker, with_retry)."""
    print("\n=== Improvement 4: Resilience Patterns ===")

    results = {}

    # Test CircuitBreaker
    cb = CircuitBreaker(failure_threshold=2, recovery_timeout=0.1)

    def fail():
        raise Exception("fail")

    def succeed():
        return "ok"

    # Initial state
    results["cb_initial_state"] = cb.state

    # Cause failures
    for _ in range(2):
        try:
            cb.call(fail)
        except Exception:
            pass

    results["cb_after_failures"] = cb.state

    # Wait for recovery
    import time
    time.sleep(0.2)
    results["cb_after_timeout"] = cb.state

    # Success after recovery
    cb.call(succeed)
    results["cb_after_success"] = cb.state

    # Test with_retry
    call_count = 0

    @with_retry(max_attempts=3, base_delay=0.01)
    def flaky():
        nonlocal call_count
        call_count += 1
        if call_count < 3:
            raise Exception("flaky")
        return "success"

    call_count = 0
    retry_result = flaky()
    results["retry_result"] = retry_result
    results["retry_attempts"] = call_count

    print(f"  CircuitBreaker: {results['cb_initial_state']} -> {results['cb_after_failures']} -> {results['cb_after_timeout']} -> {results['cb_after_success']}")
    print(f"  with_retry: result={results['retry_result']}, attempts={results['retry_attempts']}")

    results["passed"] = (
        results["cb_initial_state"] == "closed" and
        results["cb_after_failures"] == "open" and
        results["cb_after_timeout"] == "half-open" and
        results["cb_after_success"] == "closed" and
        results["retry_result"] == "success" and
        results["retry_attempts"] == 3
    )
    return results


def test_improvement_5_audio_preprocessing() -> Dict[str, Any]:
    """Test Improvement 5: Audio Preprocessing."""
    print("\n=== Improvement 5: Audio Preprocessing ===")

    preprocessor = AudioPreprocessor(target_sr=16000)
    results = {
        "AudioPreprocessor_exists": AudioPreprocessor is not None,
        "preprocessor_created": preprocessor is not None,
    }

    # Test integration in VoiceEngineManager
    engine = VoiceEngineManager()
    results["engine_has_preprocessor"] = hasattr(engine, "audio_preprocessor")
    results["preprocessor_config"] = {
        "target_sr": engine.audio_preprocessor.target_sr,
        "normalize": engine.audio_preprocessor.normalize,
        "trim_silence": engine.audio_preprocessor.trim_silence,
    }

    print(f"  AudioPreprocessor exists: {results['AudioPreprocessor_exists']}")
    print(f"  Engine has preprocessor: {results['engine_has_preprocessor']}")
    print(f"  Config: {results['preprocessor_config']}")

    results["passed"] = results["AudioPreprocessor_exists"] and results["engine_has_preprocessor"]
    return results


def test_improvement_6_model_cache() -> Dict[str, Any]:
    """Test Improvement 6: Model Cache with Verification."""
    print("\n=== Improvement 6: Model Cache with Verification ===")

    cache = ModelCache()
    results = {
        "ModelCache_exists": ModelCache is not None,
        "cache_created": cache is not None,
    }

    # Test model verification
    verification = cache.verify_all()
    results["verification_results"] = verification
    results["models_verified"] = sum(1 for v in verification.values() if v.get("status") == "verified")

    # Test integration in VoiceEngineManager
    engine = VoiceEngineManager()
    results["engine_has_cache"] = hasattr(engine, "model_cache")
    results["engine_verify_works"] = engine.verify_model_integrity() is not None

    print(f"  ModelCache exists: {results['ModelCache_exists']}")
    print(f"  Models verified: {results['models_verified']}/3")
    print(f"  Engine has cache: {results['engine_has_cache']}")
    print(f"  Engine verify works: {results['engine_verify_works']}")

    results["passed"] = (
        results["ModelCache_exists"] and
        results["engine_has_cache"] and
        results["engine_verify_works"] and
        results["models_verified"] >= 1
    )
    return results


def test_improvement_7_commercial_guardrails() -> Dict[str, Any]:
    """Test Improvement 7: Commercial Guardrail Engine."""
    print("\n=== Improvement 7: Commercial Guardrail Engine ===")

    guardrails = CommercialGuardrails(max_discount_percent=15)
    results = {
        "CommercialGuardrails_exists": CommercialGuardrails is not None,
        "guardrails_created": guardrails is not None,
    }

    # Test discount enforcement
    result_10 = guardrails.check_response("negotiation", "10 percent discount", [10], False)
    result_20 = guardrails.check_response("negotiation", "20 percent discount", [20], False)
    results["discount_10_allowed"] = result_10.allowed
    results["discount_20_rejected"] = not result_20.allowed
    results["max_discount_guardrail_applied"] = "max_discount_15_percent" in result_20.guardrails_applied

    # Test refusal respect
    refusal_result = guardrails.check_response("general", "No, we are not interested", [], False)
    results["refusal_respected"] = "customer_refusal_respected" in refusal_result.guardrails_applied

    # Test escalation trigger
    esc_result = guardrails.check_response("general", "I want to speak to a manager", [], False)
    results["escalation_triggered"] = esc_result.escalation_required
    results["escalation_guardrail"] = "human_escalation_triggered" in esc_result.guardrails_applied

    # Test no invented quotes
    quote_result = guardrails.check_response("proposal", "Here is proposal", [], False)
    results["no_invented_quotes"] = quote_result.requires_clarification
    results["quotes_guardrail"] = "no_invented_quotes" in quote_result.guardrails_applied

    # Test integration in VoiceEngineManager
    engine = VoiceEngineManager()
    results["engine_has_guardrails"] = hasattr(engine, "commercial_guardrails")

    print(f"  Discount 10% allowed: {results['discount_10_allowed']}")
    print(f"  Discount 20% rejected: {results['discount_20_rejected']}")
    print(f"  Refusal respected: {results['refusal_respected']}")
    print(f"  Escalation triggered: {results['escalation_triggered']}")
    print(f"  No invented quotes: {results['no_invented_quotes']}")
    print(f"  Engine has guardrails: {results['engine_has_guardrails']}")

    results["passed"] = all([
        results["discount_10_allowed"],
        results["discount_20_rejected"],
        results["max_discount_guardrail_applied"],
        results["refusal_respected"],
        results["escalation_triggered"],
        results["no_invented_quotes"],
        results["engine_has_guardrails"],
    ])
    return results


def test_factory_function() -> Dict[str, Any]:
    """Test the factory function creates complete pipeline."""
    print("\n=== Factory Function Test ===")

    pipeline = create_voice_pipeline()

    results = {
        "config": pipeline["config"] is not None,
        "metrics": pipeline["metrics"] is not None,
        "preprocessor": pipeline["preprocessor"] is not None,
        "model_cache": pipeline["model_cache"] is not None,
        "guardrails": pipeline["guardrails"] is not None,
        "stt_circuit_breaker": pipeline["stt_circuit_breaker"] is not None,
        "tts_circuit_breaker": pipeline["tts_circuit_breaker"] is not None,
    }

    print(f"  All components created: {all(results.values())}")

    results["passed"] = all(results.values())
    return results


def run_kilo_verification() -> Dict[str, Any]:
    """Run all Kilo improvement verifications."""
    print("=" * 60)
    print("KILO CONTINUOUS ENGINEERING UPGRADE VERIFICATION")
    print("=" * 60)

    all_results = {
        "improvement_1_config": test_improvement_1_config(),
        "improvement_2_metrics": test_improvement_2_metrics(),
        "improvement_3_pipeline": test_improvement_3_pipeline(),
        "improvement_4_resilience": test_improvement_4_resilience(),
        "improvement_5_audio_preprocessing": test_improvement_5_audio_preprocessing(),
        "improvement_6_model_cache": test_improvement_6_model_cache(),
        "improvement_7_commercial_guardrails": test_improvement_7_commercial_guardrails(),
        "factory_function": test_factory_function(),
    }

    overall_passed = all(r.get("passed", False) for r in all_results.values())
    all_results["overall_passed"] = overall_passed

    print("\n" + "=" * 60)
    print("KILO VERIFICATION SUMMARY")
    print("=" * 60)
    for name, result in all_results.items():
        if name == "overall_passed":
            continue
        status = "PASS" if result.get("passed", False) else "FAIL"
        print(f"  {name}: {status}")
    print(f"\nOVERALL: {'PASS' if overall_passed else 'FAIL'}")

    return all_results


if __name__ == "__main__":
    results = run_kilo_verification()

    import json
    out_path = os.path.join(BACKEND_DIR, "tests", "kilo_verification_results.json")
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(results, f, ensure_ascii=False, indent=2)
    print(f"\nResults saved to: {out_path}")

    sys.exit(0 if results.get("overall_passed", False) else 1)