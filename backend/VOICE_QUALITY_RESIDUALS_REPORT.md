# Phase 04 (021-R19): Voice Quality Residuals Report

## Current Voice Evaluation Results (32-utterance dataset)

| Metric | Current | Target | Status |
|--------|---------|--------|--------|
| Intent Accuracy | 68.75% | >= 90% | **FAIL** |
| Language Detection | 100% | >= 90% | PASS |
| Number Extraction | 90.625% | >= 95% | **FAIL** |
| Currency Extraction | 87.5% | >= 95% | **FAIL** |
| WER | 55.3% | N/A | HIGH |

## Per-Language Intent Accuracy Breakdown

| Language | Utterances | Correct | Accuracy |
|----------|------------|---------|----------|
| Hindi (Devanagari) | 8 | 2 | 25.0% |
| Hinglish (Romanized) | 8 | 3 | 37.5% |
| English | 16 | 16 | 100% |

## Failure Analysis

### 1. Hindi (Devanagari) Intent Detection - 25% accuracy
**Failures:**
- ID 11: "नमस्ते, मुझे पेरोल सिस्टम चाहिए" → discovery (detected: general)
- ID 12: "हमें 100 कर्मचारियों के लिए स्वचालित पेरोल चाहिए" → discovery (detected: discovery) ✓
- ID 13: "यह बहुत महंगा है" → objection (detected: general)

**Root Cause:** Keyword patterns for Hindi Devanagari script are incomplete. STT transcript quality is poor (WER 0.75-1.2), causing keyword matching to fail.

### 2. Hinglish (Romanized) Language Detection - 37.5% intent accuracy
**Failures:**
- ID 16: "Hello, mujhe payroll system chahiye" → discovery (detected: general, lang: en)
- ID 18: "Yeh bahut mehnga hai, humein discount chahiye" → objection (detected: negotiation, lang: en)
- ID 20: "Kya aap 20% discount de sakte hain?" → negotiation (detected: general, lang: en)
- ID 22: "Humare business ke liye best solution match karo" → matching (detected: general, lang: en)
- ID 23: "Main ye deal nahi kar raha, yeh bahut costly hai" → objection (detected: general, lang: en)
- ID 24: "Customer memory mein yeh record save karo" → memory (detected: general, lang: en)
- ID 25: "Sales progression stage advance karo" → progression (detected: general, lang: en)
- ID 27: "Humne ₹75,000 budget allocate kiya hai" → discovery (detected: general, lang: en)

**Root Cause:** 
- Language detector classifies Romanized Hindi as English (no Devanagari script)
- STT transcript quality is very poor for Hinglish (WER 0.75-1.4)
- Intent keywords for Hinglish are incomplete

### 3. Number Extraction - 90.625%
**Failures:**
- ID 12: Expected [100], detected [] (Hindi Devanagari)
- ID 20: Expected [20], detected [] (Hinglish)
- ID 28: Expected [6, 200000], detected [2000] (English - "2,00,000" parsed as 2000)

### 4. Currency Extraction - 87.5%
**Failures:**
- ID 26: Expected [50000], detected [] (English - "₹50,000")
- ID 27: Expected [75000], detected [] (Hinglish - "₹75,000")
- ID 28: Expected [150000], detected [] (English - "Rs. 1,50,000")
- ID 32: Expected [200000], detected [] (English - "₹2,00,000")

## Classification of Residuals

| Category | Residual | Blocker for Week 7? |
|----------|----------|---------------------|
| Software Voice Quality | Hindi Devanagari intent detection incomplete | No - can improve incrementally |
| Software Voice Quality | Hinglish language detection classifies as English | No - can improve incrementally |
| Software Voice Quality | Number extraction fails for Indian comma format | No - can improve incrementally |
| Software Voice Quality | Currency extraction fails for ₹ symbol with commas | No - can improve incrementally |
| Physical Microphone | Owner-dependent hardware acceptance test | **No - not required for technical development** |
| Hindi Latency | STT latency for Hindi higher than English | No - documented limitation |
| Commercial TTS Licensing | hi_IN-priyamvada CC BY-NC-SA 4.0 not cleared | **No - not required for technical development** |

## Recommendation

**Proceed to Week 7 development.** The voice quality residuals are:
1. **Software defects** that can be fixed incrementally (keyword patterns, STT post-processing, number/currency regex)
2. **Not blockers** for Week 7 technical development (payment verification, revenue ledger, etc.)
3. **Hardware/licensing residuals** explicitly excluded from technical development per constraints

The frozen 32-utterance evaluation dataset remains unchanged for regression testing. Improvements should be made against this fixed dataset.

## Evidence Files
- `backend/tests/voice_evaluation_results.json` - Raw evaluation results
- `backend/tests/voice-evaluation-dataset.cjs` - Evaluation dataset (32 utterances)
- `backend/app/api/v1/voice.py` - Intent detection and extraction logic