# Phase 1 — Accurate Baseline Reconciliation Report

**Date:** 2026-11-27
**Project:** `D:\vam ai agency`
**Mission:** MASTER COMMAND 020-R6 — Multilingual Voice Quality Optimization

---

## 1. Correction of Previous Acceptance Report Claims

- **Arithmetic correction:** `30 / 32 = 93.75%` (not `59.4%`).
- **Transcript classification vs. actual speech recognition:** The previous `30/32` (`93.75%`) and `32/32` (`100%`) claims evaluated deterministic keyword/regex rules on **text transcripts**, not end-to-end **audio → STT → NLU** across `tiny`/`base`/`small` models.
- **Mixed-language (`hi-en`) identification:** Whisper models output ISO 639-1 language codes (`en` or `hi`) and do **not** emit a `hi-en` code. Therefore, claiming `100%` language identification at the STT level conflates script/dominant-language tagging with mixed-language identification. Mixed-language (`hi-en`) identification is handled post-STT via lexical analysis (`detect_spoken_language`).

---

## 2. Reconciled 32-Utterance Diagnostic Benchmark (CPU INT8, Single Model Loaded at a Time)

Measured on the preserved 32-utterance diagnostic set (`15 en`, `5 hi`, `12 hi-en`) using consistent Unicode NFC + punctuation-stripped WER normalization:

| Model | Load Time | Overall Intent | Overall Numbers | Overall Currency | Avg WER | Avg STT Latency | Avg RTF |
|-------|-----------|----------------|-----------------|------------------|---------|-----------------|---------|
| `faster-whisper-tiny` | 326.3 ms | 24/32 (75.00%) | 29/32 (90.62%) | 29/32 (90.62%) | 46.44% | 531.8 ms | 0.171 |
| `faster-whisper-base` | 430.3 ms | 24/32 (75.00%) | 31/32 (96.88%) | 30/32 (93.75%) | 43.06% | 852.6 ms | 0.275 |
| `faster-whisper-small` | 1288.3 ms | 26/32 (81.25%) | 29/32 (90.62%) | 30/32 (93.75%) | 30.41% | 1998.5 ms | 0.644 |

### Per-Language Breakdown (Baseline 32-Utterance Diagnostic)

| Model | English (`15`) Intent / WER | Hindi (`5`) Intent / WER | Hinglish (`12`) Intent / WER |
|-------|------------------------------|--------------------------|------------------------------|
| `tiny` | 13/15 (86.7%) / 5.01% | 1/5 (20.0%) / 119.44% | 10/12 (83.3%) / 67.82% |
| `base` | 13/15 (86.7%) / 4.27% | 1/5 (20.0%) / 107.22% | 10/12 (83.3%) / 64.81% |
| `small` | 13/15 (86.7%) / 4.27% | 5/5 (100.0%) / 44.94% | 8/12 (66.7%) / 57.02% |

**Model Selection:** `faster-whisper-small` (CPU INT8) is selected as the default multilingual model because `tiny` and `base` fail catastrophically on Hindi Devanagari (`>107%` WER, `20%` intent), whereas `small` reduces Hindi WER to `44.94%` at `0.644` RTF while fitting in a single-model memory footprint (`~664.5 MB` RSS with TTS).

---

## 3. Baseline Week 5 Status at Phase 1

- **Week 5 Status (at Phase 1):** **PARTIAL** — mandatory audio-level Hindi/Hinglish STT failures, PyAV file-decoding crash (`av.open(..., metadata_errors="ignore")`), and missing browser actual-audio E2E verification remained open prior to Phases 2–5 remediation.
