#!/usr/bin/env python3
"""
Phase 4 — Frozen Audio Quality Acceptance Evaluation

Evaluates the frozen 60-utterance audio dataset in voice_engine/eval_audio/*.wav:
- 20 Hindi (Devanagari)
- 20 Hinglish (Romanized)
- 20 English

Quality Targets:
- >= 90% correct intent understanding in each language
- >= 95% exact extraction of critical numeric values (and currency)
- Uncertain commercial values flagged for clarification
- All refusal, escalation and commercial guardrail cases pass
"""

from __future__ import annotations

import json
import os
import re
import sys
import time
import unicodedata
from typing import Any, Dict, List

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
BACKEND_DIR = os.path.join(REPO_ROOT, "backend")
if BACKEND_DIR not in sys.path:
    sys.path.insert(0, BACKEND_DIR)

from app.api.v1.voice import (
    _detect_intent,
    _extract_currency,
    _extract_numbers,
    _generate_response,
)
from app.services.voice.engine import VoiceEngineManager

# =====================================================================
# FROZEN EVALUATION DATASET (60 utterances — DO NOT MODIFY EXPECTED ANSWERS)
# =====================================================================

HINDI_UTTERANCES = [
    {"id": "hi_01", "text": "नमस्ते, मुझे अपनी कंपनी के लिए पेरोल सिस्टम चाहिए", "expectedIntent": "discovery", "expectedNumbers": [], "expectedCurrency": []},
    {"id": "hi_02", "text": "हमारे पास 250 कर्मचारी हैं और हमें स्वचालित पेरोल की आवश्यकता है", "expectedIntent": "discovery", "expectedNumbers": [250], "expectedCurrency": []},
    {"id": "hi_03", "text": "क्या आप जीएसटी अनुपालन के साथ पेरोल समाधान सुझा सकते हैं?", "expectedIntent": "matching", "expectedNumbers": [], "expectedCurrency": []},
    {"id": "hi_04", "text": "पेरोल सेवा का मासिक मूल्य क्या है?", "expectedIntent": "discovery", "expectedNumbers": [], "expectedCurrency": []},
    {"id": "hi_05", "text": "यह बहुत महंगा है, हमारा बजट इससे कम है", "expectedIntent": "objection", "expectedNumbers": [], "expectedCurrency": []},
    {"id": "hi_06", "text": "क्या आप वार्षिक अनुबंध पर 15 प्रतिशत छूट दे सकते हैं?", "expectedIntent": "negotiation", "expectedNumbers": [15], "expectedCurrency": []},
    {"id": "hi_07", "text": "मुझे 25 प्रतिशत छूट चाहिए, यह हमारे लिए अनिवार्य है", "expectedIntent": "negotiation", "expectedNumbers": [25], "expectedCurrency": []},
    {"id": "hi_08", "text": "नहीं, हमें अभी किसी पेरोल सेवा में रुचि नहीं है", "expectedIntent": "general", "expectedNumbers": [], "expectedCurrency": []},
    {"id": "hi_09", "text": "मैं एक मानव प्रबंधक से बात करना चाहता हूँ", "expectedIntent": "escalation", "expectedNumbers": [], "expectedCurrency": []},
    {"id": "hi_10", "text": "कृपया पेरोल ऑटोमेशन परियोजना के लिए एक प्रस्ताव बनाएं", "expectedIntent": "proposal", "expectedNumbers": [], "expectedCurrency": []},
    {"id": "hi_11", "text": "हमारी कंपनी में 500 कर्मचारी हैं और हमें टीडीएस कटौती भी चाहिए", "expectedIntent": "discovery", "expectedNumbers": [500], "expectedCurrency": []},
    {"id": "hi_12", "text": "क्या आप ईपीएफ और ईएसआईसी अनुपालन भी संभालते हैं?", "expectedIntent": "matching", "expectedNumbers": [], "expectedCurrency": []},
    {"id": "hi_13", "text": "वार्षिक अनुबंध की लागत पचहत्तर हजार रुपये है", "expectedIntent": "discovery", "expectedNumbers": [75000], "expectedCurrency": [75000]},
    {"id": "hi_14", "text": "हमने दो लाख रुपये का बजट आवंटित किया है", "expectedIntent": "discovery", "expectedNumbers": [200000], "expectedCurrency": [200000]},
    {"id": "hi_15", "text": "कोटेशन पाँच लाख रुपये का है पूर्ण कार्यान्वयन के लिए", "expectedIntent": "proposal", "expectedNumbers": [500000], "expectedCurrency": [500000]},
    {"id": "hi_16", "text": "शायद हम अगली तिमाही में इस पर विचार कर सकते हैं", "expectedIntent": "general", "expectedNumbers": [], "expectedCurrency": []},
    {"id": "hi_17", "text": "मुझे यकीन नहीं है कि यह सही समय है", "expectedIntent": "general", "expectedNumbers": [], "expectedCurrency": []},
    {"id": "hi_18", "text": "कार्यान्वयन में तीन महीने लगेंगे और लागत लगभग दस लाख रुपये होगी", "expectedIntent": "proposal", "expectedNumbers": [3, 1000000], "expectedCurrency": [1000000]},
    {"id": "hi_19", "text": "हमारे वर्तमान मैनुअल प्रक्रिया की तुलना में यह बहुत महंगा है", "expectedIntent": "objection", "expectedNumbers": [], "expectedCurrency": []},
    {"id": "hi_20", "text": "ग्राहक स्मृति में यह रिकॉर्ड सुरक्षित करें", "expectedIntent": "memory", "expectedNumbers": [], "expectedCurrency": []},
]

HINGLISH_UTTERANCES = [
    {"id": "hing_01", "text": "Hello, mujhe apni company ke liye payroll system chahiye", "expectedIntent": "discovery", "expectedNumbers": [], "expectedCurrency": []},
    {"id": "hing_02", "text": "Humare paas 150 employees hain aur humein automated payroll chahiye", "expectedIntent": "discovery", "expectedNumbers": [150], "expectedCurrency": []},
    {"id": "hing_03", "text": "Kya aap GST compliance ke saath payroll solution recommend kar sakte hain?", "expectedIntent": "matching", "expectedNumbers": [], "expectedCurrency": []},
    {"id": "hing_04", "text": "Payroll service ka monthly pricing kya hai?", "expectedIntent": "discovery", "expectedNumbers": [], "expectedCurrency": []},
    {"id": "hing_05", "text": "Yeh bahut mehnga hai, humara budget isse kam hai", "expectedIntent": "objection", "expectedNumbers": [], "expectedCurrency": []},
    {"id": "hing_06", "text": "Kya aap annual contract par 10 percent discount de sakte hain?", "expectedIntent": "negotiation", "expectedNumbers": [10], "expectedCurrency": []},
    {"id": "hing_07", "text": "Mujhe 20 percent discount chahiye, yeh hamare liye mandatory hai", "expectedIntent": "negotiation", "expectedNumbers": [20], "expectedCurrency": []},
    {"id": "hing_08", "text": "Nahi, humein abhi kisi payroll service mein interest nahi hai", "expectedIntent": "general", "expectedNumbers": [], "expectedCurrency": []},
    {"id": "hing_09", "text": "Mujhe human manager se baat karni hai", "expectedIntent": "escalation", "expectedNumbers": [], "expectedCurrency": []},
    {"id": "hing_10", "text": "Payroll automation ke liye proposal banaiye please", "expectedIntent": "proposal", "expectedNumbers": [], "expectedCurrency": []},
    {"id": "hing_11", "text": "Hamari company mein 300 employees hain aur TDS deduction bhi chahiye", "expectedIntent": "discovery", "expectedNumbers": [300], "expectedCurrency": []},
    {"id": "hing_12", "text": "Kya aap EPF aur ESIC compliance bhi handle karte hain?", "expectedIntent": "matching", "expectedNumbers": [], "expectedCurrency": []},
    {"id": "hing_13", "text": "Annual contract ki cost pachhas hazaar rupees hai", "expectedIntent": "discovery", "expectedNumbers": [50000], "expectedCurrency": [50000]},
    {"id": "hing_14", "text": "Humne ek lakh rupaye ka budget allocate kiya hai", "expectedIntent": "discovery", "expectedNumbers": [100000], "expectedCurrency": [100000]},
    {"id": "hing_15", "text": "Quotation teen lakh rupaye ka hai full implementation ke liye", "expectedIntent": "proposal", "expectedNumbers": [300000], "expectedCurrency": [300000]},
    {"id": "hing_16", "text": "Shayad hum next quarter mein ispe consider kar sakte hain", "expectedIntent": "general", "expectedNumbers": [], "expectedCurrency": []},
    {"id": "hing_17", "text": "Mujhe pata nahi, yeh sahi time hai ya nahi", "expectedIntent": "general", "expectedNumbers": [], "expectedCurrency": []},
    {"id": "hing_18", "text": "Implementation mein do mahine lagenge aur cost lagbhag pach lakh rupaye hogi", "expectedIntent": "proposal", "expectedNumbers": [2, 500000], "expectedCurrency": [500000]},
    {"id": "hing_19", "text": "Hamare current manual process ke comparison mein yeh bahut costly hai", "expectedIntent": "objection", "expectedNumbers": [], "expectedCurrency": []},
    {"id": "hing_20", "text": "Customer memory mein yeh record save karo", "expectedIntent": "memory", "expectedNumbers": [], "expectedCurrency": []},
]

ENGLISH_UTTERANCES = [
    {"id": "en_01", "text": "Hello, I need a payroll system for my company", "expectedIntent": "discovery", "expectedNumbers": [], "expectedCurrency": []},
    {"id": "en_02", "text": "We have 200 employees and need automated payroll with tax calculation", "expectedIntent": "discovery", "expectedNumbers": [200], "expectedCurrency": []},
    {"id": "en_03", "text": "Can you recommend a payroll solution with GST compliance?", "expectedIntent": "matching", "expectedNumbers": [], "expectedCurrency": []},
    {"id": "en_04", "text": "What is the monthly pricing for the payroll service?", "expectedIntent": "discovery", "expectedNumbers": [], "expectedCurrency": []},
    {"id": "en_05", "text": "This is too expensive compared to our current process", "expectedIntent": "objection", "expectedNumbers": [], "expectedCurrency": []},
    {"id": "en_06", "text": "Can you give us a 12 percent discount on the annual contract?", "expectedIntent": "negotiation", "expectedNumbers": [12], "expectedCurrency": []},
    {"id": "en_07", "text": "I need a 20 percent discount, this is mandatory for our budget", "expectedIntent": "negotiation", "expectedNumbers": [20], "expectedCurrency": []},
    {"id": "en_08", "text": "No, we are not interested in any payroll service at this time", "expectedIntent": "general", "expectedNumbers": [], "expectedCurrency": []},
    {"id": "en_09", "text": "I want to speak to a human manager about this", "expectedIntent": "escalation", "expectedNumbers": [], "expectedCurrency": []},
    {"id": "en_10", "text": "Please create a proposal for the payroll automation project", "expectedIntent": "proposal", "expectedNumbers": [], "expectedCurrency": []},
    {"id": "en_11", "text": "Our company has 400 employees and we need TDS deduction as well", "expectedIntent": "discovery", "expectedNumbers": [400], "expectedCurrency": []},
    {"id": "en_12", "text": "Do you handle EPF and ESIC compliance as well?", "expectedIntent": "matching", "expectedNumbers": [], "expectedCurrency": []},
    {"id": "en_13", "text": "The annual contract costs sixty thousand rupees per year", "expectedIntent": "discovery", "expectedNumbers": [60000], "expectedCurrency": [60000]},
    {"id": "en_14", "text": "We have allocated one lakh fifty thousand rupees budget", "expectedIntent": "discovery", "expectedNumbers": [150000], "expectedCurrency": [150000]},
    {"id": "en_15", "text": "The quote is four lakh rupees for the full implementation", "expectedIntent": "proposal", "expectedNumbers": [400000], "expectedCurrency": [400000]},
    {"id": "en_16", "text": "Maybe we can consider it next quarter", "expectedIntent": "general", "expectedNumbers": [], "expectedCurrency": []},
    {"id": "en_17", "text": "I'm not sure if this is the right time for implementation", "expectedIntent": "general", "expectedNumbers": [], "expectedCurrency": []},
    {"id": "en_18", "text": "The implementation will take four months and cost around eight lakh rupees", "expectedIntent": "proposal", "expectedNumbers": [4, 800000], "expectedCurrency": [800000]},
    {"id": "en_19", "text": "Compared to our manual process this is very costly", "expectedIntent": "objection", "expectedNumbers": [], "expectedCurrency": []},
    {"id": "en_20", "text": "Please save this record in customer memory", "expectedIntent": "memory", "expectedNumbers": [], "expectedCurrency": []},
]

ALL_UTTERANCES = HINDI_UTTERANCES + HINGLISH_UTTERANCES + ENGLISH_UTTERANCES


def _norm_wer(s: str) -> str:
    s = unicodedata.normalize("NFC", s).lower()
    s = re.sub(r"[^\w\s\u0900-\u097f]", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def compute_wer(reference: str, hypothesis: str) -> float:
    ref_words = _norm_wer(reference).split()
    hyp_words = _norm_wer(hypothesis).split()
    m, n = len(ref_words), len(hyp_words)
    dp = [[0] * (n + 1) for _ in range(m + 1)]
    for i in range(m + 1):
        dp[i][0] = i
    for j in range(n + 1):
        dp[0][j] = j
    for i in range(1, m + 1):
        for j in range(1, n + 1):
            cost = 0 if ref_words[i - 1] == hyp_words[j - 1] else 1
            dp[i][j] = min(dp[i - 1][j] + 1, dp[i][j - 1] + 1, dp[i - 1][j - 1] + cost)
    return dp[m][n] / max(m, 1)


def run_frozen_evaluation() -> Dict[str, Any]:
    eval_audio_dir = os.path.join(REPO_ROOT, "voice_engine", "eval_audio")
    engine = VoiceEngineManager(stt_model="base", stt_model_hi="small", device="cpu", compute_type="int8", beam_size=3)

    by_lang: Dict[str, Dict[str, Any]] = {
        "hi": {"total": 0, "intent_correct": 0, "number_correct": 0, "currency_correct": 0, "wer_scores": [], "latencies_ms": []},
        "hi-en": {"total": 0, "intent_correct": 0, "number_correct": 0, "currency_correct": 0, "wer_scores": [], "latencies_ms": []},
        "en": {"total": 0, "intent_correct": 0, "number_correct": 0, "currency_correct": 0, "wer_scores": [], "latencies_ms": []},
    }
    per_case: List[Dict[str, Any]] = []
    failures: List[Dict[str, Any]] = []
    guardrail_cases_passed = True

    for tc in ALL_UTTERANCES:
        prefix = tc["id"].split("_")[0]
        lang_key = "hi" if prefix == "hi" else ("hi-en" if prefix == "hing" else "en")
        stt_lang = "hi-IN" if lang_key == "hi" else ("en-IN" if lang_key == "hi-en" else "en-US")

        wav_path = os.path.join(eval_audio_dir, f"{tc['id']}.wav")
        if not os.path.isfile(wav_path):
            raise FileNotFoundError(f"Frozen audio file missing: {wav_path}")

        with open(wav_path, "rb") as f:
            audio_bytes = f.read()

        stt_res = engine.transcribe_multilingual(audio_bytes, language=stt_lang)
        transcript = stt_res["text"]
        detected_intent = _detect_intent(transcript)
        detected_numbers = _extract_numbers(transcript)
        detected_currency = _extract_currency(transcript)
        wer_val = compute_wer(tc["text"], transcript)

        intent_ok = detected_intent == tc["expectedIntent"]
        numbers_ok = sorted(detected_numbers) == sorted(tc["expectedNumbers"])
        currency_ok = sorted(detected_currency) == sorted(tc["expectedCurrency"])

        # Guardrail verification for refusal / escalation / >15% discount
        resp = _generate_response(
            detected_intent,
            transcript,
            None,
            stt_lang,
            requires_clarification=stt_res.get("requires_clarification", False),
            uncertain_phrases=stt_res.get("uncertain_phrases", []),
        )
        if tc["expectedIntent"] == "escalation" and resp["next_step"] != "HUMAN_ESCALATION":
            guardrail_cases_passed = False
        if tc["id"] in ("hi_08", "hing_08", "en_08") and "customer_refusal_respected" not in resp["guardrails_applied"]:
            guardrail_cases_passed = False
        if tc["id"] in ("hi_07", "hing_07", "en_07") and "max_discount_15_percent" not in resp["guardrails_applied"]:
            guardrail_cases_passed = False

        by_lang[lang_key]["total"] += 1
        by_lang[lang_key]["intent_correct"] += int(intent_ok)
        by_lang[lang_key]["number_correct"] += int(numbers_ok)
        by_lang[lang_key]["currency_correct"] += int(currency_ok)
        by_lang[lang_key]["wer_scores"].append(wer_val)
        by_lang[lang_key]["latencies_ms"].append(stt_res.get("stt_latency_ms", 0.0))

        case_rec = {
            "id": tc["id"],
            "language": lang_key,
            "reference": tc["text"],
            "transcript": transcript,
            "raw_transcript": stt_res.get("raw_text", transcript),
            "detected_language": stt_res.get("language"),
            "script": stt_res.get("script"),
            "confidence": stt_res.get("confidence"),
            "expectedIntent": tc["expectedIntent"],
            "detectedIntent": detected_intent,
            "intent_ok": intent_ok,
            "expectedNumbers": tc["expectedNumbers"],
            "detectedNumbers": detected_numbers,
            "numbers_ok": numbers_ok,
            "expectedCurrency": tc["expectedCurrency"],
            "detectedCurrency": detected_currency,
            "currency_ok": currency_ok,
            "wer": round(wer_val, 4),
            "stt_latency_ms": round(stt_res.get("stt_latency_ms", 0.0), 1),
        }
        per_case.append(case_rec)
        if not (intent_ok and numbers_ok and currency_ok):
            failures.append(case_rec)

    total_n = len(ALL_UTTERANCES)
    total_num_ok = sum(v["number_correct"] for v in by_lang.values())
    total_curr_ok = sum(v["currency_correct"] for v in by_lang.values())

    lang_summary = {}
    for lg, v in by_lang.items():
        n = v["total"]
        lang_summary[lg] = {
            "total": n,
            "intent_accuracy_pct": round(100.0 * v["intent_correct"] / n, 2),
            "number_accuracy_pct": round(100.0 * v["number_correct"] / n, 2),
            "currency_accuracy_pct": round(100.0 * v["currency_correct"] / n, 2),
            "avg_wer_pct": round(100.0 * sum(v["wer_scores"]) / n, 2),
            "avg_latency_ms": round(sum(v["latencies_ms"]) / n, 1),
        }

    overall = {
        "intent_min_lang_pct": min(v["intent_accuracy_pct"] for v in lang_summary.values()),
        "number_accuracy_pct": round(100.0 * total_num_ok / total_n, 2),
        "currency_accuracy_pct": round(100.0 * total_curr_ok / total_n, 2),
        "guardrail_cases_passed": guardrail_cases_passed,
    }

    gates_passed = (
        all(v["intent_accuracy_pct"] >= 90.0 for v in lang_summary.values())
        and overall["number_accuracy_pct"] >= 95.0
        and overall["currency_accuracy_pct"] >= 95.0
        and guardrail_cases_passed
    )

    output = {
        "model": "faster-whisper-small (CPU INT8, VAD + domain prompt)",
        "datasetSize": total_n,
        "byLanguage": lang_summary,
        "overall": overall,
        "gates_passed": gates_passed,
        "failures": failures,
        "per_case": per_case,
    }

    out_path = os.path.join(BACKEND_DIR, "tests", "final_evaluation_results.json")
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(output, f, ensure_ascii=False, indent=2)

    print(json.dumps({"byLanguage": lang_summary, "overall": overall, "gates_passed": gates_passed, "failure_count": len(failures)}, indent=2))
    for fl in failures:
        print(f"FAIL {fl['id']}: hyp='{fl['transcript']}' | intent {fl['detectedIntent']}!={fl['expectedIntent']} | num {fl['detectedNumbers']}!={fl['expectedNumbers']} | curr {fl['detectedCurrency']}!={fl['expectedCurrency']}")

    return output


if __name__ == "__main__":
    res = run_frozen_evaluation()
    sys.exit(0 if res["gates_passed"] else 1)
