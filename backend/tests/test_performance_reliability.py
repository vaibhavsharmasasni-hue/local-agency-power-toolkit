#!/usr/bin/env python3
"""
Phase 04 - Performance and Reliability Measurements (Optimized)

Measures key performance metrics for the final handover report:
- Latency distributions (p50, p95, p99) for STT, TTS, E2E
- Memory stability over extended runs
- Circuit breaker behavior under synthetic load
- Error rates and recovery times
- Per-language breakdowns
"""

from __future__ import annotations

import gc
import json
import os
import sys
import time
import tracemalloc
from typing import Any, Dict, List

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
BACKEND_DIR = os.path.join(REPO_ROOT, "backend")
if BACKEND_DIR not in sys.path:
    sys.path.insert(0, BACKEND_DIR)

from app.services.voice.engine import VoiceEngineManager


EVAL_AUDIO_DIR = os.path.join(REPO_ROOT, "voice_engine", "eval_audio")


def get_test_audio_files() -> List[Dict[str, Any]]:
    """Get list of test audio files with expected metadata."""
    files = []
    if not os.path.isdir(EVAL_AUDIO_DIR):
        return files

    for fname in sorted(os.listdir(EVAL_AUDIO_DIR)):
        if fname.endswith(".wav"):
            lang_prefix = fname.split("_")[0]
            lang = "hi" if lang_prefix == "hi" else ("hi-en" if lang_prefix == "hing" else "en")
            stt_lang = "hi-IN" if lang == "hi" else ("en-IN" if lang == "hi-en" else "en-US")
            files.append({
                "id": fname[:-4],
                "path": os.path.join(EVAL_AUDIO_DIR, fname),
                "language": lang,
                "stt_lang": stt_lang,
            })
    return files


def percentile(data: List[float], p: float) -> float:
    """Calculate p-th percentile."""
    if not data:
        return 0.0
    sorted_data = sorted(data)
    k = (len(sorted_data) - 1) * p / 100
    f = int(k)
    c = min(f + 1, len(sorted_data) - 1)
    if f == c:
        return sorted_data[f]
    d0 = sorted_data[f] * (c - k)
    d1 = sorted_data[c] * (k - f)
    return d0 + d1


def compute_stats(latencies: List[float], label: str) -> Dict[str, float]:
    """Compute latency statistics."""
    if not latencies:
        return {"count": 0, "p50": 0, "p95": 0, "p99": 0, "mean": 0, "max": 0, "min": 0}
    return {
        "count": len(latencies),
        "p50": round(percentile(latencies, 50), 1),
        "p95": round(percentile(latencies, 95), 1),
        "p99": round(percentile(latencies, 99), 1),
        "mean": round(sum(latencies) / len(latencies), 1),
        "max": round(max(latencies), 1),
        "min": round(min(latencies), 1),
    }


def measure_latency_distribution(engine: VoiceEngineManager, test_files: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Measure detailed latency distributions - single pass through all 60 files."""
    print(f"\n=== Latency Distribution Measurement (1 run x {len(test_files)} files) ===")

    by_language = {"hi": [], "hi-en": [], "en": []}
    all_stt = []
    all_tts = []
    all_e2e = []
    errors = 0

    for tf in test_files:
        with open(tf["path"], "rb") as f:
            audio = f.read()

        e2e_start = time.perf_counter()

        try:
            stt_res = engine.transcribe_multilingual(audio, language=tf["stt_lang"])
            stt_lat = stt_res.get("stt_latency_ms", 0)
            all_stt.append(stt_lat)
            by_language[tf["language"]].append(stt_lat)

            text = stt_res.get("text", "Test")
            if text.strip():
                tts_res = engine.tts.synthesize(text, language=tf["stt_lang"])
                tts_lat = tts_res.get("tts_latency_ms", 0)
                all_tts.append(tts_lat)

            e2e_lat = (time.perf_counter() - e2e_start) * 1000
            all_e2e.append(e2e_lat)

        except Exception as e:
            errors += 1
            print(f"    Error on {tf['id']}: {e}")

    # Per-language stats
    lang_stats = {}
    for lang, lats in by_language.items():
        lang_stats[lang] = compute_stats(lats, lang)

    results = {
        "total_files": len(test_files),
        "errors": errors,
        "stt": compute_stats(all_stt, "STT"),
        "tts": compute_stats(all_tts, "TTS"),
        "e2e": compute_stats(all_e2e, "E2E"),
        "by_language": lang_stats,
    }

    print(f"  STT: p50={results['stt']['p50']}ms, p95={results['stt']['p95']}ms, p99={results['stt']['p99']}ms")
    print(f"  TTS: p50={results['tts']['p50']}ms, p95={results['tts']['p95']}ms, p99={results['tts']['p99']}ms")
    print(f"  E2E: p50={results['e2e']['p50']}ms, p95={results['e2e']['p95']}ms, p99={results['e2e']['p99']}ms")
    for lang, stats in lang_stats.items():
        print(f"  {lang}: p50={stats['p50']}ms, p95={stats['p95']}ms (n={stats['count']})")

    return results


def measure_memory_stability(engine: VoiceEngineManager, test_files: List[Dict[str, Any]], calls: int = 30) -> Dict[str, Any]:
    """Measure memory stability over extended calls."""
    print(f"\n=== Memory Stability Measurement ({calls} calls) ===")

    if not test_files:
        return {"error": "No test files"}

    test_file = test_files[0]
    with open(test_file["path"], "rb") as f:
        audio = f.read()

    tracemalloc.start()
    gc.collect()

    snapshots = []
    snapshot_interval = max(1, calls // 10)

    for i in range(calls):
        _ = engine.transcribe_multilingual(audio, language=test_file["stt_lang"])

        if i % snapshot_interval == 0:
            gc.collect()
            snap = tracemalloc.take_snapshot()
            mem_mb = sum(stat.size for stat in snap.statistics('lineno')) / (1024 * 1024)
            snapshots.append({"call": i, "memory_mb": round(mem_mb, 2)})

    gc.collect()
    final_snap = tracemalloc.take_snapshot()
    final_mem = sum(stat.size for stat in final_snap.statistics('lineno')) / (1024 * 1024)

    tracemalloc.stop()

    initial_mem = snapshots[0]["memory_mb"] if snapshots else 0
    growth = final_mem - initial_mem

    results = {
        "total_calls": calls,
        "initial_mb": round(initial_mem, 2),
        "final_mb": round(final_mem, 2),
        "growth_mb": round(growth, 2),
        "snapshots": snapshots,
        "leak_detected": growth > 50,
    }

    print(f"  Initial: {results['initial_mb']} MB")
    print(f"  Final: {results['final_mb']} MB")
    print(f"  Growth: {results['growth_mb']} MB")
    print(f"  Leak detected: {results['leak_detected']}")

    return results


def measure_circuit_breaker_behavior() -> Dict[str, Any]:
    """Measure circuit breaker behavior under synthetic load."""
    print("\n=== Circuit Breaker Behavior Measurement ===")

    from app.services.voice.kilo_improvements import CircuitBreaker

    results = {
        "stt_circuit_breaker": {},
        "tts_circuit_breaker": {},
        "synthetic_test": {},
    }

    # Test STT circuit breaker config
    engine = VoiceEngineManager()
    stt_cb = engine._stt_circuit_breaker
    tts_cb = engine._tts_circuit_breaker

    results["stt_circuit_breaker"] = {
        "failure_threshold": stt_cb.failure_threshold,
        "recovery_timeout_sec": stt_cb.recovery_timeout,
        "initial_state": stt_cb.state,
    }

    results["tts_circuit_breaker"] = {
        "failure_threshold": tts_cb.failure_threshold,
        "recovery_timeout_sec": tts_cb.recovery_timeout,
        "initial_state": tts_cb.state,
    }

    # Synthetic test with faster recovery
    test_cb = CircuitBreaker(failure_threshold=3, recovery_timeout=0.5)

    def failing_func():
        raise Exception("Simulated failure")

    # Measure state transitions
    transitions = []
    transitions.append({"state": test_cb.state, "time": 0, "event": "initial"})

    # Cause failures
    for i in range(5):
        try:
            test_cb.call(failing_func)
        except Exception:
            pass
        transitions.append({"state": test_cb.state, "failure_count": test_cb._failure_count, "event": f"failure_{i+1}"})

    # Wait for recovery
    time.sleep(0.6)
    transitions.append({"state": test_cb.state, "time": 0.6, "event": "after_timeout"})

    # Try successful call
    def success_func():
        return "ok"

    try:
        test_cb.call(success_func)
        transitions.append({"state": test_cb.state, "event": "success_after_recovery"})
    except Exception:
        pass

    results["synthetic_test"] = {
        "transitions": transitions,
        "final_state": test_cb.state,
    }

    print(f"  STT CB: threshold={stt_cb.failure_threshold}, timeout={stt_cb.recovery_timeout}s")
    print(f"  TTS CB: threshold={tts_cb.failure_threshold}, timeout={tts_cb.recovery_timeout}s")
    print(f"  Synthetic test: {' -> '.join(t['state'] for t in transitions)}")

    return results


def measure_error_rates(engine: VoiceEngineManager, test_files: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Measure error rates and types."""
    print("\n=== Error Rate Measurement ===")

    errors = []
    total_calls = 0

    # Test normal operation - sample 10 files
    sample_files = test_files[:10]
    for tf in sample_files:
        with open(tf["path"], "rb") as f:
            audio = f.read()

        total_calls += 1
        try:
            _ = engine.transcribe_multilingual(audio, language=tf["stt_lang"])
        except Exception as e:
            errors.append({"type": type(e).__name__, "message": str(e), "file": tf["id"]})

    # Test edge cases
    edge_cases = [
        (b"", "empty_audio"),
        (b"not audio data", "invalid_audio"),
        (b"x" * (11 * 1024 * 1024), "oversized_audio"),
    ]

    for audio, label in edge_cases:
        total_calls += 1
        try:
            _ = engine.transcribe_multilingual(audio, language="en-US")
        except Exception as e:
            errors.append({"type": type(e).__name__, "message": str(e), "file": label})

    results = {
        "total_calls": total_calls,
        "error_count": len(errors),
        "error_rate_pct": round(100 * len(errors) / total_calls, 2) if total_calls > 0 else 0,
        "errors": errors,
        "by_type": {},
    }

    for err in errors:
        t = err["type"]
        results["by_type"][t] = results["by_type"].get(t, 0) + 1

    print(f"  Total calls: {total_calls}")
    print(f"  Errors: {len(errors)} ({results['error_rate_pct']}%)")
    for t, c in results["by_type"].items():
        print(f"    {t}: {c}")

    return results


def measure_model_load_times() -> Dict[str, Any]:
    """Measure model cold-start and warm load times."""
    print("\n=== Model Load Time Measurement ===")

    results = {}

    # Fresh engine (cold start)
    start = time.perf_counter()
    engine = VoiceEngineManager(warmup=False)
    cold_init = (time.perf_counter() - start) * 1000
    results["cold_init_ms"] = round(cold_init, 1)

    # First transcription (model load + inference)
    test_files = get_test_audio_files()
    if test_files:
        with open(test_files[0]["path"], "rb") as f:
            audio = f.read()

        start = time.perf_counter()
        _ = engine.transcribe_multilingual(audio, language="en-US")
        first_transcribe = (time.perf_counter() - start) * 1000
        results["first_transcribe_ms"] = round(first_transcribe, 1)

        # Subsequent transcriptions (warm)
        warm_times = []
        for _ in range(5):
            start = time.perf_counter()
            _ = engine.transcribe_multilingual(audio, language="en-US")
            warm_times.append((time.perf_counter() - start) * 1000)

        results["warm_transcribe_avg_ms"] = round(sum(warm_times) / len(warm_times), 1)
        results["warm_transcribe_min_ms"] = round(min(warm_times), 1)

    # Fresh engine with warmup=True
    start = time.perf_counter()
    engine_warm = VoiceEngineManager(warmup=True)
    warm_init = (time.perf_counter() - start) * 1000
    results["warm_init_ms"] = round(warm_init, 1)

    print(f"  Cold init: {results['cold_init_ms']}ms")
    print(f"  First transcribe: {results.get('first_transcribe_ms', 'N/A')}ms")
    print(f"  Warm transcribe avg: {results.get('warm_transcribe_avg_ms', 'N/A')}ms")
    print(f"  Warm init (with warmup): {results['warm_init_ms']}ms")

    return results


def run_performance_tests() -> Dict[str, Any]:
    """Run all performance and reliability tests."""
    print("=" * 60)
    print("PERFORMANCE AND RELIABILITY MEASUREMENTS")
    print("=" * 60)

    engine = VoiceEngineManager()
    test_files = get_test_audio_files()

    all_results = {
        "timestamp": time.time(),
        "latency_distribution": measure_latency_distribution(engine, test_files),
        "memory_stability": measure_memory_stability(engine, test_files, calls=30),
        "circuit_breaker": measure_circuit_breaker_behavior(),
        "error_rates": measure_error_rates(engine, test_files),
        "model_load_times": measure_model_load_times(),
    }

    # Save results
    out_path = os.path.join(BACKEND_DIR, "tests", "performance_reliability_results.json")
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(all_results, f, ensure_ascii=False, indent=2)

    print(f"\nResults saved to: {out_path}")
    print("=" * 60)
    print("PERFORMANCE MEASUREMENT COMPLETE")
    print("=" * 60)

    return all_results


if __name__ == "__main__":
    results = run_performance_tests()
    print(json.dumps({
        "stt_p95": results["latency_distribution"]["stt"]["p95"],
        "tts_p95": results["latency_distribution"]["tts"]["p95"],
        "e2e_p95": results["latency_distribution"]["e2e"]["p95"],
        "memory_growth_mb": results["memory_stability"]["growth_mb"],
        "error_rate_pct": results["error_rates"]["error_rate_pct"],
    }, indent=2))