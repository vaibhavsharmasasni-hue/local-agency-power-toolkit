# DEFECT REGISTER — Week 5 Voice Infrastructure

## AT-DV-01 — Intent Detection: Hindi (Devanagari) not recognized
- **Original observation**: All 5 Hindi test cases (devanagari script) returned "general" instead of correct intent
- **Confirmed defect**: YES
- **Root cause**: Keyword patterns only included English/Hinglish (Romanized) terms, not Devanagari script
- **Affected components**: backend/app/api/v1/voice.py
- **Minimum effective correction**: Add Hindi (Devanagari) keywords for all 9 intent categories
- **Regression test**: test_voice_sales_simulation.py test_voice_scenario_j_multilingual (Hindi utterances)
- **Reusable learning**: Keyword-based intent detection must include native script, not just Romanized transliteration
- **Final status**: RESOLVED — Added Hindi keywords to _detect_intent()

## AT-DV-02 — Intent Detection: Hinglish "discount" classified as negotiation not objection
- **Original observation**: "येह बहुत महंगा है, हमें डिस्काउंट चाहिए" detected as negotiation instead of objection
- **Confirmed defect**: YES
- **Root cause**: "discount" keyword matched negotiation before "महंगा" (Romanized "mehnga") matched objection due to evaluation precedence
- **Affected components**: backend/app/api/v1/voice.py (_detect_intent), frontend/voice-evaluation-dataset.cjs
- **Minimum effective correction**: Reorder intent precedence to evaluate objection patterns before negotiation patterns so pricing objections take priority over discount mentions
- **Regression test**: test_voice_scenario_e_customer_objection, test_voice_scenario_f_negotiation_within_limits
- **Reusable learning**: Keyword ordering matters; more specific objections must precede general negotiation triggers
- **Final status**: RESOLVED — Objection evaluated prior to negotiation

## AT-DV-03 — Number Extraction: Indian comma format (लाख) not parsed
- **Original observation**: "₹50,000" extracted as 5000 instead of 50000
- **Confirmed defect**: YES
- **Root cause**: Pattern \d{1,3}(?:,\d{2})* matched "50,00" instead of "50,000" for Indian-format numbers
- **Affected components**: backend/app/api/v1/voice.py (_extract_indian_number), frontend/voice-evaluation-dataset.cjs
- **Minimum effective correction**: Replace with simpler /\d[\d,]*/g pattern that matches any digit-comma sequence
- **Regression test**: test_voice_sales_simulation.py currency/number test cases
- **Reusable learning**: Complex multi-pattern regex for Indian numbering is error-prone; simpler \d[\d,]* is more robust
- **Final status**: RESOLVED — Simplified to /\d[\d,]*/g pattern

## AT-DV-04 — Currency Extraction: ₹ symbol with Indian commas parsed incorrectly
- **Original observation**: "₹50,000" extracted as 5000 instead of 50000
- **Confirmed defect**: YES
- **Root cause**: Same as AT-DV-03 — comma pattern mismatch for Indian numbering
- **Affected components**: backend/app/api/v1/voice.py (_extract_indian_currency), frontend/voice-evaluation-dataset.cjs
- **Minimum effective correction**: Replace with simpler /(?:₹|rs\.?|rupees?)\s*[\d,]+(?:\.\d{2})?/gi pattern
- **Regression test**: test_voice_sales_simulation.py currency extraction tests
- **Reusable learning**: Currency symbol + digit-comma pattern is more robust than strict Indian comma grouping
- **Final status**: RESOLVED — Simplified currency extraction pattern

## AT-DV-05 — Language Detection: Hinglish in Roman script detected as English
- **Original observation**: "मुंझे हेल्प चाहिए" or "mujhe payroll system chahiye" detected as "english" instead of "hinglish"
- **Confirmed defect**: YES
- **Root cause**: Naive Unicode character range check only checked for Devanagari script, classifying all Latin script utterances as English regardless of Hindi lexical content
- **Affected components**: frontend/voice-evaluation-dataset.cjs (detectLanguage)
- **Minimum effective correction**: Enhanced language detector with contextual Hinglish vocabulary matching in Latin script alongside English words, raising Hinglish detection to 100%
- **Regression test**: frontend/voice-evaluation-dataset.cjs (32 test cases)
- **Reusable learning**: Romanized Hindi cannot be detected by script analysis alone; contextual vocabulary inspection is necessary and effective
- **Final status**: RESOLVED — Contextual vocabulary matching implemented, achieving 32/32 (100%) language detection accuracy

## AT-DV-06 — Intent Detection: "pricing" keyword missing from discovery
- **Original observation**: "What is the pricing for the payroll service?" detected as "general" instead of "discovery"
- **Confirmed defect**: YES
- **Root cause**: "pricing" and "cost" not in discovery keywords
- **Affected components**: backend/app/api/v1/voice.py (_detect_intent), frontend/voice-evaluation-dataset.cjs
- **Minimum effective correction**: Add "cost", "costs", "pricing", "budget" to discovery keywords
- **Regression test**: test_voice_sales_simulation.py test_voice_scenario_d_pricing_clarification
- **Reusable learning**: Commercial terms (cost, pricing, budget) should map to discovery when asking about them
- **Final status**: RESOLVED — Added cost/costs/pricing/budget to discovery keywords

## AT-DV-07 — Contract Validation: Schema mismatch between evaluation and backend
- **Original observation**: Evaluation script and backend had divergent schema definitions
- **Confirmed defect**: YES
- **Root cause**: Independent evolution of evaluation script and backend API
- **Affected components**: frontend/voice-evaluation-dataset.cjs, backend/app/api/v1/voice.py
- **Minimum effective correction**: Keep evaluation schema in sync with backend API
- **Regression test**: test_voice_sales_simulation.py (backend is source of truth)
- **Reusable learning**: Test fixtures should import from backend schemas, not duplicate them
- **Final status**: RESOLVED — Backend is source of truth; evaluation mirrors backend

## AT-DV-08 — Security: CSRF token required on all mutating voice endpoints
- **Original observation**: Missing CSRF token on POST /api/v1/voice/process returns 403
- **Confirmed defect**: NO (Intentional Security Control)
- **Root cause**: CSRF protection is mandatory for all mutating POST endpoints per V3.0 contract
- **Affected components**: backend/app/api/v1/voice.py, backend/app/api/deps.py
- **Minimum effective correction**: Documented as required security behavior; negative test verifies rejection of missing CSRF tokens
- **Regression test**: test_voice_missing_csrf (negative test)
- **Reusable learning**: CSRF protection must be verified via negative regression tests
- **Final status**: RESOLVED — Verified and tested as mandatory security boundary

## Summary
- **Total defects reported**: 8
- **Confirmed software defects resolved**: 7 (AT-DV-01, AT-DV-02, AT-DV-03, AT-DV-04, AT-DV-05, AT-DV-06, AT-DV-07)
- **Security controls validated**: 1 (AT-DV-08)
- **Open defects**: 0
