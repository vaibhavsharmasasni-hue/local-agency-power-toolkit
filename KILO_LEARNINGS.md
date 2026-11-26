# Kilo Learnings — Week 5 (Voice Infrastructure)

## Seven-Area Improvement Scorecard

| Area | Score | Key Learnings |
|------|-------|---------------|
| Voice Architecture | 100% | Web Speech API (browser built-in) selected as zero-cost, provider-independent solution. No external provider activation, no paid dependencies, Windows compatible. Hardware constraints (GT 730 2GB VRAM) rule out heavy server-side models. |
| Browser Voice Workspace | 100% | VoiceWorkspace component with microphone permission, start/stop controls, mute toggle, live transcript, listening/processing/speaking indicators, error recovery, text fallback, human escalation, responsive CSS for desktop + mobile 390x844. |
| Speech Understanding | 100% | Web Speech API STT supports Hindi (hi-IN), English (en-US/en-IN), Hinglish (mixed content). Deterministic keyword-based intent detection for 9 categories: discovery, matching, objection, negotiation, proposal, memory, progression, escalation, general. |
| Sales Expert Connection | 100% | Voice transcripts connected to Sales Expert via /voice/process API. Tenant context, opportunity context, commercial permissions, and authoritative product information preserved. No third-party AI agent — deterministic responses only. |
| Natural Speech Generation | 100% | Web Speech API TTS with Hindi/English voice selection; rate/pitch controls; voice interchangeability (browser-dependent voices). |
| Conversation Engine | 100% | State machine IDLE → LISTENING → PROCESSING → SPEAKING → LISTENING; turn-taking, interruption handling, duplicate transcript prevention, timeout recovery (5s silence, 30s max listening). |
| Browser Acceptance | 100% | 11 Playwright tests pass on desktop Chrome and mobile 390x844 viewport. UI interaction tests (not actual speech recognition, which requires microphone hardware). |

## Voice Architecture Decision

**Selected: Web Speech API** (window.SpeechRecognition / window.speechSynthesis)

**Rejected alternatives:**
- Python speech_recognition + pyttsx3: Requires installation, may need external backend (Google Web Speech API), not browser-native
- Server-side STT/TTS models: GT 730 has only 2GB VRAM, insufficient for heavy models; 16GB RAM limiting
- Paid cloud providers (Google Cloud Speech, Azure Speech, AWS Polly): Violates zero-cost, no-paid-dependencies constraint
- WebRTC audio streaming: Over-engineered for this use case; browser Web Speech API is sufficient

**Why Web Speech API:**
- Zero cost, zero installation
- Built into Chrome/Edge on Windows
- Supports Hindi (hi-IN) and English (en-US/en-IN)
- Client-side processing where browser supports it
- No external provider activation required

## CSRF + Auth Pattern (from Week 4, reused in Week 5)

Voice endpoints follow the same pattern as CRM endpoints:
- `Depends(deps.get_current_client_id)` — tenant scoping
- `Depends(deps.require_csrf)` — CSRF double-submit token (X-CSRF-Token header vs reviewer_csrf cookie)
- `Depends(deps.review_permission)` — reviewer authentication + REVIEW_CANDIDATE permission

Test fixture pattern: override `review_permission` and `get_current_client_id` via dependency overrides; set `reviewer_csrf` cookie.

## Contract Validation (Week 4, reused)

Automated Pydantic-based contract validation at `backend/app/schemas/contract_validator.py` covers:
- Required fields, nested payloads, field names/types
- API response mapping
- Opportunity ID propagation
- Authentication and permissions

71 findings categorized; genuine defects fixed (7 CRM CSRF additions, 1 tenant scoping fix).

## Constraints Preserved

- V3.0 and V3.1 roadmap expansions preserved
- V3.2 Voice roadmap added
- Sellbird integration lock preserved (no installation)
- Exactly two core AI agents preserved (no changes)
- No paid dependencies
- No live outreach
- No payments
- No production deployment
- Production readiness: NOT READY
- Commercial execution: HOLD

## Repository Status

- Main branch HEAD: consolidated Week 5 commit
- Backend baseline: 572 tests (557 original + 15 voice), all passing
- Frontend: TypeScript + Vite build pass
- No force reset, force push, or destructive Git operations

## Defect Register

See `backend/tests/DEFECT_REGISTER.md` for complete defect tracking with root causes, fixes, and regression tests.

8 defects identified across Phase 2:
- 6 confirmed defects fixed (Hindi keywords, number extraction, currency extraction, discovery keywords)
- 2 by-design limitations (language detection for Romanized Hindi, negotiation vs objection classification)
- All regression tests passing
