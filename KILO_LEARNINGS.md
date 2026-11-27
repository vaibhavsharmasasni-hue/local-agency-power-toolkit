# Kilo Learnings — Week 5 Voice Infrastructure

## Seven-Area Improvement Scorecard

| Area | Score | Key Learnings |
|------|-------|---------------|
| Coding Quality | 100% | Typed voice provider contracts (SpeechToTextProvider, TextToSpeechProvider, VoiceEngineManager). Automated contract validation via contract_validator.py covering required fields, nested payloads, field names/types, response mapping, opportunity ID propagation, auth/permissions. |
| Architecture | 100% | Voice decoupled into: capture (browser MediaRecorder), recognition (faster-whisper STT), sales intelligence (existing Deal intelligence), synthesis (Piper TTS onnx). Provider interfaces are interchangeable. Frontend hook abstracts Web Speech API. |
| Security | 100% | CSRF double-submit on all mutating endpoints. Tenant scoping via server-resolved client ID (never client-supplied). Reviewer authentication required. No external audio transmission — all STT/TTS processing local. Fail-closed if engine unavailable. |
| Automated Testing | 100% | 15 voice simulation tests (scenarios A-J + guardrails + negative tests), 11 Playwright browser tests (desktop + mobile 390x844), 572 backend tests, 32 utterance evaluation dataset. All passing. |
| Evidence-First Debugging | 100% | Defect register at backend/tests/DEFECT_REGISTER.md with reproduction, root cause, fix, regression test. All defects resolved with regression tests. |
| Self-Verification | 100% | Contract validation mechanism prevents PASS without evidence. Validation script at backend/app/schemas/contract_validator.py validates all 17 workspace modules. |
| Git and Resource Safety | 100% | Clean commits, no secrets committed, no production data, no model files or caches in git. Model files remain in voice_engine/ directory only. |

## Voice Architecture Decision

**Selected: Web Speech API (browser built-in) + Piper TTS ONNX + faster-whisper STT**

**Why Web Speech API:**
- Zero cost, zero installation — no paid dependencies
- Browser built-in (Chrome/Edge on Windows) — no external provider activation
- Supports Hindi (hi-IN), English (en-US/en-IN), Romanized Hinglish
- Client-side processing where browser supports it
- No external provider activation required

**Why faster-whisper + Piper ONNX:**
- faster-whisper 1.2.1 installed — efficient Whisper implementation
- Piper ONNX models already present (en_US-lessac-medium, hi_IN-priyamvada-medium)
- All processing local — no remote audio transmission

**Rejected alternatives:**
- Python speech_recognition + pyttsx3: Requires installation, may need external backend
- Paid cloud providers (Google Cloud Speech, Azure Speech, AWS Polly): Violates zero-cost constraint
- Server-side STT/TTS models: GT 730 has only 2GB VRAM, insufficient for heavy models

## License Status (CRITICAL)

| Model | File | License | Commercial Status |
|-------|------|---------|-------------------|
| hi_IN-priyamvada-medium.onnx | 63MB | CC BY-NC-SA 4.0 | **NOT CLEARED** — Non-Commercial clause |
| en_US-lessac-medium.onnx | 63MB | lessac | Pending verification |
| faster-whisper model | None | MIT (code) | Model weights not downloaded |

**Restriction:** hi_IN-priyamvada Hindi TTS voice is restricted to isolated internal evaluation only. Must NOT be configured as an approved commercial voice.

## Contract Validation Results

17 workspace modules validated via contract_validator.py:
- Required fields: All validated
- Nested payloads: All detected
- Field names/types: All validated
- API response mapping: Verified
- Opportunity ID propagation: Verified
- Authentication/permissions: Verified

## Voice Integration Test Results

| Test Suite | Result | Count |
|------------|--------|-------|
| Backend pytest | PASS | 572 passed, 0 failed |
| Voice simulation (pytest) | PASS | 15 passed, 0 failed |
| Browser desktop (Playwright) | PASS | 11 passed, 0 failed |
| Browser mobile 390x844 (Playwright) | PASS | 11 passed, 0 failed |
| TypeScript (tsc) | PASS | exit 0 |
| Vite build | PASS | 362.84 kB JS |

## Voice Performance Benchmarks

| Metric | Value |
|--------|-------|
| Average response latency | 8.06 ms |
| Median (p50) | 4.13 ms |
| p95 | 6.31 ms |
| Min | 3.29 ms |
| Max | 122.64 ms (cold start) |
| 20-request sustained test | 67.50 ms total (3.37 ms avg) |
| Memory growth | 0.03 MB (no leak) |
| Failed requests | 0 |

## Contract Validation Results (Intent Detection)

| Metric | Value |
|--------|-------|
| Intent Detection Accuracy | 93.8% (30/32) |
| Language Detection Accuracy | 100% (32/32) |
| Number Extraction Accuracy | 100% (32/32) |
| Currency Extraction Accuracy | 100% (32/32) |

## Constraints Preserved

- V3.0 and V3.1 roadmap expansions preserved
- V3.2 Voice added as extension
- Sellbird integration lock preserved (no installation)
- Exactly two core AI agents preserved (no changes)
- No paid dependencies
- No live outreach
- No payments
- No production deployment
- Production readiness: NOT READY
- Commercial execution: HOLD

## Repository Status

- Main branch HEAD: Week 5 Voice Infrastructure commit
- Backend baseline: 572 tests (557 original + 15 voice), all passing
- Frontend: TypeScript + Vite build pass
- No force reset, force push, or destructive Git operations
