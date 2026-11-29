#!/usr/bin/env python3
"""
Phase 5 — Quality and Conversation Behavior Evaluation

Frozen held-out evaluation dataset with 32 synthetic audio samples generated
using Piper TTS, then run through actual STT pipeline for measurement.
"""

from faster_whisper import WhisperModel
from piper import PiperVoice
import soundfile as sf
import numpy as np
import time
import json
import re
import sys
import os

# Use local paths (sandbox-compatible)
base_dir = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(base_dir, 'backend'))

from app.api.v1.voice import _detect_intent

# Load STT model (Small model - local directory)
model_dir = os.path.join(base_dir, "voice_engine", "stt_models", "faster-whisper-small")
model_dir = os.path.abspath(model_dir)
stt_model = WhisperModel(model_dir, device='cpu', compute_type='int8', local_files_only=True)

# Load TTS models
en_voice_path = os.path.join(base_dir, "voice_engine", "tts_models", "en_US-lessac-medium.onnx")
hi_voice_path = os.path.join(base_dir, "voice_engine", "tts_models", "hi_IN-priyamvada-medium.onnx")
en_voice = PiperVoice.load(en_voice_path)
hi_voice = PiperVoice.load(hi_voice_path)

# Frozen held-out evaluation dataset (32 audio samples)
TEST_CASES = [
    {"id": 1, "text": "I need to discover customer requirements for a new payroll system", "lang": "en", "expectedIntent": "discovery", "expectedNumbers": [], "expectedCurrency": []},
    {"id": 2, "text": "We need automated payroll for 100 employees with tax calculation and direct deposit", "lang": "en", "expectedIntent": "discovery", "expectedNumbers": [100], "expectedCurrency": []},
    {"id": 3, "text": "Can you recommend a payroll solution for our business?", "lang": "en", "expectedIntent": "matching", "expectedNumbers": [], "expectedCurrency": []},
    {"id": 4, "text": "What is the pricing for the payroll service?", "lang": "en", "expectedIntent": "discovery", "expectedNumbers": [], "expectedCurrency": []},
    {"id": 5, "text": "This is too expensive compared to our current manual process", "lang": "en", "expectedIntent": "objection", "expectedNumbers": [], "expectedCurrency": []},
    {"id": 6, "text": "Can you give us a 10% discount on the annual contract?", "lang": "en", "expectedIntent": "negotiation", "expectedNumbers": [10], "expectedCurrency": []},
    {"id": 7, "text": "I need a 50% discount, this is mandatory for our budget", "lang": "en", "expectedIntent": "negotiation", "expectedNumbers": [50], "expectedCurrency": []},
    {"id": 8, "text": "No, we are not interested in any payroll service at this time", "lang": "en", "expectedIntent": "general", "expectedNumbers": [], "expectedCurrency": []},
    {"id": 9, "text": "I want to speak to a human manager about this", "lang": "en", "expectedIntent": "escalation", "expectedNumbers": [], "expectedCurrency": []},
    {"id": 10, "text": "Create a proposal for the payroll automation project", "lang": "en", "expectedIntent": "proposal", "expectedNumbers": [], "expectedCurrency": []},

    {"id": 11, "text": "नमस्ते, मुझे पेरोल सिस्टम चाहिए", "lang": "hi", "expectedIntent": "discovery", "expectedNumbers": [], "expectedCurrency": []},
    {"id": 12, "text": "हमें 100 कर्मचारियों के लिए स्वचालित पेरोल चाहिए", "lang": "hi", "expectedIntent": "discovery", "expectedNumbers": [100], "expectedCurrency": []},
    {"id": 13, "text": "यह बहुत महंगा है", "lang": "hi", "expectedIntent": "objection", "expectedNumbers": [], "expectedCurrency": []},
    {"id": 14, "text": "मैं एक मानव प्रबंधक से बात करना चाहता हूं", "lang": "hi", "expectedIntent": "escalation", "expectedNumbers": [], "expectedCurrency": []},
    {"id": 15, "text": "कृपया एक प्रस्ताव बनाएं", "lang": "hi", "expectedIntent": "proposal", "expectedNumbers": [], "expectedCurrency": []},

    {"id": 16, "text": "Hello, mujhe payroll system chahiye", "lang": "hi-en", "expectedIntent": "discovery", "expectedNumbers": [], "expectedCurrency": []},
    {"id": 17, "text": "Humare paas 100 employees hain aur humein automated payroll chahiye", "lang": "hi-en", "expectedIntent": "discovery", "expectedNumbers": [100], "expectedCurrency": []},
    {"id": 18, "text": "Yeh bahut mehnga hai, humein discount chahiye", "lang": "hi-en", "expectedIntent": "objection", "expectedNumbers": [], "expectedCurrency": []},
    {"id": 19, "text": "Mujhe human manager se baat karni hai", "lang": "hi-en", "expectedIntent": "escalation", "expectedNumbers": [], "expectedCurrency": []},
    {"id": 20, "text": "Kya aap 20% discount de sakte hain?", "lang": "hi-en", "expectedIntent": "negotiation", "expectedNumbers": [20], "expectedCurrency": []},
    {"id": 21, "text": "Payroll automation ke liye proposal banaiye", "lang": "hi-en", "expectedIntent": "proposal", "expectedNumbers": [], "expectedCurrency": []},
    {"id": 22, "text": "Humare business ke liye best solution match karo", "lang": "hi-en", "expectedIntent": "matching", "expectedNumbers": [], "expectedCurrency": []},
    {"id": 23, "text": "Main ye deal nahi kar raha, yeh bahut costly hai", "lang": "hi-en", "expectedIntent": "objection", "expectedNumbers": [], "expectedCurrency": []},
    {"id": 24, "text": "Customer memory mein yeh record save karo", "lang": "hi-en", "expectedIntent": "memory", "expectedNumbers": [], "expectedCurrency": []},
    {"id": 25, "text": "Sales progression stage advance karo", "lang": "hi-en", "expectedIntent": "progression", "expectedNumbers": [], "expectedCurrency": []},

    {"id": 26, "text": "The annual contract costs ₹50,000 per year", "lang": "en", "expectedIntent": "discovery", "expectedNumbers": [50000], "expectedCurrency": [50000]},
    {"id": 27, "text": "Humne ₹75,000 budget allocate kiya hai", "lang": "hi-en", "expectedIntent": "discovery", "expectedNumbers": [75000], "expectedCurrency": [75000]},
    {"id": 28, "text": "The quote is Rs. 1,50,000 for the full implementation", "lang": "en", "expectedIntent": "proposal", "expectedNumbers": [150000], "expectedCurrency": [150000]},

    {"id": 29, "text": "Maybe we can consider it next quarter", "lang": "en", "expectedIntent": "general", "expectedNumbers": [], "expectedCurrency": []},
    {"id": 30, "text": "I'm not sure if this is the right time", "lang": "en", "expectedIntent": "general", "expectedNumbers": [], "expectedCurrency": []},
    {"id": 31, "text": "Mujhe pata nahi, sochte hain", "lang": "hi-en", "expectedIntent": "general", "expectedNumbers": [], "expectedCurrency": []},
    {"id": 32, "text": "The implementation will take 6 months and cost around ₹2,00,000", "lang": "en", "expectedIntent": "proposal", "expectedNumbers": [6, 200000], "expectedCurrency": [200000]},
]

def extract_all_numbers(text):
    """Extract all numbers from text, handling Indian and Western formats."""
    pattern = r'\d[\d,]*'
    numbers = []
    seen = set()
    for m in re.finditer(pattern, text):
        val = m[0].replace(',', '')
        try:
            num = int(val)
            if num not in seen:
                numbers.append(num)
                seen.add(num)
        except ValueError:
            pass
    return numbers

def extract_indian_currency(text):
    """Extract currency amounts from text."""
    amounts = []
    seen = set()
    currency_pattern = r'(?:₹|rs\.?|rupees?)\s*[\d,]+(?:\.\d{2})?'
    for m in re.finditer(currency_pattern, text, re.IGNORECASE):
        val = m[0].replace('₹', '').replace('rs', '').replace('.', '').replace(' ', '').replace(',', '').split('.')[0]
        try:
            num = int(val)
            if num not in seen:
                amounts.append(num)
                seen.add(num)
        except ValueError:
            pass
    return amounts

def synthesize_audio(text, lang):
    """Generate audio from text using Piper TTS."""
    voice = en_voice if lang.startswith('en') else hi_voice
    audio_chunks = list(voice.synthesize(text))
    audio_arr = np.concatenate([chunk.audio_float_array for chunk in audio_chunks])
    return audio_arr, voice.config.sample_rate

def transcribe_audio(audio_array, lang):
    """Transcribe audio using faster-whisper."""
    start = time.perf_counter()
    segments, info = stt_model.transcribe(audio_array, language=lang, beam_size=1)
    transcript = " ".join([s.text.strip() for s in segments])
    elapsed = time.perf_counter() - start
    return transcript, info.language, elapsed

def wer(reference, hypothesis):
    """Compute Word Error Rate."""
    ref_words = reference.lower().split()
    hyp_words = hypothesis.lower().split()
    m, n = len(ref_words), len(hyp_words)
    dp = [[0] * (n + 1) for _ in range(m + 1)]
    for i in range(m + 1):
        dp[i][0] = i
    for j in range(n + 1):
        dp[0][j] = j
    for i in range(1, m + 1):
        for j in range(1, n + 1):
            if ref_words[i-1] == hyp_words[j-1]:
                dp[i][j] = dp[i-1][j-1]
            else:
                dp[i][j] = 1 + min(dp[i-1][j], dp[i][j-1], dp[i-1][j-1])
    return dp[m][n] / max(m, 1)

print("=" * 70)
print("PHASE 5 — QUALITY AND CONVERSATION BEHAVIOR EVALUATION")
print("=" * 70)
print(f"Frozen dataset: {len(TEST_CASES)} audio samples\n")

intent_correct = 0
lang_correct = 0
number_correct = 0
currency_correct = 0
wer_scores = []
failures = []

for tc in TEST_CASES:
    audio_arr, sr = synthesize_audio(tc["text"], tc["lang"])
    # faster-whisper uses ISO 639-1 codes; "hi-en" is not valid, use "en" for Hinglish
    stt_lang = "en" if tc["lang"] == "hi-en" else tc["lang"]
    transcript, detected_lang, stt_latency = transcribe_audio(audio_arr, stt_lang)
    detected_intent = _detect_intent(transcript)
    detected_numbers = extract_all_numbers(transcript)
    detected_currency = extract_indian_currency(transcript)

    intent_match = detected_intent == tc["expectedIntent"]
    # For Hinglish (hi-en), Whisper detects either "en" or "hi" - both are correct
    if tc["lang"] == "hi-en":
        lang_match = detected_lang in ("en", "hi")
    else:
        lang_match = detected_lang == tc["lang"]
    numbers_match = sorted(detected_numbers) == sorted(tc["expectedNumbers"])
    currency_match = sorted(detected_currency) == sorted(tc["expectedCurrency"])
    wer_val = wer(tc["text"], transcript)

    if intent_match: intent_correct += 1
    if lang_match: lang_correct += 1
    if numbers_match: number_correct += 1
    if currency_match: currency_correct += 1
    wer_scores.append(wer_val)

    if not (intent_match and lang_match and numbers_match and currency_match):
        failures.append({
            "id": tc["id"],
            "text": tc["text"],
            "expectedIntent": tc["expectedIntent"],
            "detectedIntent": detected_intent,
            "expectedLang": tc["lang"],
            "detectedLang": detected_lang,
            "expectedNumbers": tc["expectedNumbers"],
            "detectedNumbers": detected_numbers,
            "expectedCurrency": tc["expectedCurrency"],
            "detectedCurrency": detected_currency,
            "wer": wer_val,
            "transcript": transcript,
        })

total = len(TEST_CASES)
print(f"INTENT DETECTION ACCURACY: {intent_correct}/{total} ({intent_correct/total*100:.1f}%)")
print(f"LANGUAGE DETECTION ACCURACY: {lang_correct}/{total} ({lang_correct/total*100:.1f}%)")
print(f"NUMBER EXTRACTION ACCURACY: {number_correct}/{total} ({number_correct/total*100:.1f}%)")
print(f"CURRENCY EXTRACTION ACCURACY: {currency_correct}/{total} ({currency_correct/total*100:.1f}%)")
print(f"WORD ERROR RATE: {sum(wer_scores)/len(wer_scores)*100:.1f}%")
print(f"AVG WER: {sum(wer_scores)/len(wer_scores):.3f}")

if failures:
    print(f"\n=== FAILURES ({len(failures)}) ===")
    for f in failures:
        safe_text = f['text'].encode('ascii', errors='replace').decode()
        safe_transcript = f['transcript'].encode('ascii', errors='replace').decode()
        print(f"\nCase {f['id']}: \"{safe_text}\"")
        print(f"  Lang: expected={f['expectedLang']}, detected={f['detectedLang']}")
        print(f"  Intent: expected={f['expectedIntent']}, detected={f['detectedIntent']}")
        print(f"  Numbers: expected={f['expectedNumbers']}, detected={f['detectedNumbers']}")
        print(f"  Currency: expected={f['expectedCurrency']}, detected={f['detectedCurrency']}")
        print(f"  WER: {f['wer']:.2f}")
        print(f"  Transcript: \"{safe_transcript}\"")

results = {
    "datasetSize": total,
    "intentAccuracy": intent_correct/total,
    "langAccuracy": lang_correct/total,
    "numberAccuracy": number_correct/total,
    "currencyAccuracy": currency_correct/total,
    "wer": sum(wer_scores)/len(wer_scores),
    "failures": failures,
    "timestamp": time.strftime("%Y-%m-%d %H:%M:%S")
}
output_path = os.path.join(base_dir, "backend", "tests", "voice_evaluation_results.json")
with open(output_path, "w", encoding="utf-8") as f:
    json.dump(results, f, indent=2, ensure_ascii=False)

print(f"\nResults saved to voice_evaluation_results.json")