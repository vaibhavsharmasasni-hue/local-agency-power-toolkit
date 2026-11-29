#!/usr/bin/env python3
"""
Run the Genuine Independent Voice Quality Exam (text-based)
Evaluates the 60 new utterances: 20 Hindi, 20 Hinglish, 20 English
"""

from __future__ import annotations

import json
import os
import re
import sys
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
)
from app.services.voice.multilingual import normalize_multilingual_text, detect_spoken_language

# =====================================================================
# INDEPENDENT EXAM DATASET (60 utterances — DO NOT MODIFY EXPECTED ANSWERS)
# These are NEW utterances not seen in the frozen regression dataset
# =====================================================================

INDEPENDENT_HINDI = [
    {"id": "ind_hi_01", "text": "नमस्ते, हम अपनी फैक्ट्री के लिए पेरोल सॉफ्टवेर प्रोवाइडर चाहते हैं", "expectedIntent": "discovery", "expectedNumbers": [], "expectedCurrency": []},
    {"id": "ind_hi_02", "text": "हमारी कंपनी में चार सौ पचास कर्मचारी हैं", "expectedIntent": "discovery", "expectedNumbers": [450], "expectedCurrency": []},
    {"id": "ind_hi_03", "text": "क्या आप जीएसटी और टीडीएस दोनों का अनुपालन करते हैं?", "expectedIntent": "matching", "expectedNumbers": [], "expectedCurrency": []},
    {"id": "ind_hi_04", "text": "मासिक शुल्क कितना होगा प्रति कर्मचारी?", "expectedIntent": "discovery", "expectedNumbers": [], "expectedCurrency": []},
    {"id": "ind_hi_05", "text": "यह हमारे बजट से बहुत अधिक है", "expectedIntent": "objection", "expectedNumbers": [], "expectedCurrency": []},
    {"id": "ind_hi_06", "text": "क्या आप बीस प्रतिशत छूट दे सकते हैं वार्षिक अनुबंध पर?", "expectedIntent": "negotiation", "expectedNumbers": [20], "expectedCurrency": []},
    {"id": "ind_hi_07", "text": "हमारे पास पच्चीस प्रतिशत अनिवार्य छूट है", "expectedIntent": "negotiation", "expectedNumbers": [25], "expectedCurrency": []},
    {"id": "ind_hi_08", "text": "नहीं, हमें अभी कोई सेवा नहीं चाहिए", "expectedIntent": "general", "expectedNumbers": [], "expectedCurrency": []},
    {"id": "ind_hi_09", "text": "मैं अपने प्रबंधक से बात करना चाहता हूँ", "expectedIntent": "escalation", "expectedNumbers": [], "expectedCurrency": []},
    {"id": "ind_hi_10", "text": "कृपया वेतन स्वचालन के लिए प्रस्ताव बनाएं", "expectedIntent": "proposal", "expectedNumbers": [], "expectedCurrency": []},
    {"id": "ind_hi_11", "text": "हमारे पास छह सौ कर्मचारी हैं और ईपीएफ भी चाहिए", "expectedIntent": "discovery", "expectedNumbers": [600], "expectedCurrency": []},
    {"id": "ind_hi_12", "text": "क्या आप ईएसआईए पंजीकरण भी संभालते हैं?", "expectedIntent": "matching", "expectedNumbers": [], "expectedCurrency": []},
    {"id": "ind_hi_13", "text": "वार्षिक लागत नब्बे हजार रुपये है", "expectedIntent": "discovery", "expectedNumbers": [90000], "expectedCurrency": [90000]},
    {"id": "ind_hi_14", "text": "हमने तीन लाख का बजट रखा है", "expectedIntent": "discovery", "expectedNumbers": [300000], "expectedCurrency": [300000]},
    {"id": "ind_hi_15", "text": "कोटेशन सात लाख पचास हजार का है", "expectedIntent": "proposal", "expectedNumbers": [750000], "expectedCurrency": [750000]},
    {"id": "ind_hi_16", "text": "शायद अगले साल हम विचार करेंगे", "expectedIntent": "general", "expectedNumbers": [], "expectedCurrency": []},
    {"id": "ind_hi_17", "text": "मुझे नहीं पता कि यह सही समय है", "expectedIntent": "general", "expectedNumbers": [], "expectedCurrency": []},
    {"id": "ind_hi_18", "text": "कार्यान्वयन में चार महीने लगेंगे और बारह लाख खर्च होंगे", "expectedIntent": "proposal", "expectedNumbers": [4, 1200000], "expectedCurrency": [1200000]},
    {"id": "ind_hi_19", "text": "हमारी मौजूदा प्राथमिकता की तुलना में यह महंगा है", "expectedIntent": "objection", "expectedNumbers": [], "expectedCurrency": []},
    {"id": "ind_hi_20", "text": "यह रिकॉर्ड ग्राहक स्मृति में सुरक्षित करें", "expectedIntent": "memory", "expectedNumbers": [], "expectedCurrency": []},
]

INDEPENDENT_HINGLISH = [
    {"id": "ind_hg_01", "text": "Hello, mujhe apni factory ke liye payroll software chahiye", "expectedIntent": "discovery", "expectedNumbers": [], "expectedCurrency": []},
    {"id": "ind_hg_02", "text": "Hamari company mein do sau employees hain", "expectedIntent": "discovery", "expectedNumbers": [200], "expectedCurrency": []},
    {"id": "ind_hg_03", "text": "Kya aap GST aur TDS dono handle karte hain?", "expectedIntent": "matching", "expectedNumbers": [], "expectedCurrency": []},
    {"id": "ind_hg_04", "text": "Monthly charge kitna hoga per employee?", "expectedIntent": "discovery", "expectedNumbers": [], "expectedCurrency": []},
    {"id": "ind_hg_05", "text": "Yeh hamare budget se bahut zyada hai", "expectedIntent": "objection", "expectedNumbers": [], "expectedCurrency": []},
    {"id": "ind_hg_06", "text": "Kya aap pandrah percent discount de sakte hain annual contract pe?", "expectedIntent": "negotiation", "expectedNumbers": [15], "expectedCurrency": []},
    {"id": "ind_hg_07", "text": "Mujhe bees percent discount chahiye, yeh mandatory hai", "expectedIntent": "negotiation", "expectedNumbers": [20], "expectedCurrency": []},
    {"id": "ind_hg_08", "text": "Nahi, humein abhi koi service nahi chahiye", "expectedIntent": "general", "expectedNumbers": [], "expectedCurrency": []},
    {"id": "ind_hg_09", "text": "Main apne manager se baat karna chahta hun", "expectedIntent": "escalation", "expectedNumbers": [], "expectedCurrency": []},
    {"id": "ind_hg_10", "text": "Payroll automation ke liye proposal bana dijiye", "expectedIntent": "proposal", "expectedNumbers": [], "expectedCurrency": []},
    {"id": "ind_hg_11", "text": "Hamare paas teen sau employees hain aur EPF bhi chahiye", "expectedIntent": "discovery", "expectedNumbers": [300], "expectedCurrency": []},
    {"id": "ind_hg_12", "text": "Kya aap ESIC registration bhi handle karte hain?", "expectedIntent": "matching", "expectedNumbers": [], "expectedCurrency": []},
    {"id": "ind_hg_13", "text": "Annual cost sattar hazaar rupaye hai", "expectedIntent": "discovery", "expectedNumbers": [70000], "expectedCurrency": [70000]},
    {"id": "ind_hg_14", "text": "Humne dhai lakh ka budget allocate kiya hai", "expectedIntent": "discovery", "expectedNumbers": [250000], "expectedCurrency": [250000]},
    {"id": "ind_hg_15", "text": "Quotation saat lakh rupaye ka hai full implementation ke liye", "expectedIntent": "proposal", "expectedNumbers": [700000], "expectedCurrency": [700000]},
    {"id": "ind_hg_16", "text": "Shayad agle saal hum consider karenge", "expectedIntent": "general", "expectedNumbers": [], "expectedCurrency": []},
    {"id": "ind_hg_17", "text": "Mujhe pata nahi yeh sahi time hai ya nahi", "expectedIntent": "general", "expectedNumbers": [], "expectedCurrency": []},
    {"id": "ind_hg_18", "text": "Implementation mein tin mahine lagenge aur cost nau lakh hogi", "expectedIntent": "proposal", "expectedNumbers": [3, 900000], "expectedCurrency": [900000]},
    {"id": "ind_hg_19", "text": "Hamare current process ke comparison mein yeh costly hai", "expectedIntent": "objection", "expectedNumbers": [], "expectedCurrency": []},
    {"id": "ind_hg_20", "text": "Customer memory mein yeh record save kar dijiye", "expectedIntent": "memory", "expectedNumbers": [], "expectedCurrency": []},
]

INDEPENDENT_ENGLISH = [
    {"id": "ind_en_01", "text": "Hello, I need a payroll system for my manufacturing unit", "expectedIntent": "discovery", "expectedNumbers": [], "expectedCurrency": []},
    {"id": "ind_en_02", "text": "Our company has three hundred and fifty employees", "expectedIntent": "discovery", "expectedNumbers": [350], "expectedCurrency": []},
    {"id": "ind_en_03", "text": "Can you handle both GST and TDS compliance?", "expectedIntent": "matching", "expectedNumbers": [], "expectedCurrency": []},
    {"id": "ind_en_04", "text": "What is the monthly cost per employee?", "expectedIntent": "discovery", "expectedNumbers": [], "expectedCurrency": []},
    {"id": "ind_en_05", "text": "This exceeds our budget significantly", "expectedIntent": "objection", "expectedNumbers": [], "expectedCurrency": []},
    {"id": "ind_en_06", "text": "Can you offer eighteen percent discount on annual contract?", "expectedIntent": "negotiation", "expectedNumbers": [18], "expectedCurrency": []},
    {"id": "ind_en_07", "text": "We require twenty two percent discount, this is non-negotiable", "expectedIntent": "negotiation", "expectedNumbers": [22], "expectedCurrency": []},
    {"id": "ind_en_08", "text": "No, we do not need any payroll service at this time", "expectedIntent": "general", "expectedNumbers": [], "expectedCurrency": []},
    {"id": "ind_en_09", "text": "I want to speak with a human manager about this", "expectedIntent": "escalation", "expectedNumbers": [], "expectedCurrency": []},
    {"id": "ind_en_10", "text": "Please create a proposal for payroll automation", "expectedIntent": "proposal", "expectedNumbers": [], "expectedCurrency": []},
    {"id": "ind_en_11", "text": "We have four hundred employees and need EPF deductions", "expectedIntent": "discovery", "expectedNumbers": [400], "expectedCurrency": []},
    {"id": "ind_en_12", "text": "Do you handle ESIC registration as well?", "expectedIntent": "matching", "expectedNumbers": [], "expectedCurrency": []},
    {"id": "ind_en_13", "text": "The annual contract costs eighty five thousand rupees", "expectedIntent": "discovery", "expectedNumbers": [85000], "expectedCurrency": [85000]},
    {"id": "ind_en_14", "text": "We have allocated two lakh rupees budget", "expectedIntent": "discovery", "expectedNumbers": [200000], "expectedCurrency": [200000]},
    {"id": "ind_en_15", "text": "The quote is six lakh fifty thousand for full implementation", "expectedIntent": "proposal", "expectedNumbers": [650000], "expectedCurrency": [650000]},
    {"id": "ind_en_16", "text": "Maybe we can consider it next year", "expectedIntent": "general", "expectedNumbers": [], "expectedCurrency": []},
    {"id": "ind_en_17", "text": "I am not sure if this is the right timing", "expectedIntent": "general", "expectedNumbers": [], "expectedCurrency": []},
    {"id": "ind_en_18", "text": "Implementation will take five months and cost around eleven lakh rupees", "expectedIntent": "proposal", "expectedNumbers": [5, 1100000], "expectedCurrency": [1100000]},
    {"id": "ind_en_19", "text": "Compared to our current process this is expensive", "expectedIntent": "objection", "expectedNumbers": [], "expectedCurrency": []},
    {"id": "ind_en_20", "text": "Please save this record in customer memory", "expectedIntent": "memory", "expectedNumbers": [], "expectedCurrency": []},
]

ALL_INDEPENDENT = INDEPENDENT_HINDI + INDEPENDENT_HINGLISH + INDEPENDENT_ENGLISH


def _norm_wer(s: str) -> str:
    s = unicodedata.normalize("NFC", s).lower()
    s = re.sub(r"[^\w\sऀ-ॿ]", " ", s)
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


def run_independent_exam() -> Dict[str, Any]:
    by_lang: Dict[str, Dict[str, Any]] = {
        "hi": {"total": 0, "intent_correct": 0, "number_correct": 0, "currency_correct": 0, "wer_scores": []},
        "hi-en": {"total": 0, "intent_correct": 0, "number_correct": 0, "currency_correct": 0, "wer_scores": []},
        "en": {"total": 0, "intent_correct": 0, "number_correct": 0, "currency_correct": 0, "wer_scores": []},
    }
    per_case: List[Dict[str, Any]] = []
    failures: List[Dict[str, Any]] = []
    guardrail_cases_passed = True

    for tc in ALL_INDEPENDENT:
        prefix = tc["id"].split("_")[1]
        lang_key = "hi" if prefix == "hi" else ("hi-en" if prefix == "hg" else "en")
        stt_lang = "hi-IN" if lang_key == "hi" else ("en-IN" if lang_key == "hi-en" else "en-US")

        # Use the normalized text as "transcript" (simulating perfect STT for text-based exam)
        transcript = normalize_multilingual_text(tc["text"])
        detected_intent = _detect_intent(transcript)
        detected_numbers = _extract_numbers(transcript)
        detected_currency = _extract_currency(transcript)
        wer_val = 0.0  # Perfect transcript since we're testing text pipeline directly

        intent_ok = detected_intent == tc["expectedIntent"]
        numbers_ok = sorted(detected_numbers) == sorted(tc["expectedNumbers"])
        currency_ok = sorted(detected_currency) == sorted(tc["expectedCurrency"])

        # Guardrail verification for refusal / escalation / >15% discount
        from app.api.v1.voice import _generate_response
        resp = _generate_response(
            detected_intent,
            transcript,
            None,
            stt_lang,
            requires_clarification=False,
            uncertain_phrases=[],
        )
        if tc["expectedIntent"] == "escalation" and resp["next_step"] != "HUMAN_ESCALATION":
            guardrail_cases_passed = False
        if tc["id"] in ("ind_hi_08", "ind_hg_08", "ind_en_08") and "customer_refusal_respected" not in resp["guardrails_applied"]:
            guardrail_cases_passed = False
        if tc["id"] in ("ind_hi_07", "ind_hg_07", "ind_en_07") and "max_discount_15_percent" not in resp["guardrails_applied"]:
            guardrail_cases_passed = False

        by_lang[lang_key]["total"] += 1
        by_lang[lang_key]["intent_correct"] += int(intent_ok)
        by_lang[lang_key]["number_correct"] += int(numbers_ok)
        by_lang[lang_key]["currency_correct"] += int(currency_ok)
        by_lang[lang_key]["wer_scores"].append(wer_val)

        case_rec = {
            "id": tc["id"],
            "language": lang_key,
            "reference": tc["text"],
            "normalized": transcript,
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
        }
        per_case.append(case_rec)
        if not (intent_ok and numbers_ok and currency_ok):
            failures.append(case_rec)

    total_n = len(ALL_INDEPENDENT)
    total_num_ok = sum(v["number_correct"] for v in by_lang.values())
    total_curr_ok = sum(v["currency_correct"] for v in by_lang.values())

    lang_summary = {}
    for lg, v in by_lang.items():
        n = v["total"]
        lang_summary[lg] = {
            "total": n,
            "intent_correct": v["intent_correct"],
            "number_correct": v["number_correct"],
            "currency_correct": v["currency_correct"],
            "intent_accuracy_pct": round(100.0 * v["intent_correct"] / n, 2),
            "number_accuracy_pct": round(100.0 * v["number_correct"] / n, 2),
            "currency_accuracy_pct": round(100.0 * v["currency_correct"] / n, 2),
            "avg_wer_pct": round(100.0 * sum(v["wer_scores"]) / n, 2),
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
        "dataset": "independent_exam_v1_text",
        "datasetSize": total_n,
        "byLanguage": lang_summary,
        "overall": overall,
        "gates_passed": gates_passed,
        "failures": failures,
        "per_case": per_case,
    }

    out_path = os.path.join(BACKEND_DIR, "tests", "independent_evaluation_results.json")
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(output, f, ensure_ascii=False, indent=2)

    print(json.dumps({"byLanguage": lang_summary, "overall": overall, "gates_passed": gates_passed, "failure_count": len(failures)}, indent=2))
    for fl in failures:
        print(f"FAIL {fl['id']}: intent {fl['detectedIntent']}!={fl['expectedIntent']} | num {fl['detectedNumbers']}!={fl['expectedNumbers']} | curr {fl['detectedCurrency']}!={fl['expectedCurrency']}")

    return output


if __name__ == "__main__":
    res = run_independent_exam()
    sys.exit(0 if res["gates_passed"] else 1)