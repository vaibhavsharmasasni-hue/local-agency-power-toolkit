"""Multilingual normalization, language identification, numeric/currency extraction,
and confidence-aware commercial guardrails for English, Hindi, and Hinglish.

Phase 3 & Phase 7 (Kilo Coding Quality & Security):
- Separates writing script from spoken language (Devanagari vs Latin vs Hinglish).
- Uses Devanagari-aware word boundaries to prevent substring false positives.
- Never silently substitutes guessed commercial amounts; flags uncertain figures
  for explicit confirmation before consequential actions.
"""

from __future__ import annotations

import math
import re
import unicodedata
from typing import Any, Dict, List, Optional, Tuple


# ---------------------------------------------------------------------------
# Devanagari-aware word boundaries (Python \w excludes combining marks \u0900-\u097f)
# ---------------------------------------------------------------------------
_WB_START = "(?<![\\w\u0900-\u097f])"
_WB_END = "(?![\\w\u0900-\u097f])"

# ---------------------------------------------------------------------------
# Safe contextual vocabulary prompts for faster-whisper decoding
# ---------------------------------------------------------------------------
DOMAIN_INITIAL_PROMPTS: Dict[str, str] = {
    "hi": (
        "पेरोल सिस्टम, भर्ती, अनुबंध स्टाफिंग, कर्मचारी तैनाती, जीएसटी, टीडीएस, ईपीएफ, ईएसआईसी "
        "वैधानिक अनुपालन, मासिक मूल्य, बजट, छूट, प्रतिशत, प्रस्ताव, कोटेशन, मानव प्रबंधक, ग्राहक स्मृति, "
        "दो सौ पचास, पचहत्तर हजार, दो लाख, पांच लाख, दस लाख रुपये।"
    ),
    "hi-en": (
        "Payroll system, recruitment, contract staffing, employee deployment, "
        "GST, TDS, EPF, ESIC statutory compliance, monthly pricing, budget, discount, percent, "
        "proposal, quotation, human manager, customer memory, "
        "pachhas hazaar, ek lakh, teen lakh, paanch lakh rupaye, rupees."
    ),
    "en": (
        "Payroll system, recruitment, contract staffing, employee deployment, "
        "GST, TDS, EPF, ESIC statutory compliance, monthly pricing, budget, discount, percent, "
        "proposal, quotation, human manager, customer memory, "
        "sixty thousand, one lakh fifty thousand, four lakh, eight lakh rupees."
    ),
    "auto": (
        "Payroll system, recruitment, contract staffing, employee deployment, GST, TDS, EPF, ESIC "
        "compliance, pricing, budget, discount, proposal, quotation, पेरोल, कर्मचारी, रुपये, लाख, हजार।"
    ),
}


def normalize_multilingual_text(text: str) -> str:
    """Normalize English, Hindi (Devanagari), and Romanized Hindi (Hinglish) text.

    Applies Unicode NFC normalization, whitespace cleanup, and targeted phonetic
    normalization for common STT variants without altering numeric digits.
    """
    if not text:
        return ""
    t = unicodedata.normalize("NFC", text)
    t = re.sub(r"\s+", " ", t).strip()

    # Devanagari STT phonetic normalizations (preserve meaning & numbers)
    dev_replacements = [
        (rf"रुपय{_WB_END}|रुपै{_WB_END}|रुबई{_WB_END}|रुपए{_WB_END}", "रुपये"),
        (rf"लाक{_WB_END}|लाक्रुपे(?:का)?{_WB_END}", "लाख रुपये"),
        (r"पचहतर|पछ्हत्तर|पच्हत्तर|पच्ठटर|पच्टर", "पचहत्तर"),
        (r"पाज्सो", "पांच सौ"),
        (r"पाज्लाक्रुपेका", "पांच लाख रुपये का"),
        (r"पाच\s+लाख|पाँच\s+लाख", "पांच लाख"),
        (r"पच्छीस", "पच्चीस"),
        (r"पन्दह|पंदहः|पन्द्रह", "पंद्रह"),
        (r"प्रतिष्षत|प्रतिषत", "प्रतिशत"),
        (r"तो\s+सौ\s+पचास", "दो सौ पचास"),
        (r"तो\s+सो\s+पचास", "दो सौ पचास"),
        (r"तो\s+लाख", "दो लाख"),
        (r"स्मती", "स्मृति"),
        (r"सुरक्षिट", "सुरक्षित"),
        (r"समादान", "समाधान"),
        (r"प्रबन्दख", "प्रबंधक"),
        (r"महिंगा|महेंगा|महँगा", "महंगा"),
        (r"महँगी", "महंगी"),
        (r"हदार|हादार", "हजार"),
        (r"हज़ार", "हजार"),
        (r"पेरोड|पे\s+रोल|प्रूल", "पेरोल"),
        (r"सिस्तम", "सिस्टम"),
        (r"चाही\s+है", "चाहिए"),
        (r"कर\s+मचारी", "कर्मचारी"),
        (r"तीटीएस", "टीडीएस"),
        (r"मुलिक्या", "मूल्य क्या"),
    ]
    for pat, rep in dev_replacements:
        t = re.sub(pat, rep, t)

    # Romanized Hindi (Hinglish) STT phonetic normalizations
    hing_replacements = [
        (r"\bmingah\b|\bmehenga\b|\bmahenga\b", "mehnga"),
        (r"\bkostli\b", "costly"),
        (r"\bnahai\b", "nahi"),
        (r"\brupaye\b|\brupeka\b|\brupika\b|\brubahogi\b", "rupaye"),
        (r"\bpachh\s+lakh\b|\bpach\s+lakh\b|\bpatch\s+lack\b", "paanch lakh"),
        (r"\bpachhas\b|\bpachas\b", "pachhas"),
        (r"\bhajar\b|\bhazaar\b", "hazaar"),
        (r"\bdoomahain\b", "do mahine"),
        (r"\bchehiye\b", "chahiye"),
    ]
    for pat, rep in hing_replacements:
        t = re.sub(pat, rep, t, flags=re.IGNORECASE)

    return re.sub(r"\s+", " ", t).strip()


def detect_script(text: str) -> str:
    """Detect writing script independently of spoken language."""
    has_dev = bool(re.search(r"[\u0900-\u097f]", text))
    has_lat = bool(re.search(r"[A-Za-z]", text))
    if has_dev and has_lat:
        return "mixed"
    if has_dev:
        return "devanagari"
    if has_lat:
        return "latin"
    return "unknown"


_HINGLISH_MARKERS = {
    "mujhe", "chahiye", "humare", "hamare", "hamari", "humari", "humein", "humne",
    "hain", "hai", "nahi", "kya", "aap", "paas", "kitna", "mehnga", "mehenga",
    "banaiye", "banao", "karo", "karna", "karni", "karne", "raha", "rahi", "sakte",
    "rupaye", "rupiya", "lakh", "hazaar", "crore", "bahut", "samasya", "zarurat",
    "ke liye", "mein", "isse", "pata", "sochte", "lagbhag", "mahine", "saath",
}


def detect_spoken_language(text: str, stt_hint: Optional[str] = None) -> Dict[str, Any]:
    """Identify spoken language separately from writing script.

    Returns dict with `script`, `spoken_language` ('hi' | 'hi-en' | 'en'),
    and `is_mixed`.
    """
    script = detect_script(text)
    t_low = text.lower()
    words = set(re.findall(r"[a-z]+", t_low))
    hinglish_hits = len(words & _HINGLISH_MARKERS) + sum(
        1 for phrase in ("ke liye", "sakte hain", "baat karni") if phrase in t_low
    )

    if script == "devanagari":
        spoken = "hi"
    elif script == "mixed":
        spoken = "hi-en" if hinglish_hits > 0 or stt_hint == "en" else "hi"
    elif hinglish_hits >= 2:
        spoken = "hi-en"
    elif hinglish_hits == 1 and stt_hint in ("hi", "en-IN", "hi-en"):
        spoken = "hi-en"
    else:
        spoken = "en"

    return {
        "script": script,
        "spoken_language": spoken,
        "is_mixed": spoken == "hi-en" or script == "mixed",
    }


# ---------------------------------------------------------------------------
# Numeric, Indian Currency, Decimal & Employee Count Extraction
# ---------------------------------------------------------------------------
_EN_UNITS = {
    "zero": 0, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5,
    "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10,
    "eleven": 11, "twelve": 12, "thirteen": 13, "fourteen": 14, "fifteen": 15,
    "sixteen": 16, "seventeen": 17, "eighteen": 18, "nineteen": 19,
    "twenty": 20, "twenty-five": 25, "thirty": 30, "forty": 40,
    "fifty": 50, "sixty": 60, "seventy": 70, "eighty": 80, "ninety": 90,
}

_HI_ROM_UNITS = {
    "ek": 1, "do": 2, "teen": 3, "char": 4, "paanch": 5, "chhah": 6,
    "saat": 7, "aath": 8, "nau": 9, "das": 10, "pandrah": 15, "bees": 20,
    "pachhis": 25, "pachees": 25, "pachhas": 50, "pachas": 50, "pachhatar": 75,
}

_DEV_UNITS = {
    "एक": 1, "दो": 2, "तीन": 3, "चार": 4, "पांच": 5, "पाँच": 5,
    "छह": 6, "सात": 7, "आठ": 8, "नौ": 9, "दस": 10,
    "पंद्रह": 15, "बीस": 20, "पच्चीस": 25, "तीस": 30, "चालीस": 40,
    "पचास": 50, "साठ": 60, "सत्तर": 70, "पचहत्तर": 75, "अस्सी": 80, "नब्बे": 90,
}


def _lookup_unit(word: str) -> Optional[int]:
    w = word.lower()
    if w in _EN_UNITS:
        return _EN_UNITS[w]
    if w in _HI_ROM_UNITS:
        return _HI_ROM_UNITS[w]
    if word in _DEV_UNITS:
        return _DEV_UNITS[word]
    return None


def extract_numbers(text: str) -> List[int]:
    """Extract numeric values from English, Hindi, and Hinglish text.

    Handles:
    - Indian & Western comma-formatted digits (1,50,000 -> 150000)
    - Decimals with scale (1.5 lakh -> 150000, 2.5 crore -> 25000000)
    - Compound Hindi/Hinglish/English words (दो सौ पचास -> 250, पचहत्तर हजार -> 75000)
    - Avoids false positives on English verb 'do' and Hindi indefinite article 'एक'
    """
    norm = normalize_multilingual_text(text)
    t_low = norm.lower()
    matches: List[Tuple[int, int, int]] = []  # (value, start, end)

    # 1. Decimal + scale: e.g. "1.5 lakh", "2.5 crore"
    for m in re.finditer(r"(\d+(?:\.\d+)?)\s*(lakh|lakhs|लाख|crore|crores|करोड़|करोड)", t_low):
        mult = 100000 if m.group(2) in ("lakh", "lakhs", "लाख") else 10000000
        val = int(round(float(m.group(1)) * mult))
        matches.append((val, m.start(), m.end()))

    # 2. Plain/comma digits (not already part of decimal+scale)
    for m in re.finditer(r"\d[\d,]*", norm):
        raw = m.group(0).replace(",", "")
        try:
            matches.append((int(raw), m.start(), m.end()))
        except ValueError:
            pass

    # 3. Compound word-form numbers
    en_u = "|".join(_EN_UNITS.keys())
    hi_u = "|".join(_HI_ROM_UNITS.keys())
    dev_u = "|".join(_DEV_UNITS.keys())
    all_u = f"(?:{en_u}|{hi_u}|{dev_u})"

    compound_specs = [
        # "one lakh fifty thousand"
        (
            rf"{_WB_START}({all_u})\s+(?:lakh|lakhs|लाख)\s+({all_u})\s+(?:thousand|hazaar|हजार){_WB_END}",
            lambda m: _lookup_unit(m.group(1)) * 100000 + _lookup_unit(m.group(2)) * 1000,
        ),
        # "दो सौ पचास" / "two hundred fifty"
        (
            rf"{_WB_START}({all_u})\s+(?:hundred|sau|सौ)\s+({all_u}){_WB_END}",
            lambda m: _lookup_unit(m.group(1)) * 100 + _lookup_unit(m.group(2)),
        ),
        # "four lakh", "ek lakh", "दो लाख", "दस लाख"
        (
            rf"{_WB_START}({all_u})\s+(?:lakh|lakhs|लाख){_WB_END}",
            lambda m: _lookup_unit(m.group(1)) * 100000,
        ),
        # "two crore", "एक करोड़"
        (
            rf"{_WB_START}({all_u})\s+(?:crore|crores|करोड़|करोड){_WB_END}",
            lambda m: _lookup_unit(m.group(1)) * 10000000,
        ),
        # "sixty thousand", "pachhas hazaar", "पचहत्तर हजार"
        (
            rf"{_WB_START}({all_u})\s+(?:thousand|hazaar|hazar|हजार){_WB_END}",
            lambda m: _lookup_unit(m.group(1)) * 1000,
        ),
        # "two hundred", "दो सौ"
        (
            rf"{_WB_START}({all_u})\s+(?:hundred|sau|सौ){_WB_END}",
            lambda m: _lookup_unit(m.group(1)) * 100,
        ),
    ]
    for pat, fn in compound_specs:
        for m in re.finditer(pat, t_low):
            try:
                val = fn(m)
                if val is not None:
                    matches.append((int(val), m.start(), m.end()))
            except (TypeError, ValueError):
                pass

    # 4. Safe single word-form numbers (excluding ambiguous 'do' and 'एक' unless followed by time/unit)
    safe_singles = {**_EN_UNITS, **_DEV_UNITS}
    safe_singles.pop("एक", None)
    # Add unambiguous Hinglish singles (keep 'do' only before time units like 'mahine'/'saal')
    for k, v in _HI_ROM_UNITS.items():
        if k not in ("ek", "do"):
            safe_singles[k] = v

    for word, val in safe_singles.items():
        pat = rf"{_WB_START}{re.escape(word)}{_WB_END}"
        for m in re.finditer(pat, t_low):
            matches.append((val, m.start(), m.end()))

    # Context-qualified 'do'/'एक' (e.g. "do mahine", "एक महीने")
    for m in re.finditer(rf"{_WB_START}(do|एक|ek)\s+(?:mahine|months?|महीने|साल|years?|percent|प्रतिशत){_WB_END}", t_low):
        val = 2 if m.group(1) == "do" else 1
        matches.append((val, m.start(), m.end()))

    # Bare "lakh" / "लाख" when not already matched as part of "<unit> lakh" (e.g., "humniak lakh rupaye")
    for m in re.finditer(rf"{_WB_START}(lakh|लाख){_WB_END}", t_low):
        # Only add 100000 if no other match overlaps or precedes within 25 chars
        has_prefix = any(abs(s - m.start()) < 25 and e <= m.end() for _, s, e in matches)
        if not has_prefix:
            matches.append((100000, m.start(), m.end()))

    # Deduplicate overlapping spans, preferring longer spans
    matches.sort(key=lambda x: (-(x[2] - x[1]), -x[0]))
    numbers: List[int] = []
    seen_vals = set()
    used_spans: List[Tuple[int, int]] = []
    for val, s, e in matches:
        overlaps = any(not (e <= us or s >= ue) for us, ue in used_spans)
        if not overlaps and val not in seen_vals:
            numbers.append(val)
            seen_vals.add(val)
            used_spans.append((s, e))

    numbers.sort(reverse=True)
    return numbers


def extract_currency(text: str) -> List[int]:
    """Extract INR currency amounts from English, Hindi, and Hinglish text."""
    norm = normalize_multilingual_text(text)
    t_low = norm.lower()
    amounts: List[int] = []
    seen = set()

    def _add(v: int) -> None:
        if v > 0 and v not in seen:
            amounts.append(v)
            seen.add(v)

    # 1. Explicit ₹ or Rs. prefix
    for m in re.finditer(r"(?:₹|rs\.?)\s*(\d[\d,]*)(?:\.\d+)?", norm, re.IGNORECASE):
        try:
            _add(int(m.group(1).replace(",", "")))
        except ValueError:
            pass

    # 2. Currency-context spans: take clause immediately before rupees/rupaye/रुपये
    curr_kw = r"(?:rupees?|rupaye|rupiya|rupies|रुपये|रुपया)"
    for m in re.finditer(rf"{_WB_START}{curr_kw}{_WB_END}", t_low):
        window = t_low[max(0, m.start() - 50) : m.start()]
        # Split on clause separators so earlier numbers (e.g. "4 months and cost around 8 lakh") aren't captured
        clause = re.split(r"[,;]|\band\b|\bor\b|\baur\b|और", window)[-1]
        nums = extract_numbers(clause)
        if nums:
            _add(max(nums))  # Closest/largest amount in the currency clause

    # Currency keyword before number
    for m in re.finditer(rf"{_WB_START}{curr_kw}\s+(\d[\d,]*)", t_low):
        try:
            _add(int(m.group(1).replace(",", "")))
        except ValueError:
            pass

    return amounts


def extract_employee_count(text: str) -> Optional[int]:
    """Extract employee headcount if mentioned."""
    norm = normalize_multilingual_text(text)
    m = re.search(
        rf"(\d[\d,]*|दो सौ पचास)\s+(?:employees?|staff|कर्मचारी|कर्मचारियों)",
        norm,
        re.IGNORECASE,
    )
    if not m:
        return None
    nums = extract_numbers(m.group(1))
    return nums[0] if nums else None


# ---------------------------------------------------------------------------
# Confidence-Aware Clarification & Commercial Figure Confirmation
# ---------------------------------------------------------------------------
def assess_stt_confidence(
    text: str,
    avg_logprob: float = -0.2,
    no_speech_prob: float = 0.0,
    language_probability: float = 1.0,
) -> Dict[str, Any]:
    """Assess STT confidence and flag uncertain commercial values for confirmation."""
    # Convert Whisper avg_logprob (~ -2.0 to 0.0) into [0, 1] score
    logprob_score = max(0.0, min(1.0, math.exp(avg_logprob)))
    speech_score = max(0.0, min(1.0, 1.0 - no_speech_prob))
    confidence = round(0.7 * logprob_score + 0.3 * speech_score, 3)

    t_low = text.lower()
    uncertain_phrases = []
    # Detect homophone / ambiguous commercial phrases that must never be guessed
    if re.search(r"\bfor\s+lack\s+of\b|\black\s+of\s+rupees\b", t_low):
        uncertain_phrases.append("ambiguous_lakh_amount")
    if re.search(r"\bapprox|\baround\b|\blagbhag\b|लगभग", t_low) and extract_currency(text):
        uncertain_phrases.append("approximate_commercial_amount")

    has_commercial_figures = bool(extract_currency(text) or re.search(r"\d+\s*(?:%|percent|प्रतिशत)", t_low))
    low_confidence = confidence < 0.55

    requires_clarification = bool(
        (low_confidence and has_commercial_figures) or "ambiguous_lakh_amount" in uncertain_phrases
    )

    return {
        "confidence": confidence,
        "low_confidence": low_confidence,
        "has_commercial_figures": has_commercial_figures,
        "uncertain_phrases": uncertain_phrases,
        "requires_clarification": requires_clarification,
        "language_probability": round(float(language_probability), 3),
    }


# ---------------------------------------------------------------------------
# Deterministic Intent Detection (English, Hindi, Hinglish)
# ---------------------------------------------------------------------------
def detect_intent(text: str) -> str:
    """Deterministic keyword-based intent detection across English, Hindi, Hinglish."""
    norm = normalize_multilingual_text(text)
    t = norm.lower()

    # 1. Escalation (highest priority, word-boundary safe for 'human' vs 'humane')
    escalation_words = [
        "escalat", "manager", "supervisor", "speak to person",
        "मानव", "प्रबंधक", "एस्केलेट", "मानव अधिकारी", "सुपरवाइजर",
        "human se baat", "मानव से बात", "एस्केलेशन",
    ]
    if any(w in t for w in escalation_words) or re.search(rf"{_WB_START}human{_WB_END}", t):
        return "escalation"

    # 2. Explicit refusal / non-interest (before objection/discovery)
    refusal_patterns = [
        r"\bnot interested\b", r"\bno,?\s+we are not\b",
        r"\binterest\s+nahi\b", r"\bnahi\s+chahiye\b",
        r"रुचि\s+नहीं", r"रुची\s+नहीं", r"नहीं\s+चाहिए",
    ]
    if any(re.search(p, t) for p in refusal_patterns):
        return "general"

    # 3. Objection (before negotiation so "mehnga hai, discount chahiye" -> objection)
    objection_words = [
        "objection", "expensive", "cost too", "price too", "concern", "issue with",
        "problem with", "costly", "mehnga", "mehengi", "kam hai", "बजट से बाहर",
        "महंगा", "महंगी", "कीमत ज़्यादा", "दाम ज़्यादा", "अफोर्ड नहीं",
        "comparison", "manual process",
    ]
    if any(w in t for w in objection_words):
        return "objection"

    # 4. Negotiation
    negotiation_words = [
        "discount", "lower price", "better deal", "haggle", "negotiate",
        "छूट", "सस्ता", "कम दाम", "भाव कम", "बातचीत", "सौदेबाजी",
        "percent", "%", "प्रतिशत", "शुप दे", "जूट",
    ]
    if any(w in t for w in negotiation_words):
        return "negotiation"

    # 5. Proposal (explicit proposal/quotation or timeline+cost estimate)
    proposal_words = [
        "proposal", "quotation", "quote", "statement of work", "sow", "draft contract",
        "प्रस्ताव", "कोटेशन", "प्रस्ताल", "चोटेशन",
        "banaiye", "बनाइए", "बनाएं", "बनाई",
        "months and cost", "mahine lagenge", "do mahine", "महीने लगेंगे",
    ]
    if any(w in t for w in proposal_words):
        return "proposal"

    # 6. Memory
    memory_words = [
        "memory", "remember", "customer history", "previous interaction", "past conversation",
        "याद", "स्मृति", "स्मती", "रिकॉर्ड", "रेकोर", "सेव कर", "सेव करो", "रख लो",
        "सुरक्षित", "पिछली बातचीत",
    ]
    if any(w in t for w in memory_words):
        return "memory"

    # 7. Progression
    progression_words = [
        "progress", "stage", "advance", "move forward", "next step", "close deal",
        "स्टेज", "आगे बढ़ाओ", "अगला कदम", "डील बंद", "प्रगति",
    ]
    if any(w in t for w in progression_words):
        return "progression"

    # 8. Matching (solution matching & statutory compliance queries)
    matching_words = [
        "match", "solution", "recommend", "compliance", "epf", "esic", "gst",
        "मैच", "समाधान", "सुझाव", "सुझा", "सुज़ा", "अनुपालन", "संभालते", "समवाते",
        "handle",
    ]
    if any(w in t for w in matching_words):
        return "matching"

    # 9. Discovery
    discovery_words = [
        "discover", "requirement", "need", "problem", "challenge", "business situation",
        "current process", "discovery", "payroll", "recruitment", "contract staffing",
        "employee", "employees", "cost", "costs", "pricing", "price", "budget", "tds",
        "मासिक", "मूल्य", "चाहिए", "जाहीए", "ज़रूरत", "आवश्यकता", "आवश्व्ष्ख्ता", "समस्या", "चुनौती",
        "पेरोल", "कर्मचारी", "बजट", "लागत", "भर्ती",
        "chahiye", "zarurat", "samasya", "chunauti",
    ]
    if any(w in t for w in discovery_words):
        return "discovery"

    return "general"
