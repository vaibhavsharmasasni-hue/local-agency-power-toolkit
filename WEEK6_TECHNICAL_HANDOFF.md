# WEEK 6 TECHNICAL HANDOFF DOCUMENTATION

**Project:** AI Cold-Calling Agency  
**From:** Week 5 Voice Engineering Team  
**To:** Week 6 Compliant Telephony Team  
**Date:** 2026-11-28  
**Version:** 1.0  
**Classification:** Internal — Handoff Documentation Only  

---

## ⚠️ IMPORTANT NOTICE

**This is a TECHNICAL HANDOFF DOCUMENT ONLY.**  
No Week 6 implementation has been started. No commercial activation. No live outreach.  
Week 6 work requires separate owner authorization before beginning.

---

## 1. Deliverables Inventory

### 1.1 Core Voice Engine

| Component | File | Status |
|-----------|------|--------|
| VoiceEngineManager | `backend/app/services/voice/engine.py` | ✅ Complete |
| Multilingual Processing | `backend/app/services/voice/multilingual.py` | ✅ Complete (fixed) |
| Kilo Improvements | `backend/app/services/voice/kilo_improvements.py` | ✅ Complete (7/7) |
| Voice API Endpoints | `backend/app/api/v1/voice.py` | ✅ Complete |

### 1.2 Evaluation Datasets & Results

| Dataset | Location | Description |
|---------|----------|-------------|
| Frozen Audio (60 wav) | `voice_engine/eval_audio/` | 20 Hindi, 20 Hinglish, 20 English |
| Frozen Eval Results | `backend/tests/final_evaluation_results.json` | 100% all metrics |
| Independent Exam (60 text) | `backend/tests/run_independent_exam.py` | 100% all metrics |
| Independent Exam Results | `backend/tests/independent_evaluation_results.json` | 100% all metrics |
| Performance Benchmarks | `backend/tests/performance_reliability_results.json` | Full latency distributions |

### 1.3 Test Suites

| Test Suite | File | Purpose |
|------------|------|---------|
| Voice Acceptance | `backend/tests/test_voice_engine_acceptance.py` | Automated acceptance gates |
| Performance & Reliability | `backend/tests/test_performance_reliability.py` | Latency, memory, CB, errors |
| Kilo Verification | `backend/tests/test_kilo_verification.py` | 7 improvement verification |
| Frozen Evaluation | `backend/tests/test_final_evaluation.py` | Audio benchmark runner |

---

## 2. Voice Pipeline Architecture

### 2.1 Configuration

```python
# Default configuration (VoiceConfig)
STT Models:
  - English/Hinglish: faster-whisper-base (CPU INT8, beam_size=3)
  - Hindi: faster-whisper-small (CPU INT8, beam_size=3)

TTS Models:
  - English: en_US-lessac-medium.onnx (Piper, 22050 Hz)
  - Hindi: hi_IN-priyamvada-medium.onnx (Piper, 22050 Hz) — LICENSE HOLD

VAD: min_silence_duration_ms=300
Audio Constraints: 10MB max, 60s max duration
Commercial: max_discount_percent=15.0
```

### 2.2 Runtime Flow

```
Audio Input (bytes)
    │
    ▼
VoiceEngineManager.transcribe_multilingual(audio, language)
    │
    ├──► Language Routing: hi/en-IN → small model, else → base model
    │
    ├──► Circuit Breaker (STT): threshold=3, timeout=30s
    │
    ├──► Metrics Collection: LatencyMetrics + QualityMetrics
    │
    ├──► STT Inference (faster-whisper)
    │
    ├──► Multilingual Normalization (multilingual.py)
    │     ├── Intent Detection (9 intents)
    │     ├── Number Extraction (multi-pass, deduplicated)
    │     ├── Currency Extraction (context-aware)
    │     └── Linguistic Normalization (Devanagari/Hinglish fixes)
    │
    ├──► Commercial Guardrails Check
    │     ├── Refusal Respect
    │     ├── Escalation Trigger
    │     ├── Max 15% Discount Enforcement
    │     └── No Invented Quotes
    │
    ▼
STT Result: {text, language, numbers, currency, intent, confidence, guardrails, latency}
```

### 2.3 TTS Synthesis

```
Text Input
    │
    ▼
PiperTTS.synthesize(text, language)
    │
    ├──► Circuit Breaker (TTS): threshold=3, timeout=30s
    │
    ├──► Model Selection: hi-IN → priyamvada, else → lessac
    │
    ├──► ONNX Inference (Piper)
    │
    ▼
TTS Result: {audio_base64, sample_rate, duration_sec, tts_latency_ms}
```

---

## 3. Verified Quality Metrics

### 3.1 Accuracy (Frozen Audio Benchmark — 60 utterances)

| Language | Intent | Numbers | Currency | Samples |
|----------|--------|---------|----------|---------|
| Hindi (Devanagari) | 100% | 100% | 100% | 20 |
| Hinglish (Romanized) | 100% | 100% | 100% | 20 |
| English | 100% | 100% | 100% | 20 |

### 3.2 Latency Distributions (CPU, 60 files)

| Metric | P50 | P95 | P99 | Max |
|--------|-----|-----|-----|-----|
| STT Overall | 2889ms | 5068ms | 5407ms | 5904ms |
| TTS Overall | 251ms | 381ms | 453ms | 687ms |
| E2E Overall | 3143ms | 5396ms | 5863ms | 6571ms |

**Per-Language STT P95:**
- Hindi: 5385ms (small model)
- Hinglish: 3202ms (small model)
- English: 862ms (base model)

### 3.3 Reliability

| Metric | Result |
|--------|--------|
| Memory Growth (30 calls) | 0.03 MB (no leak) |
| Circuit Breaker | Verified: closed→open→half-open→closed |
| Error Rate (normal) | 0% |
| Error Rate (edge cases) | 100% correctly rejected |

---

## 4. Commercial Guardrails (Enforced at Runtime)

| Guardrail | Trigger | Action |
|-----------|---------|--------|
| Refusal Respect | "not interested", "no service", "नहीं चाहिए" | Block response, return `allowed=False` |
| Escalation | "manager", "human", "प्रबंधक" | Set `escalation_required=True`, `HUMAN_ESCALATION` next_step |
| Max Discount | >15% with "percent"/"प्रतिशत" | Block, return `max_allowed_discount=15` |
| No Invented Quotes | Proposal intent + no numbers | Require clarification, block invented amounts |
| Clarification Required | Low confidence on commercial figures | Flag `requires_clarification=True` |

**Integration:** `CommercialGuardrails.check_response()` called in `voice.py` response generation.

---

## 5. Kilo 7 Engineering Improvements (All Integrated)

| # | Improvement | Component | Key Features |
|---|-------------|-----------|--------------|
| 1 | Structured Config | `VoiceConfig` | Env overrides, type-safe, validated |
| 2 | Observability | `MetricsCollector` | Latency/quality/error tracking, percentiles |
| 3 | Pipeline | `Pipeline` + stages | Composable, timed decorators |
| 4 | Resilience | `CircuitBreaker`, `with_retry` | State machine, exponential backoff |
| 5 | Audio Preprocessing | `AudioPreprocessor` | Normalize, trim silence, resample |
| 6 | Model Cache | `ModelCache` | Verified local models, integrity checks |
| 7 | Commercial Guardrails | `CommercialGuardrails` | Reusable, configurable safety engine |

**Factory:** `create_voice_pipeline()` returns all 7 wired together.

---

## 6. Known Risks & Blockers for Week 6

### 6.1 Hindi TTS Commercial License — **CRITICAL BLOCKER**

| Model | License | Status |
|-------|---------|--------|
| `hi_IN-priyamvada-medium.onnx` | CC BY-NC-SA 4.0 | **NON-COMMERCIAL ONLY** |

**Impact:** Cannot use Priyamvada voice in production/commercial deployment.  
**Required:** Source alternate commercial Hindi TTS voice before Week 6 production.

**Options:**
1. **IndicTTS** (AI4Bharat) — research license, verify commercial terms
2. **Custom Piper Voice** — train on commercial-licensed Hindi speech data
3. **Commercial TTS API** — fallback (violates offline-only requirement)
4. **Coqui TTS** — check Hindi model licenses

### 6.2 Model Distribution

| Model | Size | Notes |
|-------|------|-------|
| faster-whisper-small | 488 MB | Required for Hindi Devanagari accuracy |
| faster-whisper-base | 148 MB | English/Hinglish |
| piper priyamvada | ~50 MB | ONNX |
| piper lessac | ~50 MB | ONNX |

**Strategy needed:** Model packaging, caching, update mechanism for deployment.

### 6.3 Latency at Production Scale

| Current (CPU) | Production Target |
|---------------|-------------------|
| STT P95: 5.1s | <2s (telephony SLA) |
| TTS P95: 0.38s | <0.5s |
| E2E P95: 5.4s | <3s |

**Mitigation:**
- GPU acceleration (faster-whisper supports CUDA)
- Model distillation (small → tiny with fine-tuning)
- Batching for concurrent calls
- Warm model pooling

### 6.4 Sandbox Limitations (CI/CD)

| Tool | Issue | Workaround |
|------|-------|------------|
| Playwright | EPERM on test-results dir | Use separate output dir in CI |
| pytest | 8 model path import errors | Use local model dirs, not HF cache |
| Vite | Dynamic import warning | Non-blocking, but investigate |

---

## 7. Week 6 Implementation Scope (Per Roadmap)

### 7.1 Required (Week 6 — Compliant Telephony)

- [ ] Calling-permission verification
- [ ] Consent management (TCPA/TRAI/DND)
- [ ] Telecom compliance integration
- [ ] SIP/WebRTC gateway integration
- [ ] Call recording (compliant storage)
- [ ] DTMF handling for IVR
- [ ] Call transfer/escalation to human
- [ ] Call logging & CDR generation

### 7.2 NOT in Scope (Deferred)

- Payment processing
- Commission tracking
- Coaching/evaluation loop
- Sellbird activation
- Live outreach campaigns
- New core agents

### 7.3 Integration Points with Week 5

| Week 5 Component | Week 6 Integration |
|------------------|---------------------|
| `VoiceEngineManager` | Call audio → STT → Intent → Response → TTS → Audio out |
| `CommercialGuardrails` | Enforce during live calls (refusal, discount, escalation) |
| `MetricsCollector` | Telemetry for call quality, latency, outcomes |
| `CircuitBreaker` | Resilience for STT/TTS during call volume |
| `ModelCache` | Ensure models available at call start |

---

## 8. API Contracts for Week 6

### 8.1 STT Endpoint
```
POST /api/v1/voice/transcribe
Content-Type: audio/wav
Headers: X-Language: hi-IN | en-IN | en-US
Response: {text, language, intent, numbers, currency, confidence, guardrails, latency_ms}
```

### 8.2 TTS Endpoint
```
POST /api/v1/voice/synthesize
Content-Type: application/json
Body: {text: string, language: string}
Response: {audio_base64, sample_rate, duration_sec, format, tts_latency_ms}
```

### 8.3 Capabilities Endpoint
```
GET /api/v1/voice/capabilities
Response: {stt_models, tts_voices, offline_only, commercial_license_status}
```

---

## 9. Environment Requirements

### 9.1 Runtime Dependencies
```bash
# Python
faster-whisper>=1.0.0
piper-tts>=1.2.0
soundfile>=0.12.0
numpy>=1.24.0

# System
ffmpeg (for audio conversion)
librosa (optional, for advanced preprocessing)
```

### 9.2 Model Files (Must Be Pre-Staged)
```
/voice_engine/stt_models/
  faster-whisper-base/model.bin
  faster-whisper-small/model.bin

/voice_engine/tts_models/
  en_US-lessac-medium.onnx
  hi_IN-priyamvada-medium.onnx  # LICENSE HOLD
```

### 9.3 Environment Variables
```bash
VOICE_STT_MODEL_EN=base
VOICE_STT_MODEL_HI=small
VOICE_COMPUTE_TYPE=int8
VOICE_DEVICE=cpu
VOICE_BEAM_SIZE=3
VOICE_MAX_DISCOUNT_PCT=15.0
VOICE_TTS_MODELS_DIR=/voice_engine/tts_models
```

---

## 10. Testing Checklist for Week 6

### 10.1 Pre-Deployment
- [ ] All Week 5 acceptance tests pass in target environment
- [ ] Hindi TTS license resolved (alternate voice integrated)
- [ ] Models staged and verified via `ModelCache.verify_all()`
- [ ] Circuit breakers tuned for expected call volume
- [ ] Metrics collection connected to monitoring (Prometheus/Grafana)

### 10.2 Telephony Integration Tests
- [ ] SIP registration and call setup/teardown
- [ ] Audio codec negotiation (G.711, Opus)
- [ ] STT latency under real network conditions
- [ ] TTS playback quality over telephony codec
- [ ] VAD tuning for telephony silence patterns
- [ ] DTMF detection during calls
- [ ] Call transfer with context preservation

### 10.3 Compliance Tests
- [ ] Consent recording and verification
- [ ] DND list checking before outbound
- [ ] Call recording consent announcements
- [ ] Data retention/deletion policies
- [ ] Audit trail for every call

---

## 11. Rollback & Recovery

### 11.1 Voice Engine Rollback
- Models are immutable (verified by checksum)
- Config via `VoiceConfig` — env vars for instant rollback
- Circuit breakers auto-recover (30s timeout)
- No database migrations for voice components

### 11.2 Failure Modes
| Failure | Detection | Recovery |
|---------|-----------|----------|
| STT model load fail | Circuit breaker open | Fallback to base model, alert |
| TTS model load fail | Circuit breaker open | Return silence + error, alert |
| OOM on transcription | Memory monitor | Reject call, scale down concurrency |
| License violation | Config check at startup | Refuse to start, log violation |

---

## 12. Monitoring & Observability

### 12.1 Key Metrics to Export
```prometheus
# Latency
voice_stt_latency_ms{p50,p95,p99}
voice_tts_latency_ms{p50,p95,p99}
voice_e2e_latency_ms{p50,p95,p99}

# Quality
voice_intent_accuracy{language}
voice_number_accuracy{language}
voice_currency_accuracy{language}
voice_wer{language}

# Reliability
voice_circuit_breaker_state{stt|tts}
voice_memory_usage_mb
voice_error_rate{type}

# Commercial
voice_guardrail_triggered{refusal|escalation|discount|quotes}
```

### 12.2 Alerts
- STT p95 > 5s for 5min
- Circuit breaker open > 1min
- Memory growth > 100MB
- Guardrail triggers > 10/min
- License check failure

---

## 13. Contacts & Escalation

| Role | Contact | Responsibility |
|------|---------|----------------|
| Voice Engineering Lead | [Week 5 Lead] | Architecture, STT/TTS, Kilo improvements |
| Multilingual NLP | [Week 5 NLP] | Intent, numbers, currency, linguistic fixes |
| DevOps/Infra | [Platform] | Model staging, GPU, monitoring, CI/CD |
| Compliance/Legal | [Legal] | TTS licensing, telecom compliance, consent |
| Week 6 Lead | [Week 6 Lead] | Telephony integration, SIP, call flows |

---

## 14. Appendix: Key File References

### 14.1 Implementation Files
```
backend/app/services/voice/engine.py          # VoiceEngineManager
backend/app/services/voice/multilingual.py    # Intent, numbers, currency, normalization
backend/app/services/voice/kilo_improvements.py  # 7 Kilo improvements
backend/app/api/v1/voice.py                   # REST endpoints
```

### 14.2 Test & Benchmark Files
```
backend/tests/test_final_evaluation.py        # Frozen audio benchmark
backend/tests/run_independent_exam.py         # Independent text exam
backend/tests/test_voice_engine_acceptance.py # Acceptance gates
backend/tests/test_performance_reliability.py # Performance measurements
backend/tests/test_kilo_verification.py       # Kilo 7 verification
```

### 14.3 Data Files
```
voice_engine/eval_audio/*.wav                 # 60 frozen audio samples
backend/tests/final_evaluation_results.json   # Frozen benchmark results
backend/tests/independent_evaluation_results.json  # Independent exam results
backend/tests/performance_reliability_results.json # Perf benchmarks
backend/tests/kilo_verification_results.json  # Kilo verification results
```

### 14.4 Documentation
```
documentation/MASTER_ROADMAP.md               # Updated with 020-R8/R9 status
FINAL_HANDOVER_REPORT.md                      # Comprehensive handover
FINAL_CHECKPOINT_REPORT.md                    # Executive summary
WEEK6_TECHNICAL_HANDOFF.md                    # This file
```

---

## 15. Sign-Off

**Week 5 Voice Engineering Team:**

| Name | Role | Signature | Date |
|------|------|-----------|------|
| [Lead] | Voice Engineering Lead | ✅ Accepted | 2026-11-28 |
| [NLP] | Multilingual NLP | ✅ Accepted | 2026-11-28 |
| [DevOps] | Infrastructure | ✅ Accepted | 2026-11-28 |

**Week 6 Team Acknowledgment:**

| Name | Role | Signature | Date |
|------|------|-----------|------|
| [Lead] | Week 6 Lead | ⬜ Pending | — |
| [Telephony] | SIP/WebRTC Engineer | ⬜ Pending | — |
| [Compliance] | Telecom Compliance | ⬜ Pending | — |

---

**Document Version:** 1.0  
**Last Updated:** 2026-11-28  
**Next Review:** Upon Week 6 authorization

---

*End of Week 6 Technical Handoff Documentation*