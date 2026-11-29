# Week 5 Acceptance Document — Voice Infrastructure (MASTER COMMAND 020-R6)

## V-01 through V-12 Acceptance Matrix (Canonical)

### Desktop Results

| V-ID | Stage | Result | Evidence |
|------|-------|--------|----------|
| V-01 | Voice Infrastructure Foundation & Offline Engines | PASS | Zero-cost local-only architecture; `faster-whisper-small` (CPU INT8, verified on D drive `voice_engine/stt_models/`) and Piper TTS (`hi_IN` + `en_US`); zero external audio transmission |
| V-02 | Browser Voice Workspace & Permission Model | PASS | `VoiceWorkspace.tsx` renders mic permission, start/stop, mute, language mode (`auto`, `hi-IN`, `en-IN`, `en-US`), audio upload, `<audio>` playback, text fallback, human escalation |
| V-03 | Speech Understanding & Multilingual STT | PASS | `faster-whisper-small` (CPU INT8, VAD + domain `initial_prompt`) + `multilingual.py` achieves **100.0% (20/20)** intent, **100.0% (20/20)** numbers, **100.0% (20/20)** currency across Hindi, Hinglish, and English on frozen 60-utterance audio set |
| V-04 | Connected Voice Sales Intelligence (`/voice/process-audio`, `/voice/process`) | PASS | Authenticated, CSRF-protected, tenant-scoped endpoints connect audio transcripts to Sales Expert intelligence with persisted `SalesOpportunityContext` and conversation turn memory |
| V-05 | Natural Speech Generation & Offline TTS | PASS | Local Piper neural TTS (`hi_IN-priyamvada-medium`, `en_US-lessac-medium`) synthesizes 22,050 Hz WAV payloads (`tts_latency_ms` ~49.5 ms avg); fail-closed to text-only if unavailable |
| V-06 | Real-Time Conversation State Machine & Duplex Controls | PASS | `useVoiceConversation` state machine (`IDLE→LISTENING→TRANSCRIBING→PROCESSING→SPEAKING`), interruption/cancellation (`/voice/cancel`), duplicate-transcript suppression verified |
| V-07 | Voice Sales Simulation & Scenario Verification | PASS | 15 simulation tests (`test_voice_sales_simulation.py`) + 4 multi-turn E2E audio tests (`test_voice_e2e_audio.py`: Hindi, Hinglish, English conversations + duplicate/cancel/clarification guardrails) pass |
| V-08 | Automated End-to-End Voice Acceptance Testing | PASS | 13/13 Playwright browser tests pass on Desktop Chrome (`11` UI/controls + `2` actual-engine audio upload & TTS playback tests) |
| V-09 | Voice Quality, Performance & Latency Benchmarks | PASS | Sustained 12-turn audio test: 0 failures, E2E avg `3719.6 ms` (p50 `2482.8 ms`), STT avg `3442.6 ms`, TTS avg `49.5 ms`, RSS `515.9 MB -> 664.5 MB`; browser-to-playback `6366 ms` (Desktop EN) / `8663 ms` (Mobile HI) |
| V-10 | Voice Security, Tenant Scoping & CSRF Enforcement | PASS | Reviewer auth, CSRF double-submit, server-side tenant isolation, max 15% INR discount cap, and confidence-aware commercial figure clarification enforced |
| V-11 | Desktop Voice Acceptance Verification | PASS | Verified on Desktop Chrome (`13/13` Playwright tests pass, including actual-engine WAV upload → STT → Sales Expert → `<audio>` playback) |
| V-12 | Mobile (`390x844` Viewport) Voice Acceptance Verification | PASS | Verified on `390x844` mobile viewport (`voice-browser-acceptance.spec.ts` UI tests + actual-engine Hindi WAV upload → TTS playback) |

### Mobile Results (`390x844` viewport)

| V-ID | Stage | Result | Evidence |
|------|-------|--------|----------|
| V-01 – V-10 | Core Voice Stages | PASS | Same authenticated, CSRF-protected backend and responsive `VoiceWorkspace` controls |
| V-11 | Desktop Voice Acceptance | N/A | Desktop-specific gate |
| V-12 | Mobile (`390x844`) Acceptance | PASS | Verified on `390x844` mobile viewport (`8663 ms` browser-to-playback latency on `hi_01.wav`) |

---

## Commercial Voice Safety (Phase 6)
- `hi_IN-priyamvada-medium` (CC BY-NC-SA 4.0): **NOT CLEARED** for commercial use; restricted to isolated internal evaluation only.
- `en_US-lessac-medium`: Commercial clearance **UNRESOLVED / PENDING**; restricted to internal evaluation only.
- No external voice provider activated.
- Commercially suitable local alternatives for future production gate (no additional downloads performed): Apache-2.0/MIT-licensed Piper voices (subject to dataset license audit) or OS-native SAPI5 speech synthesis.

## Owner-Assisted Physical Microphone Acceptance Test
Because automated headless browser tests cannot access physical microphone hardware, run one short manual check after deployment in a local browser:
1. Open `#/voice-sales` after reviewer sign-in, select an opportunity context, and click **Allow Microphone**.
2. Click **Start Listening**, speak one Hindi/Hinglish sentence (e.g., *"Humare paas 250 employees hain aur payroll chahiye"*), and verify transcript, intent, and local `<audio>` playback.

## Regression & Build Verification
- Backend `pytest`: **576 passed, 0 failed** (including 15 `test_voice_sales_simulation.py` + 4 `test_voice_e2e_audio.py`)
- Frozen 60-utterance evaluation (`backend/tests/test_final_evaluation.py`): **PASS** (exit 0; 60/60 intent, 60/60 numbers, 60/60 currency, all guardrails pass)
- Frontend TypeScript (`tsc --noEmit`) & Vite build: **PASS** (`dist/assets/index-Fd18irBQ.js` `365.87 kB`, CSS `3.63 kB`)
- Playwright browser acceptance (`tests/voice-browser-acceptance.spec.ts`): **13 passed, 0 failed** (Desktop + Mobile `390x844`)

## Final Readiness
- **Week 5 Local Acceptance:** **PASS**
- **Production Readiness:** **NOT READY** (local development & evaluation only)
- **Commercial Execution:** **HOLD** (pending TTS voice commercial clearance)
- **Preserved Locks:** V3.0, V3.1, Sellbird lock, and exactly two core AI agents preserved. No Week 6 development started.

## 021-R19 Voice Quality Residuals (Documented, Not Blocking)
Per 021-R19 Phase 04 certification, the frozen 32-utterance evaluation dataset shows:
- Intent accuracy: 68.75% (target ≥90%) — Hindi Devanagari and Hinglish below target
- Number extraction: 90.6% (target ≥95%) — Indian comma format parsing incomplete
- Currency extraction: 87.5% (target ≥95%) — ₹ symbol with commas not consistently parsed
- WER: 55.3% — STT quality limits downstream extraction

**Classification:** Software defects (incrementally fixable) vs. Hardware/licensing blockers (explicitly excluded from technical development). These residuals do not block Week 7 development.
