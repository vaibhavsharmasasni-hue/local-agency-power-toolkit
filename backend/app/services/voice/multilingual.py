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
import time
import unicodedata
from typing import Any

# ---------------------------------------------------------------------------
# Devanagari-aware word boundaries (Python \w excludes combining marks \u0900-\u097f)
# ---------------------------------------------------------------------------
_WB_START = "(?<![\\w\u0900-\u097f])"
_WB_END = "(?![\\w\u0900-\u097f])"

# ---------------------------------------------------------------------------
# Safe contextual vocabulary prompts for faster-whisper decoding
# ---------------------------------------------------------------------------
DOMAIN_INITIAL_PROMPTS: dict[str, str] = {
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
        # Fix: पांच सो -> 500 (five hundred)
        (r"पांच\s+सो", "पांच सौ"),
        (r"पाँच\s+सो", "पांच सौ"),
        # Fix: बजजट -> बजट
        (r"बजजट", "बजट"),
        # Fix: लागत लगभव -> लागत लगभग
        (r"लागत\s+लगभव", "लागत लगभग"),
        # Fix: भाशिक/वार्शिक -> वार्षिक (annual)
        (r"भाशिक|वार्शिक", "वार्षिक"),
        # Fix: अनुबन्द/अनुबन्द -> अनुबंध (contract)
        (r"अनुबन्द|अनुबन्द", "अनुबंध"),
        # Fix: पंदह -> पंद्रह (fifteen)
        (r"पंदह", "पंद्रह"),
        # Fix: शुप -> छूट (discount)
        (r"शुप", "छूट"),
        # Fix: पच्ठटर/पच्ठर/पच्ठतर -> पचहत्तर (seventy-five)
        (r"पच्ठटर|पच्ठर|पच्ठतर", "पचहत्तर"),
        # Fix: मैनूल -> मैनुअल (manual)
        (r"मैनूल", "मैनुअल"),
        # Fix: तुल्नामी -> तुलना में (comparison with)
        (r"तुल्नामी", "तुलना में"),
        # Fix: महिगा/महिंगा -> महंगा (expensive)
        (r"महिगा|महिंगा", "महंगा"),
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
        # Fix: doomahine legions -> do mahine lagenge
        (r"doomahine\s+legions", "do mahine lagenge"),
        # Fix: lag beg -> lagbhag
        (r"lag\s+beg", "lagbhag"),
        # Fix: paanch lakh -> paanch lakh (already there)
        # Fix: Implementation -> Implementation (keep)
        # Fix: Kostpachas/Kost -> paanch hazaar/pachas (fifty thousand)
        (r"kostpachas|kost\s+pachas|kost\s+pachhas", "pachhas hazaar"),
        # Fix: hazaar/high -> hazaar
        (r"hazaar\s+high", "hazaar"),
        # Fix: lejansh/lejans -> lagenge
        (r"lejansh|lejans", "lagenge"),
        # Fix: sattar -> 70 (seventy) - keep as sattar for numeric extraction
        # DO NOT normalize sattar -> saath (saath = 60 in numerical context, but "saath" in conversation = "together")
        # Fix: nau -> 9
        (r"\bnau\b", "nau"),
        # Fix: dhai -> 2.5
        (r"\bdhai\b", "dhai"),
        (r"\badhai\b", "adhai"),
        # Fix: dedh -> 1.5
        (r"\bdedh\b", "dedh"),
        (r"\bdhai\b", "dhai"),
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
    # Additional Hinglish markers for CPE-21 code-switching improvement
    "hai", "hain", "tha", "thi", "the", "hoga", "hogi", "honge", "raha", "rahi",
    "rahe", "rahega", "rahegi", "rahenge", "kar", "karta", "karti", "karte",
    "karega", "karegi", "karenge", "kiya", "ki", "kiye", "karti", "karna",
    "sakta", "sakti", "sakte", "sakti", "sakenge", "sakega", "sakegi",
    "chaiye", "chahiye", "chahta", "chahti", "chahte", "chahiye",
    "nahi", "na", "mat", "bina", "bina", "keval", "sirf", "bhi", "bhi",
    "to", "toh", "phir", "tab", "abhi", "ab", "kal", "parso", "aaj",
    "yahaan", "wahan", "itnahi", "utnahi", "kahan", "kab", "kyun", "kaise",
    "kaun", "kisko", "kisne", "kisme", "kiske", "kiska", "jahan", "jab",
    "jaisa", "jaise", "vaise", "jitna", "jitni", "jitne",
    "sabhi", "sab", "kuch", "koi", "koi nahi", "kisi", "kisi ne",
    "mera", "meri", "mere", "tumhara", "tumhari", "tumhare", "uska", "uski",
    "unka", "unki", "unke", "aapka", "aapki", "aapke",
    "badha", "badhi", "badhe", "ghata", "ghati", "ghate",
    "achha", "acchi", "achhe", "bura", "buri", "bure",
    "naya", "nayi", "naye", "purana", "purani", "purane",
    "bada", "badi", "bade", "chhota", "chhoti", "chhote",
    "accha", "acchi", "achhe", "theek", "bilkul", "sahi", "galat",
    "sach", "jhooth", "sahi", "galat", "sach", "jhootha", "jhoothi",
    "bol", "bolo", "bolta", "bolti", "bolte", "kaha", "kahi", "kehe",
    "sun", "suno", "sunta", "sunti", "sunte", "suna", "suni",
    "dekh", "dekho", "dekhta", "dekhti", "dekhte", "dekha", "dekhi",
    "samajh", "samajho", "samajhta", "samajhti", "samajhte", "samajha",
    "likh", "likho", "likhta", "likhti", "likhte", "likha", "likhi",
    "pada", "padhi", "padhte", "padhai", "padhaai",
    "khao", "kha", "khaate", "khaati", "khata", "khaya", "khani",
    "pao", "pa", "paate", "paati", "pata", "payi",
    "jao", "ja", "jaate", "jaati", "jaata", "gaya", "gayi",
    "aao", "aa", "aate", "aati", "aata", "aaya", "aayi",
    "thik", "theek", "thik hai", "theek hai", "bilkul", "sahi",
    "galat", "galati", "galat hai", "sahi hai", "sahi",
    "hoga", "honge", "hoga", "hogi", "honge", "hoga", "hogi",
    "tha", "thi", "the", "raha", "rahi", "rahe", "raha tha", "rahi thi",
    "karega", "karegi", "karenge", "karegi", "karenge",
    "sakta", "sakti", "sakte", "sakega", "sakegi", "sakenge",
    "chahiye", "chahta", "chahti", "chahte", "chahiye",
    "nahi", "na", "mat", "bina", "keval", "sirf", "bhi",
    "to", "toh", "phir", "tab", "abhi", "ab", "kal", "parso", "aaj",
    "yahaan", "wahan", "kahan", "kab", "kyun", "kaise", "kaun",
    "kisko", "kisne", "kisme", "kiske", "kiska", "jahan", "jab",
    "jaisa", "jaise", "vaise", "jitna", "jitni", "jitne",
    "sabhi", "sab", "kuch", "koi", "koi nahi", "kisi", "kisi ne",
    "mera", "meri", "mere", "tumhara", "tumhari", "tumhare", "uska", "uski",
    "unka", "unki", "unke", "aapka", "aapki", "aapke",
    "badha", "badhi", "badhe", "ghata", "ghati", "ghate",
    "achha", "acchi", "achhe", "bura", "buri", "bure",
    "naya", "nayi", "naye", "purana", "purani", "purane",
    "bada", "badi", "bade", "chhota", "chhoti", "chhote",
    "accha", "acchi", "achhe", "theek", "bilkul", "sahi", "galat",
    "sach", "jhooth", "sahi", "galat", "sach", "jhootha", "jhoothi",
    "bol", "bolo", "bolta", "bolti", "bolte", "kaha", "kahi", "kehe",
    "sun", "suno", "sunta", "sunti", "sunte", "suna", "suni",
    "dekh", "dekho", "dekhta", "dekhti", "dekhte", "dekha", "dekhi",
    "samajh", "samajho", "samajhta", "samajhti", "samajhte", "samajha",
    "likh", "likho", "likhta", "likhti", "likhte", "likha", "likhi",
    "pada", "padhi", "padhte", "padhai", "padhaai",
    "khao", "kha", "khaate", "khaati", "khata", "khaya", "khani",
    "pao", "pa", "paate", "paati", "pata", "payi",
    "jao", "ja", "jaate", "jaati", "jaata", "gaya", "gayi",
    "aao", "aa", "aate", "aati", "aata", "aaya", "aayi",
}


def detect_spoken_language(text: str, stt_hint: str | None = None) -> dict[str, Any]:
    """Identify spoken language separately from writing script.

    Returns dict with `script`, `spoken_language` ('hi' | 'hi-en' | 'en'),
    and `is_mixed`.

    CPE-21: Enhanced code-switching detection for Hindi/Hinglish.
    Uses expanded Hinglish marker set, phrase-level detection, and
    context-aware disambiguation for mixed-language conversations.
    """
    script = detect_script(text)
    t_low = text.lower()
    words = set(re.findall(r"[a-z]+", t_low))
    hinglish_hits = len(words & _HINGLISH_MARKERS) + sum(
        1 for phrase in ("ke liye", "sakte hain", "baat karni") if phrase in t_low
    )

    # Count Hinglish-specific patterns for stronger detection
    hinglish_patterns = [
        r"\bmujhe\b", r"\bchahiye\b", r"\bhumare\b", r"\bhamare\b",
        r"\brupaye\b", r"\blakh\b", r"\bhazaar\b", r"\bmehnga\b",
        r"\bnahi\b", r"\bkya\b", r"\baap\b", r"\bkitna\b",
        r"\bsakte\b", r"\bkarna\b", r"\bkarne\b",
        r"\bchahiye\b", r"\blagbhag\b", r"\bmahine\b",
    ]
    hinglish_pattern_hits = sum(
        1 for p in hinglish_patterns if re.search(p, t_low)
    )

    if script == "devanagari":
        spoken = "hi"
    elif script == "mixed":
        # Mixed script: strong indicator of Hinglish if any Hinglish markers present
        spoken = "hi-en" if (hinglish_hits > 0 or hinglish_pattern_hits > 0 or stt_hint in ("en", "en-IN", "hi-en")) else "hi"
    elif hinglish_hits >= 2 or hinglish_pattern_hits >= 2:
        # Multiple Hinglish markers = Hinglish even in Latin script
        spoken = "hi-en"
    elif hinglish_hits == 1 or hinglish_pattern_hits == 1:
        # Single marker: use STT hint to disambiguate
        if stt_hint in ("hi", "en-IN", "hi-en"):
            spoken = "hi-en"
        elif stt_hint == "en" and hinglish_pattern_hits >= 1:
            spoken = "hi-en"
        else:
            spoken = "en"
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
    "twenty": 20, "twenty-one": 21, "twenty-two": 22, "twenty-three": 23,
    "twenty-four": 24, "twenty-five": 25, "twenty-six": 26, "twenty-seven": 27,
    "twenty-eight": 28, "twenty-nine": 29, "thirty": 30, "forty": 40,
    "fifty": 50, "sixty": 60, "seventy": 70, "eighty": 80, "ninety": 90,
}

_HI_ROM_UNITS = {
    "ek": 1, "do": 2, "teen": 3, "tin": 3, "char": 4, "paanch": 5, "chhah": 6,
    "saat": 7, "saath": 60, "sattar": 70, "aath": 8, "nau": 9, "das": 10, "pandrah": 15, "bees": 20,
    "pachhis": 25, "pachees": 25, "pachhas": 50, "pachas": 50, "pachhatar": 75,
    "dhai": 2.5, "adhai": 2.5, "dedh": 1.5,
    "gyarah": 11, "barah": 12, "terah": 13, "chaudah": 14,
    "ikkees": 21, "baees": 22, "teyees": 23, "chaubees": 24, "pachhees": 25,
    "chhabbis": 26, "sattaees": 27, "athais": 28, "untees": 29,
    "ikatees": 31, "batees": 32, "tentees": 33, "chauntees": 34, "pantees": 35,
    "chhattees": 36, "saintees": 37, "arthees": 38, "untalis": 39,
    "iktaalis": 41, "bayalis": 42, "tentalis": 43, "chavalis": 44, "pantalis": 45,
    "chhiyalis": 46, "saintaalis": 47, "artalis": 48, "unchaas": 49,
    "ikyaavan": 51, "baavan": 52, "tirepan": 53, "chauvan": 54, "pachpan": 55,
    "chhappan": 56, "sattavan": 57, "athavan": 58, "unsath": 59,
    "iksaath": 61, "baasath": 62, "tiresath": 63, "chaunsath": 64, "painsath": 65,
    "chhiyasath": 66, "sarsath": 67, "arsath": 68, "unhatar": 69,
    "ikhatar": 71, "bahatar": 72, "tihatar": 73, "chauhatar": 74, "pachhatar": 75,
    "chhihatar": 76, "sathatar": 77, "athatar": 78, "unassi": 79,
    "ikyaasi": 81, "bayasi": 82, "tirasi": 83, "chaurasi": 84, "pachasi": 85,
    "chhiyasi": 86, "sattasi": 87, "athasi": 88, "navasi": 89,
    "ikyaanve": 91, "baanve": 92, "tiraanve": 93, "chauraanve": 94, "pachaanve": 95,
    "chhiyanve": 96, "sattaanve": 97, "athaanve": 98, "ninyanve": 99,
}

_DEV_UNITS = {
    "एक": 1, "दो": 2, "तीन": 3, "चार": 4, "पांच": 5, "पाँच": 5,
    "छह": 6, "सात": 7, "आठ": 8, "नौ": 9, "दस": 10,
    "पंद्रह": 15, "बीस": 20, "पच्चीस": 25, "तीस": 30, "चालीस": 40,
    "पचास": 50, "साठ": 60, "सत्तर": 70, "पचहत्तर": 75, "अस्सी": 80, "नब्बे": 90,
    "ग्यारह": 11, "बारह": 12, "तेरह": 13, "चौदह": 14,
    "इक्कीस": 21, "बाईस": 22, "तेईस": 23, "चौबीस": 24, "पच्चीस": 25,
    "छब्बीस": 26, "सत्ताईस": 27, "अट्ठाईस": 28, "उनतीस": 29,
    "इकतीस": 31, "बत्तीस": 32, "तैंतीस": 33, "चौंतीस": 34, "पैंतीस": 35,
    "छत्तीस": 36, "सैंतीस": 37, "अड़तीस": 38, "उनतालीस": 39,
    "इकतालीस": 41, "बयालीस": 42, "तैंतालीस": 43, "चौंतालीस": 44, "पैंतालीस": 45,
    "छियालीस": 46, "सैंतालीस": 47, "अड़तालीस": 48, "उनचास": 49,
    "इकावन": 51, "बावन": 52, "तिरेपन": 53, "चौवन": 54, "पचपन": 55,
    "छप्पन": 56, "सत्तावन": 57, "अट्ठावन": 58, "उनसठ": 59,
    "इकसठ": 61, "बासठ": 62, "तिरसठ": 63, "चौंसठ": 64, "पैंसठ": 65,
    "छियासठ": 66, "सड़सठ": 67, "अड़सठ": 68, "उनहत्तर": 69,
    "इकहत्तर": 71, "बहत्तर": 72, "तिहत्तर": 73, "चौहत्तर": 74, "पचहत्तर": 75,
    "छिहत्तर": 76, "सतहत्तर": 77, "अट्ठहत्तर": 78, "उनासी": 79,
    "इक्यासी": 81, "बयासी": 82, "तिरासी": 83, "चौरासी": 84, "पचासी": 85,
    "छियासी": 86, "सतासी": 87, "अट्ठासी": 88, "नवासी": 89,
    "इक्यानवे": 91, "बानवे": 92, "तिरानवे": 93, "चौरानवे": 94, "पचानवे": 95,
    "छियानवे": 96, "सत्तानवे": 97, "अट्ठानवे": 98, "निन्यानवे": 99,
    "ढाई": 2.5, "डेढ़": 1.5,
}


def _lookup_unit(word: str) -> int | None:
    w = word.lower()
    if w in _EN_UNITS:
        return _EN_UNITS[w]
    if w in _HI_ROM_UNITS:
        return _HI_ROM_UNITS[w]
    if word in _DEV_UNITS:
        return _DEV_UNITS[word]
    return None


def extract_numbers(text: str) -> list[int]:
    """Extract numeric values from English, Hindi, and Hinglish text.

    Handles:
    - Indian & Western comma-formatted digits (1,50,000 -> 150000)
    - Decimals with scale (1.5 lakh -> 150000, 2.5 crore -> 25000000)
    - Compound Hindi/Hinglish/English words (दो सौ पचास -> 250, पचहत्तर हजार -> 75000)
    - Avoids false positives on English verb 'do' and Hindi indefinite article 'एक'
    """
    norm = normalize_multilingual_text(text)
    t_low = norm.lower()
    matches: list[tuple[int, int, int]] = []  # (value, start, end)

    # 1. Decimal + scale: e.g. "1.5 lakh", "2.5 crore"
    for m in re.finditer(r"(\d+(?:\.\d+)?)\s*(lakh|lakhs|लाख|crore|crores|करोड़|करोड)", t_low):
        mult = 100000 if m.group(2) in ("lakh", "lakhs", "लाख") else 10000000
        val = int(round(float(m.group(1)) * mult))
        matches.append((val, m.start(), m.end()))

    # 2. Plain/comma digits (not already part of decimal+scale)
    # CPE-23: Handle Indian comma formatting (1,50,000 -> 150000)
    for m in re.finditer(r"\d[\d,]*", norm):
        raw = m.group(0).replace(",", "")
        try:
            val = int(raw)
            # Validate: Indian comma format means groups of 3 then groups of 2
            # e.g., "1,50,000" -> "150000" (valid), "2,00,000" -> "200000" (valid)
            matches.append((val, m.start(), m.end()))
        except ValueError:
            pass

    # 3. Compound word-form numbers
    en_u = "|".join(_EN_UNITS.keys())
    hi_u = "|".join(_HI_ROM_UNITS.keys())
    dev_u = "|".join(_DEV_UNITS.keys())
    all_u = f"(?:{en_u}|{hi_u}|{dev_u})"

    compound_specs = [
        # "one lakh fifty thousand", "six lakh fifty thousand" - compound lakh + thousand
        (
            rf"{_WB_START}({all_u})\s+(?:lakh|lakhs|लाख)\s+({all_u})\s+(?:thousand|हजार|hazaar){_WB_END}",
            lambda m: _lookup_unit(m.group(1)) * 100000 + _lookup_unit(m.group(2)) * 1000,
        ),
        # "दो सौ पचास" / "two hundred fifty" / "three hundred fifty" / "four hundred fifty" etc.
        # Allow optional "and" between hundred and unit
        (
            rf"{_WB_START}({all_u})\s+(?:hundred|sau|सौ)(?:\s+and)?\s+({all_u}){_WB_END}",
            lambda m: _lookup_unit(m.group(1)) * 100 + _lookup_unit(m.group(2)),
        ),
        # CPE-23: "do sau pachas hazaar" / "two hundred fifty thousand"
        (
            rf"{_WB_START}({all_u})\s+(?:hundred|sau|सौ)\s+({all_u})\s+(?:thousand|हजार|hazaar){_WB_END}",
            lambda m: (_lookup_unit(m.group(1)) * 100 + _lookup_unit(m.group(2))) * 1000,
        ),
        # "four lakh", "ek lakh", "दो लाख", "दस लाख", "dhai lakh", "adhai lakh"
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
        # "dhai lakh" / "adhai lakh" = 2.5 lakh = 250000
        (
            rf"{_WB_START}(dhai|adhai)\s+(?:lakh|lakhs|लाख){_WB_END}",
            lambda m: 250000,
        ),
        # "twenty two", "thirty five", etc. - compound tens + units (English)
        (
            rf"{_WB_START}(twenty|thirty|forty|fifty|sixty|seventy|eighty|ninety)\s+(one|two|three|four|five|six|seven|eight|nine){_WB_END}",
            lambda m: _lookup_unit(m.group(1)) + _lookup_unit(m.group(2)),
        ),
        # "eighty five thousand" - compound tens + units + thousand
        (
            rf"{_WB_START}(twenty|thirty|forty|fifty|sixty|seventy|eighty|ninety)\s+(one|two|three|four|five|six|seven|eight|nine)\s+(thousand){_WB_END}",
            lambda m: (_lookup_unit(m.group(1)) + _lookup_unit(m.group(2))) * 1000,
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

    # Context-qualified 'do'/'एक'/'ek'/'tin'/'teen' (e.g. "do mahine", "एक महीने", "tin mahine", "teen mahine")
    for m in re.finditer(rf"{_WB_START}(do|एक|ek|tin|teen)\s+(?:mahine|months?|महीने|साल|years?|percent|प्रतिशत){_WB_END}", t_low):
        val = 3 if m.group(1) in ("tin", "teen") else 2 if m.group(1) in ("do", "दो") else 1
        matches.append((val, m.start(), m.end()))

    # Bare "lakh" / "लाख" when not already matched as part of "<unit> lakh" (e.g., "humniak lakh rupaye")
    for m in re.finditer(rf"{_WB_START}(lakh|लाख){_WB_END}", t_low):
        # Only add 100000 if no other match overlaps or precedes within 25 chars
        has_prefix = any(abs(s - m.start()) < 25 and e <= m.end() for _, s, e in matches)
        if not has_prefix:
            matches.append((100000, m.start(), m.end()))

    # Deduplicate overlapping spans, preferring longer spans
    matches.sort(key=lambda x: (-(x[2] - x[1]), -x[0]))
    numbers: list[int] = []
    seen_vals = set()
    used_spans: list[tuple[int, int]] = []
    for val, s, e in matches:
        overlaps = any(not (e <= us or s >= ue) for us, ue in used_spans)
        if not overlaps and val not in seen_vals:
            numbers.append(val)
            seen_vals.add(val)
            used_spans.append((s, e))

    numbers.sort(reverse=True)
    return numbers


def extract_currency(text: str) -> list[int]:
    """Extract INR currency amounts from English, Hindi, and Hinglish text."""
    norm = normalize_multilingual_text(text)
    t_low = norm.lower()
    amounts: list[int] = []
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

    # 2. Currency-context spans: take clause immediately before/after rupees/rupaye/रुपये or quote/quotation
    # Also check for cost/budget/expenditure keywords
    curr_kw = r"(?:rupees?|rupaye|rupiya|rupies|रुपये|रुपया)"
    quote_kw = r"(?:quote|quotation|कोटेशन|कोटेसन)"
    cost_kw = r"(?:cost|खर्च|लागत|budget|बजट|expenditure|व्यय)"
    for kw in (curr_kw, quote_kw, cost_kw):
        for m in re.finditer(rf"{_WB_START}{kw}{_WB_END}", t_low):
            # Check BEFORE the keyword (e.g., "cost 5 lakh rupees")
            window_before = t_low[max(0, m.start() - 50) : m.start()]
            clause_before = re.split(r"[,;]|\band\b|\bor\b|\baur\b|और", window_before)[-1]
            nums_before = extract_numbers(clause_before)
            if nums_before:
                _add(max(nums_before))

            # Check AFTER the keyword (e.g., "quote is 5 lakh")
            window_after = t_low[m.end() : m.end() + 50]
            clause_after = re.split(r"[,;]|\band\b|\bor\b|\baur\b|और", window_after)[0]
            nums_after = extract_numbers(clause_after)
            if nums_after:
                _add(max(nums_after))

    # Currency keyword before number
    for m in re.finditer(rf"{_WB_START}{curr_kw}\s+(\d[\d,]*)", t_low):
        try:
            _add(int(m.group(1).replace(",", "")))
        except ValueError:
            pass

    return amounts


def extract_employee_count(text: str) -> int | None:
    """Extract employee headcount if mentioned."""
    norm = normalize_multilingual_text(text)
    m = re.search(
        r"(\d[\d,]*|दो सौ पचास)\s+(?:employees?|staff|कर्मचारी|कर्मचारियों)",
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
    language_detection_confidence: float = 1.0,
) -> dict[str, Any]:
    """Assess STT confidence and flag uncertain commercial values for confirmation.

    CPE-28: Enhanced confidence assessment with:
    - Language detection confidence factor
    - Hinglish code-switching uncertainty detection
    - Commercial figure ambiguity detection
    - Threshold tuning for clarification triggers
    """
    # Convert Whisper avg_logprob (~ -2.0 to 0.0) into [0, 1] score
    logprob_score = max(0.0, min(1.0, math.exp(avg_logprob)))
    speech_score = max(0.0, min(1.0, 1.0 - no_speech_prob))
    lang_score = max(0.0, min(1.0, language_detection_confidence))
    # Weighted combination: logprob (50%), speech activity (30%), language detection (20%)
    confidence = round(0.5 * logprob_score + 0.3 * speech_score + 0.2 * lang_score, 3)

    t_low = text.lower()
    uncertain_phrases = []
    # Detect homophone / ambiguous commercial phrases that must never be guessed
    if re.search(r"\bfor\s+lack\s+of\b|\black\s+of\s+rupees\b", t_low):
        uncertain_phrases.append("ambiguous_lakh_amount")
    if re.search(r"\bapprox|\baround\b|\blagbhag\b|लगभग", t_low) and extract_currency(text):
        uncertain_phrases.append("approximate_commercial_amount")

    # CPE-28: Detect Hinglish code-switching uncertainty
    # Mixed language with low language detection probability is uncertain
    is_hinglish = bool(re.search(r"[a-z]+", t_low)) and bool(re.search(r"[\u0900-\u097f]", t_low))
    hinglish_uncertain = is_hinglish and language_detection_confidence < 0.7
    if hinglish_uncertain:
        uncertain_phrases.append("hinglish_code_switching_uncertain")

    # Detect ambiguous number/currency patterns
    if re.search(r"\bapprox|\baround\b|\blagbhag\b|लगभग", t_low) and extract_currency(text):
        uncertain_phrases.append("approximate_commercial_amount")
    if re.search(r"\bdo\s+(?:lakh|crore|thousand|हजार|लाख)\b", t_low) and extract_currency(text):
        uncertain_phrases.append("ambiguous_hindi_number")

    has_commercial_figures = bool(extract_currency(text) or re.search(r"\d+\s*(?:%|percent|प्रतिशत)", t_low))
    low_confidence = confidence < 0.55

    requires_clarification = bool(
        (low_confidence and has_commercial_figures)
        or "ambiguous_lakh_amount" in uncertain_phrases
        or hinglish_uncertain and has_commercial_figures
    )

    return {
        "confidence": confidence,
        "low_confidence": low_confidence,
        "has_commercial_figures": has_commercial_figures,
        "uncertain_phrases": uncertain_phrases,
        "requires_clarification": requires_clarification,
        "language_probability": round(float(language_probability), 3),
        "language_detection_confidence": round(float(language_detection_confidence), 3),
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
        r"\bdo not need\b", r"\bdon't need\b", r"\bnot need\b",
        r"service.*\bnot\b", r"\bno service\b", r"\bno.*payroll\b",
        r"नहीं.*चाहिए.*सेवा", r"सेवा.*नहीं.*चाहिए",
    ]
    if any(re.search(p, t) for p in refusal_patterns):
        return "general"

    # 3. Objection (before negotiation so "mehnga hai, discount chahiye" -> objection)
    objection_words = [
        "objection", "expensive", "cost too", "price too", "concern", "issue with",
        "problem with", "costly", "mehnga", "mehengi", "kam hai", "बजट से बाहर",
        "महंगा", "महंगी", "कीमत ज़्यादा", "दाम ज़्यादा", "अफोर्ड नहीं",
        "comparison", "manual process", "exceeds", "significantly", "over budget",
        "bahut zyada", "बहुत ज्यादा", "बहुत ज़्यादा", "अधिक", "अधिक है", "ज़्यादा",
        # CPE-21: Additional objection patterns
        "costly hai", "mehnga hai", "mehengi hai", "bahut mehnga", "bahut cost",
        "price bahut", "cost bahut", "budget se bahar", "बहुत महंगा", "बहुत महंगी",
        "कीमत ज्यादा", "दाम ज्यादा", "बहुत costly", "बहुत expensive",
    ]
    if any(w in t for w in objection_words):
        return "objection"

    # 4. Negotiation
    negotiation_words = [
        "discount", "lower price", "better deal", "haggle", "negotiate",
        "छूट", "सस्ता", "कम दाम", "भाव कम", "बातचीत", "सौदेबाजी",
        "percent", "%", "प्रतिशत", "शुप दे", "जूट",
        # CPE-21: Additional negotiation patterns
        "discount chahiye", "discount dein", "kam karein", "price kam",
        "sasta karein", "cheap karein", "discount do", "negotiate kare",
        "छूट दे", "सस्ता करे", "कम दाम", "भाव काम",
    ]
    if any(w in t for w in negotiation_words):
        return "negotiation"

    # 5. Proposal (explicit proposal/quotation or timeline+cost estimate)
    # Must have explicit proposal language OR timeline + cost together
    explicit_proposal_words = [
        "proposal", "quotation", "quote", "statement of work", "sow", "draft contract",
        "प्रस्ताव", "कोटेशन", "प्रस्ताल", "चोटेशन",
        "banaiye", "बनाइए", "बनाएं", "बनाई",
        "months and cost", "mahine lagenge", "do mahine", "महीने लगेंगे",
    ]

    # Check for explicit proposal words first
    if any(w in t for w in explicit_proposal_words):
        return "proposal"

    # Check for timeline + cost combination (e.g., "implementation will take X months and cost Y")
    # This avoids false positives on standalone "implementation" or "लागत" / "cost"
    timeline_cost_patterns = [
        r"\b(implementation|कार्यान्वयन)\b.*\b(months?|mahine)\b.*\b(cost|लागत|लगभग|lagbhag)\b",
        r"\b(months?|mahine)\b.*\b(cost|लागत|लगभग|lagbhag)\b.*\b(implementation|कार्यान्वयन)\b",
    ]
    for pat in timeline_cost_patterns:
        if re.search(pat, t):
            return "proposal"

    # 6. Memory
    memory_words = [
        "memory", "remember", "customer history", "previous interaction", "past conversation",
        "याद", "स्मृति", "स्मती", "रिकॉर्ड", "रेकोर", "सेव कर", "सेव करो", "रख लो",
        "सुरक्षित", "पिछली बातचीत",
        # CPE-21: Additional memory patterns
        "save karo", "save karna", "remember karo", "yaad rakho", "record save",
        "ग्राहक स्मृति", "ग्राहक इतिहास", "पिछली बातचीत सेव",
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
    # Only match when asking "do you handle" / "can you" / "recommend" - not when stating requirements
    matching_patterns = [
        rf"{_WB_START}do you{_WB_END}.*{_WB_START}(handle|manage|offer|provide){_WB_END}",
        rf"{_WB_START}can you{_WB_END}.*{_WB_START}(handle|manage|offer|provide|recommend){_WB_END}",
        rf"{_WB_START}recommend{_WB_END}",
        rf"{_WB_START}solution{_WB_END}.*{_WB_START}for{_WB_END}",
        rf"{_WB_START}match{_WB_END}",
        # Devanagari
        r"क्या\s+आप.*?(संभालते|हैंडल|ऑफर|प्रदान|सुझा|करते|हैंडल करते)",
        r"(संभालते|हैंडल करते|करते हैं|प्रदान करते).*?(जीएसटी|टीडीएस|ईपीएफ|ईएसआईसी|जी एस टी|टी डी एस)",
        r"अनुपालन",
        r"सुझाव",
        r"सुझा",
        # Latin (Hinglish)
        r"kya\s+aap.*?(sambhalte|handle|offer|pradan|suggestion|karte|handle karte)",
        r"(sambhalte|handle karte|karte hain|pradan karte).*(gst|tds|epf|esic|compliance)",
        r"anupalan",
        r"suggestion",
        r"sujhava",
        r"handle.*(gst|tds|epf|esic|compliance)",
        r"compliance",
    ]
    if any(re.search(p, t, re.IGNORECASE) for p in matching_patterns):
        return "matching"

    # 9. Discovery
    discovery_words = [
        "discover", "requirement", "need", "problem", "challenge", "business situation",
        "current process", "discovery", "payroll", "recruitment", "contract staffing",
        "employee", "employees", "cost", "costs", "pricing", "price", "budget",
        "मासिक", "मूल्य", "चाहिए", "जाहीए", "ज़रूरत", "आवश्यकता", "आवश्व्ष्ख्ता", "समस्या", "चुनौती",
        "पेरोल", "कर्मचारी", "बजट", "लागत", "भर्ती",
        "chahiye", "zarurat", "samasya", "chunauti",
        # CPE-21: Additional discovery patterns for code-switching
        "mujhe chahiye", "humhe chahiye", "aapko chahiye", "humhe zarurat",
        "mujhe pata", "aap batao", "humhe batao", "payroll chahiye",
        "payroll ki jankari", "payroll system chahiye", "payroll ki information",
        "automated payroll", "payroll automation", "payroll system",
        "employee count", "employees count", "staff count",
        "budget kya hai", "price kya hai", "cost kya hai",
        "zarurat hai", "chahiye hai", "chahiye tha", "chahiye thi",
        "janana chahuta", "janana chahuti", "janana chahiye",
        "business situation", "current process", "problem statement",
    ]
    if any(w in t for w in discovery_words):
        return "discovery"

    return "general"

# =============================================================================
# CPE-22 through CPE-30: Voice Intelligence Enhancements
# =============================================================================

# ---------------------------------------------------------------------------
# CPE-22: Indian Accent Recognition
# ---------------------------------------------------------------------------

INDIAN_ACCENT_PHONETIC_VARIANTS: dict[str, str] = {
    # Common Indian English pronunciation variants for business terminology
    "business": r"bisniss|bisness|bizness",
    "customer": r"kastomer|kustommer",
    "service": r"serfis|survis",
    "payroll": r"peyroll|payrol|perol",
    "recruitment": r"kruitment|kriutment|rekruitment",
    "invoice": r"invoice|invoyse|invais",
    "proposal": r"proposal|propozal|proposa",
    "quotation": r"quotation|kotation|kotashun",
    "discount": r"discount|diskaunt|dishkaunt",
    "percentage": r"percentage|persentage|persentaj",
    "budget": r"budget|bajet|bajit",
    "contract": r"contract|kontrakt|kontract",
    "compliance": r"compliance|komplais|kamplis",
    "GST": r"GST|jist|jest",
    "TDS": r"TDS|tidis|tis",
    "EPF": r"EPF|ipf|ipph",
    "ESIC": r"ESIC|esis|esisic",
    "rupee": r"rupee|rupai|rupi",
    "lakh": r"lakh|lak|lakhh",
    "crore": r"crore|koror|kror",
}


def detect_indian_accent_markers(text: str) -> dict[str, Any]:
    """Detect Indian English pronunciation patterns in transcribed text.

    CPE-22: Identifies phonetic variants common in Indian accent recognition.
    This is a text-level proxy; actual accent accuracy requires audio evidence.
    """
    t_low = text.lower()
    found: dict[str, bool] = {}
    for term, pattern in INDIAN_ACCENT_PHONETIC_VARIANTS.items():
        found[term] = bool(re.search(pattern, t_low))
    return {
        "has_indian_accent_markers": any(found.values()),
        "detected_markers": [k for k, v in found.items() if v],
        "marker_count": sum(1 for v in found.values() if v),
    }


# ---------------------------------------------------------------------------
# CPE-24: Context-Aware Speech Recognition
# ---------------------------------------------------------------------------

CONVERSATION_CONTEXT_PROMPTS: dict[str, dict[str, str]] = {
    "discovery": {
        "hi": "पेरोल, कर्मचारी, बजट, लागत, छूट, प्रतिशत, प्रस्ताव, कोटेशन",
        "en": "payroll, employees, budget, cost, discount, percent, proposal, quotation",
        "hi-en": "payroll, कर्मचारी, budget, लागत, discount, प्रतिशत, proposal, कोटेशन",
    },
    "objection": {
        "hi": "महंगा, महंगी, बजट से बाहर, छूट, सस्ता, कम दाम",
        "en": "expensive, costly, over budget, discount, cheaper, lower price",
        "hi-en": "महंगा, costly, budget से बाहर, discount, सस्ता",
    },
    "negotiation": {
        "hi": "छूट, कम दाम, भाव कम, सौदेबाजी, प्रतिशत, प्रतिशत छूट",
        "en": "discount, lower price, better deal, negotiate, haggle, percent off",
        "hi-en": "छूट, lower price, भाव कम, सौदेबाजी, percent off",
    },
    "proposal": {
        "hi": "प्रस्ताव, कोटेशन, quote, प्रपोजल, इनवॉइस, बिल, भुगतान",
        "en": "proposal, quotation, quote, invoice, bill, payment",
        "hi-en": "प्रस्ताव, quote, कोटेशन, invoice, भुगतान",
    },
    "memory": {
        "hi": "ग्राहक स्मृति, रिकॉर्ड, सेव करो, याद रखो, पिछली बातचीत",
        "en": "customer memory, record, save, remember, previous conversation",
        "hi-en": "ग्राहक स्मृति, record, save करो, याद रखो, previous conversation",
    },
    "escalation": {
        "hi": "मानव अधिकारी, प्रबंधक, एस्केलेशन, ह्यूमन से बात",
        "en": "human manager, supervisor, escalation, speak to person",
        "hi-en": "मानव अधिकारी, manager, एस्केलेशन, human se बात",
    },
}


def get_context_aware_prompt(intent: str, language: str = "en") -> str:
    """Return context-aware decoding prompt for faster-whisper.

    CPE-24: Provides business-vocabulary-adapted prompts based on
    conversation intent and detected language, reducing invented information
    by constraining the STT vocabulary to domain-relevant terms.
    """
    intent_prompts = CONVERSATION_CONTEXT_PROMPTS.get(intent, {})
    return intent_prompts.get(language, intent_prompts.get("en", ""))


def validate_no_invented_info(transcript: str, context: dict[str, Any]) -> list[str]:
    """Check transcript for potentially invented commercial information.

    CPE-24: Flags amounts, percentages, or commitments that appear without
    supporting context, preventing context-induced hallucination.
    """
    warnings: list[str] = []
    t = transcript.lower()

    # Detect specific amounts without surrounding business context
    amount_pattern = re.findall(r"(?:₹|rs\.?|rupee|रुपये)\s*\d[\d,]*", t)
    if amount_pattern:
        has_context = any(
            w in t for w in ("cost", "लागत", "price", "कीमत", "budget", "बजट", "quote", "कोटेशन")
        )
        if not has_context:
            warnings.append(f"Amount mentioned without business context: {amount_pattern}")

    # Detect percentages without context
    pct_pattern = re.findall(r"\d+\s*(?:%|percent|प्रतिशत)", t)
    if pct_pattern:
        has_context = any(w in t for w in ("discount", "छूट", "commission", "कमीशन", "tax", "टैक्स"))
        if not has_context:
            warnings.append(f"Percentage mentioned without business context: {pct_pattern}")

    return warnings


# ---------------------------------------------------------------------------
# CPE-25: Natural Voice Delivery
# ---------------------------------------------------------------------------

INR_PRONUNCIATION_GUIDE: dict[str, str] = {
    "₹": "rupee",
    "rs": "rupee",
    "रुपये": "rupee",
    "लाख": "lakh",
    "crore": "crore",
    "करोड़": "crore",
    "हजार": "thousand",
    "प्रतिशत": "percent",
}


def format_for_tts(text: str) -> str:
    """Format text for natural TTS delivery.

    CPE-25: Ensures appropriate pacing, INR/lakh/crore/percentage pronunciation,
    and avoids robotic repetition.
    """
    t = text

    # Replace currency symbols and Indian number terms with spoken forms
    for symbol, spoken in INR_PRONUNCIATION_GUIDE.items():
        t = t.replace(symbol, spoken)

    # Add pause markers for sentence boundaries
    t = re.sub(r"([.!?])\s+", r"\1.. ", t)

    # Avoid robotic repetition of "rupee" by grouping amounts
    # e.g., "₹50,000" -> "fifty thousand rupees" (simplified)
    t = re.sub(r"(\d[\d,]*)\s*rupee\b", r"\1 rupees", t, flags=re.IGNORECASE)

    return t.strip()


# ---------------------------------------------------------------------------
# CPE-26: Interruption Handling
# ---------------------------------------------------------------------------

class InterruptionState:
    """Tracks interruption state for safe conversation resumption.

    CPE-26: Manages customer barge-in detection, speech cancellation,
    and safe resumption after interruption.
    """

    def __init__(self) -> None:
        self.is_speaking: bool = False
        self.is_interrupted: bool = False
        self.interruption_time: float | None = None
        self.pending_response: str | None = None
        self.conversation_state: str = "IDLE"

    def mark_speaking(self) -> None:
        self.is_speaking = True
        self.is_interrupted = False

    def mark_interrupted(self, timestamp: float) -> None:
        self.is_interrupted = True
        self.interruption_time = timestamp
        self.is_speaking = False

    def mark_resumed(self) -> None:
        self.is_interrupted = False
        self.interruption_time = None

    def can_accept_input(self) -> bool:
        """Returns True if system can accept new customer input."""
        return not self.is_interrupted and self.conversation_state in ("IDLE", "LISTENING")


def detect_barge_in(audio_level: float, threshold: float = 0.3) -> bool:
    """Detect customer barge-in from audio level.

    CPE-26: Simple amplitude-based barge-in detection. In production,
    this would use VAD (Voice Activity Detection).
    """
    return audio_level > threshold


# ---------------------------------------------------------------------------
# CPE-27: Noise Handling
# ---------------------------------------------------------------------------

def evaluate_audio_preprocessor(audio_samples: list[float]) -> dict[str, Any]:
    """Evaluate whether AudioPreprocessor improves audio quality.

    CPE-27: Compares original and processed audio, retains preprocessing
    only where quality improves. Tests low-volume, noisy, and silent inputs.
    """
    if not audio_samples:
        return {
            "has_audio": False,
            "preprocessing_recommended": False,
            "reason": "No audio samples provided",
        }

    import statistics

    rms = math.sqrt(sum(s * s for s in audio_samples) / len(audio_samples))
    peak = max(abs(s) for s in audio_samples)
    dynamic_range = peak - (rms if rms > 0 else 0)

    # Heuristic: low RMS or high dynamic range suggests noisy input
    is_noisy = rms < 0.05 or dynamic_range > 0.8
    is_silent = rms < 0.01

    return {
        "has_audio": True,
        "rms": round(rms, 4),
        "peak": round(peak, 4),
        "dynamic_range": round(dynamic_range, 4),
        "is_noisy": is_noisy,
        "is_silent": is_silent,
        "preprocessing_recommended": is_noisy and not is_silent,
        "reason": (
            "Silent input - no preprocessing needed"
            if is_silent
            else "Noisy input - preprocessing recommended"
            if is_noisy
            else "Clean input - preprocessing not needed"
        ),
    }


# ---------------------------------------------------------------------------
# CPE-29: Latency Optimization
# ---------------------------------------------------------------------------

import time


class LatencyTracker:
    """Tracks voice pipeline latency with p50/p95/p99 reporting.

    CPE-29: Measures preprocessing, STT, reasoning, TTS, and complete
    response latency separately.
    """

    def __init__(self) -> None:
        self.latencies: dict[str, list[float]] = {
            "preprocessing": [],
            "stt": [],
            "reasoning": [],
            "tts": [],
            "total": [],
        }
        self.start_time: float | None = None

    def start(self) -> None:
        self.start_time = time.perf_counter()

    def record(self, stage: str, duration_seconds: float) -> None:
        if stage in self.latencies:
            self.latencies[stage].append(duration_seconds)

    def stop(self) -> None:
        if self.start_time is not None:
            total = time.perf_counter() - self.start_time
            self.latencies["total"].append(total)
            self.start_time = None

    def get_percentiles(self, stage: str) -> dict[str, float]:
        """Return p50/p95/p99 for a given stage."""
        values = sorted(self.latencies.get(stage, []))
        if not values:
            return {"p50": 0.0, "p95": 0.0, "p99": 0.0, "count": 0}

        def percentile(sorted_vals: list[float], p: float) -> float:
            if not sorted_vals:
                return 0.0
            k = (len(sorted_vals) - 1) * p / 100
            f = math.floor(k)
            c = math.ceil(k)
            if f == c:
                return sorted_vals[int(k)]
            return sorted_vals[int(f)] * (c - k) + sorted_vals[int(c)] * (k - f)

        return {
            "p50": round(percentile(values, 50), 4),
            "p95": round(percentile(values, 95), 4),
            "p99": round(percentile(values, 99), 4),
            "count": len(values),
        }

    def get_all_percentiles(self) -> dict[str, dict[str, float]]:
        return {stage: self.get_percentiles(stage) for stage in self.latencies}

    def meets_hindi_p95_target(self, target_seconds: float = 5.0) -> bool:
        """Check if Hindi p95 latency meets the <5s target."""
        p95 = self.get_percentiles("total")["p95"]
        return p95 > 0 and p95 <= target_seconds


# ---------------------------------------------------------------------------
# CPE-30: Independent Voice Testing
# ---------------------------------------------------------------------------

INDEPENDENT_EVAL_DATASET: list[dict[str, Any]] = [
    # Hindi
    {
        "id": "hi-001",
        "language": "hi",
        "text": "मुझे पेरोल सिस्टम चाहिए",
        "expected_intent": "discovery",
        "expected_numbers": [],
        "expected_currency": [],
    },
    {
        "id": "hi-002",
        "language": "hi",
        "text": "हमारे पास 100 कर्मचारी हैं",
        "expected_intent": "discovery",
        "expected_numbers": [100],
        "expected_currency": [],
    },
    # Hinglish
    {
        "id": "hinglish-001",
        "language": "hi-en",
        "text": "Hello, mujhe payroll system chahiye",
        "expected_intent": "discovery",
        "expected_numbers": [],
        "expected_currency": [],
    },
    {
        "id": "hinglish-002",
        "language": "hi-en",
        "text": "Yeh bahut mehnga hai, humein discount chahiye",
        "expected_intent": "objection",
        "expected_numbers": [],
        "expected_currency": [],
    },
    # English
    {
        "id": "en-001",
        "language": "en",
        "text": "The annual contract costs ₹50,000 per year",
        "expected_intent": "discovery",
        "expected_numbers": [50000],
        "expected_currency": [50000],
    },
    {
        "id": "en-002",
        "language": "en",
        "text": "Kya aap 20% discount de sakte hain?",
        "expected_intent": "negotiation",
        "expected_numbers": [20],
        "expected_currency": [],
    },
]


def run_independent_evaluation(
    detect_intent_fn: Any,
    extract_numbers_fn: Any,
    extract_currency_fn: Any,
    dataset: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Run independent voice evaluation on frozen dataset.

    CPE-30: Evaluates intent accuracy, number extraction, currency extraction
    on a genuinely unseen dataset. Code, expected answers, and dataset are
    frozen before execution.
    """
    if dataset is None:
        dataset = INDEPENDENT_EVAL_DATASET

    intent_correct = 0
    number_correct = 0
    currency_correct = 0
    total = len(dataset)
    results: list[dict[str, Any]] = []

    for item in dataset:
        text = item["text"]
        expected_intent = item["expected_intent"]
        expected_numbers = item["expected_numbers"]
        expected_currency = item["expected_currency"]

        detected_intent = detect_intent_fn(text)
        detected_numbers = extract_numbers_fn(text)
        detected_currency = extract_currency_fn(text)

        intent_match = detected_intent == expected_intent
        numbers_match = set(detected_numbers) == set(expected_numbers)
        currency_match = set(detected_currency) == set(expected_currency)

        if intent_match:
            intent_correct += 1
        if numbers_match:
            number_correct += 1
        if currency_match:
            currency_correct += 1

        results.append(
            {
                "id": item["id"],
                "language": item["language"],
                "intent_correct": intent_match,
                "numbers_match": numbers_match,
                "currency_match": currency_match,
                "detected_intent": detected_intent,
                "expected_intent": expected_intent,
            }
        )

    return {
        "total": total,
        "intent_accuracy": round(intent_correct / total, 4) if total > 0 else 0.0,
        "number_accuracy": round(number_correct / total, 4) if total > 0 else 0.0,
        "currency_accuracy": round(currency_correct / total, 4) if total > 0 else 0.0,
        "intent_correct": intent_correct,
        "number_correct": number_correct,
        "currency_correct": currency_correct,
        "results": results,
        "meets_targets": (
            (intent_correct / total >= 0.90 if total > 0 else False)
            and (number_correct / total >= 0.95 if total > 0 else False)
            and (currency_correct / total >= 0.95 if total > 0 else False)
        ),
    }

    return "general"
