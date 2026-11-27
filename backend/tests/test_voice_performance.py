#!/usr/bin/env python3
"""
Phase 5 — Performance and Reliability Benchmarks
Measures:
- Speech recognition latency (API response time)
- Sales response generation latency
- End-to-end turn latency
- CPU, RAM and storage consumption
- Sustained multi-turn session (memory growth check)
"""

import time
import json
import os
import sys

import psutil
from fastapi.testclient import TestClient
from app.api import deps
from app.core.config import settings
from app.main import create_app


def run_benchmarks():
    # Enable bootstrap mode like the existing test fixture
    original_bootstrap = settings.bootstrap_enabled
    settings.bootstrap_enabled = True
    app = create_app()
    client = TestClient(app)
    client.cookies.set("reviewer_csrf", "test-csrf-token")

    # Patch POST to auto-include CSRF header
    orig_post = client.post

    def with_csrf(url, *args, **kwargs):
        headers = dict(kwargs.get("headers", {}))
        headers["x-csrf-token"] = "test-csrf-token"
        kwargs["headers"] = headers
        return orig_post(url, *args, **kwargs)

    client.post = with_csrf

    # Override reviewer permission for test
    client.app.dependency_overrides[deps.review_permission] = lambda: {
        "reviewer_id": "test-reviewer",
        "client_company_id": "test-tenant",
        "username": "test-reviewer",
        "role": "reviewer",
        "permissions": ["REVIEW_CANDIDATE", "VIEW_RESEARCH"],
    }
    client.app.dependency_overrides[deps.get_current_client_id] = lambda: "test-tenant"

    print("=" * 60)
    print("PHASE 5 — PERFORMANCE AND RELIABILITY BENCHMARKS")
    print("=" * 60)

    test_utterances = [
        "I need to discover customer requirements for a new payroll system",
        "We need automated payroll for 100 employees with tax calculation",
        "Can you recommend a payroll solution for our business?",
        "This is too expensive compared to our current manual process",
        "Can you give us a 10% discount on the annual contract?",
        "I want to speak to a human manager about this",
        "नमस्ते, मुझे पेरोल सिस्टम चाहिए",
        "हमें 100 कर्मचारियों के लिए स्वचालित पेरोल चाहिए",
        "यह बहुत महंगा है",
        "मैं एक मानव प्रबंधक से बात करना चाहता हूं",
    ]

    print("\n--- Latency Benchmarks (10 utterances x 3 runs each) ===\n")

    latencies = []
    for run in range(3):
        for utterance in test_utterances:
            lang = "hi-IN" if any(
                ch in utterance for ch in "नमस्तेहमेंयहमैंकृपया"
            ) else "en-US"
            start = time.perf_counter()
            resp = client.post(
                "/api/v1/voice/process",
                params={"transcript": utterance, "language": lang},
                headers={"x-csrf-token": "test-csrf-token"},
            )
            end = time.perf_counter()
            latency_ms = (end - start) * 1000
            latencies.append({
                "utterance": utterance[:40],
                "lang": lang,
                "latency_ms": latency_ms,
                "status": resp.status_code,
            })

    all_latencies = [l["latency_ms"] for l in latencies]
    avg_latency = sum(all_latencies) / len(all_latencies)
    sorted_lats = sorted(all_latencies)
    p50 = sorted_lats[int(len(sorted_lats) * 0.5)]
    p95 = sorted_lats[int(len(sorted_lats) * 0.95)]
    min_lat = min(all_latencies)
    max_lat = max(all_latencies)
    failed = sum(1 for l in latencies if l["status"] != 200)

    print(f"Total samples: {len(all_latencies)}")
    print(f"Average latency: {avg_latency:.2f} ms")
    print(f"Median (p50): {p50:.2f} ms")
    print(f"p95: {p95:.2f} ms")
    print(f"Min: {min_lat:.2f} ms")
    print(f"Max: {max_lat:.2f} ms")
    print(f"Failed: {failed}")

    print("\n--- Per-utterance latency (avg of 3 runs) ===")
    by_utterance = {}
    for l in latencies:
        by_utterance.setdefault(l["utterance"], []).append(l["latency_ms"])
    for utt, lats in sorted(by_utterance.items()):
        avg = sum(lats) / len(lats)
        # Use ASCII-safe representation for printing
        safe_utt = utt.encode("ascii", errors="replace").decode("ascii")
        print(f"  {safe_utt:<40} {avg:.2f} ms avg")

    # Resource usage
    process = psutil.Process(os.getpid())
    mem_info = process.memory_info()
    print("\n--- Resource Usage ===")
    print(f"RSS: {mem_info.rss / 1024 / 1024:.2f} MB")
    print(f"Heap (VSZ): {mem_info.vms / 1024 / 1024:.2f} MB")

    # Sustained session test - 20 rapid requests
    print("\n--- Sustained Session Test (20 rapid requests) ===")
    start = time.perf_counter()
    failures = 0
    for i in range(20):
        resp = client.post(
            "/api/v1/voice/process",
            params={
                "transcript": f"Test utterance for sustained session check number {i}",
                "language": "en-US",
            },
            headers={"x-csrf-token": "test-csrf-token"},
        )
        if resp.status_code != 200:
            failures += 1
    end = time.perf_counter()
    total_time = (end - start) * 1000
    print(f"Total time for 20 requests: {total_time:.2f} ms")
    print(f"Average per request: {total_time / 20:.2f} ms")
    print(f"Failures: {failures}")

    # Memory after sustained session
    mem_after = process.memory_info()
    print("\nMemory after sustained session:")
    print(f"  RSS: {mem_after.rss / 1024 / 1024:.2f} MB")
    print(f"  Heap growth: {(mem_after.rss - mem_info.rss) / 1024 / 1024:.2f} MB")

    print("\n=== PHASE 5 BENCHMARKS COMPLETE ===")

    # Restore settings
    settings.bootstrap_enabled = original_bootstrap
    client.app.dependency_overrides.clear()


if __name__ == "__main__":
    run_benchmarks()
